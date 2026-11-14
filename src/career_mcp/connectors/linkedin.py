"""LinkedIn connector - supports data export import and profile URL scraping."""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

from .base import BaseConnector, ConnectorResult
from ..models import (
    ProfessionalProfile, Employment, Education, Certification,
    Skill, Project, Achievement, SourceType,
)
from ..config import load_config


class LinkedInConnector(BaseConnector):
    name = "linkedin"
    description = "LinkedIn professional profile (via data export or URL)"

    def __init__(self):
        self._config = load_config()

    async def is_available(self) -> bool:
        export_path = self._config.linkedin_export_path
        url = self._config.linkedin_url
        return bool(export_path and Path(export_path).exists()) or bool(url)

    async def fetch(self, **kwargs) -> ConnectorResult:
        result = ConnectorResult(source_name=self.name)

        export_path = kwargs.get("export_path") or self._config.linkedin_export_path
        if export_path and Path(export_path).exists():
            return await self._import_export(Path(export_path), result)

        # Without export, we can only note the URL is configured
        url = self._config.linkedin_url
        if url:
            result.profile.name = ""
            result.error = (
                "LinkedIn data export not found. To use this connector:\n"
                "1. Go to LinkedIn Settings > Data Privacy > Get a copy of your data\n"
                "2. Request your data and download the ZIP\n"
                "3. Set LINKEDIN_EXPORT_PATH in .env to the ZIP or extracted folder path\n"
                f"Profile URL configured: {url}"
            )
            result.success = False
        else:
            result.success = False
            result.error = "No LinkedIn URL or export path configured."

        return result

    async def _import_export(self, path: Path, result: ConnectorResult) -> ConnectorResult:
        """Parse LinkedIn data export (ZIP or extracted directory)."""
        try:
            data_dir = path
            if path.suffix == ".zip":
                import tempfile
                tmp = Path(tempfile.mkdtemp(prefix="linkedin_export_"))
                with zipfile.ZipFile(path) as zf:
                    zf.extractall(tmp)
                data_dir = tmp

            # Profile
            profile_file = data_dir / "Profile.csv"
            if profile_file.exists():
                rows = list(csv.DictReader(open(profile_file, encoding="utf-8")))
                if rows:
                    r = rows[0]
                    result.profile.name = f"{r.get('First Name', '')} {r.get('Last Name', '')}".strip()
                    result.profile.headline = r.get("Headline", "")
                    result.profile.summary = r.get("Summary", "")
                    result.profile.location = r.get("Geo Location", "")

            # Positions / Employment
            positions_file = data_dir / "Positions.csv"
            if positions_file.exists():
                for r in csv.DictReader(open(positions_file, encoding="utf-8")):
                    result.profile.employment.append(Employment(
                        company=r.get("Company Name", ""),
                        title=r.get("Title", ""),
                        start_date=f"{r.get('Started On', '')}",
                        end_date=r.get("Finished On", ""),
                        description=r.get("Description", ""),
                        is_current=not bool(r.get("Finished On", "")),
                        source=SourceType.LINKEDIN,
                    ))

            # Education
            edu_file = data_dir / "Education.csv"
            if edu_file.exists():
                for r in csv.DictReader(open(edu_file, encoding="utf-8")):
                    result.profile.education.append(Education(
                        institution=r.get("School Name", ""),
                        degree=r.get("Degree Name", ""),
                        field_of_study=r.get("Notes", ""),
                        start_date=r.get("Start Date", ""),
                        end_date=r.get("End Date", ""),
                        source=SourceType.LINKEDIN,
                    ))

            # Skills
            skills_file = data_dir / "Skills.csv"
            if skills_file.exists():
                for r in csv.DictReader(open(skills_file, encoding="utf-8")):
                    name = r.get("Name", "").strip()
                    if name:
                        result.skills.append(Skill(
                            name=name,
                            source=SourceType.LINKEDIN,
                            evidence="Listed on LinkedIn profile",
                        ))

            # Certifications
            certs_file = data_dir / "Certifications.csv"
            if certs_file.exists():
                for r in csv.DictReader(open(certs_file, encoding="utf-8")):
                    result.profile.certifications.append(Certification(
                        name=r.get("Name", ""),
                        issuer=r.get("Authority", ""),
                        issue_date=r.get("Started On", ""),
                        expiry_date=r.get("Finished On", ""),
                        credential_url=r.get("Url", ""),
                        source=SourceType.LINKEDIN,
                    ))

            # Projects
            projects_file = data_dir / "Projects.csv"
            if projects_file.exists():
                for r in csv.DictReader(open(projects_file, encoding="utf-8")):
                    result.projects.append(Project(
                        name=r.get("Title", ""),
                        description=r.get("Description", ""),
                        url=r.get("Url", ""),
                        source=SourceType.LINKEDIN,
                    ))

            result.success = True
            result.count_items()

        except Exception as e:
            result.success = False
            result.error = f"Failed to parse LinkedIn export: {e}"

        return result

    def status(self) -> dict:
        base = super().status()
        export_path = self._config.linkedin_export_path
        base["has_export"] = bool(export_path and Path(export_path).exists())
        base["url"] = self._config.linkedin_url
        return base
