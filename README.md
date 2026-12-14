# HireMatch AI — Intelligent Resume & Job Matching ML Platform

HireMatch AI is an end-to-end NLP and full-stack software engineering platform for semantic resume-to-job matching, transparent technical skill gap analysis, multi-job ranking, and reproducible ML model evaluation.

> **Responsible AI Guarantee:** HireMatch AI explicitly distinguishes **semantic similarity** (cosine similarity between normalized Sentence-BERT embeddings) from **hiring probability**. It never presents similarity scores as guaranteed ATS pass rates or hiring outcomes, and never uses demographic or protected attributes for scoring.

---

## 1. System Architecture

```mermaid
flowchart LR
    U["React + Vite + TypeScript UI"] -->|Axios + JWT| API["FastAPI Backend"]
    API -->|Argon2 + JWT| AUTH["Auth & Ownership Layer"]
    API -->|PyMuPDF / python-docx| PARSE["Resume Validator & Text Cleaner"]
    API -->|Loaded once at startup| ML["SentenceTransformer Bi-Encoder + LRU Cache"]
    API -->|Boundary-safe aliases| SKILL["Transparent Skill & Evidence Engine"]
    API -->|Motor Async| DB[("MongoDB Atlas / Local")]
    API -->|ReportLab| PDF["PDF Analysis Report Generator"]
    COLAB["Google Colab GPU Notebook"] -->|Exports fine-tuned checkpoint + JSON metrics| ART["artifacts/"]
    ART -.->|Mounted read-only| ML
```

---

## 2. Dataset Audit & Preprocessing (`0xnbk/resume-ats-score-v1-en`)

- **Dataset:** [`0xnbk/resume-ats-score-v1-en`](https://huggingface.co/datasets/0xnbk/resume-ats-score-v1-en) (Apache 2.0), derived from `cnamuangtoun/resume-job-description-fit`.
- **Raw Size:** `6,374` pairs (`5,099` train, `1,275` validation).
- **Schema Audit Findings (`ml/preprocessing/inspect_dataset.py`):**
  1. **Separator:** `100%` of rows use whitespace-padded `SEP` (`\s+SEP\s+`), **not** `[SEP]`.
  2. **Upstream Split Leakage:** In the published Hugging Face `train`/`validation` split, `424 / 467` unique resumes (`1,229 / 1,275` validation rows = `96.4%`) and `254 / 264` unique jobs (`1,263 / 1,275` rows = `99.1%`) appear in `train`.
  3. **Weak Algorithmic Labels:** `ats_score` values cluster into three non-overlapping bands (`No Fit`: `19.16–30.26`, `Potential Fit`: `50.00–60.36`, `Good Fit`: `78.66–90.05`). These are weak compatibility signals mapped from discrete fit tiers, not human hiring outcomes.
- **Reproducible Cleaning & Grouped Split (`ml/preprocessing/prepare_dataset.py`):**
  - Removed `1` truncated resume (`21` chars) and `100` exact normalized pair duplicates → **`6,273` clean pairs**.
  - Split strictly grouped by `resume_hash` (70% / 15% / 15%, `seed=42`):
    - **Train:** `4,391` rows (`479` unique resumes, `308` unique jobs)
    - **Validation:** `941` rows (`101` unique resumes, `241` unique jobs, `31` resumes with ≥ 10 jobs)
    - **Test:** `941` rows (`101` unique resumes, `237` unique jobs, `31` resumes with ≥ 10 jobs)
  - **Verified Overlap:** `0` shared resumes and `0` shared pairs across train, validation, and test.
- **Independent Human-Reviewed Benchmark (`datasets/human_eval.json`):** `20` curated pairs (`2` technical resumes × `10` varied roles) used solely for sanity & ranking evaluation.

---

## 3. Model Selection & Training

- **Base Model:** `sentence-transformers/all-MiniLM-L6-v2` (384-dim embeddings, 22M parameters, fast CPU/GPU bi-encoder inference).
- **Loss Function:** `CosineSimilarityLoss` (MSE between cosine similarity and normalized `[0, 1]` targets `ats_score / 100.0`).
- **Hyperparameters:** `epochs=3`, `batch_size=16`, `lr=2e-5`, `optimizer=adamw_torch`, `warmup_ratio=0.1`, `max_seq_length=256`, `seed=42`, early stopping (`patience=2`) + TensorBoard logging.
- **Training Notebook:** [`notebooks/hirematch_training.ipynb`](notebooks/hirematch_training.ipynb) (self-contained Google Colab GPU notebook with CUDA detection, EDA, baselines, training, test evaluation, Google Drive backup, and inference demo).
- **Local Script:** `python -m ml.training.train`

> **GPU Training Status:** Local hardware uses Intel Arc integrated graphics (no CUDA GPU; measured `2.961s` per batch of 16 on CPU, ~`40.7 min` for 3 epochs). Full 3-epoch GPU fine-tuning is **pending Colab GPU execution** via `notebooks/hirematch_training.ipynb` (a 2-epoch real backpropagation smoke test passes in `tests/test_ml_inference.py`). Until the fine-tuned checkpoint is placed in `artifacts/models/hirematch-minilm-v1`, the backend serves the verified pretrained `all-MiniLM-L6-v2` baseline.

---

## 4. Evaluation Results (Genuine Observed Metrics)

Evaluated on the leakage-free held-out test set (`n = 941`, `30` eligible candidate ranking groups with ≥ 10 jobs and ≥ 1 `Good Fit`):

| Model | MSE (0-1) | RMSE (0-100) | Spearman | Precision@5 | Recall@10 | NDCG@10 | Human Eval ρ | Latency (ms/pair) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **TF-IDF + Cosine Baseline** | 0.242952 | 49.29 | 0.1372 | 0.4200 | 0.6967 | 0.6421 | 0.9135 | 1.97 |
| **Pretrained `all-MiniLM-L6-v2`** | 0.069624 | 26.39 | 0.1702 | 0.4467 | 0.7081 | 0.6317 | 0.8936 | 86.91 (CPU) |
| **Fine-Tuned MiniLM (`hirematch-minilm-v1`)** | *Pending Colab GPU* | — | — | — | — | — | — | — |

### Why Zero-Shot Spearman Is Low on `0xnbk/resume-ats-score-v1-en`
Error analysis (`artifacts/evaluation/error_analysis.json`) reveals two real causes:
1. **256-Token Truncation:** Resumes have a median length of ~5,000 characters (~750+ words), truncating downstream experience beyond 256 subword tokens.
2. **Noisy Upstream Weak Labels:** Once the 96.4% resume leakage from the HF random split is removed, held-out pairs expose noisy `Good Fit` labels in the upstream corpus (e.g., clerical/data-entry resumes labeled `Good Fit` for senior Salesforce Architect roles), whereas on clean human-reviewed pairs (`datasets/human_eval.json`), `all-MiniLM-L6-v2` achieves `Spearman = 0.8936` and `NDCG@10 = 0.9656`.

---

## 5. Local Setup & Execution Commands

### Prerequisites
- Python 3.12+ (`uv` or `venv`)
- Node.js 20+ & npm
- MongoDB Atlas URI (or local MongoDB on `mongodb://localhost:27017`)

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env with your MONGODB_URI, a strong JWT_SECRET_KEY,
# optional GEMINI_API_KEY (template+ML fallback activates automatically if unset),
# and SMTP_* or GMAIL_* credentials for approval-gated email sending.
```

### 2. Python ML & Backend Setup
```bash
uv venv --python 3.12 .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate

uv pip install -r requirements-dev.txt
```

### 3. Run Dataset Inspection, Preprocessing & Baseline Evaluation
```bash
python -m ml.preprocessing.inspect_dataset
python -m ml.preprocessing.prepare_dataset
python -m ml.evaluation.evaluate
```

### 4. Start Backend API
```bash
python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```
*(Windows PowerShell without activating `.venv`: `.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000`. Using `python -m uvicorn` avoids the Windows `uv` script trampoline error `uv trampoline failed to canonicalize script path`.)*
Interactive OpenAPI docs: `http://localhost:8000/docs`

### 5. Start Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 6. Run Automated Tests
```bash
# Backend + ML unit, integration & E2E tests
python -m pytest -v tests/

# Frontend component tests & production build
cd frontend
npm test
npm run build
```

---

## 6. Key API Endpoints

| Group | Method & Path | Description |
|---|---|---|
| **System** | `GET /health`, `GET /ready` | Liveness and DB + ML readiness probe |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `PATCH /api/auth/me` | Argon2 password hashing & JWT Bearer auth |
| **Resumes** | `POST /api/resumes/upload`, `GET /api/resumes`, `DELETE /api/resumes/{id}` | Magic-byte & MIME validated PDF/DOCX parsing |
| **Jobs** | `POST /api/jobs`, `GET /api/jobs`, `GET /api/jobs/{id}`, `DELETE /api/jobs/{id}` | JD CRUD + required/optional skill partitioning |
| **ML** | `POST /api/ml/analyze`, `POST /api/ml/batch-match`, `POST /api/ml/extract-skills`, `GET /api/ml/model-info` | Cosine similarity, multi-job ranking, explainable evidence |
| **Analytics** | `GET /api/analytics/overview`, `GET /api/analytics/history`, `GET /api/analytics/skills`, `GET /api/analytics/training-metrics` | User metrics + real evaluation/training artifacts |
| **Reports** | `GET /api/reports/{id}/pdf` | Downloadable ReportLab PDF analysis report |
| **Master Profile** | `POST /api/profile/upload`, `GET /api/profile`, `PUT /api/profile` | Structured Master Resume upload, edit & verification (never overwritten) |
| **JD Intelligence** | `POST /api/jobs/extract-metadata`, `POST /api/jobs/analyze`, `GET /api/jobs/analyses` | Gemini + Sentence-BERT JD analysis & project matching |
| **Tailored Resumes** | `POST /api/resumes/generate`, `POST /api/resumes/regenerate-section`, `GET/PUT /api/resumes/{id}`, `GET /api/resumes/{id}/{pdf,docx,compare}` | Truthfulness-verified ATS single-column A4 PDF/DOCX tailoring & before/after comparison |
| **HR Emails & Outreach** | `POST /api/emails/generate`, `POST /api/emails/{id}/regenerate`, `PUT /api/emails/{id}`, `POST /api/emails/{id}/approve-and-send` | Personalized HR emails, LinkedIn/WhatsApp outreach, and approval-locked sending |
| **Application Tracker** | `GET /api/applications`, `PATCH /api/applications/{id}`, `DELETE /api/applications/{id}` | 8-KPI dashboard + searchable/filterable/paginated history |
| **Bulk Processing** | `POST /api/bulk/process`, `GET /api/bulk/{id}/status`, `GET /api/bulk/{id}/download` | Independent CSV/Excel processing + company-wise ZIP export |

---

## 6B. AI Application Studio & Tailoring Safeguards

- **Truthfulness & Grounding:** Generated tailored resumes pass through deterministic post-generation verification (`backend/app/services/truthfulness.py`) that preserves exact contact details and education dates, strips unverified technical skills, rejects unverified numeric metrics, and isolates academic projects from professional employment.
- **Data Minimization & Prompt-Injection Defense:** Candidate contact details (email, phone, location, personal URLs) are stripped before calling external Gemini APIs (`backend/app/services/ai_service.py`) and re-hydrated locally. Uploaded resumes and JDs are wrapped as untrusted data delimiters.
- **Approval-Gated Email Delivery:** Emails are always saved as `pending_approval` drafts first. Sending requires explicit `approved=true`, recipient validation, company-to-resume attachment matching, rate-limit enforcement, and duplicate-send prevention.
- **ATS-Friendly Output:** Both PDF (ReportLab) and DOCX (`python-docx`) exports use single-column A4 layouts, white backgrounds, selectable text, clickable hyperlinks, and automatic `{Candidate}_{Company}_{Role}_Resume.{pdf,docx}` filenames across three templates (`classic_ats`, `modern_professional`, `minimal_technical`).

---

## 7. Deployment & Resource Constraints

- **Docker Compose:** Run `docker compose up --build` (after setting `JWT_SECRET_KEY` and mounting/exporting `artifacts/`).
- **Frontend (Vercel):** Deploy `frontend/` with `frontend/vercel.json` and set `VITE_API_BASE_URL` to your backend HTTPS URL.
- **Backend (Render / Railway):** Use `docker/backend.Dockerfile` (`render.yaml` included).
- **Memory & Free-Tier Warning:** PyTorch + `sentence-transformers` + `all-MiniLM-L6-v2` consumes roughly **900 MB – 1.4 GB RAM** at runtime (especially during model loading and concurrent batch requests). **512 MB free-tier instances (e.g., Render Free) will likely OOM**; allocate at least **2 GB RAM** or export to ONNX Runtime for ultra-low-memory hosting.
- **Database (MongoDB Atlas):** Create an M0/M10 cluster, whitelist backend egress IPs, and configure `MONGODB_URI` in environment secrets.

---

## 8. Security, Privacy & Known Limitations

- **Security & Privacy:** Raw PDF/DOCX uploads are discarded immediately after text extraction (`RETAIN_UPLOADED_FILES=false` by default). Complete resume text, credentials, and JWTs are never written to application logs. All resource routes enforce strict `user_id` ownership checks.
- **Known Limitations:**
  - `max_seq_length=256` truncates very long resumes when encoding full-document embeddings (partially mitigated by sentence-level evidence chunking in `ml/inference/recommender.py`).
  - Rule-based skill catalog (`40+` normalized canonical skills) cannot detect uncatalogued niche tools verbatim, though semantic embeddings still capture conceptual overlap and uncertainty notices highlight adjacent technologies.
- **Future Improvements:** Hierarchical chunk-pooling (`mean/max` over 256-token resume windows) for long CVs, ONNX INT8 quantization for <400 MB RAM deployment, and human-in-the-loop preference feedback pairs (`MultipleNegativesRankingLoss`).
