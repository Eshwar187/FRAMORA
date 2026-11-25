"""
Checkpoint saving, resume support, and model version registry utilities.
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import torch


REGISTRY_PATH = Path(__file__).resolve().parent.parent / "checkpoints" / "model_registry.json"


def is_better_checkpoint(
    val_auc: float,
    val_loss: float,
    best_auc: float,
    best_loss: float,
    tol: float = 1e-6,
) -> bool:
    """Primary criterion: higher validation ROC-AUC; tie-breaker: lower validation loss."""
    if val_auc > best_auc + tol:
        return True
    if abs(val_auc - best_auc) <= tol and val_loss < best_loss:
        return True
    return False


def save_checkpoint(
    checkpoint_path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    epoch: int,
    best_metric: float,
    config: Dict[str, Any],
    best_loss: float = float("inf"),
    history: Optional[list] = None,
) -> None:
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = checkpoint_path.with_suffix(".tmp")
    payload = {
        "epoch": epoch,
        "best_metric": best_metric,
        "best_loss": best_loss,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "config": config,
        "history": history or [],
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }
    torch.save(payload, tmp_path)
    for attempt in range(5):
        try:
            tmp_path.replace(checkpoint_path)
            return
        except PermissionError:
            if attempt == 4:
                torch.save(payload, checkpoint_path)
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
                return
            time.sleep(0.05)


def load_checkpoint(
    checkpoint_path: Path,
    model: torch.nn.Module,
    optimizer: Optional[torch.optim.Optimizer] = None,
    map_location: str = "cpu",
) -> Tuple[int, float]:
    from typing import Tuple as _T  # noqa: F401
    ckpt = torch.load(checkpoint_path, map_location=map_location, weights_only=True)
    model.load_state_dict(ckpt["model_state_dict"])
    if optimizer is not None and "optimizer_state_dict" in ckpt:
        optimizer.load_state_dict(ckpt["optimizer_state_dict"])
    return int(ckpt.get("epoch", 0)), float(ckpt.get("best_metric", 0.0))


def register_model_version(
    model_name: str,
    version: str,
    checkpoint_path: str,
    metrics: Dict[str, Any],
    training_type: str,
) -> Dict[str, Any]:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    registry: Dict[str, Any] = {}
    if REGISTRY_PATH.exists():
        registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    registry[f"{model_name}:{version}"] = {
        "model_name": model_name,
        "version": version,
        "training_type": training_type,
        "checkpoint_path": checkpoint_path,
        "metrics": metrics,
        "registered_at": datetime.now(timezone.utc).isoformat(),
    }
    REGISTRY_PATH.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    return registry[f"{model_name}:{version}"]
