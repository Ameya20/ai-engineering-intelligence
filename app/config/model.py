"""Resolves settings.model_name into whatever LlmAgent(model=...) needs.

ADK auto-resolves some provider prefixes (gemini-*, groq/*, openai/*, ...)
from a plain string via its internal registry, but others (e.g. cerebras/*)
aren't in that lazy-registration list and need an explicit LiteLlm wrapper
even though LiteLLM itself supports them. Falling back to LiteLlm whenever
the registry doesn't recognize the string means new providers work by just
setting ADK_MODEL, without another code change here.
"""
from __future__ import annotations

from typing import Any

from google.adk.models.registry import LLMRegistry

from app.config.settings import settings


def build_model() -> Any:
    model_name = settings.model_name
    try:
        LLMRegistry.resolve(model_name)
        return model_name
    except ValueError:
        from google.adk.models.lite_llm import LiteLlm

        return LiteLlm(model=model_name)
