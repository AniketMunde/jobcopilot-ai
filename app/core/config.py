from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "JobCopilot AI"
    database_url: str = "sqlite:///app/data/jobcopilot.db"
    default_countries: str = "Germany,Austria,Netherlands,Switzerland,Remote Europe"
    freshness_hours: int = 24
    max_jobs_per_source: int = 30
    enable_langgraph: bool = False
    use_local_models: bool = True
    embedding_model_name: str = "BAAI/bge-small-en-v1.5"
    reranker_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    enable_optional_llm: bool = False
    openai_api_key: str | None = None
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:1.5b-instruct"
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    serpapi_api_key: str | None = None
    apify_token: str | None = None
    google_cse_api_key: str | None = None
    google_cse_id: str | None = None
    jooble_api_key: str | None = None
    enable_sample_jobs: bool = False
    company_registry_path: str = str(Path(__file__).resolve().parents[2] / "config/company_registry.json")
    discovery_cache_dir: str = "app/data/source_cache"
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def countries(self) -> list[str]:
        return [c.strip() for c in self.default_countries.split(",") if c.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()
