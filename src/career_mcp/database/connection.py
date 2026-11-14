"""Database connection and ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, Text, JSON
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ..config import load_config


class Base(DeclarativeBase):
    pass


class ProfileRecord(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), default="")
    headline = Column(String(500), default="")
    summary = Column(Text, default="")
    location = Column(String(255), default="")
    email = Column(String(255), default="")
    phone = Column(String(50), default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SkillRecord(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), default="")
    proficiency = Column(String(50), default="")
    source = Column(String(50), default="manual")
    evidence = Column(Text, default="")
    source_url = Column(String(500), default="")
    last_used = Column(String(50), default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class ProjectRecord(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    url = Column(String(500), default="")
    technologies = Column(JSON, default=list)
    role = Column(String(255), default="")
    highlights = Column(JSON, default=list)
    source = Column(String(50), default="manual")
    source_url = Column(String(500), default="")
    stars = Column(Integer, nullable=True)
    forks = Column(Integer, nullable=True)
    is_significant = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AchievementRecord(Base):
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, default="")
    date = Column(String(50), default="")
    source = Column(String(50), default="manual")
    evidence = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class EmploymentRecord(Base):
    __tablename__ = "employment"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company = Column(String(255), nullable=False)
    title = Column(String(255), nullable=False)
    start_date = Column(String(50), default="")
    end_date = Column(String(50), default="")
    description = Column(Text, default="")
    is_current = Column(Boolean, default=False)
    source = Column(String(50), default="manual")
    source_url = Column(String(500), default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class EducationRecord(Base):
    __tablename__ = "education"

    id = Column(Integer, primary_key=True, autoincrement=True)
    institution = Column(String(255), nullable=False)
    degree = Column(String(255), default="")
    field_of_study = Column(String(255), default="")
    start_date = Column(String(50), default="")
    end_date = Column(String(50), default="")
    source = Column(String(50), default="manual")
    created_at = Column(DateTime, default=datetime.utcnow)


class CertificationRecord(Base):
    __tablename__ = "certifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    issuer = Column(String(255), default="")
    issue_date = Column(String(50), default="")
    expiry_date = Column(String(50), default="")
    credential_url = Column(String(500), default="")
    source = Column(String(50), default="manual")
    created_at = Column(DateTime, default=datetime.utcnow)


class ChangeRecord(Base):
    __tablename__ = "changes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    change_id = Column(String(8), nullable=False, unique=True)
    field_name = Column(String(255), nullable=False)
    current_value = Column(Text, default="")
    proposed_value = Column(Text, default="")
    reason = Column(Text, default="")
    evidence = Column(Text, default="")
    confidence = Column(Float, default=0.0)
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    applied_at = Column(DateTime, nullable=True)
    verified_at = Column(DateTime, nullable=True)


class SyncHistoryRecord(Base):
    __tablename__ = "sync_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_name = Column(String(50), nullable=False)
    synced_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="success")
    items_found = Column(Integer, default=0)
    items_new = Column(Integer, default=0)
    items_updated = Column(Integer, default=0)
    error = Column(Text, default="")


_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        config = load_config()
        _engine = create_engine(config.database_url, echo=False)
        Base.metadata.create_all(_engine)
    return _engine


def get_session() -> Session:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine())
    return _SessionLocal()
