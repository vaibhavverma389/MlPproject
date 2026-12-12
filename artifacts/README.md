# Model & Evaluation Artifacts

This directory stores generated ML evaluation outputs and locally/Colab-trained model artifacts.

## Layout

- `evaluation/`
  - `metrics_summary.json` — Comparison of TF-IDF baseline, pretrained `all-MiniLM-L6-v2`, and fine-tuned `all-MiniLM-L6-v2` (when trained).
  - `baseline_comparison.csv` — Tabular metrics comparison (`MSE`, `RMSE`, `MAE`, `Spearman`, `Pearson`, `Precision@5`, `Recall@10`, `NDCG@10`, `Latency`).
  - `ranking_evaluation.json` — Detailed grouped ranking metrics and group-size eligibility audit.
  - `error_analysis.json` — Worst-prediction examples and failure-mode categorization.
  - `training_runs.json` — Recorded metadata from real training runs (Colab GPU or local).
  - `*.png` — Score distribution, baseline comparison, and training/validation loss plots.
- `models/` (gitignored)
  - `hirematch-minilm-v1/` — Exported Sentence Transformers checkpoint directory (`config.json`, `model.safetensors`, `tokenizer.json`, `hirematch_metadata.json`).
- `checkpoints/` (gitignored)
  - Intermediate training checkpoints.
- `tensorboard/` (gitignored)
  - TensorBoard event logs produced during training.

## Policy

Large model weights (`*.safetensors`, `*.bin`, `*.pt`) are excluded from Git via `.gitignore`.
Download or place the trained `hirematch-minilm-v1` directory under `artifacts/models/hirematch-minilm-v1` and set `MODEL_ARTIFACT_PATH=./artifacts/models/hirematch-minilm-v1` in `.env`.
