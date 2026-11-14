"""Ingestion service - fetches and stores data from source connectors."""

from __future__ import annotations

from datetime import datetime

from ..connectors import ConnectorRegistry, ConnectorResult
from ..database.repository import ProfileRepository
from ..models import SyncRecord, SourceType


class IngestionService:

    def __init__(self):
        self.repo = ProfileRepository()

    async def sync_source(self, source_name: str, **kwargs) -> SyncRecord:
        """Sync a single source connector."""
        connector = ConnectorRegistry.get(source_name)
        if not connector:
            return SyncRecord(
                source_name=source_name,
                status="error",
                error=f"Unknown source: {source_name}",
            )

        if not connector.supported:
            return SyncRecord(
                source_name=source_name,
                status="error",
                error=f"{source_name} connector is not yet implemented.",
            )

        if not await connector.is_available():
            return SyncRecord(
                source_name=source_name,
                status="error",
                error=f"{source_name} is not configured or unavailable.",
            )

        result = await connector.fetch(**kwargs)
        if not result.success:
            record = SyncRecord(
                source_name=source_name,
                status="error",
                error=result.error,
            )
            self.repo.save_sync_record(record)
            return record

        return self._store_result(result)

    async def sync_all(self, source_names: list[str] | None = None) -> list[SyncRecord]:
        """Sync multiple or all enabled sources."""
        if source_names:
            names = source_names
        else:
            names = [n for n, c in ConnectorRegistry.all().items() if c.supported]

        records = []
        for name in names:
            record = await self.sync_source(name)
            records.append(record)
        return records

    def _store_result(self, result: ConnectorResult) -> SyncRecord:
        """Store fetched data into the database."""
        new_count = 0
        updated_count = 0

        # Store profile info
        if result.profile.name or result.profile.headline or result.profile.summary:
            self.repo.upsert_profile(result.profile)

        # Store employment
        for emp in result.profile.employment:
            if self.repo.add_employment(emp):
                new_count += 1
            else:
                updated_count += 1

        # Store education
        for edu in result.profile.education:
            if self.repo.add_education(edu):
                new_count += 1

        # Store certifications
        for cert in result.profile.certifications:
            if self.repo.add_certification(cert):
                new_count += 1

        # Store skills
        for skill in result.skills:
            if self.repo.add_skill(skill):
                new_count += 1
            else:
                updated_count += 1

        # Store projects
        for project in result.projects:
            if self.repo.add_project(project):
                new_count += 1
            else:
                updated_count += 1

        # Store achievements
        for achievement in result.achievements:
            if self.repo.add_achievement(achievement):
                new_count += 1

        record = SyncRecord(
            source_name=result.source_name,
            status="success",
            items_found=result.items_found,
            items_new=new_count,
            items_updated=updated_count,
        )
        self.repo.save_sync_record(record)
        return record
