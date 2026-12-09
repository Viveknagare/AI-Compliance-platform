"""Environment-based application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


@dataclass(frozen=True)
class Settings:
    """Settings loaded from the process environment and local .env file."""

    llm_provider: str
    groq_api_key: str | None
    groq_model: str
    openai_api_key: str | None
    openai_model: str
    chroma_persist_directory: str
    demo_password: str | None

    @property
    def has_llm_credentials(self) -> bool:
        if self.llm_provider == "openai":
            return bool(self.openai_api_key)
        return bool(self.groq_api_key)

    @property
    def llm_api_key_env_name(self) -> str:
        return "OPENAI_API_KEY" if self.llm_provider == "openai" else "GROQ_API_KEY"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once so Streamlit reruns use a consistent configuration."""

    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    return Settings(
        llm_provider=provider,
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip() or None,
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip() or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-6-luna").strip(),
        chroma_persist_directory=os.getenv(
            "CHROMA_PERSIST_DIRECTORY", "./data/chroma"
        ).strip(),
        demo_password=os.getenv("DEMO_PASSWORD", "") or None,
    )


@lru_cache(maxsize=1)
def create_chat_model():
    """Build the LangChain chat client for the selected provider."""

    settings = get_settings()
    if settings.llm_provider not in {"groq", "openai"}:
        raise RuntimeError("LLM_PROVIDER must be either 'openai' or 'groq'.")
    if not settings.has_llm_credentials:
        raise RuntimeError(
            f"{settings.llm_provider.title()} is not configured. Add "
            f"{settings.llm_api_key_env_name} to your local .env file."
        )

    if settings.llm_provider == "openai":
        model_name = settings.openai_model
        api_key = settings.openai_api_key
        base_url = None
    else:
        model_name = settings.groq_model
        api_key = settings.groq_api_key
        base_url = GROQ_BASE_URL
    if not model_name:
        raise RuntimeError(f"{settings.llm_provider.upper()}_MODEL must be configured.")

    # Import lazily so the app shell can render before external services are used.
    from langchain_openai import ChatOpenAI

    model_options = {"max_tokens": 8192}
    if model_name == "gpt-6-luna" or model_name in {
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
    }:
        model_options["reasoning_effort"] = "low"

    client_options = {
        "model": model_name,
        "api_key": api_key,
        "temperature": 0.1,
        **model_options,
    }
    if base_url:
        client_options["base_url"] = base_url
    if settings.llm_provider == "groq":
        client_options["temperature"] = 0.1
    else:
        client_options.pop("temperature", None)
    return ChatOpenAI(**client_options)
