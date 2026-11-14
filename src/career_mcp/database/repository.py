"""Database repository - CRUD operations."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import func

from .connection import (
    get_session,
    ProfileRecord,
    SkillRecord,
    ProjectRecord,
    AchievementRecord,
    EmploymentRecord,
    EducationRecord,
    CertificationRecord,
    ChangeRecord,
    SyncHistoryRecord,
)
from ..models import (
    ProfessionalProfile,
    Skill,
    Project,
    Achievement,
    Employment,
    Education,
    Certification,
    ProposedChange,
    SyncRecord,
    SourceType,
)


class ProfileRepository:

    def get_profile(self) -> ProfessionalProfile:
        with get_session() as session:
            rec = session.query(ProfileRecord).first()
            if not rec:
                return ProfessionalProfile()
            employment = [
                Employment(
                    company=e.company, title=e.title, start_date=e.start_date,
                    end_date=e.end_date, description=e.description,
                    is_current=e.is_current, source=SourceType(e.source),
                    source_url=e.source_url,
                )
                for e in session.query(EmploymentRecord).all()
            ]
            education = [
                Education(
                    institution=e.institution, degree=e.degree,
                    field_of_study=e.field_of_study, start_date=e.start_date,
                    end_date=e.end_date, source=SourceType(e.source),
                )
                for e in session.query(EducationRecord).all()
            ]
            certifications = [
                Certification(
                    name=c.name, issuer=c.issuer, issue_date=c.issue_date,
                    expiry_date=c.expiry_date, credential_url=c.credential_url,
                    source=SourceType(c.source),
                )
                for c in session.query(CertificationRecord).all()
            ]
            return ProfessionalProfile(
                name=rec.name, headline=rec.headline, summary=rec.summary,
                location=rec.location, email=rec.email, phone=rec.phone,
                employment=employment, education=education,
                certifications=certifications, updated_at=rec.updated_at,
            )

    def upsert_profile(self, profile: ProfessionalProfile) -> None:
        with get_session() as session:
            rec = session.query(ProfileRecord).first()
            if not rec:
                rec = ProfileRecord()
                session.add(rec)
            rec.name = profile.name or rec.name
            rec.headline = profile.headline or rec.headline
            rec.summary = profile.summary or rec.summary
            rec.location = profile.location or rec.location
            rec.email = profile.email or rec.email
            rec.phone = profile.phone or rec.phone
            rec.updated_at = datetime.utcnow()
            session.commit()

    def add_skill(self, skill: Skill) -> bool:
        """Add skill, returns False if duplicate."""
        with get_session() as session:
            existing = session.query(SkillRecord).filter(
                func.lower(SkillRecord.name) == skill.name.lower(),
                SkillRecord.source == skill.source.value,
            ).first()
            if existing:
                existing.evidence = skill.evidence or existing.evidence
                existing.proficiency = skill.proficiency or existing.proficiency
                existing.category = skill.category or existing.category
                session.commit()
                return False
            session.add(SkillRecord(
                name=skill.name, category=skill.category,
                proficiency=skill.proficiency, source=skill.source.value,
                evidence=skill.evidence, source_url=skill.source_url,
                last_used=skill.last_used or "",
            ))
            session.commit()
            return True

    def get_skills(self) -> list[Skill]:
        with get_session() as session:
            return [
                Skill(
                    name=s.name, category=s.category, proficiency=s.proficiency,
                    source=SourceType(s.source), evidence=s.evidence,
                    source_url=s.source_url, last_used=s.last_used,
                )
                for s in session.query(SkillRecord).all()
            ]

    def add_project(self, project: Project) -> bool:
        with get_session() as session:
            existing = session.query(ProjectRecord).filter(
                func.lower(ProjectRecord.name) == project.name.lower(),
                ProjectRecord.source == project.source.value,
            ).first()
            if existing:
                existing.description = project.description or existing.description
                existing.technologies = project.technologies or existing.technologies
                existing.stars = project.stars if project.stars is not None else existing.stars
                existing.forks = project.forks if project.forks is not None else existing.forks
                session.commit()
                return False
            session.add(ProjectRecord(
                name=project.name, description=project.description, url=project.url,
                technologies=project.technologies, role=project.role,
                highlights=project.highlights, source=project.source.value,
                source_url=project.source_url, stars=project.stars,
                forks=project.forks, is_significant=project.is_significant,
            ))
            session.commit()
            return True

    def get_projects(self) -> list[Project]:
        with get_session() as session:
            return [
                Project(
                    name=p.name, description=p.description, url=p.url,
                    technologies=p.technologies or [], role=p.role,
                    highlights=p.highlights or [], source=SourceType(p.source),
                    source_url=p.source_url, stars=p.stars, forks=p.forks,
                    is_significant=p.is_significant,
                )
                for p in session.query(ProjectRecord).all()
            ]

    def add_achievement(self, achievement: Achievement) -> bool:
        with get_session() as session:
            existing = session.query(AchievementRecord).filter(
                func.lower(AchievementRecord.title) == achievement.title.lower(),
            ).first()
            if existing:
                return False
            session.add(AchievementRecord(
                title=achievement.title, description=achievement.description,
                date=achievement.date or "", source=achievement.source.value,
                evidence=achievement.evidence,
            ))
            session.commit()
            return True

    def get_achievements(self) -> list[Achievement]:
        with get_session() as session:
            return [
                Achievement(
                    title=a.title, description=a.description, date=a.date,
                    source=SourceType(a.source), evidence=a.evidence,
                )
                for a in session.query(AchievementRecord).all()
            ]

    def add_employment(self, emp: Employment) -> bool:
        with get_session() as session:
            existing = session.query(EmploymentRecord).filter(
                func.lower(EmploymentRecord.company) == emp.company.lower(),
                func.lower(EmploymentRecord.title) == emp.title.lower(),
            ).first()
            if existing:
                existing.description = emp.description or existing.description
                existing.is_current = emp.is_current
                existing.start_date = emp.start_date or existing.start_date
                existing.end_date = emp.end_date or existing.end_date
                session.commit()
                return False
            session.add(EmploymentRecord(
                company=emp.company, title=emp.title,
                start_date=emp.start_date or "", end_date=emp.end_date or "",
                description=emp.description, is_current=emp.is_current,
                source=emp.source.value, source_url=emp.source_url,
            ))
            session.commit()
            return True

    def add_education(self, edu: Education) -> bool:
        with get_session() as session:
            existing = session.query(EducationRecord).filter(
                func.lower(EducationRecord.institution) == edu.institution.lower(),
                func.lower(EducationRecord.degree) == edu.degree.lower(),
            ).first()
            if existing:
                return False
            session.add(EducationRecord(
                institution=edu.institution, degree=edu.degree,
                field_of_study=edu.field_of_study,
                start_date=edu.start_date or "", end_date=edu.end_date or "",
                source=edu.source.value,
            ))
            session.commit()
            return True

    def add_certification(self, cert: Certification) -> bool:
        with get_session() as session:
            existing = session.query(CertificationRecord).filter(
                func.lower(CertificationRecord.name) == cert.name.lower(),
            ).first()
            if existing:
                return False
            session.add(CertificationRecord(
                name=cert.name, issuer=cert.issuer,
                issue_date=cert.issue_date or "",
                expiry_date=cert.expiry_date or "",
                credential_url=cert.credential_url,
                source=cert.source.value,
            ))
            session.commit()
            return True

    # --- Changes ---

    def save_change(self, change: ProposedChange) -> None:
        with get_session() as session:
            existing = session.query(ChangeRecord).filter(
                ChangeRecord.change_id == change.change_id,
            ).first()
            if existing:
                existing.proposed_value = change.proposed_value
                existing.reason = change.reason
                existing.evidence = change.evidence
                existing.confidence = change.confidence
                existing.status = change.status.value
                existing.applied_at = change.applied_at
                existing.verified_at = change.verified_at
            else:
                session.add(ChangeRecord(
                    change_id=change.change_id, field_name=change.field_name,
                    current_value=change.current_value,
                    proposed_value=change.proposed_value,
                    reason=change.reason, evidence=change.evidence,
                    confidence=change.confidence, status=change.status.value,
                    created_at=change.created_at,
                ))
            session.commit()

    def get_changes(self, status: Optional[str] = None) -> list[ProposedChange]:
        with get_session() as session:
            q = session.query(ChangeRecord)
            if status:
                q = q.filter(ChangeRecord.status == status)
            return [
                ProposedChange(
                    change_id=c.change_id, field_name=c.field_name,
                    current_value=c.current_value, proposed_value=c.proposed_value,
                    reason=c.reason, evidence=c.evidence,
                    confidence=c.confidence,
                    status=c.status,
                    created_at=c.created_at, applied_at=c.applied_at,
                    verified_at=c.verified_at,
                )
                for c in q.all()
            ]

    def get_change(self, change_id: str) -> Optional[ProposedChange]:
        with get_session() as session:
            c = session.query(ChangeRecord).filter(
                ChangeRecord.change_id == change_id,
            ).first()
            if not c:
                return None
            return ProposedChange(
                change_id=c.change_id, field_name=c.field_name,
                current_value=c.current_value, proposed_value=c.proposed_value,
                reason=c.reason, evidence=c.evidence,
                confidence=c.confidence,
                status=c.status,
                created_at=c.created_at, applied_at=c.applied_at,
                verified_at=c.verified_at,
            )

    def update_change_status(self, change_id: str, status: str, **kwargs) -> bool:
        with get_session() as session:
            c = session.query(ChangeRecord).filter(
                ChangeRecord.change_id == change_id,
            ).first()
            if not c:
                return False
            c.status = status
            for k, v in kwargs.items():
                if hasattr(c, k):
                    setattr(c, k, v)
            session.commit()
            return True

    # --- Sync History ---

    def save_sync_record(self, record: SyncRecord) -> None:
        with get_session() as session:
            session.add(SyncHistoryRecord(
                source_name=record.source_name, synced_at=record.synced_at,
                status=record.status, items_found=record.items_found,
                items_new=record.items_new, items_updated=record.items_updated,
                error=record.error,
            ))
            session.commit()

    def get_sync_history(self, source_name: Optional[str] = None, limit: int = 10) -> list[SyncRecord]:
        with get_session() as session:
            q = session.query(SyncHistoryRecord).order_by(SyncHistoryRecord.synced_at.desc())
            if source_name:
                q = q.filter(SyncHistoryRecord.source_name == source_name)
            return [
                SyncRecord(
                    source_name=s.source_name, synced_at=s.synced_at,
                    status=s.status, items_found=s.items_found,
                    items_new=s.items_new, items_updated=s.items_updated,
                    error=s.error,
                )
                for s in q.limit(limit).all()
            ]
