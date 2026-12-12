# HireMatch AI Datasets

## 1. Primary Dataset: `0xnbk/resume-ats-score-v1-en`

- **Source:** [Hugging Face — `0xnbk/resume-ats-score-v1-en`](https://huggingface.co/datasets/0xnbk/resume-ats-score-v1-en)
- **Upstream Origin:** Derived from `cnamuangtoun/resume-job-description-fit`
- **License:** Apache 2.0

### Verified Schema Inspection

Running `python -m ml.preprocessing.inspect_dataset` against the downloaded Hugging Face dataset verified:

- **Original Splits:** `train` (5,099 rows) + `validation` (1,275 rows) = **6,374 total rows**
- **Columns:**
  - `text` (`string`): Combined text separated by whitespace-padded `SEP` (`100%` of rows; zero `[SEP]` occurrences and zero multi-separator rows).
  - `ats_score` (`float64`): Continuous weak compatibility score observed in range `19.16` to `90.05`.
  - `original_label` (`string`): `"No Fit"`, `"Potential Fit"`, or `"Good Fit"`.

### Label Provenance & Limitations

- Inspection of `ats_score` grouped by `original_label` reveals three non-overlapping score clusters:
  - `No Fit`: `19.16 – 30.26` (train mean `24.88`)
  - `Potential Fit`: `50.00 – 60.36` (train mean `54.85`)
  - `Good Fit`: `78.66 – 90.05` (train mean `84.82`)
- **Important:** `ats_score` values are **weak algorithmic compatibility labels** derived from categorical fit tiers, **not** verified human hiring decisions, interview callbacks, or true hiring probabilities.
- **Data Leakage Found in Default HF Split:** In the upstream HF split, `424 / 467` unique resumes (`1,229 / 1,275` validation rows = `96.4%`) and `254 / 264` unique jobs (`1,263 / 1,275` rows = `99.1%`) also appear in `train`.

### Reproducible Leakage-Free Preprocessing (`python -m ml.preprocessing.prepare_dataset`)

1. Combined both HF splits (`6,374` rows) and split `resume_text` / `job_text` on `\s+SEP\s+`.
2. Normalized text using `normalize_text()` while preserving technical tokens (`C++`, `C#`, `.NET`, `Node.js`, `Next.js`, `CI/CD`).
3. Removed `1` truncated resume sample (`"Understanding of C, C"`, 21 chars) and `100` normalized `(resume, job)` duplicates -> **`6,273` clean pairs**.
4. Normalized `ats_score / 100.0` into `[0, 1]` `target_score` for `CosineSimilarityLoss`.
5. Split strictly grouped by `resume_hash` (70% / 15% / 15%, `seed=42`):
   - `train`: `4,391` rows (`479` unique resumes, `308` unique jobs)
   - `val`: `941` rows (`101` unique resumes, `241` unique jobs, `31` resumes with >= 10 candidate jobs)
   - `test`: `941` rows (`101` unique resumes, `237` unique jobs, `31` resumes with >= 10 candidate jobs)
   - **Resume & Pair Overlap across train/val/test:** `0` (verified in `datasets/processed/preprocessing_metadata.json`).
   - **Caveat:** Job descriptions can still repeat across train and test resumes (`233 / 237` test jobs appear in train), so test metrics measure generalization to **unseen candidate resumes** across the job pool.

## 2. Independent Human-Reviewed Evaluation Set (`datasets/human_eval.json`)

- **Size:** `20` pairs (`2` candidate profiles × `10` varied job descriptions across Backend/NLP, Frontend/TypeScript, Cloud/MLOps, Java, .NET, Nursing, and Enterprise Sales).
- **Purpose:** Small, independently reviewed sanity-check & ranking benchmark (`Precision@5`, `Recall@10`, `NDCG@10`). **Never used for training.**

## Storage Policy

Raw (`datasets/raw/`) and processed (`datasets/processed/`) parquet files are excluded from Git via `.gitignore` and regenerated deterministically via `python -m ml.preprocessing.prepare_dataset`.
