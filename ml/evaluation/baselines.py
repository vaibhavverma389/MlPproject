"""Baseline models: TF-IDF + cosine similarity and pretrained all-MiniLM-L6-v2."""

from __future__ import annotations

import time
from typing import Iterable

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

# Preserves C++, C#, .NET, Node.js, Next.js, CI/CD alongside standard alphanumeric words
TECH_TOKEN_PATTERN = r"(?u)(?:\.?[A-Za-z0-9_]+(?:[+#./-][A-Za-z0-9_+#]+)*|\b\w\w+\b)"


class TfidfCosineBaseline:
    """TF-IDF vectorizer fit strictly on training corpus + L2-normalized cosine similarity."""

    def __init__(self, max_features: int = 30000, ngram_range: tuple[int, int] = (1, 2)) -> None:
        self.vectorizer = TfidfVectorizer(
            max_features=max_features,
            ngram_range=ngram_range,
            sublinear_tf=True,
            lowercase=True,
            token_pattern=TECH_TOKEN_PATTERN,
            stop_words="english",
        )
        self._is_fit = False

    def fit(self, corpus_texts: Iterable[str]) -> "TfidfCosineBaseline":
        self.vectorizer.fit(list(corpus_texts))
        self._is_fit = True
        return self

    def predict(self, resumes: list[str], jobs: list[str]) -> tuple[np.ndarray, float]:
        if not self._is_fit:
            raise RuntimeError("TfidfCosineBaseline must be fit on training texts before prediction.")
        if len(resumes) != len(jobs):
            raise ValueError("resumes and jobs must have equal length.")
        if not resumes:
            return np.zeros((0,), dtype=np.float32), 0.0

        t0 = time.perf_counter()
        res_mat = normalize(self.vectorizer.transform(resumes), norm="l2", axis=1)
        job_mat = normalize(self.vectorizer.transform(jobs), norm="l2", axis=1)
        sims = np.asarray(res_mat.multiply(job_mat).sum(axis=1)).ravel()
        sims = np.clip(sims, 0.0, 1.0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return sims.astype(np.float32), round(elapsed_ms, 2)


class PretrainedMiniLMBaseline:
    """Zero-shot pretrained sentence-transformers/all-MiniLM-L6-v2 cosine similarity baseline."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        max_seq_length: int = 256,
        device: str | None = None,
    ) -> None:
        self.model_name = model_name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = SentenceTransformer(model_name, device=self.device)
        self.model.max_seq_length = max_seq_length

    def predict(
        self,
        resumes: list[str],
        jobs: list[str],
        batch_size: int = 32,
    ) -> tuple[np.ndarray, float]:
        if len(resumes) != len(jobs):
            raise ValueError("resumes and jobs must have equal length.")
        if not resumes:
            return np.zeros((0,), dtype=np.float32), 0.0

        t0 = time.perf_counter()
        res_embs = self.model.encode(
            resumes,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        job_embs = self.model.encode(
            jobs,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        sims = np.sum(res_embs * job_embs, axis=1)
        sims = np.clip(sims, -1.0, 1.0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return sims.astype(np.float32), round(elapsed_ms, 2)
