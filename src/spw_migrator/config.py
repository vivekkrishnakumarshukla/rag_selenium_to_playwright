from __future__ import annotations

from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field
import os


class Settings(BaseModel):
    llm_provider: Literal["deepseek", "openai", "offline"] = "deepseek"
    deepseek_api_key: str | None = None
    deepseek_model: str = "deepseek-v4-pro"
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_reasoning_effort: str = "high"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5.5"
    openai_base_url: str = "https://api.openai.com/v1"
    embedding_provider: Literal["local", "openai"] = "local"
    openai_embedding_model: str = "text-embedding-3-small"
    max_context_chunks: int = Field(default=10, ge=1, le=50)
    max_context_chars: int = Field(default=28000, ge=1000)
    llm_temperature: float = 0.05
    stream_llm: bool = True
    log_level: str = "INFO"


def load_settings(env_file: Path | None = None) -> Settings:
    if env_file and env_file.exists():
        load_dotenv(env_file)
    else:
        load_dotenv()
    return Settings(
        llm_provider=os.getenv("LLM_PROVIDER", "deepseek").lower(),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY") or None,
        deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro"),
        deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        deepseek_reasoning_effort=os.getenv("DEEPSEEK_REASONING_EFFORT", "high"),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5.5"),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        embedding_provider=os.getenv("EMBEDDING_PROVIDER", "local").lower(),
        openai_embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        max_context_chunks=int(os.getenv("MAX_CONTEXT_CHUNKS", "10")),
        max_context_chars=int(os.getenv("MAX_CONTEXT_CHARS", "28000")),
        llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0.05")),
        stream_llm=os.getenv("STREAM_LLM", "true").lower() == "true",
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )
