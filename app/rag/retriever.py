from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass
class RetrievalDoc:
    doc_id: str
    text: str
    metadata: dict[str, Any]


class TfidfRetriever:
    def __init__(self) -> None:
        self._docs: list[RetrievalDoc] = []
        self._vectorizer = TfidfVectorizer(min_df=1, ngram_range=(1, 2))
        self._matrix = None

    def fit(self, docs: list[RetrievalDoc]) -> None:
        self._docs = docs
        texts = [doc.text for doc in docs]
        if not texts:
            self._matrix = None
            return
        self._matrix = self._vectorizer.fit_transform(texts)

    def search(self, query: str, top_k: int = 5) -> list[RetrievalDoc]:
        if not self._docs or self._matrix is None:
            return []
        q = self._vectorizer.transform([query])
        scores = cosine_similarity(q, self._matrix)[0]
        idx = np.argsort(scores)[::-1][:top_k]
        return [self._docs[int(i)] for i in idx if scores[int(i)] > 0]
