# HireMatch AI — ML & System Design Interview Preparation

---

### 1. What is NLP (Natural Language Processing)?
Natural Language Processing is a subfield of AI/ML focused on enabling computers to represent, parse, and reason over human language. In HireMatch AI, NLP bridges unstructured text (resumes and job descriptions) into dense mathematical representations (embeddings) and structured entities (normalized technical skills and requirement clauses) so candidates and roles can be compared beyond brittle exact-keyword matching.

### 2. What is Sentence-BERT (SBERT)?
Standard BERT is a **cross-encoder** for sentence pairs: encoding `(resume, job)` together requires feeding both concatenated texts through 12 attention layers for *every* pair, making searching 1,000 jobs scale as $O(N)$ full transformer passes. **Sentence-BERT** (Reimers & Gurevych, 2019) converts BERT into a **siamese / bi-encoder** architecture: each document is passed independently through a transformer (`all-MiniLM-L6-v2`, 6 layers, 384-d) followed by **mean pooling** over token embeddings and **L2 normalization**. Once embedded, comparing 1 resume against 1,000 jobs is a single matrix multiplication (`job_embs @ resume_emb`), enabling millisecond ranking and embedding caching.

### 3. What are Embeddings?
Embeddings are fixed-length dense floating-point vectors ($\mathbb{R}^{384}$ for `all-MiniLM-L6-v2`) in a continuous semantic vector space where texts with similar meaning occupy nearby directions. Unlike sparse bag-of-words / TF-IDF vectors (which have zero overlap between `"Kubernetes"` and `"k8s"`, or `"ML"` and `"predictive modeling"`), transformer embeddings capture contextual semantics across synonyms and phrasing.

### 4. How Does Cosine Similarity Work?
Given two embedding vectors $u, v \in \mathbb{R}^d$, cosine similarity measures the cosine of the angle between them:
$$\cos(\theta) = \frac{u \cdot v}{\|u\|_2 \|v\|_2}$$
Because HireMatch AI L2-normalizes every embedding ($\|u\|_2 = \|v\|_2 = 1$), cosine similarity reduces to a fast vector dot product $u \cdot v \in [-1, 1]$. Using angle rather than Euclidean distance prevents longer or shorter texts from distorting magnitude.

### 5. What is Fine-Tuning?
Fine-tuning initializes a neural network with weights pretrained on massive general corpora (where `all-MiniLM-L6-v2` learned general English semantics) and continues gradient-based optimization with a small learning rate (`2e-5`) on a domain-specific objective (`CosineSimilarityLoss` on resume-job pairs). This adapts the embedding space so domain-relevant skill clusters align closely while preserving general language understanding.

### 6. What Happens During Backpropagation?
1. **Forward pass:** Tokenized `(resume, job)` pairs pass through MiniLM's self-attention and feed-forward layers, mean pooling, and L2 normalization to yield $u$ and $v$, then compute `CosineSimilarityLoss`: $\mathcal{L} = (\cos(u, v) - y)^2$.
2. **Backward pass:** PyTorch autograd applies the chain rule from $\mathcal{L}$ back through cosine similarity, pooling, and transformer weights to compute $\nabla_\theta \mathcal{L}$ for each parameter $\theta$.
3. **Parameter update:** `AdamW` maintains exponential moving averages of first and second gradient moments, applies decoupled weight decay, scales by the warmup/linearly decayed learning rate schedule, and updates $\theta \leftarrow \theta - \eta \cdot \text{step}(\nabla_\theta \mathcal{L})$.

### 7. What Are Epochs and Batch Sizes?
- **Batch size (`16`):** Number of `(resume, job)` training pairs processed together before computing one average loss and one optimizer parameter update. Larger batches stabilize gradients and exploit GPU parallelism; smaller batches reduce VRAM footprint.
- **Epoch (`3`):** One complete pass over all `4,391` training pairs (`275` gradient steps per epoch at batch size 16; `825` total optimization steps over 3 epochs).

### 8. What is Overfitting (and How Did We Prevent Data Leakage)?
Overfitting occurs when a model memorizes training-set artifacts instead of generalizing to unseen examples.
In `0xnbk/resume-ats-score-v1-en`, we discovered **96.4% resume leakage** in the default Hugging Face split (`424 / 467` validation resumes appeared in train!). Evaluating on that random split would drastically overstate generalization because the model memorizes specific resumes. We prevented this by:
1. Performing a strict **`resume_hash`-grouped 70/15/15 split** (`0` overlap across train/val/test).
2. Tracking validation Spearman rank correlation per epoch with `EarlyStoppingCallback` and `load_best_model_at_end=True`.
3. Evaluating on an independent human-reviewed benchmark (`datasets/human_eval.json`).

### 9. Why Use FastAPI?
- **Native async I/O (`async/await`):** Pairs cleanly with `motor` (async MongoDB) without blocking event-loop threads.
- **Lifespan state management:** Loads the SentenceTransformer model **once** at startup rather than per HTTP request.
- **Pydantic v2 validation:** Strictly validates request/response schemas and emits automatic OpenAPI/Swagger documentation at `/docs`.
- **Clean HTTP error semantics:** Returns explicit `400`, `401`, `413`, `404`, and `503` (fail-closed if ML model is down) status codes.

### 10. How Is the Model Deployed?
Training and evaluation are strictly decoupled from online serving:
1. **Offline/GPU Training:** `notebooks/hirematch_training.ipynb` fine-tunes the bi-encoder on Google Colab GPU and exports the checkpoint via `model.save_pretrained(...)` alongside `hirematch_metadata.json` and `training_runs.json`.
2. **Containerized Serving:** `docker/backend.Dockerfile` packages the FastAPI inference server and mounts `artifacts/`. At startup (`lifespan`), `MLEngineManager` loads the model once onto CPU or GPU, populates an LRU embedding cache (`2,048` entries), and serves low-latency cosine similarity + skill gap analysis behind Nginx (`docker-compose.yml`) or Render/Railway + Vercel.
