"""
FRAMORA AI Unified Model Inference Interface.
Supports lazy PyTorch & checkpoint loading so FastAPI can import it cleanly
even in lightweight 512 MB environments where PyTorch or checkpoints are absent.
"""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

AI_ROOT = Path(__file__).resolve().parent.parent


class InferenceUnavailableError(RuntimeError):
    """Raised when neural inference is requested but torch or checkpoint is unavailable."""


class CheckpointIncompatibleError(ValueError):
    """Raised when a model checkpoint fails metadata or tensor-shape validation."""


def _sha256_file(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class FramoraInferenceEngine:
    """Unified inference interface for HighlightNet v1, B-Roll Ranker v1, and Edit Intelligence."""

    def __init__(self, ai_root: Optional[Path] = None):
        self.ai_root = ai_root or AI_ROOT
        self._highlightnet = None
        self._broll_ranker = None

    @property
    def torch_available(self) -> bool:
        return importlib.util.find_spec("torch") is not None

    def get_status(self) -> Dict[str, Any]:
        registry_path = self.ai_root / "checkpoints" / "model_registry.json"
        registry = {}
        if registry_path.exists():
            registry = json.loads(registry_path.read_text(encoding="utf-8"))

        hn_ckpt = self.ai_root / "checkpoints" / "highlightnet_v1" / "best.pt"
        br_ckpt = self.ai_root / "checkpoints" / "broll_ranker_v1" / "best.pt"

        hn_entries = [v for k, v in registry.items() if k.startswith("highlightnet:")]
        hn_latest = sorted(hn_entries, key=lambda x: x.get("registered_at", ""))[-1] if hn_entries else None
        br_entries = [v for k, v in registry.items() if k.startswith("broll_ranker:")]
        br_latest = sorted(br_entries, key=lambda x: x.get("registered_at", ""))[-1] if br_entries else None

        return {
            "torch_available": self.torch_available,
            "models": {
                "highlightnet_v1": {
                    "checkpoint_exists": hn_ckpt.exists(),
                    "checkpoint_sha256": _sha256_file(hn_ckpt),
                    "ready": self.torch_available and hn_ckpt.exists(),
                    "registry": hn_latest,
                },
                "broll_ranker_v1": {
                    "checkpoint_exists": br_ckpt.exists(),
                    "checkpoint_sha256": _sha256_file(br_ckpt),
                    "ready": self.torch_available and br_ckpt.exists(),
                    "registry": br_latest,
                },
                "framora_asr_v1": {
                    "status": "colab_notebook_ready",
                    "ready": False,
                },
                "framora_vision_v1": {
                    "status": "colab_notebook_ready",
                    "ready": False,
                },
                "edit_intelligence_v1": {
                    "status": "active",
                    "ready": True,
                },
            },
        }

    def _ensure_torch(self):
        if not self.torch_available:
            raise InferenceUnavailableError(
                "PyTorch is not installed in this environment; neural inference is unavailable."
            )
        import torch
        if not torch.cuda.is_available():
            torch.backends.mkldnn.enabled = False
        return torch

    @staticmethod
    def validate_highlightnet_checkpoint(ckpt: Dict[str, Any]) -> Dict[str, Any]:
        """Validates checkpoint metadata and weight tensor shapes before instantiation."""
        if not isinstance(ckpt, dict) or "model_state_dict" not in ckpt:
            raise CheckpointIncompatibleError("Checkpoint missing 'model_state_dict'.")
        cfg = ckpt.get("config")
        if not isinstance(cfg, dict):
            raise CheckpointIncompatibleError("Checkpoint missing 'config' metadata.")

        input_dim = int(cfg.get("input_dim", -1))
        hidden_dim = int(cfg.get("hidden_dim", -1))
        num_layers = int(cfg.get("num_layers", -1))
        arch = cfg.get("architecture", "")
        if input_dim not in (16, 32) or hidden_dim <= 0 or num_layers <= 0:
            raise CheckpointIncompatibleError(
                f"Invalid HighlightNet dimensions in checkpoint config: input_dim={input_dim}, hidden_dim={hidden_dim}, num_layers={num_layers}"
            )
        if arch == "HighlightNet32dWithMask" and (input_dim != 32 or not cfg.get("uses_availability_masks", False)):
            raise CheckpointIncompatibleError(
                "HighlightNet32dWithMask checkpoint must have input_dim=32 and uses_availability_masks=True."
            )

        state = ckpt["model_state_dict"]
        stem_w = state.get("conv_stem.0.weight")
        if stem_w is None or tuple(stem_w.shape) != (hidden_dim, input_dim, 3):
            raise CheckpointIncompatibleError(
                f"conv_stem.0.weight shape {tuple(stem_w.shape) if stem_w is not None else None} "
                f"does not match expected ({hidden_dim}, {input_dim}, 3)."
            )
        return cfg

    def _load_highlightnet(self):
        if self._highlightnet is not None:
            return self._highlightnet
        torch = self._ensure_torch()
        ckpt_path = self.ai_root / "checkpoints" / "highlightnet_v1" / "best.pt"
        if not ckpt_path.exists():
            raise InferenceUnavailableError(f"HighlightNet checkpoint not found at {ckpt_path}")

        if str(self.ai_root) not in sys.path:
            sys.path.insert(0, str(self.ai_root))
        from models.highlightnet import HighlightNet

        ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
        cfg = self.validate_highlightnet_checkpoint(ckpt)
        model = HighlightNet(
            input_dim=cfg["input_dim"],
            hidden_dim=cfg["hidden_dim"],
            num_layers=cfg["num_layers"],
            dropout=cfg.get("dropout", 0.3),
        )
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        self._highlightnet = model
        self._highlightnet_input_dim = int(cfg["input_dim"])
        return model

    def _load_broll_ranker(self):
        if self._broll_ranker is not None:
            return self._broll_ranker
        torch = self._ensure_torch()
        ckpt_path = self.ai_root / "checkpoints" / "broll_ranker_v1" / "best.pt"
        if not ckpt_path.exists():
            raise InferenceUnavailableError(f"B-Roll Ranker checkpoint not found at {ckpt_path}")

        if str(self.ai_root) not in sys.path:
            sys.path.insert(0, str(self.ai_root))
        from models.broll_ranker import BRollRanker

        ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
        cfg = ckpt.get("config", {})
        model = BRollRanker(
            dialogue_dim=cfg.get("dialogue_dim", 12),
            broll_dim=cfg.get("broll_dim", 12),
            hidden_dim=cfg.get("hidden_dim", 64),
            dropout=cfg.get("dropout", 0.15),
        )
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        self._broll_ranker = model
        return model

    def predict_highlight_scores(
        self,
        feature_sequences: List[List[List[float]]],
        availability_masks: Optional[List[List[List[float]]]] = None,
    ) -> List[Dict[str, Any]]:
        """Scores candidate temporal windows [N, seq_len, 16|32] with HighlightNet."""
        torch = self._ensure_torch()
        model = self._load_highlightnet()
        expected_dim = getattr(self, "_highlightnet_input_dim", 16)
        with torch.no_grad():
            x = torch.tensor(feature_sequences, dtype=torch.float32)
            if expected_dim == 32 and x.shape[-1] == 16:
                if availability_masks is not None:
                    m = torch.tensor(availability_masks, dtype=torch.float32)
                else:
                    m = torch.ones_like(x)
                x = torch.cat([x, m], dim=-1)
            if x.shape[-1] != expected_dim:
                raise CheckpointIncompatibleError(
                    f"Input feature dim {x.shape[-1]} does not match HighlightNet expected dim {expected_dim}."
                )
            logits, attn = model(x)
            probs = torch.sigmoid(logits).tolist()
            attn_list = attn.tolist()
        if isinstance(probs, float):
            probs = [probs]
            attn_list = [attn_list]
        return [
            {"score": round(float(p), 4), "attention_weights": [round(float(a), 4) for a in aw]}
            for p, aw in zip(probs, attn_list)
        ]

    def rank_broll_candidates(
        self,
        dialogue_features: List[float],
        broll_candidates: List[List[float]],
    ) -> List[Dict[str, Any]]:
        """Ranks B-roll candidate feature vectors against dialogue context features."""
        torch = self._ensure_torch()
        model = self._load_broll_ranker()
        with torch.no_grad():
            d = torch.tensor([dialogue_features] * len(broll_candidates), dtype=torch.float32)
            b = torch.tensor(broll_candidates, dtype=torch.float32)
            logits = model(d, b)
            probs = torch.sigmoid(logits).tolist()
        if isinstance(probs, float):
            probs = [probs]
        ranked = [
            {"candidate_index": idx, "score": round(float(p), 4)}
            for idx, p in enumerate(probs)
        ]
        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def plan_hybrid_edits(
        self,
        highlight_predictions: List[Dict[str, Any]],
        broll_predictions: List[Dict[str, Any]],
        timeline_duration_sec: float,
        fps: int = 30,
    ) -> Dict[str, Any]:
        """Combines neural scores with deterministic timeline validation."""
        if str(self.ai_root) not in sys.path:
            sys.path.insert(0, str(self.ai_root))
        from models.edit_intelligence import EditIntelligencePlanner

        planner = EditIntelligencePlanner()
        return planner.propose_and_validate_edits(
            highlight_predictions=highlight_predictions,
            broll_predictions=broll_predictions,
            timeline_duration_sec=timeline_duration_sec,
            fps=fps,
        )
