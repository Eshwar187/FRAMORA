"""
Evaluates Lexical-only, Visual-Embedding-only, and Learned BRollRanker on the
Semantic B-Roll Retrieval Benchmark (v2 Workstreams 4 & 5).
"""

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from sklearn.metrics import roc_auc_score

AI_ROOT = Path(__file__).resolve().parent.parent
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from datasets.broll_semantic_benchmark import build_semantic_broll_splits
from models.broll_ranker import BRollRanker


def _ranking_metrics(recs: List[Dict[str, Any]], scores: List[float]) -> Dict[str, float]:
    grouped = defaultdict(list)
    for r, s in zip(recs, scores):
        grouped[r["source_video_id"]].append((float(s), int(r["label"])))

    mrrs, r1s, r3s, r5s, ndcg3s, ndcg5s = [], [], [], [], [], []
    for _, pairs in grouped.items():
        ranked = sorted(pairs, key=lambda x: x[0], reverse=True)
        tot = sum(l for _, l in ranked)
        mrrs.append(next((1.0 / i for i, (_, l) in enumerate(ranked, 1) if l == 1), 0.0))
        r1s.append(sum(l for _, l in ranked[:1]) / max(1, tot))
        r3s.append(sum(l for _, l in ranked[:3]) / max(1, tot))
        r5s.append(sum(l for _, l in ranked[:5]) / max(1, tot))

        def _ndcg(k: int) -> float:
            dcg = sum(l / np.log2(i + 2) for i, (_, l) in enumerate(ranked[:k]))
            ideal = sorted([l for _, l in ranked], reverse=True)[:k]
            idcg = sum(l / np.log2(i + 2) for i, l in enumerate(ideal))
            return float(dcg / idcg) if idcg > 0 else 0.0

        ndcg3s.append(_ndcg(3))
        ndcg5s.append(_ndcg(5))

    y_true = [int(r["label"]) for r in recs]
    auc = float(roc_auc_score(y_true, scores)) if len(set(y_true)) > 1 else 0.0
    return {
        "roc_auc": round(auc, 4),
        "mrr": round(float(np.mean(mrrs)), 4),
        "recall_at_1": round(float(np.mean(r1s)), 4),
        "recall_at_3": round(float(np.mean(r3s)), 4),
        "recall_at_5": round(float(np.mean(r5s)), 4),
        "ndcg_at_3": round(float(np.mean(ndcg3s)), 4),
        "ndcg_at_5": round(float(np.mean(ndcg5s)), 4),
    }


def run_benchmark(include_summe: bool = True, epochs: int = 30) -> Dict[str, Any]:
    torch.manual_seed(42)
    np.random.seed(42)
    torch.set_num_threads(1)
    torch.backends.mkldnn.enabled = False

    tr, va, te, manifest = build_semantic_broll_splits(include_summe=include_summe, seed=42)

    dx_tr = torch.tensor([r["dialogue_features"] for r in tr], dtype=torch.float32)
    bx_tr = torch.tensor([r["broll_features"] for r in tr], dtype=torch.float32)
    y_tr = torch.tensor([r["label"] for r in tr], dtype=torch.float32)
    loader = DataLoader(TensorDataset(dx_tr, bx_tr, y_tr), batch_size=32, shuffle=True)

    model = BRollRanker(dialogue_dim=12, broll_dim=12, hidden_dim=64, dropout=0.15)
    opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=1e-4)
    pos_w = torch.tensor([(len(y_tr) - y_tr.sum()) / max(1.0, y_tr.sum())], dtype=torch.float32)
    crit = nn.BCEWithLogitsLoss(pos_weight=pos_w)

    dx_va = torch.tensor([r["dialogue_features"] for r in va], dtype=torch.float32)
    bx_va = torch.tensor([r["broll_features"] for r in va], dtype=torch.float32)
    y_va = [int(r["label"]) for r in va]

    best_auc, best_state = -1.0, None
    for _ in range(epochs):
        model.train()
        for db, bb, yb in loader:
            opt.zero_grad()
            loss = crit(model(db, bb), yb)
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            vp = torch.sigmoid(model(dx_va, bx_va)).numpy().tolist()
        v_auc = float(roc_auc_score(y_va, vp)) if len(set(y_va)) > 1 else 0.0
        if v_auc >= best_auc:
            best_auc = v_auc
            best_state = {k: v.clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.eval()
    dx_te = torch.tensor([r["dialogue_features"] for r in te], dtype=torch.float32)
    bx_te = torch.tensor([r["broll_features"] for r in te], dtype=torch.float32)
    with torch.no_grad():
        learned_scores = torch.sigmoid(model(dx_te, bx_te)).numpy().tolist()

    lexical_scores = [float(r["broll_features"][10]) for r in te]
    emb_scores = [float(r["visual_cosine"]) for r in te]

    return {
        "manifest": manifest,
        "best_val_roc_auc": round(best_auc, 4),
        "test_comparison": {
            "lexical_only": _ranking_metrics(te, lexical_scores),
            "visual_embedding_only": _ranking_metrics(te, emb_scores),
            "learned_broll_ranker": _ranking_metrics(te, learned_scores),
        },
    }


def main():
    res_research = run_benchmark(include_summe=True)
    res_ccby = run_benchmark(include_summe=False)
    out = {"research_tvsum_summe": res_research, "commercial_ccby_tvsum_only": res_ccby}
    out_path = AI_ROOT / "reports" / "broll_semantic_v2_eval.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Research (TVSum+SumMe):", json.dumps(res_research["test_comparison"], indent=2))
    print("CC-BY Only (TVSum):", json.dumps(res_ccby["test_comparison"], indent=2))


if __name__ == "__main__":
    main()
