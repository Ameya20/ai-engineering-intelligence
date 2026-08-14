"""Environment-backed configuration. No hardcoded secrets."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    google_api_key: str | None = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    groq_api_key: str | None = os.getenv("GROQ_API_KEY")
    cerebras_api_key: str | None = os.getenv("CEREBRAS_API_KEY")
    model_name: str = os.getenv("ADK_MODEL", "gemini-2.5-flash")
    github_token: str | None = os.getenv("GITHUB_TOKEN")
    app_name: str = "ai-engineering-intelligence"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()
