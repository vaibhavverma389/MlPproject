"""Unit tests for dataset inspection helpers, text cleaning, and grouped splitting."""

from __future__ import annotations

import pandas as pd

from ml.preprocessing.inspect_dataset import split_resume_and_job
from ml.preprocessing.prepare_dataset import assign_grouped_splits
from ml.preprocessing.text_cleaner import normalize_text


def test_split_resume_and_job_handles_sep_variants() -> None:
    r1, j1, kind1 = split_resume_and_job("Python developer resume  SEP  Senior Backend Engineer JD")
    assert r1 == "Python developer resume"
    assert j1 == "Senior Backend Engineer JD"
    assert kind1 == "SEP_whitespace"

    r2, j2, kind2 = split_resume_and_job("Resume text [SEP] Job text")
    assert r2 == "Resume text"
    assert j2 == "Job text"
    assert kind2 == "[SEP]"

    r3, j3, kind3 = split_resume_and_job("Only resume without separator")
    assert r3 == "Only resume without separator"
    assert j3 == ""
    assert kind3 == "missing_sep"


def test_normalize_text_preserves_technical_tokens() -> None:
    raw = "<p>Expert in C++, C#, .NET, ASP.NET Core, Node.js, Next.js, Scikit-learn &amp; CI/CD!</p>"
    cleaned = normalize_text(raw, preserve_newlines=False)
    for token in ("C++", "C#", ".NET", "ASP.NET Core", "Node.js", "Next.js", "Scikit-learn", "CI/CD"):
        assert token in cleaned


def test_assign_grouped_splits_prevents_group_leakage() -> None:
    rows = []
    for res_idx in range(30):
        for job_idx in range((res_idx % 5) + 1):
            rows.append({"resume_hash": f"res_{res_idx}", "job_hash": f"job_{job_idx}"})
    df = pd.DataFrame(rows)
    splits = assign_grouped_splits(df, group_col="resume_hash", ratios=(0.7, 0.15, 0.15), seed=42)
    df["split"] = splits

    tr = set(df[df["split"] == "train"]["resume_hash"])
    va = set(df[df["split"] == "val"]["resume_hash"])
    te = set(df[df["split"] == "test"]["resume_hash"])

    assert len(tr & va) == 0
    assert len(tr & te) == 0
    assert len(va & te) == 0
    assert len(tr) > 0 and len(va) > 0 and len(te) > 0
