"""Generate the self-contained Google Colab GPU training notebook notebooks/hirematch_training.ipynb."""

from __future__ import annotations

from pathlib import Path
import nbformat as nbf


def build_notebook(output_path: Path = Path("notebooks/hirematch_training.ipynb")) -> Path:
    nb = nbf.v4.new_notebook()
    cells = []

    cells.append(
        nbf.v4.new_markdown_cell(
            """# HireMatch AI — GPU Fine-Tuning & Evaluation Pipeline

**Base Model:** `sentence-transformers/all-MiniLM-L6-v2`  
**Dataset:** [`0xnbk/resume-ats-score-v1-en`](https://huggingface.co/datasets/0xnbk/resume-ats-score-v1-en) (Apache 2.0)  
**Loss Function:** `CosineSimilarityLoss` on normalized `[0, 1]` weak compatibility targets (`ats_score / 100.0`)

> **Important Note on Label Provenance:** `ats_score` values are algorithmically derived compatibility scores (clustering around ~25 No Fit, ~55 Potential Fit, ~85 Good Fit), **not** verified hiring probabilities. Furthermore, the default Hugging Face split contains ~96.4% resume leakage across `train` and `validation`, so this notebook performs a strict **resume-grouped 70 / 15 / 15 split** before training and evaluation."""
        )
    )

    cells.append(
        nbf.v4.new_markdown_cell("## 1. Dependency Installation")
    )
    cells.append(
        nbf.v4.new_code_cell(
            """# Install compatible ML dependencies (uncomment or run directly in Google Colab)
%pip install -q --upgrade "torch>=2.4.0" "transformers>=4.45.0" "sentence-transformers>=3.2.0" "datasets>=3.0.0" "accelerate>=0.34.0" "scikit-learn>=1.5.0" "pandas>=2.2.0" "numpy>=1.26.0" "scipy>=1.14.0" "matplotlib>=3.9.0" "tensorboard>=2.17.0" """
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 2. Environment, Reproducibility Seed, & CUDA GPU Detection"))
    cells.append(
        nbf.v4.new_code_cell(
            """import os
import json
import math
import time
import uuid
import html
import hashlib
import random
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import matplotlib.pyplot as plt
from scipy.stats import spearmanr, pearsonr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.preprocessing import normalize
from datasets import Dataset, load_dataset
from transformers import EarlyStoppingCallback, TrainerCallback
from sentence_transformers import (
    SentenceTransformer,
    SentenceTransformerTrainer,
    SentenceTransformerTrainingArguments,
)

try:
    from sentence_transformers.sentence_transformer.evaluation import EmbeddingSimilarityEvaluator
    from sentence_transformers.sentence_transformer.losses import CosineSimilarityLoss
except ImportError:
    from sentence_transformers.evaluation import EmbeddingSimilarityEvaluator
    from sentence_transformers.losses import CosineSimilarityLoss

# Hyperparameters (Section 4 specification)
CONFIG = {
    "dataset_id": "0xnbk/resume-ats-score-v1-en",
    "base_model": "sentence-transformers/all-MiniLM-L6-v2",
    "epochs": 3,
    "batch_size": 16,
    "learning_rate": 2e-5,
    "optimizer": "adamw_torch",
    "warmup_ratio": 0.1,
    "max_seq_length": 256,
    "seed": 42,
    "early_stopping_patience": 2,
}

def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

set_seed(CONFIG["seed"])

CUDA_AVAILABLE = torch.cuda.is_available()
DEVICE = "cuda" if CUDA_AVAILABLE else "cpu"
GPU_NAME = torch.cuda.get_device_properties(0).name if CUDA_AVAILABLE else None
GPU_MEM_GB = round(torch.cuda.get_device_properties(0).total_memory / (1024 ** 3), 2) if CUDA_AVAILABLE else None

print(f"PyTorch: {torch.__version__} | Device: {DEVICE} | CUDA Available: {CUDA_AVAILABLE}")
if CUDA_AVAILABLE:
    print(f"GPU: {GPU_NAME} | VRAM: {GPU_MEM_GB} GB")
    !nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader
else:
    print("WARNING: No CUDA GPU detected; falling back to CPU execution.")"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 3. Download & Inspect Dataset Schema (`0xnbk/resume-ats-score-v1-en`)"))
    cells.append(
        nbf.v4.new_code_cell(
            """raw_ds = load_dataset(CONFIG["dataset_id"])
print("Splits:", {k: len(v) for k, v in raw_ds.items()})
print("Features:", raw_ds["train"].features)

raw_frames = [ds_split.to_pandas().assign(hf_original_split=name) for name, ds_split in raw_ds.items()]
raw_df = pd.concat(raw_frames, ignore_index=True)
print(f"Combined raw rows: {len(raw_df)}")
print(raw_df[["ats_score", "original_label"]].head(3))"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 4. Exploratory Data Analysis & Leakage Detection"))
    cells.append(
        nbf.v4.new_code_cell(
            """def split_resume_and_job(text: str):
    if not isinstance(text, str):
        return "", "", "non_string"
    if "[SEP]" in text:
        a, b = text.split("[SEP]", maxsplit=1)
        return a.strip(), b.strip(), "[SEP]"
    m = re.search(r"\\s+SEP\\s+", text)
    if m:
        return text[:m.start()].strip(), text[m.end():].strip(), "SEP_whitespace"
    return text.strip(), "", "missing_sep"

def normalize_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    cleaned = html.unescape(text)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = unicodedata.normalize("NFKC", cleaned).replace("\\u00a0", " ").replace("\\u200b", "")
    cleaned = re.sub(r"[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]", " ", cleaned)
    cleaned = re.sub(r"[ \\t\\r\\f\\v]+", " ", cleaned).strip()
    return cleaned

def norm_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode("utf-8")).hexdigest()[:16]

parsed = [split_resume_and_job(t) for t in raw_df["text"].fillna("")]
raw_df["resume_text"] = [normalize_text(p[0]) for p in parsed]
raw_df["job_text"] = [normalize_text(p[1]) for p in parsed]
raw_df["sep_kind"] = [p[2] for p in parsed]
raw_df["resume_hash"] = raw_df["resume_text"].map(norm_hash)
raw_df["job_hash"] = raw_df["job_text"].map(norm_hash)

print("Separator counts:", raw_df["sep_kind"].value_counts().to_dict())
print("\\nScore statistics by original_label:")
print(raw_df.groupby("original_label")["ats_score"].agg(["count", "min", "mean", "max"]))

hf_tr = raw_df[raw_df["hf_original_split"] == "train"]
hf_va = raw_df[raw_df["hf_original_split"] == "validation"]
overlap_resumes = len(set(hf_tr["resume_hash"]) & set(hf_va["resume_hash"]))
print(f"\\nHF default validation resume leakage: {overlap_resumes}/{hf_va['resume_hash'].nunique()} unique resumes appear in train!")

fig, ax = plt.subplots(figsize=(8, 4))
raw_df["ats_score"].hist(bins=30, ax=ax, color="#4f46e5", edgecolor="white")
ax.set_title("ATS Score Distribution (Weak Labels in 0xnbk/resume-ats-score-v1-en)")
ax.set_xlabel("ats_score (0-100 scale)")
ax.set_ylabel("Count")
plt.tight_layout()
plt.show()"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 5. Cleaning, Score Normalization & Leakage-Free Grouped Split (70/15/15)"))
    cells.append(
        nbf.v4.new_code_cell(
            """LABEL_TO_GRADED = {"No Fit": 0, "Potential Fit": 1, "Good Fit": 2}

clean_df = raw_df[
    raw_df["ats_score"].notna()
    & (raw_df["ats_score"] >= 0.0)
    & (raw_df["ats_score"] <= 100.0)
    & (raw_df["resume_text"].str.len() >= 50)
    & (raw_df["job_text"].str.len() >= 30)
    & (raw_df["sep_kind"] != "missing_sep")
].copy().reset_index(drop=True)

clean_df["pair_hash"] = [
    hashlib.sha256(f"{r}||{j}".encode("utf-8")).hexdigest()[:16]
    for r, j in zip(clean_df["resume_hash"], clean_df["job_hash"])
]
clean_df = clean_df.drop_duplicates(subset=["pair_hash"], keep="first").reset_index(drop=True)
clean_df["target_score"] = (clean_df["ats_score"] / 100.0).clip(0.0, 1.0).astype(np.float32)
clean_df["graded_relevance"] = clean_df["original_label"].map(LABEL_TO_GRADED).fillna(0).astype(int)
clean_df["is_relevant"] = (clean_df["graded_relevance"] == 2).astype(int)

def assign_grouped_splits(df: pd.DataFrame, group_col: str = "resume_hash", ratios=(0.70, 0.15, 0.15), seed: int = 42):
    rng = np.random.default_rng(seed)
    counts = df.groupby(group_col).size().reset_index(name="n")
    counts = counts.iloc[rng.permutation(len(counts))].sort_values(by="n", ascending=False, kind="mergesort")
    targets = {"train": ratios[0] * len(df), "val": ratios[1] * len(df), "test": ratios[2] * len(df)}
    current = {"train": 0, "val": 0, "test": 0}
    mapping = {}
    for _, row in counts.iterrows():
        sp = max(("train", "val", "test"), key=lambda s: (targets[s] - current[s]) / max(targets[s], 1.0))
        mapping[str(row[group_col])] = sp
        current[sp] += int(row["n"])
    return df[group_col].map(mapping)

clean_df["split"] = assign_grouped_splits(clean_df, group_col="resume_hash", seed=CONFIG["seed"])
train_df = clean_df[clean_df["split"] == "train"].reset_index(drop=True)
val_df = clean_df[clean_df["split"] == "val"].reset_index(drop=True)
test_df = clean_df[clean_df["split"] == "test"].reset_index(drop=True)

assert len(set(train_df["resume_hash"]) & set(val_df["resume_hash"])) == 0
assert len(set(train_df["resume_hash"]) & set(test_df["resume_hash"])) == 0
assert len(set(val_df["resume_hash"]) & set(test_df["resume_hash"])) == 0

print(f"Cleaned rows: {len(clean_df)} | Train: {len(train_df)} | Val: {len(val_df)} | Test: {len(test_df)}")
print("Zero resume leakage verified across train/val/test.")"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 6. Evaluation Helpers & Baseline Benchmarks (TF-IDF & Pretrained MiniLM)"))
    cells.append(
        nbf.v4.new_code_cell(
            """def dcg_at_k(rel, k):
    r = rel[:k]
    if len(r) == 0:
        return 0.0
    return float(np.sum((np.power(2.0, r) - 1.0) / np.log2(np.arange(2, len(r) + 2))))

def evaluate_predictions(name: str, df: pd.DataFrame, preds: np.ndarray, latency_ms: float) -> dict:
    y_true = df["target_score"].to_numpy(dtype=np.float64)
    y_pred = np.asarray(preds, dtype=np.float64)
    mse = float(mean_squared_error(y_true, y_pred))
    sp = float(spearmanr(y_true, y_pred).statistic)
    pe = float(pearsonr(y_true, y_pred).statistic)

    work = df.copy()
    work["pred_score"] = y_pred
    p5_list, r10_list, ndcg10_list = [], [], []
    for _, grp in work.groupby("resume_hash"):
        if len(grp) < 10 or grp["is_relevant"].sum() == 0:
            continue
        ranked = grp.sort_values("pred_score", ascending=False)
        bin_rel = ranked["is_relevant"].to_numpy(dtype=np.float64)
        grad_rel = ranked["graded_relevance"].to_numpy(dtype=np.float64)
        p5_list.append(float(np.sum(bin_rel[:5]) / 5.0))
        r10_list.append(float(np.sum(bin_rel[:10]) / float(grp["is_relevant"].sum())))
        idcg = dcg_at_k(np.sort(grad_rel)[::-1], 10)
        ndcg10_list.append(dcg_at_k(grad_rel, 10) / idcg if idcg > 0 else 0.0)

    return {
        "model": name,
        "mse": round(mse, 6),
        "rmse": round(math.sqrt(mse), 6),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 6),
        "spearman": round(sp, 6),
        "pearson": round(pe, 6),
        "precision_at_5": round(float(np.mean(p5_list)), 6) if p5_list else None,
        "recall_at_10": round(float(np.mean(r10_list)), 6) if r10_list else None,
        "ndcg_at_10": round(float(np.mean(ndcg10_list)), 6) if ndcg10_list else None,
        "valid_ranking_groups": len(p5_list),
        "total_latency_ms": round(latency_ms, 2),
        "latency_ms_per_pair": round(latency_ms / max(len(df), 1), 3),
    }

# Baseline 1: TF-IDF + Cosine Similarity (fit strictly on train)
TECH_PATTERN = r"(?u)(?:\\.?[A-Za-z0-9_]+(?:[+#./-][A-Za-z0-9_+#]+)*|\\b\\w\\w+\\b)"
tfidf = TfidfVectorizer(max_features=30000, ngram_range=(1, 2), sublinear_tf=True, token_pattern=TECH_PATTERN, stop_words="english")
tfidf.fit(pd.concat([train_df["resume_text"], train_df["job_text"]], ignore_index=True))

t0 = time.perf_counter()
r_mat = normalize(tfidf.transform(test_df["resume_text"].tolist()), norm="l2")
j_mat = normalize(tfidf.transform(test_df["job_text"].tolist()), norm="l2")
tfidf_preds = np.clip(np.asarray(r_mat.multiply(j_mat).sum(axis=1)).ravel(), 0.0, 1.0)
tfidf_ms = (time.perf_counter() - t0) * 1000.0

# Baseline 2: Zero-Shot Pretrained all-MiniLM-L6-v2
base_model = SentenceTransformer(CONFIG["base_model"], device=DEVICE)
base_model.max_seq_length = CONFIG["max_seq_length"]

t0 = time.perf_counter()
r_emb = base_model.encode(test_df["resume_text"].tolist(), batch_size=32, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
j_emb = base_model.encode(test_df["job_text"].tolist(), batch_size=32, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
base_preds = np.clip(np.sum(r_emb * j_emb, axis=1), -1.0, 1.0)
base_ms = (time.perf_counter() - t0) * 1000.0

results_table = [
    evaluate_predictions("TF-IDF + Cosine Baseline", test_df, tfidf_preds, tfidf_ms),
    evaluate_predictions("Pretrained all-MiniLM-L6-v2", test_df, base_preds, base_ms),
]
print(pd.DataFrame(results_table).to_string(index=False))"""
        )
    )

    cells.append(
        nbf.v4.new_markdown_cell(
            """## 7. Sentence Transformer Fine-Tuning (`CosineSimilarityLoss`)

We fine-tune `sentence-transformers/all-MiniLM-L6-v2` with `CosineSimilarityLoss` (which computes MSE between `cosine_similarity(u, v)` and normalized target labels in `[0, 1]`), using `AdamW`, learning rate `2e-5`, warmup ratio `0.1`, batch size `16`, max sequence length `256`, epoch-level validation via `EmbeddingSimilarityEvaluator`, best-checkpoint selection, and `EarlyStoppingCallback`."""
        )
    )
    cells.append(
        nbf.v4.new_code_cell(
            """class HistoryCallback(TrainerCallback):
    def __init__(self):
        self.train_history = []
        self.eval_history = []

    def on_log(self, args, state, control, logs=None, **kwargs):
        if not logs:
            return
        if "loss" in logs:
            self.train_history.append({
                "step": int(state.global_step),
                "epoch": round(float(logs.get("epoch", state.epoch or 0.0)), 4),
                "loss": round(float(logs["loss"]), 6),
            })
        if any(k.startswith("eval_") for k in logs):
            entry = {"step": int(state.global_step), "epoch": round(float(logs.get("epoch", state.epoch or 0.0)), 4)}
            for k, v in logs.items():
                if k.startswith("eval_") and isinstance(v, (int, float)):
                    entry[k] = round(float(v), 6)
            self.eval_history.append(entry)

train_ds = Dataset.from_dict({
    "sentence1": train_df["resume_text"].tolist(),
    "sentence2": train_df["job_text"].tolist(),
    "label": train_df["target_score"].astype(float).tolist(),
})
val_ds = Dataset.from_dict({
    "sentence1": val_df["resume_text"].tolist(),
    "sentence2": val_df["job_text"].tolist(),
    "label": val_df["target_score"].astype(float).tolist(),
})

ft_model = SentenceTransformer(CONFIG["base_model"], device=DEVICE)
ft_model.max_seq_length = CONFIG["max_seq_length"]

loss_fn = CosineSimilarityLoss(model=ft_model)
evaluator = EmbeddingSimilarityEvaluator(
    sentences1=val_df["resume_text"].tolist(),
    sentences2=val_df["job_text"].tolist(),
    scores=val_df["target_score"].astype(float).tolist(),
    batch_size=CONFIG["batch_size"],
    name="val",
    write_csv=False,
)

ARTIFACTS_DIR = Path("./artifacts")
CKPT_DIR = ARTIFACTS_DIR / "checkpoints" / "hirematch-minilm-v1"
EXPORT_DIR = ARTIFACTS_DIR / "models" / "hirematch-minilm-v1"
EVAL_DIR = ARTIFACTS_DIR / "evaluation"
TB_DIR = ARTIFACTS_DIR / "tensorboard"
for d in (CKPT_DIR, EXPORT_DIR, EVAL_DIR, TB_DIR):
    d.mkdir(parents=True, exist_ok=True)

run_id = f"colab-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
(TB_DIR / run_id).mkdir(parents=True, exist_ok=True)
os.environ["TENSORBOARD_LOGGING_DIR"] = str(TB_DIR / run_id)

training_args = SentenceTransformerTrainingArguments(
    output_dir=str(CKPT_DIR),
    num_train_epochs=CONFIG["epochs"],
    per_device_train_batch_size=CONFIG["batch_size"],
    per_device_eval_batch_size=CONFIG["batch_size"],
    learning_rate=CONFIG["learning_rate"],
    warmup_ratio=CONFIG["warmup_ratio"],
    optim=CONFIG["optimizer"],
    fp16=CUDA_AVAILABLE,
    eval_strategy="epoch",
    save_strategy="epoch",
    save_total_limit=2,
    load_best_model_at_end=True,
    metric_for_best_model="eval_val_spearman_cosine",
    greater_is_better=True,
    logging_strategy="steps",
    logging_steps=25,
    report_to=["tensorboard"],
    seed=CONFIG["seed"],
    data_seed=CONFIG["seed"],
)

history_cb = HistoryCallback()
trainer = SentenceTransformerTrainer(
    model=ft_model,
    args=training_args,
    train_dataset=train_ds,
    eval_dataset=val_ds,
    loss=loss_fn,
    evaluator=evaluator,
    callbacks=[history_cb, EarlyStoppingCallback(early_stopping_patience=CONFIG["early_stopping_patience"])],
)

train_start = time.perf_counter()
train_result = trainer.train()
train_duration_s = round(time.perf_counter() - train_start, 2)
print(f"Training completed in {train_duration_s}s | Final train loss: {train_result.training_loss:.6f}")"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 8. Training & Validation Curves"))
    cells.append(
        nbf.v4.new_code_cell(
            """fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
if history_cb.train_history:
    axes[0].plot(
        [x["step"] for x in history_cb.train_history],
        [x["loss"] for x in history_cb.train_history],
        color="#4f46e5",
        linewidth=1.8,
    )
axes[0].set_title("Training Loss vs Steps")
axes[0].set_xlabel("Step")
axes[0].set_ylabel("CosineSimilarityLoss")
axes[0].grid(alpha=0.25)

if history_cb.eval_history:
    epochs_x = [x["epoch"] for x in history_cb.eval_history]
    sp_vals = [x.get("eval_val_spearman_cosine") for x in history_cb.eval_history]
    axes[1].plot(epochs_x, sp_vals, marker="o", color="#10b981", linewidth=2.0, label="Val Spearman")
axes[1].set_title("Validation Spearman Correlation by Epoch")
axes[1].set_xlabel("Epoch")
axes[1].legend(frameon=False)
axes[1].grid(alpha=0.25)

plt.tight_layout()
plt.savefig(EVAL_DIR / "training_curves.png", dpi=140)
plt.show()"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 9. Held-Out Test Evaluation & Model Artifact Export"))
    cells.append(
        nbf.v4.new_code_cell(
            """t0 = time.perf_counter()
ft_r = ft_model.encode(test_df["resume_text"].tolist(), batch_size=32, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
ft_j = ft_model.encode(test_df["job_text"].tolist(), batch_size=32, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
ft_preds = np.clip(np.sum(ft_r * ft_j, axis=1), -1.0, 1.0)
ft_ms = (time.perf_counter() - t0) * 1000.0

ft_metrics = evaluate_predictions("Fine-Tuned HireMatch MiniLM", test_df, ft_preds, ft_ms)
results_table.append(ft_metrics)

comp_df = pd.DataFrame(results_table)
print(comp_df.to_string(index=False))
comp_df.to_csv(EVAL_DIR / "baseline_comparison.csv", index=False)

# Save model using Sentence Transformers save mechanism
ft_model.save_pretrained(str(EXPORT_DIR))
model_version = f"hirematch-minilm-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"

metadata = {
    "model_version": model_version,
    "training_run_id": run_id,
    "base_model": CONFIG["base_model"],
    "dataset_id": CONFIG["dataset_id"],
    "dataset_version": "1.0.0-grouped-resume-split",
    "loss_function": "CosineSimilarityLoss",
    "hyperparameters": {**CONFIG, "train_samples": len(train_df), "val_samples": len(val_df)},
    "hardware": {"device": DEVICE, "cuda_available": CUDA_AVAILABLE, "gpu_name": GPU_NAME, "gpu_memory_gb": GPU_MEM_GB},
    "duration_seconds": train_duration_s,
    "final_train_loss": round(float(train_result.training_loss), 6),
    "trained_at": datetime.now(timezone.utc).isoformat(),
}
(EXPORT_DIR / "hirematch_metadata.json").write_text(json.dumps(metadata, indent=2))

training_runs = [{
    "run_id": run_id,
    "model_version": model_version,
    "dataset_version": "1.0.0-grouped-resume-split",
    "status": "completed",
    "epochs_configured": CONFIG["epochs"],
    "epochs_completed": round(float(trainer.state.epoch or CONFIG["epochs"]), 2),
    "train_loss_final": round(float(train_result.training_loss), 6),
    "train_history": history_cb.train_history,
    "validation_history": history_cb.eval_history,
    "duration_seconds": train_duration_s,
    "hardware": metadata["hardware"],
    "checkpoint_path": str(EXPORT_DIR),
    "test_metrics": ft_metrics,
    "completed_at": datetime.now(timezone.utc).isoformat(),
}]
(EVAL_DIR / "training_runs.json").write_text(json.dumps(training_runs, indent=2))
(EVAL_DIR / "metrics_summary.json").write_text(json.dumps({"models": results_table, "finetuned_status": "evaluated"}, indent=2))
print(f"Saved model and evaluation artifacts to {ARTIFACTS_DIR}")"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 10. Optional Google Drive Backup (Google Colab)"))
    cells.append(
        nbf.v4.new_code_cell(
            """import shutil

try:
    from google.colab import drive
    drive.mount("/content/drive")
    DRIVE_DEST = Path("/content/drive/MyDrive/hirematch_ai_artifacts")
    shutil.copytree(ARTIFACTS_DIR, DRIVE_DEST, dirs_exist_ok=True)
    print(f"Backed up model and evaluation artifacts to {DRIVE_DEST}")
except ImportError:
    print("Not running inside Google Colab; skipping Google Drive mount.")"""
        )
    )

    cells.append(nbf.v4.new_markdown_cell("## 11. Real Inference Demonstration"))
    cells.append(
        nbf.v4.new_code_cell(
            """loaded_model = SentenceTransformer(str(EXPORT_DIR), device=DEVICE)
loaded_model.max_seq_length = CONFIG["max_seq_length"]

sample_resume = (
    "Backend ML Engineer with 4 years of experience in Python, FastAPI, PyTorch, "
    "Hugging Face Transformers, Sentence Transformers, Docker, MongoDB, and AWS."
)
candidate_jobs = [
    "Applied NLP Engineer requiring Python, PyTorch, Sentence Transformers, FastAPI, and Docker.",
    "Frontend TypeScript Engineer requiring React, Next.js, Tailwind CSS, and Figma.",
    "Registered ICU Nurse requiring ACLS/BLS certification and clinical patient care.",
]

r_vec = loaded_model.encode([sample_resume], normalize_embeddings=True)[0]
j_vecs = loaded_model.encode(candidate_jobs, normalize_embeddings=True)
scores = j_vecs @ r_vec

for job, sc in sorted(zip(candidate_jobs, scores), key=lambda x: x[1], reverse=True):
    print(f"Cosine Similarity: {sc:.4f} ({max(0.0, sc)*100:.1f}%) | {job}")"""
        )
    )

    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, output_path)
    return output_path


if __name__ == "__main__":
    p = build_notebook()
    print(f"Generated notebook: {p}")
