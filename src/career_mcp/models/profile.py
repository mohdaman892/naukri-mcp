"""Pydantic models for professional profile data."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    LINKEDIN = "linkedin"
    GITHUB = "github"
    PORTFOLIO = "portfolio"
    NAUKRI = "naukri"
    LEETCODE = "leetcode"
    CODEFORCES = "codeforces"
    GITLAB = "gitlab"
    KAGGLE = "kaggle"
    MANUAL = "manual"


class Employment(BaseModel):
    company: str
    title: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: str = ""
    is_current: bool = False
    source: SourceType = SourceType.MANUAL
    source_url: str = ""


class Education(BaseModel):
    institution: str
    degree: str
    field_of_study: str = ""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    source: SourceType = SourceType.MANUAL


class Certification(BaseModel):
    name: str
    issuer: str = ""
    issue_date: Optional[str] = None
    expiry_date: Optional[str] = None
    credential_url: str = ""
    source: SourceType = SourceType.MANUAL


class ProfessionalProfile(BaseModel):
    name: str = ""
    headline: str = ""
    summary: str = ""
    location: str = ""
    email: str = ""
    phone: str = ""
    employment: list[Employment] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    updated_at: Optional[datetime] = None
