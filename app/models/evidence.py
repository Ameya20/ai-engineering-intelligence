"""Shared evidence structure. Every research claim in the system should be
traceable back to one of these — no agent should assert a fact without
attaching (or explicitly noting the absence of) evidence."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SourceType = Literal["github", "documentation", "blog", "paper", "release", "discussion"]


class ResearchEvidence(BaseModel):
    source_url: str | None = Field(default=None, description="None only when no tool was available to fetch a source")
    source_type: SourceType
    title: str
    published_at: datetime | None = None
    retrieved_at: datetime
    claim: str
    relevance: float = Field(ge=0, le=1)
    reliability: float = Field(ge=0, le=1)
