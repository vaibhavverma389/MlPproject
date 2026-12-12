"""Fine-tune sentence-transformers/all-MiniLM-L6-v2 with CosineSimilarityLoss and full tracking."""

from __future__ import annotations

import argparse
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import torch
from datasets import Dataset
from sentence_transformers import SentenceTransformer, SentenceTransformerTrainer, SentenceTransformerTrainingArguments
from transformers import EarlyStoppingCallback, TrainerCallback

try:
    from sentence_transformers.sentence_transformer.evaluation import EmbeddingSimilarityEvaluator
    from sentence_transformers.sentence_transformer.losses import CosineSimilarityLoss
except ImportError:  # Fallback for older sentence-transformers v3.x
    from sentence_transformers.evaluation import EmbeddingSimilarityEvaluator
    from sentence_transformers.losses import CosineSimilarityLoss

from ml.evaluation.evaluate import run_full_evaluation
from ml.evaluation.plots import plot_training_curves


class MetricsHistoryCallback(TrainerCallback):
    """Capture genuine step-by-step training losses and epoch validation metrics."""

    def __init__(self) -> None:
        self.train_history: list[dict[str, Any]] = []
        self.eval_history: list[dict[str, Any]] = []

    def on_log(self, args: Any, state: Any, control: Any, logs: dict[str, Any] | None = None, **kwargs: Any) -> None:
        if not logs:
            return
        if "loss" in logs:
            self.train_history.append(
                {
                    "step": int(state.global_step),
                    "epoch": round(float(logs.get("epoch", state.epoch or 0.0)), 4),
                    "loss": round(float(logs["loss"]), 6),
                    "learning_rate": float(logs["learning_rate"]) if "learning_rate" in logs else None,
                }
            )
        if any(k.startswith("eval_") for k in logs):
            entry: dict[str, Any] = {
                "step": int(state.global_step),
                "epoch": round(float(logs.get("epoch", state.epoch or 0.0)), 4),
            }
            for k, v in logs.items():
                if k.startswith("eval_") and isinstance(v, (int, float)):
                    entry[k] = round(float(v), 6)
            self.eval_history.append(entry)


def get_hardware_info() -> dict[str, Any]:
    cuda_ok = torch.cuda.is_available()
    info: dict[str, Any] = {
        "device": "cuda" if cuda_ok else "cpu",
        "cuda_available": cuda_ok,
        "torch_version": torch.__version__,
        "gpu_name": None,
        "gpu_memory_gb": None,
    }
    if cuda_ok:
        props = torch.cuda.get_device_properties(0)
        info["gpu_name"] = props.name
        info["gpu_memory_gb"] = round(props.total_memory / (1024**3), 2)
    return info


def train_model(
    processed_dir: Path = Path("datasets/processed"),
    base_model_path: str = "artifacts/models/pretrained-all-MiniLM-L6-v2",
    output_model_dir: Path = Path("artifacts/models/hirematch-minilm-v1"),
    checkpoint_dir: Path = Path("artifacts/checkpoints/hirematch-minilm-v1"),
    tensorboard_dir: Path = Path("artifacts/tensorboard"),
    evaluation_dir: Path = Path("artifacts/evaluation"),
    epochs: int = 3,
    batch_size: int = 16,
    learning_rate: float = 2e-5,
    warmup_ratio: float = 0.1,
    max_seq_length: int = 256,
    seed: int = 42,
    early_stopping_patience: int = 2,
    max_train_samples: int | None = None,
) -> dict[str, Any]:
    """Run actual SentenceTransformer training with CosineSimilarityLoss and validation."""
    train_df = pd.read_parquet(processed_dir / "train.parquet")
    val_df = pd.read_parquet(processed_dir / "val.parquet")

    if max_train_samples is not None and max_train_samples > 0:
        train_df = train_df.head(max_train_samples).copy()

    hw = get_hardware_info()
    source_model = (
        base_model_path
        if Path(base_model_path).exists() and any(Path(base_model_path).iterdir())
        else "sentence-transformers/all-MiniLM-L6-v2"
    )

    model = SentenceTransformer(source_model, device=hw["device"])
    model.max_seq_length = max_seq_length

    train_dataset = Dataset.from_dict(
        {
            "sentence1": train_df["resume_text"].tolist(),
            "sentence2": train_df["job_text"].tolist(),
            "label": train_df["target_score"].astype(float).tolist(),
        }
    )
    val_dataset = Dataset.from_dict(
        {
            "sentence1": val_df["resume_text"].tolist(),
            "sentence2": val_df["job_text"].tolist(),
            "label": val_df["target_score"].astype(float).tolist(),
        }
    )

    loss_fn = CosineSimilarityLoss(model=model)
    evaluator = EmbeddingSimilarityEvaluator(
        sentences1=val_df["resume_text"].tolist(),
        sentences2=val_df["job_text"].tolist(),
        scores=val_df["target_score"].astype(float).tolist(),
        batch_size=batch_size,
        name="val",
        write_csv=False,
    )

    run_id = f"run-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    run_tb_dir = tensorboard_dir / run_id
    run_tb_dir.mkdir(parents=True, exist_ok=True)
    os.environ["TENSORBOARD_LOGGING_DIR"] = str(run_tb_dir)
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    output_model_dir.mkdir(parents=True, exist_ok=True)
    evaluation_dir.mkdir(parents=True, exist_ok=True)

    args = SentenceTransformerTrainingArguments(
        output_dir=str(checkpoint_dir),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=learning_rate,
        warmup_ratio=warmup_ratio,
        optim="adamw_torch",
        fp16=hw["cuda_available"],
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_val_spearman_cosine",
        greater_is_better=True,
        logging_strategy="steps",
        logging_steps=25,
        report_to=["tensorboard"],
        seed=seed,
        data_seed=seed,
    )

    history_cb = MetricsHistoryCallback()
    early_stop_cb = EarlyStoppingCallback(early_stopping_patience=early_stopping_patience)

    trainer = SentenceTransformerTrainer(
        model=model,
        args=args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        loss=loss_fn,
        evaluator=evaluator,
        callbacks=[history_cb, early_stop_cb],
    )

    t0 = time.perf_counter()
    train_output = trainer.train()
    duration_sec = round(time.perf_counter() - t0, 2)

    # Save best model using Sentence Transformers native save mechanism
    model.save_pretrained(str(output_model_dir))
    model_version = f"hirematch-minilm-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"

    metadata = {
        "model_version": model_version,
        "training_run_id": run_id,
        "base_model": "sentence-transformers/all-MiniLM-L6-v2",
        "dataset_id": "0xnbk/resume-ats-score-v1-en",
        "dataset_version": "1.0.0-grouped-resume-split",
        "loss_function": "CosineSimilarityLoss",
        "hyperparameters": {
            "epochs": epochs,
            "batch_size": batch_size,
            "learning_rate": learning_rate,
            "optimizer": "adamw_torch",
            "warmup_ratio": warmup_ratio,
            "max_seq_length": max_seq_length,
            "seed": seed,
            "train_samples": len(train_df),
            "val_samples": len(val_df),
        },
        "hardware": hw,
        "duration_seconds": duration_sec,
        "final_train_loss": round(float(train_output.training_loss), 6),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    (output_model_dir / "hirematch_metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    curve_path = plot_training_curves(
        history_cb.train_history,
        history_cb.eval_history,
        evaluation_dir / "training_curves.png",
    )

    # Run held-out test evaluation immediately after saving best checkpoint
    eval_summary = run_full_evaluation(
        processed_dir=processed_dir,
        output_dir=evaluation_dir,
        pretrained_local_dir=Path(base_model_path),
        finetuned_dir=output_model_dir,
    )

    run_record = {
        "run_id": run_id,
        "model_version": model_version,
        "dataset_version": "1.0.0-grouped-resume-split",
        "status": "completed",
        "epochs_configured": epochs,
        "epochs_completed": round(float(trainer.state.epoch or epochs), 2),
        "train_loss_final": round(float(train_output.training_loss), 6),
        "train_history": history_cb.train_history,
        "validation_history": history_cb.eval_history,
        "duration_seconds": duration_sec,
        "hardware": hw,
        "checkpoint_path": str(output_model_dir).replace("\\", "/"),
        "tensorboard_dir": str(run_tb_dir).replace("\\", "/"),
        "training_curve_plot": str(curve_path).replace("\\", "/") if curve_path else None,
        "test_metrics": next(
            (m for m in eval_summary["models"] if m["model"] == "Fine-Tuned HireMatch MiniLM"),
            None,
        ),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }

    runs_file = evaluation_dir / "training_runs.json"
    existing_runs: list[dict[str, Any]] = []
    if runs_file.exists():
        try:
            existing_runs = json.loads(runs_file.read_text(encoding="utf-8"))
        except Exception:
            existing_runs = []
    existing_runs.insert(0, run_record)
    runs_file.write_text(json.dumps(existing_runs, indent=2), encoding="utf-8")

    return run_record


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune HireMatch MiniLM model")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--max-seq-length", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-train-samples", type=int, default=None)
    args = parser.parse_args()

    result = train_model(
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        max_seq_length=args.max_seq_length,
        seed=args.seed,
        max_train_samples=args.max_train_samples,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
