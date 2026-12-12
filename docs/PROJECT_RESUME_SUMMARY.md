# HireMatch AI — Resume & Portfolio Summary

## Resume Project Entry

**HireMatch AI — End-to-End Semantic Resume & Job Matching Platform**  
*Python, PyTorch, Sentence-Transformers, FastAPI, MongoDB, React, TypeScript, Tailwind CSS, Docker*

- **Architected a full-stack NLP matching platform** pairing a `sentence-transformers/all-MiniLM-L6-v2` bi-encoder inference service (with startup singleton loading and thread-safe LRU embedding caching) with a FastAPI + async MongoDB backend and a 13-page React/TypeScript SaaS dashboard.
- **Audited and remediated dataset leakage** in `0xnbk/resume-ats-score-v1-en` (`6,374` pairs): discovered whitespace-padded `SEP` tokenization, algorithmic 3-band weak labels, and **96.4% resume leakage** across the upstream validation split; engineered a reproducible `resume_hash`-grouped `70/15/15` split (`0` resume/pair overlap) and an independent human-reviewed evaluation benchmark.
- **Implemented rigorous baseline & ranking evaluation** (`MSE`, `Spearman`, `Precision@5`, `Recall@10`, `NDCG@10`, latency, error analysis) and built a self-contained Google Colab GPU fine-tuning pipeline (`CosineSimilarityLoss`, `AdamW`, TensorBoard, early stopping).
- **Built an explainable skill gap & PDF reporting engine** featuring boundary-aware normalization across 40+ tech aliases (`C++`, `C#`, `.NET`, `Next.js`), snippet-level semantic evidence alignment, related-skill uncertainty notes, magic-byte validated PDF/DOCX parsing (`PyMuPDF`, `python-docx`), Argon2/JWT authentication, and automated `pytest` + `Vitest` CI pipelines.

---

## 60-Second Interview Pitch

> "I built HireMatch AI, a full-stack semantic resume-to-job matching platform using Sentence-BERT (`all-MiniLM-L6-v2`), FastAPI, MongoDB, and React/TypeScript. Rather than treating it as a black-box score generator, I started by auditing the Hugging Face `0xnbk/resume-ats-score-v1-en` dataset—where I uncovered 96.4% resume leakage in the default validation split and discovered the labels were algorithmically clustered weak bands—and rebuilt a zero-leakage grouped split plus a Colab GPU fine-tuning pipeline with `CosineSimilarityLoss`. In production, the FastAPI backend loads the encoder once at startup with an LRU embedding cache, pairs semantic cosine similarity with boundary-safe technical skill evidence and sentence-level alignment, exports ReportLab PDF reports, and explicitly distinguishes semantic similarity from hiring probability."
