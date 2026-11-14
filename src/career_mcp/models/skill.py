"""Pydantic models for skills."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel

from .profile import SourceType


class Skill(BaseModel):
    name: str
    category: str = ""  # e.g. "programming_language", "framework", "tool", "soft_skill"
    proficiency: str = ""  # e.g. "beginner", "intermediate", "advanced", "expert"
    source: SourceType = SourceType.MANUAL
    evidence: str = ""  # supporting evidence from source
    source_url: str = ""
    last_used: Optional[str] = None
