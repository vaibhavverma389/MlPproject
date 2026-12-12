"""Tests for ML inference, embedding cache, failure modes, and training smoke run."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch

from ml.evaluation.metrics import compute_grouped_ranking_metrics
from ml.inference.predictor import ModelNotAvailableError, ResumeMatchPredictor
from ml.training.train import train_model


def test_predictor_raises_when_model_unavailable(tmp_path: Path) -> None:
    missing_dir = tmp_path / "does_not_exist"
    with pytest.raises(ModelNotAvailableError):
        ResumeMatchPredictor(
            model_path=missing_dir,
            allow_base_fallback=False,
        )


def test_predictor_local_baseline_cache_and_ranking() -> None:
    local_base = Path("artifacts/models/pretrained-all-MiniLM-L6-v2")
    if not local_base.exists():
        pytest.skip("Local pretrained model directory not present.")

    predictor = ResumeMatchPredictor(
        model_path=Path("artifacts/models/nonexistent-finetuned"),
        fallback_model_name="sentence-transformers/all-MiniLM-L6-v2",
        allow_base_fallback=True,
        max_seq_length=256,
        device="cpu",
        cache_max_size=128,
    )
    assert predictor.is_ready
    assert predictor.model_stage == "pretrained_baseline"

    resume = "Senior Python engineer skilled in FastAPI, PyTorch, Docker, PostgreSQL, and NLP."
    good_job = "Python Backend & NLP Engineer: FastAPI, PyTorch, Docker, and PostgreSQL."
    bad_job = "Registered ICU Nurse requiring ACLS certification and hospital bedside care."

    pred_good = predictor.predict_similarity(resume, good_job)
    pred_bad = predictor.predict_similarity(resume, bad_job)
    assert pred_good.similarity_percentage > pred_bad.similarity_percentage

    # Second call should hit LRU embedding cache for both strings
    pred_good_cached = predictor.predict_similarity(resume, good_job)
    assert pred_good_cached.cache_hits == 2
    assert pred_good_cached.similarity_percentage == pred_good.similarity_percentage

    ranked, _ = predictor.rank_jobs_for_resume(
        resume,
        [
            {"job_id": "bad", "title": "Nurse", "description": bad_job},
            {"job_id": "good", "title": "Python NLP", "description": good_job},
        ],
    )
    assert ranked[0]["job_id"] == "good"
    assert ranked[0]["rank"] == 1


def test_ranking_metrics_require_valid_groups() -> None:
    tiny_df = pd.DataFrame(
        [
            {"resume_hash": "r1", "pred_score": 0.9, "is_relevant": 1, "graded_relevance": 2},
            {"resume_hash": "r1", "pred_score": 0.1, "is_relevant": 0, "graded_relevance": 0},
        ]
    )
    res = compute_grouped_ranking_metrics(tiny_df, group_col="resume_hash", min_group_size=10)
    assert res["applicable"] is False
    assert res["precision_at_5"] is None


def test_real_training_step_and_checkpoint_reload(tmp_path: Path) -> None:
    """Verify actual forward pass, CosineSimilarityLoss backward update, and save/load."""
    local_base = Path("artifacts/models/pretrained-all-MiniLM-L6-v2")
    if not local_base.exists():
        pytest.skip("Local pretrained model directory not present.")

    proc_dir = tmp_path / "processed"
    proc_dir.mkdir()
    train_df = pd.DataFrame(
        [
            {
                "resume_text": "Python FastAPI developer with PostgreSQL and Docker experience.",
                "job_text": "Hiring Python FastAPI Backend Engineer with Docker and PostgreSQL.",
                "target_score": 0.9,
                "original_label": "Good Fit",
                "resume_hash": "r1",
                "job_hash": "j1",
                "graded_relevance": 2,
                "is_relevant": 1,
            },
            {
                "resume_text": "ICU Registered Nurse with bedside critical care skills.",
                "job_text": "Hiring React TypeScript Next.js Frontend Engineer.",
                "target_score": 0.2,
                "original_label": "No Fit",
                "resume_hash": "r2",
                "job_hash": "j2",
                "graded_relevance": 0,
                "is_relevant": 0,
            },
        ]
    )
    val_df = train_df.copy()
    train_df.to_parquet(proc_dir / "train.parquet", index=False)
    val_df.to_parquet(proc_dir / "val.parquet", index=False)
    val_df.to_parquet(proc_dir / "test.parquet", index=False)

    before_model = ResumeMatchPredictor(model_path=local_base, allow_base_fallback=False, device="cpu")
    before_w = before_model.model[0].auto_model.encoder.layer[5].output.dense.weight.detach().clone()

    out_model = tmp_path / "out_model"
    ckpt_dir = tmp_path / "ckpts"
    tb_dir = tmp_path / "tb"
    eval_dir = tmp_path / "eval"

    run_record = train_model(
        processed_dir=proc_dir,
        base_model_path=str(local_base),
        output_model_dir=out_model,
        checkpoint_dir=ckpt_dir,
        tensorboard_dir=tb_dir,
        evaluation_dir=eval_dir,
        epochs=2,
        batch_size=2,
        learning_rate=5e-5,
        warmup_ratio=0.0,
        max_seq_length=128,
        seed=42,
    )

    assert run_record["status"] == "completed"
    assert (out_model / "hirematch_metadata.json").exists()

    reloaded = ResumeMatchPredictor(model_path=out_model, allow_base_fallback=False, device="cpu")
    after_w = reloaded.model[0].auto_model.encoder.layer[5].output.dense.weight.detach().clone()
    assert not torch.equal(before_w, after_w), "Encoder weights must update after training backpropagation."
    assert reloaded.model_stage == "fine_tuned"
    pred = reloaded.predict_similarity(train_df.iloc[0]["resume_text"], train_df.iloc[0]["job_text"])
    assert isinstance(pred.cosine_similarity, float)
