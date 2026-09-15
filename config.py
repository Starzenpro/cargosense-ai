"""
Central configuration for CargoSense AI.

All external AI services (Azure OpenAI, Azure Document Intelligence) are
optional at runtime: if credentials are not supplied, the corresponding
provider falls back to a deterministic local implementation so the whole
stack is fully runnable and testable offline (see app/providers/*).
"""
import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class Settings:
    # --- Azure OpenAI (LLM + embeddings) ---
    azure_openai_endpoint: str | None = os.getenv("AZURE_OPENAI_ENDPOINT")
    azure_openai_key: str | None = os.getenv("AZURE_OPENAI_API_KEY")
    azure_openai_chat_deployment: str = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o-mini")
    azure_openai_embedding_deployment: str = os.getenv(
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small"
    )
    azure_openai_api_version: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-06-01")

    # --- Azure AI Document Intelligence ---
    azure_docint_endpoint: str | None = os.getenv("AZURE_DOCINTELLIGENCE_ENDPOINT")
    azure_docint_key: str | None = os.getenv("AZURE_DOCINTELLIGENCE_KEY")

    # --- Paths ---
    base_dir: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir: str = os.path.join(base_dir, "data")
    model_dir: str = os.path.join(base_dir, "app", "models")
    kb_dir: str = os.path.join(data_dir, "knowledge_base")

    # --- MLOps ---
    mlflow_tracking_uri: str = os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{base_dir}/mlflow.db")
    drift_psi_threshold: float = float(os.getenv("DRIFT_PSI_THRESHOLD", "0.2"))

    @property
    def azure_openai_configured(self) -> bool:
        return bool(self.azure_openai_endpoint and self.azure_openai_key)

    @property
    def azure_docint_configured(self) -> bool:
        return bool(self.azure_docint_endpoint and self.azure_docint_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
