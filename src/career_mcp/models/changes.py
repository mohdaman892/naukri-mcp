"""Pydantic models for proposed changes."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLIED = "applied"
    VERIFIED = "verified"
    FAILED = "failed"


class ProposedChange(BaseModel):
    change_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    field_name: str
    current_value: str = ""
    proposed_value: str = ""
    reason: str = ""
    evidence: str = ""
    confidence: float = 0.0  # 0.0 to 1.0
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    applied_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None


class SyncRecord(BaseModel):
    source_name: str
    synced_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "success"
    items_found: int = 0
    items_new: int = 0
    items_updated: int = 0
    error: str = ""
