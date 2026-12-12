"""Evaluation metrics for semantic similarity regression and grouped job ranking."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr
from sklearn.metrics import mean_absolute_error, mean_squared_error


def compute_regression_and_correlation(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> dict[str, float]:
    """Compute MSE, RMSE, MAE, Pearson r, and Spearman rho on [0, 1] similarity scores."""
    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred = np.asarray(y_pred, dtype=np.float64)

    mse = float(mean_squared_error(y_true, y_pred))
    rmse = float(math.sqrt(mse))
    mae = float(mean_absolute_error(y_true, y_pred))

    if len(y_true) < 2 or np.std(y_true) == 0.0 or np.std(y_pred) == 0.0:
        sp_rho, sp_p = 0.0, 1.0
        pe_r, pe_p = 0.0, 1.0
    else:
        sp_res = spearmanr(y_true, y_pred)
        pe_res = pearsonr(y_true, y_pred)
        sp_rho = float(sp_res.statistic)
        sp_p = float(sp_res.pvalue)
        pe_r = float(pe_res.statistic)
        pe_p = float(pe_res.pvalue)

    return {
        "mse": round(mse, 6),
        "rmse": round(rmse, 6),
        "rmse_100_scale": round(rmse * 100.0, 4),
        "mae": round(mae, 6),
        "spearman": round(sp_rho, 6),
        "spearman_pvalue": float(sp_p),
        "pearson": round(pe_r, 6),
        "pearson_pvalue": float(pe_p),
    }


def _dcg_at_k(relevances: np.ndarray, k: int) -> float:
    rel_k = relevances[:k]
    if len(rel_k) == 0:
        return 0.0
    discounts = np.log2(np.arange(2, len(rel_k) + 2))
    gains = (np.power(2.0, rel_k) - 1.0) / discounts
    return float(np.sum(gains))


def compute_grouped_ranking_metrics(
    df: pd.DataFrame,
    group_col: str,
    pred_col: str = "pred_score",
    binary_rel_col: str = "is_relevant",
    graded_rel_col: str = "graded_relevance",
    min_group_size: int = 10,
) -> dict[str, Any]:
    """Compute Precision@5, Recall@10, and NDCG@10 strictly on valid candidate groups.

    A group is eligible only when it contains at least `min_group_size` candidates
    and at least one positive relevant item (so Recall@10 and NDCG@10 are well-defined).
    """
    required_cols = {group_col, pred_col, binary_rel_col, graded_rel_col}
    missing = required_cols - set(df.columns)
    if missing:
        return {
            "applicable": False,
            "reason": f"Missing required columns for ranking evaluation: {sorted(missing)}",
            "num_valid_groups": 0,
            "precision_at_5": None,
            "recall_at_10": None,
            "ndcg_at_10": None,
        }

    p5_scores: list[float] = []
    r10_scores: list[float] = []
    ndcg10_scores: list[float] = []
    total_groups = 0

    for _, group in df.groupby(group_col):
        total_groups += 1
        if len(group) < min_group_size:
            continue
        total_pos = int(group[binary_rel_col].sum())
        if total_pos <= 0:
            continue

        ranked = group.sort_values(by=pred_col, ascending=False)
        bin_rel = ranked[binary_rel_col].to_numpy(dtype=np.float64)
        grad_rel = ranked[graded_rel_col].to_numpy(dtype=np.float64)

        p5 = float(np.sum(bin_rel[:5]) / 5.0)
        r10 = float(np.sum(bin_rel[:10]) / float(total_pos))

        dcg10 = _dcg_at_k(grad_rel, 10)
        ideal_rel = np.sort(grad_rel)[::-1]
        idcg10 = _dcg_at_k(ideal_rel, 10)
        ndcg10 = float(dcg10 / idcg10) if idcg10 > 0.0 else 0.0

        p5_scores.append(p5)
        r10_scores.append(r10)
        ndcg10_scores.append(ndcg10)

    if not p5_scores:
        return {
            "applicable": False,
            "reason": (
                f"No candidate groups in {group_col} met eligibility "
                f"(size >= {min_group_size} and >= 1 positive relevant item)."
            ),
            "total_groups": total_groups,
            "num_valid_groups": 0,
            "precision_at_5": None,
            "recall_at_10": None,
            "ndcg_at_10": None,
        }

    return {
        "applicable": True,
        "group_by": group_col,
        "min_group_size": min_group_size,
        "total_groups": total_groups,
        "num_valid_groups": len(p5_scores),
        "precision_at_5": round(float(np.mean(p5_scores)), 6),
        "recall_at_10": round(float(np.mean(r10_scores)), 6),
        "ndcg_at_10": round(float(np.mean(ndcg10_scores)), 6),
    }
