"""Evaluate TF-IDF baseline, pretrained MiniLM, and fine-tuned MiniLM on test & human benchmarks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.evaluation.baselines import PretrainedMiniLMBaseline, TfidfCosineBaseline
from ml.evaluation.metrics import compute_grouped_ranking_metrics, compute_regression_and_correlation
from ml.evaluation.plots import plot_baseline_comparison
from ml.inference.predictor import ResumeMatchPredictor


def _load_human_eval(path: Path = Path("datasets/human_eval.json")) -> pd.DataFrame | None:
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    res_map = {r["resume_id"]: r["text"] for r in raw["resumes"]}
    job_map = {j["job_id"]: j["text"] for j in raw["jobs"]}
    rows = []
    for p in raw["pairs"]:
        rows.append(
            {
                "resume_hash": p["resume_id"],
                "job_hash": p["job_id"],
                "resume_text": res_map[p["resume_id"]],
                "job_text": job_map[p["job_id"]],
                "target_score": float(p["target_score_0_1"]),
                "original_label": p["human_label"],
                "graded_relevance": int(p["graded_relevance"]),
                "is_relevant": 1 if int(p["graded_relevance"]) == 2 else 0,
            }
        )
    return pd.DataFrame(rows)


def _categorize_error(row: pd.Series) -> str:
    err = float(row["pred_score"] - row["target_score"])
    res_words = len(str(row["resume_text"]).split())
    job_words = len(str(row["job_text"]).split())
    if res_words > 250 or job_words > 250:
        if err < -0.15:
            return "possible_256_token_truncation_underestimate"
        if err > 0.15:
            return "long_document_lexical_or_domain_overestimate"
    if row["original_label"] == "No Fit" and err > 0.25:
        return "false_positive_shared_generic_or_adjacent_terms"
    if row["original_label"] == "Good Fit" and err < -0.25:
        return "false_negative_terminology_mismatch_or_implicit_fit"
    return "weak_label_calibration_gap"


def run_error_analysis(
    df: pd.DataFrame,
    y_pred: np.ndarray,
    model_label: str,
    top_k: int = 10,
) -> dict[str, Any]:
    work = df.copy()
    work["pred_score"] = y_pred
    work["abs_error"] = np.abs(work["pred_score"] - work["target_score"])
    work["signed_error"] = work["pred_score"] - work["target_score"]

    # Breakdown by original_label tier
    by_label: dict[str, dict[str, float]] = {}
    for lbl, grp in work.groupby("original_label"):
        by_label[str(lbl)] = {
            "count": int(len(grp)),
            "mean_target": round(float(grp["target_score"].mean()), 4),
            "mean_pred": round(float(grp["pred_score"].mean()), 4),
            "mae": round(float(grp["abs_error"].mean()), 4),
        }

    worst = work.sort_values("abs_error", ascending=False).head(top_k)
    examples: list[dict[str, Any]] = []
    for _, row in worst.iterrows():
        examples.append(
            {
                "original_label": str(row["original_label"]),
                "target_score": round(float(row["target_score"]), 4),
                "pred_score": round(float(row["pred_score"]), 4),
                "abs_error": round(float(row["abs_error"]), 4),
                "failure_category": _categorize_error(row),
                "resume_word_count": len(str(row["resume_text"]).split()),
                "job_word_count": len(str(row["job_text"]).split()),
                "resume_excerpt": str(row["resume_text"])[:220],
                "job_excerpt": str(row["job_text"])[:220],
            }
        )

    return {
        "model": model_label,
        "by_label_tier": by_label,
        "worst_predictions": examples,
    }


def _evaluate_model_predictions(
    name: str,
    test_df: pd.DataFrame,
    test_pred: np.ndarray,
    test_latency_ms: float,
    human_df: pd.DataFrame | None = None,
    human_pred: np.ndarray | None = None,
    human_latency_ms: float | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    reg = compute_regression_and_correlation(test_df["target_score"].to_numpy(), test_pred)

    test_ranked = test_df.copy()
    test_ranked["pred_score"] = test_pred
    rank_res = compute_grouped_ranking_metrics(
        test_ranked,
        group_col="resume_hash",
        pred_col="pred_score",
        min_group_size=10,
    )

    latency_per_pair = round(test_latency_ms / max(len(test_df), 1), 3)

    summary_row: dict[str, Any] = {
        "model": name,
        "num_test_pairs": int(len(test_df)),
        "mse": reg["mse"],
        "rmse": reg["rmse"],
        "rmse_100_scale": reg["rmse_100_scale"],
        "mae": reg["mae"],
        "spearman": reg["spearman"],
        "pearson": reg["pearson"],
        "precision_at_5": rank_res["precision_at_5"],
        "recall_at_10": rank_res["recall_at_10"],
        "ndcg_at_10": rank_res["ndcg_at_10"],
        "valid_ranking_groups": rank_res["num_valid_groups"],
        "total_latency_ms": test_latency_ms,
        "latency_ms_per_pair": latency_per_pair,
    }

    if human_df is not None and human_pred is not None:
        h_reg = compute_regression_and_correlation(human_df["target_score"].to_numpy(), human_pred)
        h_ranked = human_df.copy()
        h_ranked["pred_score"] = human_pred
        h_rank = compute_grouped_ranking_metrics(
            h_ranked,
            group_col="resume_hash",
            pred_col="pred_score",
            min_group_size=10,
        )
        summary_row["human_eval_spearman"] = h_reg["spearman"]
        summary_row["human_eval_mse"] = h_reg["mse"]
        summary_row["human_eval_ndcg_at_10"] = h_rank["ndcg_at_10"]
        summary_row["human_eval_precision_at_5"] = h_rank["precision_at_5"]
        summary_row["human_eval_recall_at_10"] = h_rank["recall_at_10"]
        summary_row["human_eval_latency_ms"] = human_latency_ms

    ranking_detail = {
        "model": name,
        "heldout_test_ranking": rank_res,
    }
    if human_df is not None and human_pred is not None:
        h_ranked = human_df.copy()
        h_ranked["pred_score"] = human_pred
        ranking_detail["human_eval_ranking"] = compute_grouped_ranking_metrics(
            h_ranked,
            group_col="resume_hash",
            pred_col="pred_score",
            min_group_size=10,
        )

    return summary_row, ranking_detail


def run_full_evaluation(
    processed_dir: Path = Path("datasets/processed"),
    output_dir: Path = Path("artifacts/evaluation"),
    pretrained_local_dir: Path = Path("artifacts/models/pretrained-all-MiniLM-L6-v2"),
    finetuned_dir: Path = Path("artifacts/models/hirematch-minilm-v1"),
    human_eval_path: Path = Path("datasets/human_eval.json"),
) -> dict[str, Any]:
    """Run reproducible evaluation across available baselines and fine-tuned checkpoint."""
    train_df = pd.read_parquet(processed_dir / "train.parquet")
    test_df = pd.read_parquet(processed_dir / "test.parquet")
    human_df = _load_human_eval(human_eval_path)

    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_rows: list[dict[str, Any]] = []
    ranking_reports: list[dict[str, Any]] = []
    error_reports: list[dict[str, Any]] = []

    # 1. TF-IDF + Cosine Similarity Baseline (fit strictly on train)
    tfidf = TfidfCosineBaseline(max_features=30000, ngram_range=(1, 2))
    tfidf.fit(pd.concat([train_df["resume_text"], train_df["job_text"]], ignore_index=True))
    tfidf_pred, tfidf_ms = tfidf.predict(test_df["resume_text"].tolist(), test_df["job_text"].tolist())
    h_tfidf_pred, h_tfidf_ms = (
        tfidf.predict(human_df["resume_text"].tolist(), human_df["job_text"].tolist())
        if human_df is not None
        else (None, None)
    )
    row, r_det = _evaluate_model_predictions(
        "TF-IDF + Cosine Baseline",
        test_df,
        tfidf_pred,
        tfidf_ms,
        human_df,
        h_tfidf_pred,
        h_tfidf_ms,
    )
    comparison_rows.append(row)
    ranking_reports.append(r_det)
    error_reports.append(run_error_analysis(test_df, tfidf_pred, "TF-IDF + Cosine Baseline"))

    # 2. Pretrained all-MiniLM-L6-v2 Baseline
    base_source = (
        str(pretrained_local_dir)
        if pretrained_local_dir.exists() and any(pretrained_local_dir.iterdir())
        else "sentence-transformers/all-MiniLM-L6-v2"
    )
    minilm_base = PretrainedMiniLMBaseline(model_name=base_source, max_seq_length=256)
    base_pred, base_ms = minilm_base.predict(
        test_df["resume_text"].tolist(),
        test_df["job_text"].tolist(),
        batch_size=32,
    )
    h_base_pred, h_base_ms = (
        minilm_base.predict(human_df["resume_text"].tolist(), human_df["job_text"].tolist(), batch_size=32)
        if human_df is not None
        else (None, None)
    )
    row, r_det = _evaluate_model_predictions(
        "Pretrained all-MiniLM-L6-v2",
        test_df,
        base_pred,
        base_ms,
        human_df,
        h_base_pred,
        h_base_ms,
    )
    comparison_rows.append(row)
    ranking_reports.append(r_det)
    error_reports.append(run_error_analysis(test_df, base_pred, "Pretrained all-MiniLM-L6-v2"))

    # 3. Fine-Tuned all-MiniLM-L6-v2 (if checkpoint exists locally)
    finetuned_status = "pending_training"
    if finetuned_dir.exists() and any(finetuned_dir.iterdir()):
        predictor = ResumeMatchPredictor(
            model_path=finetuned_dir,
            allow_base_fallback=False,
            max_seq_length=256,
            cache_max_size=0,  # Disable cache during benchmark so latency reflects real forward inference
        )
        ft_pred, ft_ms = predictor.predict_batch_pairs(
            test_df["resume_text"].tolist(),
            test_df["job_text"].tolist(),
            batch_size=32,
        )
        h_ft_pred, h_ft_ms = (
            predictor.predict_batch_pairs(
                human_df["resume_text"].tolist(),
                human_df["job_text"].tolist(),
                batch_size=32,
            )
            if human_df is not None
            else (None, None)
        )
        row, r_det = _evaluate_model_predictions(
            "Fine-Tuned HireMatch MiniLM",
            test_df,
            ft_pred,
            ft_ms,
            human_df,
            h_ft_pred,
            h_ft_ms,
        )
        comparison_rows.append(row)
        ranking_reports.append(r_det)
        error_reports.append(run_error_analysis(test_df, ft_pred, "Fine-Tuned HireMatch MiniLM"))
        finetuned_status = "evaluated"

    # Honest investigation notes
    observations: list[str] = []
    if len(comparison_rows) >= 2:
        tfidf_r = comparison_rows[0]
        base_r = comparison_rows[1]
        if base_r["spearman"] > tfidf_r["spearman"]:
            observations.append(
                f"Zero-shot pretrained MiniLM outperforms TF-IDF on rank correlation "
                f"(Spearman {base_r['spearman']:.4f} vs {tfidf_r['spearman']:.4f})."
            )
        else:
            observations.append(
                f"Zero-shot pretrained MiniLM did NOT exceed TF-IDF on Spearman correlation "
                f"({base_r['spearman']:.4f} vs {tfidf_r['spearman']:.4f}) — domain-specific fine-tuning is needed because "
                f"all-MiniLM-L6-v2 was pretrained on general sentence pairs, not long 256+ token resumes."
            )
    if finetuned_status == "evaluated" and len(comparison_rows) >= 3:
        base_r = comparison_rows[1]
        ft_r = comparison_rows[2]
        if ft_r["mse"] < base_r["mse"] and ft_r["spearman"] > base_r["spearman"]:
            observations.append(
                f"Fine-tuned MiniLM improved over pretrained MiniLM: MSE dropped from {base_r['mse']:.4f} "
                f"to {ft_r['mse']:.4f}, and Spearman increased from {base_r['spearman']:.4f} to {ft_r['spearman']:.4f}."
            )
        else:
            observations.append(
                f"Fine-tuned MiniLM vs pretrained baseline comparison: MSE {ft_r['mse']:.4f} vs {base_r['mse']:.4f}, "
                f"Spearman {ft_r['spearman']:.4f} vs {base_r['spearman']:.4f}. "
                f"Investigate 256-token truncation on long resumes (median ~5,000 chars) and weak-label clustering."
            )
    else:
        observations.append(
            "Fine-tuned checkpoint is not yet present locally; run notebooks/hirematch_training.ipynb on Colab GPU "
            "or ml/training/train.py to generate artifacts/models/hirematch-minilm-v1."
        )

    limitations = [
        "Sequence length limit: all-MiniLM-L6-v2 with max_seq_length=256 truncates long resumes (median ~5,000 chars ~750-1,000 words), losing tail skills/projects unless chunked.",
        "Weak supervision: Training targets come from algorithmic 3-tier ATS scores (~25, ~55, ~85) rather than verified human recruiter outcomes.",
        "Cosine similarity calibration: Semantic embedding similarity measures topical/skill overlap, NOT hiring probability or candidate seniority verification.",
        "Job-pool overlap: While train/val/test splits have zero resume leakage, job postings overlap across candidate resumes in the source dataset.",
    ]

    plot_path = plot_baseline_comparison(comparison_rows, output_dir / "baseline_comparison.png")

    comp_df = pd.DataFrame(comparison_rows)
    comp_df.to_csv(output_dir / "baseline_comparison.csv", index=False)
    (output_dir / "ranking_evaluation.json").write_text(json.dumps(ranking_reports, indent=2), encoding="utf-8")
    (output_dir / "error_analysis.json").write_text(json.dumps(error_reports, indent=2), encoding="utf-8")

    summary = {
        "dataset_version": "1.0.0-grouped-resume-split",
        "finetuned_status": finetuned_status,
        "models": comparison_rows,
        "observations": observations,
        "limitations": limitations,
        "artifacts": {
            "csv": "artifacts/evaluation/baseline_comparison.csv",
            "ranking_json": "artifacts/evaluation/ranking_evaluation.json",
            "error_analysis_json": "artifacts/evaluation/error_analysis.json",
            "comparison_plot": str(plot_path).replace("\\", "/"),
        },
    }
    (output_dir / "metrics_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    summary = run_full_evaluation()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
