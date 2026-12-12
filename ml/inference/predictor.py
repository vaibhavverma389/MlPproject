"""Sentence-Transformer inference engine with startup loading, L2 embeddings, and LRU cache."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from ml.preprocessing.text_cleaner import normalize_text


class ModelNotAvailableError(RuntimeError):
    """Raised when the configured ML model cannot be loaded or queried."""


@dataclass
class SimilarityPrediction:
    cosine_similarity: float
    similarity_score_0_1: float
    similarity_percentage: float
    latency_ms: float
    model_version: str
    model_stage: str
    cache_hits: int
    device: str


class EmbeddingCache:
    """Thread-safe bounded LRU cache for normalized text embeddings."""

    def __init__(self, max_size: int = 2048) -> None:
        self.max_size = max(0, max_size)
        self._store: OrderedDict[str, np.ndarray] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def _key(self, text: str, model_version: str) -> str:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return f"{model_version}:{digest}"

    def get(self, text: str, model_version: str) -> np.ndarray | None:
        if self.max_size == 0:
            return None
        key = self._key(text, model_version)
        with self._lock:
            vec = self._store.get(key)
            if vec is not None:
                self._store.move_to_end(key)
                self.hits += 1
                return vec
            self.misses += 1
            return None

    def put(self, text: str, model_version: str, embedding: np.ndarray) -> None:
        if self.max_size == 0:
            return
        key = self._key(text, model_version)
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = embedding
            while len(self._store) > self.max_size:
                self._store.popitem(last=False)

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "size": len(self._store),
                "max_size": self.max_size,
                "hits": self.hits,
                "misses": self.misses,
            }


def resolve_device(requested: str = "auto") -> str:
    req = (requested or "auto").strip().lower()
    if req == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    if req == "cuda" and not torch.cuda.is_available():
        return "cpu"
    return req


class ResumeMatchPredictor:
    """Loads a SentenceTransformer model once and serves normalized cosine similarity scores."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        fallback_model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        allow_base_fallback: bool = False,
        max_seq_length: int = 256,
        device: str = "auto",
        cache_max_size: int = 2048,
    ) -> None:
        self.requested_path = Path(model_path)
        self.fallback_model_name = fallback_model_name
        self.allow_base_fallback = allow_base_fallback
        self.max_seq_length = max_seq_length
        self.device = resolve_device(device)
        self.cache = EmbeddingCache(max_size=cache_max_size)
        self._infer_lock = threading.Lock()

        self.model: SentenceTransformer | None = None
        self.model_stage = "unavailable"
        self.model_version = "unavailable"
        self.metadata: dict[str, Any] = {}
        self.load_error: str | None = None

        self._load_model()

    def _load_model(self) -> None:
        target_source: str | None = None
        stage = "unavailable"

        if self.requested_path.exists() and any(self.requested_path.iterdir()):
            target_source = str(self.requested_path)
            stage = "fine_tuned"
        elif self.allow_base_fallback and self.fallback_model_name:
            local_pretrained = self.requested_path.parent / "pretrained-all-MiniLM-L6-v2"
            if (
                self.fallback_model_name == "sentence-transformers/all-MiniLM-L6-v2"
                and local_pretrained.exists()
                and any(local_pretrained.iterdir())
            ):
                target_source = str(local_pretrained)
            else:
                target_source = self.fallback_model_name
            stage = "pretrained_baseline"
        else:
            self.load_error = (
                f"Model artifact not found at '{self.requested_path}' and base fallback is disabled."
            )
            raise ModelNotAvailableError(self.load_error)

        try:
            loaded = SentenceTransformer(target_source, device=self.device)
            loaded.max_seq_length = self.max_seq_length
            self.model = loaded
            self.model_stage = stage
            self.load_error = None

            meta_file = self.requested_path / "hirematch_metadata.json"
            if stage == "fine_tuned" and meta_file.exists():
                self.metadata = json.loads(meta_file.read_text(encoding="utf-8"))
                self.model_version = str(self.metadata.get("model_version", "fine_tuned-local"))
            elif stage == "fine_tuned":
                self.model_version = f"fine_tuned:{self.requested_path.name}"
                self.metadata = {
                    "model_version": self.model_version,
                    "base_model": self.fallback_model_name,
                    "source": str(self.requested_path),
                }
            else:
                self.model_version = f"baseline:{self.fallback_model_name}"
                self.metadata = {
                    "model_version": self.model_version,
                    "base_model": self.fallback_model_name,
                    "source": self.fallback_model_name,
                    "note": "Running pretrained MiniLM baseline because fine-tuned checkpoint directory is not populated yet.",
                }
        except Exception as exc:
            self.model = None
            self.model_stage = "unavailable"
            self.load_error = f"Failed to load SentenceTransformer from '{target_source}': {exc}"
            raise ModelNotAvailableError(self.load_error) from exc

    @property
    def is_ready(self) -> bool:
        return self.model is not None

    def get_model_info(self) -> dict[str, Any]:
        dim = None
        if self.model is not None:
            dim_fn = getattr(self.model, "get_embedding_dimension", None) or getattr(
                self.model, "get_sentence_embedding_dimension", None
            )
            if callable(dim_fn):
                dim = dim_fn()
        return {
            "ready": self.is_ready,
            "model_stage": self.model_stage,
            "model_version": self.model_version,
            "device": self.device,
            "max_seq_length": self.max_seq_length,
            "embedding_dimension": dim,
            "requested_artifact_path": str(self.requested_path),
            "cache": self.cache.stats(),
            "metadata": self.metadata,
            "load_error": self.load_error,
        }

    def encode_texts(self, texts: list[str], batch_size: int = 32) -> tuple[np.ndarray, int]:
        """Return L2-normalized embeddings for a list of texts and count cache hits."""
        if self.model is None:
            raise ModelNotAvailableError(self.load_error or "Model is not loaded.")
        if not texts:
            dim = 384
            dim_fn = getattr(self.model, "get_embedding_dimension", None) or getattr(
                self.model, "get_sentence_embedding_dimension", None
            )
            if callable(dim_fn):
                dim = dim_fn() or 384
            return np.zeros((0, dim), dtype=np.float32), 0

        normalized_inputs = [normalize_text(t, preserve_newlines=False) for t in texts]
        vectors: list[np.ndarray | None] = [None] * len(normalized_inputs)
        missing_indices: list[int] = []
        missing_texts: list[str] = []
        cache_hits = 0

        for idx, text in enumerate(normalized_inputs):
            cached = self.cache.get(text, self.model_version)
            if cached is not None:
                vectors[idx] = cached
                cache_hits += 1
            else:
                missing_indices.append(idx)
                missing_texts.append(text)

        if missing_texts:
            with self._infer_lock:
                encoded = self.model.encode(
                    missing_texts,
                    batch_size=batch_size,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            for local_i, orig_idx in enumerate(missing_indices):
                vec = np.asarray(encoded[local_i], dtype=np.float32)
                norm = np.linalg.norm(vec)
                if norm > 0:
                    vec = vec / norm
                vectors[orig_idx] = vec
                self.cache.put(normalized_inputs[orig_idx], self.model_version, vec)

        stacked = np.vstack([v for v in vectors if v is not None]).astype(np.float32)
        return stacked, cache_hits

    def predict_similarity(self, resume_text: str, job_text: str) -> SimilarityPrediction:
        """Compute normalized cosine similarity between a resume and job description."""
        if self.model is None:
            raise ModelNotAvailableError(self.load_error or "Model is not loaded.")

        t0 = time.perf_counter()
        embs, cache_hits = self.encode_texts([resume_text, job_text], batch_size=2)
        cos_sim = float(np.dot(embs[0], embs[1]))
        cos_sim = max(-1.0, min(1.0, cos_sim))
        clipped = max(0.0, min(1.0, cos_sim))
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        return SimilarityPrediction(
            cosine_similarity=round(cos_sim, 6),
            similarity_score_0_1=round(clipped, 6),
            similarity_percentage=round(clipped * 100.0, 2),
            latency_ms=round(elapsed_ms, 2),
            model_version=self.model_version,
            model_stage=self.model_stage,
            cache_hits=cache_hits,
            device=self.device,
        )

    def predict_batch_pairs(
        self,
        resumes: list[str],
        jobs: list[str],
        batch_size: int = 32,
    ) -> tuple[np.ndarray, float]:
        """Compute pairwise cosine similarities for aligned lists of resumes and jobs."""
        if len(resumes) != len(jobs):
            raise ValueError("resumes and jobs must have equal length.")
        if self.model is None:
            raise ModelNotAvailableError(self.load_error or "Model is not loaded.")
        if not resumes:
            return np.zeros((0,), dtype=np.float32), 0.0

        t0 = time.perf_counter()
        res_embs, _ = self.encode_texts(resumes, batch_size=batch_size)
        job_embs, _ = self.encode_texts(jobs, batch_size=batch_size)
        sims = np.sum(res_embs * job_embs, axis=1)
        sims = np.clip(sims, -1.0, 1.0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return sims, round(elapsed_ms, 2)

    def rank_jobs_for_resume(
        self,
        resume_text: str,
        job_items: list[dict[str, Any]],
        batch_size: int = 32,
    ) -> tuple[list[dict[str, Any]], float]:
        """Rank candidate job descriptions against a single resume by cosine similarity."""
        if self.model is None:
            raise ModelNotAvailableError(self.load_error or "Model is not loaded.")
        if not job_items:
            return [], 0.0

        t0 = time.perf_counter()
        res_emb, _ = self.encode_texts([resume_text], batch_size=1)
        job_texts = [str(item["description"]) for item in job_items]
        job_embs, _ = self.encode_texts(job_texts, batch_size=batch_size)
        sims = (job_embs @ res_emb[0]).astype(np.float64)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        ranked: list[dict[str, Any]] = []
        for idx, item in enumerate(job_items):
            cos_val = float(max(-1.0, min(1.0, sims[idx])))
            clipped = float(max(0.0, min(1.0, cos_val)))
            ranked.append(
                {
                    **item,
                    "cosine_similarity": round(cos_val, 6),
                    "similarity_score_0_1": round(clipped, 6),
                    "similarity_percentage": round(clipped * 100.0, 2),
                }
            )
        ranked.sort(key=lambda r: r["cosine_similarity"], reverse=True)
        for rank_idx, entry in enumerate(ranked, start=1):
            entry["rank"] = rank_idx
        return ranked, round(elapsed_ms, 2)
