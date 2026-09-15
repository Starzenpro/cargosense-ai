"""
LLM provider abstraction.

Design goal (matches the job spec's "AI Solution Design" requirement to
build on Azure AI Services / Azure OpenAI while keeping solutions
practical and testable): callers never talk to Azure OpenAI directly.
They ask `get_llm_provider()` for a provider and call `.chat()` /
`.embed()`. In production, set AZURE_OPENAI_* env vars and the Azure
implementation is used. In dev/CI, with no credentials, a deterministic
local provider is used instead so the app and its test suite run with
zero external dependencies or cost.
"""
from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod

from app.config import get_settings

settings = get_settings()


class LLMProvider(ABC):
    @abstractmethod
    def chat(self, system: str, prompt: str, max_tokens: int = 400) -> str:
        ...

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class AzureOpenAIProvider(LLMProvider):
    """Thin wrapper around the `openai` SDK pointed at an Azure deployment."""

    def __init__(self) -> None:
        from openai import AzureOpenAI  # imported lazily, optional dependency

        self._client = AzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_key,
            api_version=settings.azure_openai_api_version,
        )

    def chat(self, system: str, prompt: str, max_tokens: int = 400) -> str:
        resp = self._client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            max_tokens=max_tokens,
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.embeddings.create(
            model=settings.azure_openai_embedding_deployment, input=texts
        )
        return [d.embedding for d in resp.data]


class LocalHashEmbeddingProvider(LLMProvider):
    """
    Deterministic, dependency-free fallback.

    Embeddings: a stable hashing-trick bag-of-words vector (not
    semantically rich, but deterministic and good enough to prove out
    retrieval plumbing in dev/CI without downloading model weights).

    Chat: extractive templating over whatever context the caller passed
    in the prompt, so answers are grounded and reproducible in tests.
    """

    _DIM = 256

    def chat(self, system: str, prompt: str, max_tokens: int = 400) -> str:
        return (
            "[local-llm-fallback] "
            + self._extractive_summary(prompt)[: max_tokens * 4]
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_vector(t) for t in texts]

    def _hash_vector(self, text: str) -> list[float]:
        vec = [0.0] * self._DIM
        for token in text.lower().split():
            h = int(hashlib.md5(token.encode()).hexdigest(), 16)
            vec[h % self._DIM] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    @staticmethod
    def _extractive_summary(prompt: str) -> str:
        # Pull whatever looks like "Context:" content out of the RAG prompt
        # and return the most relevant-looking sentence(s) verbatim.
        marker = "Context:"
        if marker in prompt:
            context = prompt.split(marker, 1)[1]
            sentences = [s.strip() for s in context.replace("\n", " ").split(".") if s.strip()]
            return ". ".join(sentences[:2]) + ("." if sentences else "")
        return "No answer could be derived from the supplied context."


def get_llm_provider() -> LLMProvider:
    if settings.azure_openai_configured:
        try:
            return AzureOpenAIProvider()
        except Exception:  # noqa: BLE001 - deliberate: any Azure SDK/auth
            # Fail safe rather than fail loud: an unreachable Azure
            # endpoint should degrade the copilot, not take it down.
            return LocalHashEmbeddingProvider()
    return LocalHashEmbeddingProvider()
