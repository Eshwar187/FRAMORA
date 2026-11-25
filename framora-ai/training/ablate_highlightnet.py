"""
Controlled HighlightNet Ablation & Architecture Comparison (v2 Workstream 3).

Experiments (all selected strictly on validation ROC-AUC, threshold calibrated on val,
and evaluated once on held-out test):
1. logreg_obs7_pooled: Logistic Regression on mean+std of the 7 observed features.
2. highlightnet_16d_padded: Original 16-dim HighlightNet (hidden=64, layers=2).
3. highlightnet_32d_with_mask: 16 features + 16 availability_mask channels (hidden=32, layers=1).
4. highlightnet_obs7_compact: Observed-7-dim HighlightNet (hidden=32, layers=1, dropout=0.3).
5. temporal_conv_statpool_obs7: Conv1D + Mean/Max/Attention Statistical Pooling (hidden=32).
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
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

AI_ROOT = Path(__file__).resolve().parent.parent
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from datasets.tvsum_summe_loader import load_tvsum_summe_dataset
from models.highlightnet import HighlightNet

OBS_IDX = [8, 9, 10, 11, 12, 13, 15]


class TemporalConvStatPoolNet(nn.Module):
    """Lightweight Conv1D + Mean/Max/Attention pooling for low-sample temporal highlight detection."""

    def __init__(self, input_dim: int = 7, hidden_dim: int = 32, dropout: float = 0.3):
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv1d(input_dim, hidden_dim, kernel_size=3, padding=1),
            nn.BatchNorm1d(hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Conv1d(hidden_dim, hidden_dim, kernel_size=3, padding=1),
            nn.BatchNorm1d(hidden_dim),
            nn.GELU(),
        )
        self.attn = nn.Sequential(nn.Linear(hidden_dim, 16), nn.Tanh(), nn.Linear(16, 1))
        self.head = nn.Sequential(
            nn.LayerNorm(hidden_dim * 3),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim * 3, 1),
        )

    def forward(self, x: torch.Tensor):
        h = self.stem(x.transpose(1, 2)).transpose(1, 2)  # [B, T, H]
        w = torch.softmax(self.attn(h).squeeze(-1), dim=-1)  # [B, T]
        attn_pool = torch.bmm(w.unsqueeze(1), h).squeeze(1)
        mean_pool = h.mean(dim=1)
        max_pool = h.max(dim=1).values
        feat = torch.cat([mean_pool, max_pool, attn_pool], dim=-1)
        return self.head(feat).squeeze(-1), w


def _calibrate_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.25, 0.75, 51):
        f1 = f1_score(y_true, (y_prob >= t).astype(int), zero_division=0)
        if f1 > best_f1:
            best_f1 = f1
            best_t = float(t)
    return round(best_t, 4)


def _compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float, gtscores: List[float] = None) -> Dict[str, float]:
    y_pred = (y_prob >= threshold).astype(int)
    m = {
        "threshold": threshold,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4) if len(set(y_true)) > 1 else 0.0,
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4) if len(set(y_true)) > 1 else 0.0,
    }
    if gtscores is not None:
        rho, _ = spearmanr(gtscores, y_prob)
        m["spearman_rho"] = round(float(0.0 if np.isnan(rho) else rho), 4)
    return m


def _run_torch_experiment(
    name: str,
    model_fn,
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    x_va: np.ndarray,
    y_va: np.ndarray,
    x_te: np.ndarray,
    y_te: np.ndarray,
    te_gt: List[float],
    epochs: int = 30,
    lr: float = 1e-3,
    weight_decay: float = 1e-3,
    use_pos_weight: bool = True,
    seed: int = 42,
) -> Dict[str, Any]:
    torch.manual_seed(seed)
    np.random.seed(seed)
    torch.set_num_threads(1)
    torch.backends.mkldnn.enabled = False
    model = model_fn()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    pos_w = torch.tensor([(len(y_tr) - y_tr.sum()) / max(1.0, y_tr.sum())], dtype=torch.float32)
    crit = nn.BCEWithLogitsLoss(pos_weight=pos_w if use_pos_weight else None)

    tr_loader = DataLoader(
        TensorDataset(torch.from_numpy(x_tr), torch.from_numpy(y_tr)),
        batch_size=32,
        shuffle=True,
    )

    best_auc, best_loss, best_state, best_epoch = -1.0, float("inf"), None, 0
    for ep in range(1, epochs + 1):
        model.train()
        for xb, yb in tr_loader:
            opt.zero_grad()
            logits, _ = model(xb)
            loss = crit(logits, yb)
            loss.backward()
            opt.step()

        model.eval()
        with torch.no_grad():
            va_logits, _ = model(torch.from_numpy(x_va))
            va_loss = float(nn.BCEWithLogitsLoss()(va_logits, torch.from_numpy(y_va)).item())
            va_prob = torch.sigmoid(va_logits).numpy()
        va_auc = float(roc_auc_score(y_va.astype(int), va_prob))
        if (va_auc > best_auc + 1e-6) or (abs(va_auc - best_auc) <= 1e-6 and va_loss < best_loss):
            best_auc, best_loss, best_epoch = va_auc, va_loss, ep
            best_state = {k: v.clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        va_prob = torch.sigmoid(model(torch.from_numpy(x_va))[0]).numpy()
        te_prob = torch.sigmoid(model(torch.from_numpy(x_te))[0]).numpy()

    cal_thresh = _calibrate_threshold(y_va.astype(int), va_prob)
    return {
        "experiment": name,
        "params": sum(p.numel() for p in model.parameters()),
        "best_epoch": best_epoch,
        "val_metrics": _compute_metrics(y_va.astype(int), va_prob, cal_thresh),
        "test_metrics_at_0_5": _compute_metrics(y_te.astype(int), te_prob, 0.5, te_gt),
        "test_metrics_val_calibrated": _compute_metrics(y_te.astype(int), te_prob, cal_thresh, te_gt),
    }


def main():
    tr, va, te, manifest = load_tvsum_summe_dataset(save_manifest_file=False)
    y_tr = np.array([r["label"] for r in tr], dtype=np.float32)
    y_va = np.array([r["label"] for r in va], dtype=np.float32)
    y_te = np.array([r["label"] for r in te], dtype=np.float32)
    te_gt = [r["gtscore_mean"] for r in te]

    f_tr = np.array([r["features"] for r in tr], dtype=np.float32)
    f_va = np.array([r["features"] for r in va], dtype=np.float32)
    f_te = np.array([r["features"] for r in te], dtype=np.float32)

    m_tr = np.array([r["availability_masks"] for r in tr], dtype=np.float32)
    m_va = np.array([r["availability_masks"] for r in va], dtype=np.float32)
    m_te = np.array([r["availability_masks"] for r in te], dtype=np.float32)

    results: List[Dict[str, Any]] = []

    # 1. Logistic Regression on pooled observed 7 dims
    def _pool(arr):
        sub = arr[:, :, OBS_IDX]
        return np.concatenate([sub.mean(axis=1), sub.std(axis=1)], axis=1)

    clf = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)
    clf.fit(_pool(f_tr), y_tr.astype(int))
    lr_va = clf.predict_proba(_pool(f_va))[:, 1]
    lr_te = clf.predict_proba(_pool(f_te))[:, 1]
    lr_t = _calibrate_threshold(y_va.astype(int), lr_va)
    results.append({
        "experiment": "logreg_obs7_pooled",
        "params": 15,
        "best_epoch": 1,
        "val_metrics": _compute_metrics(y_va.astype(int), lr_va, lr_t),
        "test_metrics_at_0_5": _compute_metrics(y_te.astype(int), lr_te, 0.5, te_gt),
        "test_metrics_val_calibrated": _compute_metrics(y_te.astype(int), lr_te, lr_t, te_gt),
    })

    # 2. Original 16-dim padded HighlightNet
    results.append(_run_torch_experiment(
        "highlightnet_16d_padded",
        lambda: HighlightNet(input_dim=16, hidden_dim=64, num_layers=2, dropout=0.2),
        f_tr, y_tr, f_va, y_va, f_te, y_te, te_gt, epochs=25, lr=1e-3, weight_decay=1e-4,
    ))

    # 3. 32-dim (16 features + 16 mask channels) compact HighlightNet
    results.append(_run_torch_experiment(
        "highlightnet_32d_with_mask",
        lambda: HighlightNet(input_dim=32, hidden_dim=32, num_layers=1, dropout=0.3),
        np.concatenate([f_tr, m_tr], axis=-1), y_tr,
        np.concatenate([f_va, m_va], axis=-1), y_va,
        np.concatenate([f_te, m_te], axis=-1), y_te, te_gt,
        epochs=30, lr=1e-3, weight_decay=1e-3,
    ))

    # 4. Compact observed-7-dim HighlightNet
    results.append(_run_torch_experiment(
        "highlightnet_obs7_compact",
        lambda: HighlightNet(input_dim=7, hidden_dim=32, num_layers=1, dropout=0.3),
        f_tr[:, :, OBS_IDX], y_tr,
        f_va[:, :, OBS_IDX], y_va,
        f_te[:, :, OBS_IDX], y_te, te_gt,
        epochs=30, lr=1e-3, weight_decay=1e-3,
    ))

    # 5. Conv1D + Mean/Max/Attention Statistical Pooling (obs 7 dims)
    results.append(_run_torch_experiment(
        "temporal_conv_statpool_obs7",
        lambda: TemporalConvStatPoolNet(input_dim=7, hidden_dim=32, dropout=0.3),
        f_tr[:, :, OBS_IDX], y_tr,
        f_va[:, :, OBS_IDX], y_va,
        f_te[:, :, OBS_IDX], y_te, te_gt,
        epochs=30, lr=1e-3, weight_decay=2e-3,
    ))

    out_path = AI_ROOT / "reports" / "highlightnet_v2_ablation.json"
    out_path.write_text(json.dumps({"splits": manifest, "experiments": results}, indent=2), encoding="utf-8")
    for r in results:
        vm = r["val_metrics"]
        tm = r["test_metrics_val_calibrated"]
        print(
            f"{r['experiment']:28s} | params={r['params']:6d} | "
            f"val_auc={vm['roc_auc']:.4f} | test_auc={tm['roc_auc']:.4f} | "
            f"test_pr={tm['pr_auc']:.4f} | test_f1={tm['f1']:.4f} | rho={tm['spearman_rho']:.4f}"
        )


if __name__ == "__main__":
    main()
