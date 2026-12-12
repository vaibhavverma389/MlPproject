# Model Evaluation & Limitations Report

## Dataset Audit Findings (`0xnbk/resume-ats-score-v1-en`)

1. **Separator Format:** All `6,374` examples (`5,099` train, `1,275` validation) concatenate resume and job descriptions using whitespace-padded `SEP` (`\s+SEP\s+`), not `[SEP]`.
2. **Upstream Split Leakage:** In the published Hugging Face `train`/`validation` split, `424 / 467` unique resumes (`96.4%` of validation rows) and `254 / 264` unique jobs (`99.1%` of validation rows) overlap with `train`.
3. **Weak Algorithmic Labels:** `ats_score` values cluster sharply around three bands (`19.16–30.26` for `No Fit`, `50.00–60.36` for `Potential Fit`, `78.66–90.05` for `Good Fit`), indicating algorithmic mapping from 3-class fit labels rather than human recruitment probabilities.
4. **Upstream Label Noise:** Error analysis on held-out pairs surfaces noisy positive labels in the source corpus (e.g., administrative/data-entry resumes labeled `Good Fit` for 10-year Salesforce Architect roles).

## Baseline Results on Leakage-Free Resume-Grouped Test Split (`n = 941`, `30` eligible ranking groups)

| Model | MSE (0-1) | RMSE (0-100) | Spearman | Precision@5 | Recall@10 | NDCG@10 | Latency (ms/pair) |
|---|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF + Cosine Baseline | 0.242952 | 49.29 | 0.1372 | 0.4200 | 0.6967 | 0.6421 | 1.97 |
| Pretrained `all-MiniLM-L6-v2` | 0.069624 | 26.39 | 0.1702 | 0.4467 | 0.7081 | 0.6317 | 86.91 |
| Fine-Tuned `hirematch-minilm-v1` | *Pending GPU training* | — | — | — | — | — | — |

On the clean 20-pair independently human-reviewed benchmark (`datasets/human_eval.json`), Pretrained `all-MiniLM-L6-v2` achieves `Spearman = 0.8936`, `MSE = 0.0274`, and `NDCG@10 = 0.9656`, confirming strong semantic separation on clean technical vs non-technical pairs while highlighting the impact of 256-token truncation and label noise on the large corpus.

## Current GPU Training Status

- Local workstation hardware uses **Intel(R) Arc(TM) Graphics** (no CUDA GPU). CPU benchmarking measured `2.961s` per batch of 16 pairs (`~40.7 minutes` for 3 epochs).
- Consequently, full 3-epoch GPU fine-tuning is **pending execution** via [`notebooks/hirematch_training.ipynb`](file:///d:/Project/MLML/notebooks/hirematch_training.ipynb) on Google Colab GPU.
- The backend transparently loads `sentence-transformers/all-MiniLM-L6-v2` as its verified pretrained baseline until the fine-tuned `artifacts/models/hirematch-minilm-v1` artifact is exported and mounted.
