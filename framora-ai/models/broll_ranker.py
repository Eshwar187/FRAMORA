"""
B-Roll Ranker v1 — Custom Neural Ranking Head (Trained from Scratch).

Architecture:
Dual-tower projection for dialogue context features and B-roll candidate features,
combined via element-wise interaction [d, b, d*b, |d-b|] into an MLP ranking head.
"""

import torch
import torch.nn as nn


class BRollRanker(nn.Module):
    def __init__(
        self,
        dialogue_dim: int = 12,
        broll_dim: int = 12,
        hidden_dim: int = 64,
        dropout: float = 0.15,
    ):
        super().__init__()
        self.dialogue_tower = nn.Sequential(
            nn.Linear(dialogue_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
        )
        self.broll_tower = nn.Sequential(
            nn.Linear(broll_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
        )
        self.rank_head = nn.Sequential(
            nn.Linear(hidden_dim * 4, hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 32),
            nn.GELU(),
            nn.Linear(32, 1),
        )

    def forward(self, dialogue_x: torch.Tensor, broll_x: torch.Tensor) -> torch.Tensor:
        """
        dialogue_x: [batch, dialogue_dim]
        broll_x: [batch, broll_dim]
        Returns: relevance logits [batch]
        """
        d = self.dialogue_tower(dialogue_x)
        b = self.broll_tower(broll_x)
        inter = torch.cat([d, b, d * b, torch.abs(d - b)], dim=-1)
        return self.rank_head(inter).squeeze(-1)
