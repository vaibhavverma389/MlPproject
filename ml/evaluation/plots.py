"""Matplotlib chart generators for dataset EDA, training curves, and model comparisons."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_score_distribution(df: pd.DataFrame, output_path: Path) -> Path:
    """Plot histogram of raw ats_score values colored/annotated by original_label tiers."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.5, 4.8), dpi=140)

    scores = df["ats_score"].astype(float).to_numpy()
    ax.hist(scores, bins=30, color="#4f46e5", alpha=0.82, edgecolor="white")
    ax.axvline(40.0, color="#ef4444", linestyle="--", linewidth=1.3, label="No Fit / Potential Fit (40)")
    ax.axvline(70.0, color="#10b981", linestyle="--", linewidth=1.3, label="Potential Fit / Good Fit (70)")

    ax.set_title("Dataset Compatibility Score Distribution (0xnbk/resume-ats-score-v1-en)", fontsize=12)
    ax.set_xlabel("ATS Compatibility Score (weak label, 0-100 scale)")
    ax.set_ylabel("Pair Count")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def plot_baseline_comparison(comparison_rows: list[dict[str, Any]], output_path: Path) -> Path:
    """Plot side-by-side comparison of MSE and Spearman correlation across models."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    models = [row["model"] for row in comparison_rows]
    mses = [float(row["mse"]) for row in comparison_rows]
    spearmans = [float(row["spearman"]) for row in comparison_rows]

    x = np.arange(len(models))
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5), dpi=140)

    bars1 = axes[0].bar(x, mses, color=["#64748b", "#3b82f6", "#4f46e5"][: len(models)], width=0.52)
    axes[0].set_title("Mean Squared Error (lower is better)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(models, rotation=12, ha="right", fontsize=9)
    axes[0].set_ylabel("MSE on [0, 1] Target")
    axes[0].grid(axis="y", alpha=0.25)
    for bar, val in zip(bars1, mses):
        axes[0].text(bar.get_x() + bar.get_width() / 2, val + 0.002, f"{val:.4f}", ha="center", va="bottom", fontsize=8.5)

    bars2 = axes[1].bar(x, spearmans, color=["#64748b", "#3b82f6", "#10b981"][: len(models)], width=0.52)
    axes[1].set_title("Spearman Rank Correlation (higher is better)")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(models, rotation=12, ha="right", fontsize=9)
    axes[1].set_ylabel("Spearman rho")
    axes[1].set_ylim(min(0.0, min(spearmans) - 0.1), 1.0)
    axes[1].grid(axis="y", alpha=0.25)
    for bar, val in zip(bars2, spearmans):
        axes[1].text(bar.get_x() + bar.get_width() / 2, val + 0.015, f"{val:.4f}", ha="center", va="bottom", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def plot_training_curves(
    train_history: list[dict[str, Any]],
    eval_history: list[dict[str, Any]],
    output_path: Path,
) -> Path | None:
    """Plot training loss and validation metrics recorded from an actual training run."""
    if not train_history and not eval_history:
        return None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), dpi=140)

    if train_history:
        steps = [item["step"] for item in train_history]
        losses = [item["loss"] for item in train_history]
        axes[0].plot(steps, losses, color="#4f46e5", linewidth=1.8, label="Train Loss")
        axes[0].legend(frameon=False)
    axes[0].set_title("Training Loss vs Steps")
    axes[0].set_xlabel("Optimization Step")
    axes[0].set_ylabel("CosineSimilarityLoss (MSE)")
    axes[0].grid(alpha=0.25)

    if eval_history:
        eval_steps = [item.get("epoch", idx + 1) for idx, item in enumerate(eval_history)]
        eval_spearman = [item.get("eval_spearman", item.get("spearman_cosine")) for item in eval_history]
        eval_loss = [item.get("eval_loss") for item in eval_history]
        has_eval_line = False
        if any(v is not None for v in eval_spearman):
            valid_x = [x for x, y in zip(eval_steps, eval_spearman) if y is not None]
            valid_y = [y for y in eval_spearman if y is not None]
            axes[1].plot(valid_x, valid_y, marker="o", color="#10b981", linewidth=2.0, label="Val Spearman")
            has_eval_line = True
        if any(v is not None for v in eval_loss):
            valid_x = [x for x, y in zip(eval_steps, eval_loss) if y is not None]
            valid_y = [y for y in eval_loss if y is not None]
            axes[1].plot(valid_x, valid_y, marker="s", color="#f59e0b", linewidth=1.8, label="Val Loss")
            has_eval_line = True
        if has_eval_line:
            axes[1].legend(frameon=False)
    axes[1].set_title("Validation Metrics by Epoch")
    axes[1].set_xlabel("Epoch")
    axes[1].grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path
