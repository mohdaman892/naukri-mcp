"""Pydantic models for projects."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field

from .profile import SourceType


class Project(BaseModel):
    name: str
    description: str = ""
    url: str = ""
    technologies: list[str] = Field(default_factory=list)
    role: str = ""
    highlights: list[str] = Field(default_factory=list)
    source: SourceType = SourceType.MANUAL
    source_url: str = ""
    stars: Optional[int] = None
    forks: Optional[int] = None
    is_significant: bool = True  # distinguishes substantial work from trivial


class Achievement(BaseModel):
    title: str
    description: str = ""
    date: Optional[str] = None
    source: SourceType = SourceType.MANUAL
    evidence: str = ""
