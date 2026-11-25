"""
Training & Evaluation Script for B-Roll Ranker v1 (Custom Ranking Head from Scratch).
Evaluates ROC-AUC, F1, Accuracy, and per-source-video MRR / Precision@3 on held-out test split.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Any, List
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score

AI_ROOT = Path(__file__).resolve().parent.parent
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from datasets.preprocess import generate_broll_ranker_dataset
from datasets.broll_real_dataset import load_real_broll_dataset, RAW_DIR as BROLL_RAW_DIR
from models.broll_ranker import BRollRanker
from training.checkpoint_utils import (
    save_checkpoint,
    load_checkpoint,
    register_model_version,
    is_better_checkpoint,
)


def evaluate_ranker(
    model: nn.Module,
    recs: List[Dict[str, Any]],
    batch_size: int,
    device: torch.device,
) -> Dict[str, float]:
    model.eval()
    dx = torch.tensor([r["dialogue_features"] for r in recs], dtype=torch.float32)
    bx = torch.tensor([r["broll_features"] for r in recs], dtype=torch.float32)
    y = torch.tensor([r["label"] for r in recs], dtype=torch.float32)
    loader = DataLoader(TensorDataset(dx, bx, y), batch_size=batch_size, shuffle=False)

    probs_all = []
    criterion = nn.BCEWithLogitsLoss()
    total_loss = 0.0
    with torch.no_grad():
        for d_b, b_b, y_b in loader:
            d_b, b_b, y_b = d_b.to(device), b_b.to(device), y_b.to(device)
            logits = model(d_b, b_b)
            total_loss += float(criterion(logits, y_b).item()) * len(y_b)
            probs_all.extend(torch.sigmoid(logits).cpu().numpy().tolist())

    y_true = np.array([r["label"] for r in recs], dtype=int)
    y_prob = np.array(probs_all, dtype=float)
    y_pred = (y_prob >= 0.5).astype(int)

    # Per-source-video ranking metrics (MRR & Precision@3)
    grouped = defaultdict(list)
    for rec, p in zip(recs, probs_all):
        grouped[rec["source_video_id"]].append((p, int(rec["label"])))

    mrr_scores, r1_scores, r3_scores, r5_scores, ndcg3_scores, ndcg5_scores = [], [], [], [], [], []
    for _, pairs in grouped.items():
        ranked = sorted(pairs, key=lambda x: x[0], reverse=True)
        total_pos = sum(lbl for _, lbl in ranked)
        rr = 0.0
        for rank_idx, (_, lbl) in enumerate(ranked, start=1):
            if lbl == 1:
                rr = 1.0 / rank_idx
                break
        mrr_scores.append(rr)

        def _recall_at(k: int) -> float:
            if total_pos == 0:
                return 0.0
            return sum(lbl for _, lbl in ranked[:k]) / total_pos

        def _ndcg_at(k: int) -> float:
            dcg = sum(lbl / np.log2(idx + 2) for idx, (_, lbl) in enumerate(ranked[:k]))
            ideal = sorted([lbl for _, lbl in ranked], reverse=True)[:k]
            idcg = sum(lbl / np.log2(idx + 2) for idx, lbl in enumerate(ideal))
            return float(dcg / idcg) if idcg > 0 else 0.0

        r1_scores.append(_recall_at(1))
        r3_scores.append(_recall_at(3))
        r5_scores.append(_recall_at(5))
        ndcg3_scores.append(_ndcg_at(3))
        ndcg5_scores.append(_ndcg_at(5))

    return {
        "loss": round(total_loss / max(1, len(y_true)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4) if len(set(y_true)) > 1 else 0.0,
        "mrr": round(float(np.mean(mrr_scores)), 4),
        "recall_at_1": round(float(np.mean(r1_scores)), 4),
        "recall_at_3": round(float(np.mean(r3_scores)), 4),
        "recall_at_5": round(float(np.mean(r5_scores)), 4),
        "ndcg_at_3": round(float(np.mean(ndcg3_scores)), 4),
        "ndcg_at_5": round(float(np.mean(ndcg5_scores)), 4),
        "precision_at_3": round(float(np.mean([sum(lbl for _, lbl in sorted(p, key=lambda x: x[0], reverse=True)[:3]) / max(1, min(3, len(p))) for p in grouped.values()])), 4),
    }


def evaluate_lexical_baseline(recs: List[Dict[str, Any]]) -> Dict[str, float]:
    """Ranks candidates solely by lexical overlap (dim 10) for comparison."""
    grouped = defaultdict(list)
    for rec in recs:
        grouped[rec["source_video_id"]].append((float(rec["broll_features"][10]), int(rec["label"])))
    mrrs, r3s, ndcg5s = [], [], []
    for _, pairs in grouped.items():
        ranked = sorted(pairs, key=lambda x: x[0], reverse=True)
        total_pos = sum(lbl for _, lbl in ranked)
        rr = next((1.0 / i for i, (_, l) in enumerate(ranked, 1) if l == 1), 0.0)
        mrrs.append(rr)
        r3s.append(sum(l for _, l in ranked[:3]) / max(1, total_pos))
        dcg = sum(l / np.log2(i + 2) for i, (_, l) in enumerate(ranked[:5]))
        idcg = sum(l / np.log2(i + 2) for i, l in enumerate(sorted([l for _, l in ranked], reverse=True)[:5]))
        ndcg5s.append(dcg / idcg if idcg > 0 else 0.0)
    return {
        "mrr": round(float(np.mean(mrrs)), 4),
        "recall_at_3": round(float(np.mean(r3s)), 4),
        "ndcg_at_5": round(float(np.mean(ndcg5s)), 4),
    }


def main(resume: bool = False, dataset: str = "auto") -> Dict[str, Any]:
    cfg_path = AI_ROOT / "configs" / "broll_ranker_v1.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cpu":
        torch.backends.mkldnn.enabled = False

    has_real = (
        (BROLL_RAW_DIR / "eccv16_dataset_tvsum_google_pool5.h5").exists()
        and (BROLL_RAW_DIR / "tvsum" / "ydata-tvsum50.mat").exists()
        and (BROLL_RAW_DIR / "eccv16_dataset_summe_google_pool5.h5").exists()
    )
    use_real = (dataset == "real") or (dataset == "auto" and has_real)
    if use_real:
        train_recs, val_recs, test_recs, manifest = load_real_broll_dataset(seed=cfg["seed"])
        dataset_mode = "tvsum_summe_real_broll"
    else:
        train_recs, val_recs, test_recs, manifest = generate_broll_ranker_dataset(
            feature_dim=cfg["dialogue_dim"], seed=cfg["seed"]
        )
        dataset_mode = "synthetic_fallback"

    dx = torch.tensor([r["dialogue_features"] for r in train_recs], dtype=torch.float32)
    bx = torch.tensor([r["broll_features"] for r in train_recs], dtype=torch.float32)
    y = torch.tensor([r["label"] for r in train_recs], dtype=torch.float32)
    train_loader = DataLoader(TensorDataset(dx, bx, y), batch_size=cfg["batch_size"], shuffle=True)

    model = BRollRanker(
        dialogue_dim=cfg["dialogue_dim"],
        broll_dim=cfg["broll_dim"],
        hidden_dim=cfg["hidden_dim"],
        dropout=cfg["dropout"],
    ).to(device)

    pos_count = sum(1 for r in train_recs if r["label"] >= 0.5)
    neg_count = max(1, len(train_recs) - pos_count)
    pos_weight = torch.tensor([neg_count / max(1, pos_count)], dtype=torch.float32, device=device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["learning_rate"], weight_decay=cfg["weight_decay"])
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    use_amp = bool(cfg.get("use_amp", False) and device.type == "cuda")
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    ckpt_dir = AI_ROOT / "checkpoints" / "broll_ranker_v1"
    latest_ckpt = ckpt_dir / "latest.pt"
    best_ckpt = ckpt_dir / "best.pt"

    start_epoch = 0
    best_val_auc = -1.0
    best_val_loss = float("inf")
    history = []
    if resume and latest_ckpt.exists():
        start_epoch, best_val_auc = load_checkpoint(latest_ckpt, model, optimizer, map_location=str(device))

    for epoch in range(start_epoch + 1, cfg["epochs"] + 1):
        model.train()
        train_loss_sum = 0.0
        train_count = 0
        for d_b, b_b, y_b in train_loader:
            d_b, b_b, y_b = d_b.to(device), b_b.to(device), y_b.to(device)
            optimizer.zero_grad()
            with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                logits = model(d_b, b_b)
                loss = criterion(logits, y_b)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            train_loss_sum += float(loss.item()) * len(y_b)
            train_count += len(y_b)

        val_metrics = evaluate_ranker(model, val_recs, cfg["batch_size"], device)
        history.append({
            "epoch": epoch,
            "train_loss": round(train_loss_sum / max(1, train_count), 4),
            "val": val_metrics,
        })
        if is_better_checkpoint(val_metrics["roc_auc"], val_metrics["loss"], best_val_auc, best_val_loss):
            best_val_auc = val_metrics["roc_auc"]
            best_val_loss = val_metrics["loss"]
            save_checkpoint(
                best_ckpt, model, optimizer, epoch, best_val_auc, cfg,
                best_loss=best_val_loss, history=history,
            )
        save_checkpoint(
            latest_ckpt, model, optimizer, epoch, best_val_auc, cfg,
            best_loss=best_val_loss, history=history,
        )

    load_checkpoint(best_ckpt, model, map_location=str(device))
    test_metrics = evaluate_ranker(model, test_recs, cfg["batch_size"], device)
    baseline_metrics = evaluate_lexical_baseline(test_recs)

    report = {
        "model_name": cfg["model_name"],
        "version": cfg["version"],
        "architecture": cfg["architecture"],
        "training_type": cfg["training_type"],
        "dataset_mode": dataset_mode,
        "device": str(device),
        "amp_enabled": use_amp,
        "epochs_completed": len(history),
        "dataset_manifest": manifest,
        "best_val_roc_auc": best_val_auc,
        "best_val_loss": best_val_loss,
        "baseline_comparison": {"lexical_overlap_baseline": baseline_metrics},
        "history": history,
        "test_metrics": test_metrics,
        "checkpoint_path": str(best_ckpt.relative_to(AI_ROOT.parent)),
    }

    report_path = AI_ROOT / "reports" / "broll_ranker_v1_eval.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    register_model_version(
        model_name=cfg["model_name"],
        version=cfg["version"],
        checkpoint_path=report["checkpoint_path"],
        metrics=test_metrics,
        training_type=cfg["training_type"],
    )
    print("B-Roll Ranker v1 training complete. Test metrics:", json.dumps(test_metrics))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dataset", choices=["auto", "real", "synthetic"], default="auto")
    args = parser.parse_args()
    main(resume=args.resume, dataset=args.dataset)
