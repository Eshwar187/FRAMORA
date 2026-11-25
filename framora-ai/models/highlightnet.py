"""
HighlightNet v1 — Custom Temporal Highlight Detection Model (Trained from Scratch).

Architecture:
1. Temporal 1D-Convolution stem (kernel_size=3) for local acoustic/motion transitions.
2. Bidirectional GRU encoder capturing narrative opener -> climax -> resolution arc.
3. Additive Temporal Attention pooling producing interpretable frame weights + clip score.
"""

import torch
import torch.nn as nn


class HighlightNet(nn.Module):
    def __init__(
        self,
        input_dim: int = 16,
        hidden_dim: int = 64,
        num_layers: int = 2,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.conv_stem = nn.Sequential(
            nn.Conv1d(input_dim, hidden_dim, kernel_size=3, padding=1),
            nn.BatchNorm1d(hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.gru = nn.GRU(
            input_size=hidden_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        enc_dim = hidden_dim * 2
        self.attn_proj = nn.Sequential(
            nn.Linear(enc_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, 1),
        )
        self.head = nn.Sequential(
            nn.LayerNorm(enc_dim),
            nn.Linear(enc_dim, hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 1),
        )

    def forward(self, x: torch.Tensor):
        """
        x: [batch, seq_len, input_dim]
        Returns: (logits [batch], attention_weights [batch, seq_len])
        """
        # Conv1d expects [batch, channels, seq_len]
        h = self.conv_stem(x.transpose(1, 2)).transpose(1, 2)
        enc, _ = self.gru(h)  # [batch, seq_len, hidden_dim * 2]
        attn_scores = self.attn_proj(enc).squeeze(-1)  # [batch, seq_len]
        attn_weights = torch.softmax(attn_scores, dim=-1)
        pooled = torch.bmm(attn_weights.unsqueeze(1), enc).squeeze(1)
        logits = self.head(pooled).squeeze(-1)
        return logits, attn_weights
