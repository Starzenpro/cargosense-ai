"""
Retrieval-Augmented Generation over the freight operations knowledge
base (SOPs, incoterms reference, customs playbooks).

Retrieval uses scikit-learn TF-IDF cosine similarity by default — fast,
dependency-light, and fully deterministic, which matters for CI. Swap in
Azure AI Search + Azure OpenAI embeddings for production semantic
retrieval by setting AZURE_OPENAI_* env vars; the chunking/ingestion and
prompt-construction logic is unchanged either way (see
app/providers/llm_provider.py for the provider switch).
"""
from __future__ import annotations

import glob
import os

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import get_settings
from app.providers.llm_provider import get_llm_provider

settings = get_settings()

SYSTEM_PROMPT = (
    "You are CargoSense, a freight-operations assistant. Answer only from "
    "the provided context. If the context does not contain the answer, say "
    "you don't have that information rather than guessing."
)


class RAGEngine:
    def __init__(self, kb_dir: str | None = None) -> None:
        self._kb_dir = kb_dir or settings.kb_dir
        self._llm = get_llm_provider()
        self._chunks: list[str] = []
        self._sources: list[str] = []
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self._load_knowledge_base()

    def _load_knowledge_base(self) -> None:
        for path in sorted(glob.glob(os.path.join(self._kb_dir, "*.md"))):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for para in [p.strip() for p in text.split("\n\n") if p.strip()]:
                self._chunks.append(para)
                self._sources.append(os.path.basename(path))
        if self._chunks:
            self._vectorizer = TfidfVectorizer(stop_words="english")
            self._matrix = self._vectorizer.fit_transform(self._chunks)

    def retrieve(self, question: str, top_k: int = 3) -> list[tuple[str, str]]:
        if not self._chunks or self._vectorizer is None:
            return []
        q_vec = self._vectorizer.transform([question])
        sims = cosine_similarity(q_vec, self._matrix)[0]
        ranked = sorted(range(len(sims)), key=lambda i: sims[i], reverse=True)
        results = [(self._chunks[i], self._sources[i]) for i in ranked[:top_k] if sims[i] > 0]
        return results

    def ask(self, question: str) -> dict:
        hits = self.retrieve(question)
        if not hits:
            return {
                "answer": "I don't have anything in the knowledge base about that yet.",
                "sources": [],
                "engine": "no-context",
            }
        context = "\n\n".join(chunk for chunk, _ in hits)
        prompt = f"Question: {question}\n\nContext:\n{context}\n\nAnswer concisely, citing the context."
        answer = self._llm.chat(SYSTEM_PROMPT, prompt)
        return {
            "answer": answer,
            "sources": sorted({src for _, src in hits}),
            "engine": type(self._llm).__name__,
        }
