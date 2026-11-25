"""
Training & Evaluation Script for HighlightNet v1 (Custom Temporal Model from Scratch).
Supports mixed precision (when CUDA available), checkpoint saving/resuming,
source-video-level split evaluation, and model registry versioning.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Any
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score

AI_ROOT = Path(__file__).resolve().parent.parent
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from datasets.preprocess import generate_highlightnet_dataset
from datasets.tvsum_summe_loader import load_tvsum_summe_dataset, RAW_DIR as TVSUM_RAW_DIR
from models.highlightnet import HighlightNet
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from scipy.stats import spearmanr
from training.checkpoint_utils import (
    save_checkpoint,
    load_checkpoint,
    register_model_version,
    is_better_checkpoint,
)


def evaluate_split(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    gtscores: list = None,
) -> Dict[str, float]:
    model.eval()
    all_probs, all_labels = [], []
    total_loss = 0.0
    criterion = nn.BCEWithLogitsLoss()

    with torch.no_grad():
        for xb, yb in loader:
            xb, yb = xb.to(device), yb.to(device)
            logits, _ = model(xb)
            loss = criterion(logits, yb)
            total_loss += float(loss.item()) * len(yb)
            probs = torch.sigmoid(logits).cpu().numpy()
            all_probs.extend(probs.tolist())
            all_labels.extend(yb.cpu().numpy().tolist())

    y_true = np.array(all_labels, dtype=int)
    y_prob = np.array(all_probs, dtype=float)
    y_pred = (y_prob >= 0.5).astype(int)

    metrics = {
        "loss": round(total_loss / max(1, len(y_true)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4) if len(set(y_true)) > 1 else 0.0,
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4) if len(set(y_true)) > 1 else 0.0,
    }
    if gtscores and len(gtscores) == len(y_prob):
        rho, _ = spearmanr(gtscores, y_prob)
        metrics["spearman_rho"] = round(float(0.0 if np.isnan(rho) else rho), 4)
    return metrics


def evaluate_baselines(train_recs, test_recs) -> Dict[str, Dict[str, float]]:
    """Evaluates simple heuristic and linear baselines on the exact same held-out test split."""
    obs_idx = [8, 9, 10, 11, 12, 13, 15]

    def _pool(recs):
        arr = np.array([r["features"] for r in recs], dtype=np.float32)[:, :, obs_idx]
        return np.concatenate([arr.mean(axis=1), arr.std(axis=1)], axis=1)

    y_train = np.array([r["label"] for r in train_recs], dtype=int)
    y_test = np.array([r["label"] for r in test_recs], dtype=int)

    # 1. Heuristic visual salience baseline (mean of scene_change, motion_intensity, visual_change)
    test_arr = np.array([r["features"] for r in test_recs], dtype=np.float32)
    heur_prob = test_arr[:, :, [8, 9, 11]].mean(axis=(1, 2))
    heur_pred = (heur_prob >= float(np.median(heur_prob))).astype(int)

    # 2. Logistic Regression on pooled observed features
    X_tr, X_te = _pool(train_recs), _pool(test_recs)
    clf = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)
    clf.fit(X_tr, y_train)
    lr_prob = clf.predict_proba(X_te)[:, 1]
    lr_pred = (lr_prob >= 0.5).astype(int)

    def _pack(prob, pred):
        return {
            "accuracy": round(float(accuracy_score(y_test, pred)), 4),
            "f1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, prob)), 4) if len(set(y_test)) > 1 else 0.0,
            "pr_auc": round(float(average_precision_score(y_test, prob)), 4) if len(set(y_test)) > 1 else 0.0,
        }

    return {
        "visual_heuristic_baseline": _pack(heur_prob, heur_pred),
        "logistic_regression_baseline": _pack(lr_prob, lr_pred),
    }


def main(resume: bool = False, dataset: str = "auto") -> Dict[str, Any]:
    cfg_path = AI_ROOT / "configs" / "highlightnet_v1.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    torch.set_num_threads(1)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cpu":
        torch.backends.mkldnn.enabled = False

    has_real = (
        (TVSUM_RAW_DIR / "eccv16_dataset_tvsum_google_pool5.h5").exists()
        and (TVSUM_RAW_DIR / "eccv16_dataset_summe_google_pool5.h5").exists()
    )
    use_real = (dataset == "real") or (dataset == "auto" and has_real)

    if use_real:
        train_recs, val_recs, test_recs, manifest = load_tvsum_summe_dataset(
            seq_len=cfg["seq_len"], seed=cfg["seed"]
        )
        dataset_mode = "tvsum_summe_real"
    else:
        train_recs, val_recs, test_recs, manifest = generate_highlightnet_dataset(
            seq_len=cfg["seq_len"], input_dim=cfg.get("base_input_dim", 16), seed=cfg["seed"]
        )
        dataset_mode = "synthetic_fallback"

    uses_masks = bool(cfg.get("uses_availability_masks", False))

    def to_loader(recs, shuffle=False):
        feats = np.array([r["features"] for r in recs], dtype=np.float32)
        if uses_masks:
            if "availability_masks" in recs[0]:
                masks = np.array([r["availability_masks"] for r in recs], dtype=np.float32)
            else:
                masks = np.ones_like(feats, dtype=np.float32)
            feats = np.concatenate([feats, masks], axis=-1)
        x = torch.from_numpy(feats)
        y = torch.tensor([r["label"] for r in recs], dtype=torch.float32)
        return DataLoader(TensorDataset(x, y), batch_size=cfg["batch_size"], shuffle=shuffle)

    train_loader = to_loader(train_recs, shuffle=True)
    val_loader = to_loader(val_recs)
    test_loader = to_loader(test_recs)

    model = HighlightNet(
        input_dim=cfg["input_dim"],
        hidden_dim=cfg["hidden_dim"],
        num_layers=cfg["num_layers"],
        dropout=cfg["dropout"],
    ).to(device)

    pos_count = sum(1 for r in train_recs if r["label"] >= 0.5)
    neg_count = max(1, len(train_recs) - pos_count)
    pos_weight = torch.tensor([neg_count / max(1, pos_count)], dtype=torch.float32, device=device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["learning_rate"], weight_decay=cfg["weight_decay"])
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    use_amp = bool(cfg.get("use_amp", False) and device.type == "cuda")
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    ckpt_dir = AI_ROOT / "checkpoints" / "highlightnet_v1"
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
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad()
            with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                logits, _ = model(xb)
                loss = criterion(logits, yb)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            train_loss_sum += float(loss.item()) * len(yb)
            train_count += len(yb)

        val_metrics = evaluate_split(model, val_loader, device)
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
    test_gtscores = [r.get("gtscore_mean") for r in test_recs] if all("gtscore_mean" in r for r in test_recs) else None
    test_metrics = evaluate_split(model, test_loader, device, gtscores=test_gtscores)
    baseline_metrics = evaluate_baselines(train_recs, test_recs)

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
        "baseline_comparison": baseline_metrics,
        "history": history,
        "test_metrics": test_metrics,
        "checkpoint_path": str(best_ckpt.relative_to(AI_ROOT.parent)),
    }

    report_path = AI_ROOT / "reports" / "highlightnet_v1_eval.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    register_model_version(
        model_name=cfg["model_name"],
        version=cfg["version"],
        checkpoint_path=report["checkpoint_path"],
        metrics=test_metrics,
        training_type=cfg["training_type"],
    )
    print("HighlightNet v1 training complete. Test metrics:", json.dumps(test_metrics))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dataset", choices=["auto", "real", "synthetic"], default="auto")
    args = parser.parse_args()
    main(resume=args.resume, dataset=args.dataset)
