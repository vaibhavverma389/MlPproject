"""Inspect schema, separators, scores, duplicates, and leakage in 0xnbk/resume-ats-score-v1-en."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from datasets import load_dataset

DATASET_ID = "0xnbk/resume-ats-score-v1-en"
SEP_PATTERN = re.compile(r"(?:\s*\[SEP\]\s*|\s+SEP\s+)")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]


def split_resume_and_job(text: str) -> tuple[str, str, str]:
    """Split combined resume/job text and report which separator matched."""
    if not isinstance(text, str):
        return "", "", "non_string"
    if "[SEP]" in text:
        parts = text.split("[SEP]", maxsplit=1)
        return parts[0].strip(), parts[1].strip(), "[SEP]"
    match = re.search(r"\s+SEP\s+", text)
    if match:
        idx_start, idx_end = match.span()
        return text[:idx_start].strip(), text[idx_end:].strip(), "SEP_whitespace"
    return text.strip(), "", "missing_sep"


def inspect_huggingface_dataset(
    output_path: Path | None = None,
    raw_dir: Path | None = Path("datasets/raw"),
) -> dict[str, Any]:
    """Download and audit 0xnbk/resume-ats-score-v1-en without assuming schema."""
    dataset = load_dataset(DATASET_ID)

    if raw_dir is not None:
        raw_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "dataset_id": DATASET_ID,
        "splits": {},
        "cross_split_leakage": {},
    }

    split_frames: dict[str, pd.DataFrame] = {}
    for split_name, ds_split in dataset.items():
        df = ds_split.to_pandas()
        if raw_dir is not None:
            df.to_parquet(raw_dir / f"{split_name}.parquet", index=False)
        split_frames[split_name] = df

        columns = {col: str(dtype) for col, dtype in df.dtypes.items()}
        null_counts = {col: int(df[col].isna().sum()) for col in df.columns}

        sep_counts: Counter[str] = Counter()
        multi_sep_count = 0
        resumes: list[str] = []
        jobs: list[str] = []
        for raw_text in df["text"].fillna(""):
            res, job, sep_kind = split_resume_and_job(raw_text)
            sep_counts[sep_kind] += 1
            if len(re.findall(r"(?:\[SEP\]|\s+SEP\s+)", raw_text)) > 1:
                multi_sep_count += 1
            resumes.append(res)
            jobs.append(job)

        df["_resume"] = resumes
        df["_job"] = jobs
        df["_resume_hash"] = [_sha256(r) for r in resumes]
        df["_job_hash"] = [_sha256(j) for j in jobs]
        df["_pair_hash"] = [_sha256(f"{r}||{j}") for r, j in zip(resumes, jobs)]

        scores = pd.to_numeric(df["ats_score"], errors="coerce")
        label_stats: dict[str, dict[str, Any]] = {}
        if "original_label" in df.columns:
            for lbl, grp in df.groupby("original_label"):
                grp_scores = pd.to_numeric(grp["ats_score"], errors="coerce").dropna()
                label_stats[str(lbl)] = {
                    "count": int(len(grp)),
                    "score_min": float(grp_scores.min()) if len(grp_scores) else None,
                    "score_max": float(grp_scores.max()) if len(grp_scores) else None,
                    "score_mean": round(float(grp_scores.mean()), 4) if len(grp_scores) else None,
                }

        empty_resumes = int(sum(1 for r in resumes if len(r) == 0))
        empty_jobs = int(sum(1 for j in jobs if len(j) == 0))
        res_group_sizes = df["_resume_hash"].value_counts()
        job_group_sizes = df["_job_hash"].value_counts()

        report["splits"][split_name] = {
            "num_rows": int(len(df)),
            "columns": columns,
            "null_counts": null_counts,
            "separator_counts": dict(sep_counts),
            "multi_separator_rows": int(multi_sep_count),
            "empty_resume_count": empty_resumes,
            "empty_job_count": empty_jobs,
            "exact_text_duplicates": int(df["text"].duplicated().sum()),
            "pair_hash_duplicates": int(df["_pair_hash"].duplicated().sum()),
            "unique_resumes": int(df["_resume_hash"].nunique()),
            "unique_jobs": int(df["_job_hash"].nunique()),
            "pairs_per_resume": {
                "min": int(res_group_sizes.min()),
                "median": float(res_group_sizes.median()),
                "mean": round(float(res_group_sizes.mean()), 2),
                "max": int(res_group_sizes.max()),
                "resumes_with_ge_5_jobs": int((res_group_sizes >= 5).sum()),
                "resumes_with_ge_10_jobs": int((res_group_sizes >= 10).sum()),
            },
            "pairs_per_job": {
                "min": int(job_group_sizes.min()),
                "median": float(job_group_sizes.median()),
                "mean": round(float(job_group_sizes.mean()), 2),
                "max": int(job_group_sizes.max()),
                "jobs_with_ge_5_resumes": int((job_group_sizes >= 5).sum()),
                "jobs_with_ge_10_resumes": int((job_group_sizes >= 10).sum()),
            },
            "resume_char_len": {
                "min": int(min((len(r) for r in resumes), default=0)),
                "median": float(np.median([len(r) for r in resumes])) if resumes else 0.0,
                "max": int(max((len(r) for r in resumes), default=0)),
            },
            "job_char_len": {
                "min": int(min((len(j) for j in jobs), default=0)),
                "median": float(np.median([len(j) for j in jobs])) if jobs else 0.0,
                "max": int(max((len(j) for j in jobs), default=0)),
            },
            "ats_score_stats": {
                "min": float(scores.min()),
                "p25": float(scores.quantile(0.25)),
                "median": float(scores.median()),
                "mean": round(float(scores.mean()), 4),
                "p75": float(scores.quantile(0.75)),
                "max": float(scores.max()),
                "std": round(float(scores.std()), 4),
            },
            "label_distribution": label_stats,
        }

    if "train" in split_frames and "validation" in split_frames:
        tr = split_frames["train"]
        va = split_frames["validation"]
        tr_pairs = set(tr["_pair_hash"])
        va_pairs = set(va["_pair_hash"])
        tr_res = set(tr["_resume_hash"])
        va_res = set(va["_resume_hash"])
        tr_jobs = set(tr["_job_hash"])
        va_jobs = set(va["_job_hash"])

        report["cross_split_leakage"] = {
            "exact_pair_overlap_count": len(tr_pairs & va_pairs),
            "resume_overlap_unique_count": len(tr_res & va_res),
            "validation_rows_with_seen_resume": int(va["_resume_hash"].isin(tr_res).sum()),
            "job_overlap_unique_count": len(tr_jobs & va_jobs),
            "validation_rows_with_seen_job": int(va["_job_hash"].isin(tr_jobs).sum()),
        }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def main() -> None:
    out_file = Path("datasets/inspection_report.json")
    report = inspect_huggingface_dataset(out_file)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
