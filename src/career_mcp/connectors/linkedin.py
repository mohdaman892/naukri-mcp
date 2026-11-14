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


PLAYWRIGHT_DATA_DIR = Path("playwright-data")


class LinkedInConnector(BaseConnector):
    name = "linkedin"
    description = "LinkedIn professional profile (via data export or authorized browser access)"

    def __init__(self):
        self._config = load_config()
        self._context = None
        self._page = None

    async def is_available(self) -> bool:
        export_path = self._config.linkedin_export_path
        url = self._config.linkedin_url
        return bool(export_path and Path(export_path).exists()) or bool(url)

    async def _ensure_browser(self):
        """Launch or reuse a persistent Playwright browser context."""
        if self._page and not self._page.is_closed():
            return

        from playwright.async_api import async_playwright

        pw = await async_playwright().start()
        PLAYWRIGHT_DATA_DIR.mkdir(exist_ok=True)
        self._context = await pw.chromium.launch_persistent_context(
            user_data_dir=str(PLAYWRIGHT_DATA_DIR),
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._page = self._context.pages[0] if self._context.pages else await self._context.new_page()

    async def fetch(self, **kwargs) -> ConnectorResult:
        result = ConnectorResult(source_name=self.name)

        export_path = kwargs.get("export_path") or self._config.linkedin_export_path
        if export_path and Path(export_path).exists():
            path_obj = Path(export_path)
            if path_obj.suffix.lower() == ".pdf":
                return await self._import_pdf(path_obj, result)
            return await self._import_export(path_obj, result)

        url = kwargs.get("url") or self._config.linkedin_url
        if not url:
            result.success = False
            result.error = "No LinkedIn URL or export path configured."
            return result

        # Attempt authorized browser access
        try:
            await self._ensure_browser()
            await self._page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await self._page.wait_for_timeout(3000)

            current_url = self._page.url.lower()
            if "login" in current_url or "checkpoint" in current_url or "authwall" in current_url:
                result.success = False
                result.error = (
                    "LinkedIn requires login or encountered an authwall.\n"
                    "1. Please complete login in the opened Chromium browser window.\n"
                    "2. Run sync again once logged in.\n"
                    "Alternative: download your LinkedIn data export (Settings > Data Privacy > Get a copy of your data) "
                    "and set LINKEDIN_EXPORT_PATH in .env."
                )
                return result

            # Parse profile from live page
            await self._scrape_page(result, url)
            result.success = True
            result.count_items()
            return result

        except Exception as e:
            result.success = False
            result.error = (
                f"Browser access to LinkedIn failed: {e}\n"
                "Alternative: Download your LinkedIn data export (Settings > Data Privacy > Get a copy of your data) "
                "and set LINKEDIN_EXPORT_PATH in .env."
            )
            return result

    async def _scrape_page(self, result: ConnectorResult, profile_url: str) -> None:
        """Extract profile information from the loaded LinkedIn page."""
        page = self._page

        # Name
        name_el = await page.query_selector("h1.text-heading-xlarge, h1")
        if name_el:
            result.profile.name = (await name_el.inner_text()).strip()

        # Headline
        headline_el = await page.query_selector(".text-body-medium.break-words, div[data-generated-suggestion-target]")
        if headline_el:
            result.profile.headline = (await headline_el.inner_text()).strip()

        # About / Summary
        about_el = await page.query_selector("section:has(#about) .inline-show-more-text, section[data-section='about'] p")
        if about_el:
            result.profile.summary = (await about_el.inner_text()).strip()

        # Location
        loc_el = await page.query_selector(".text-body-small.inline.t-black--light.break-words")
        if loc_el:
            result.profile.location = (await loc_el.inner_text()).strip()

        # Experience items
        exp_items = await page.query_selector_all("section:has(#experience) li.artdeco-list__item")
        for item in exp_items:
            text = (await item.inner_text()).strip()
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            if len(lines) >= 2:
                title = lines[0]
                company = lines[1]
                dates = lines[2] if len(lines) > 2 else ""
                desc = "\n".join(lines[3:]) if len(lines) > 3 else ""
                result.profile.employment.append(Employment(
                    company=company,
                    title=title,
                    start_date=dates,
                    description=desc,
                    source=SourceType.LINKEDIN,
                    source_url=profile_url,
                ))

        # Education items
        edu_items = await page.query_selector_all("section:has(#education) li.artdeco-list__item")
        for item in edu_items:
            lines = [l.strip() for l in (await item.inner_text()).split("\n") if l.strip()]
            if lines:
                school = lines[0]
                degree = lines[1] if len(lines) > 1 else ""
                result.profile.education.append(Education(
                    institution=school,
                    degree=degree,
                    source=SourceType.LINKEDIN,
                ))

        # Skills items
        skill_items = await page.query_selector_all("section:has(#skills) li.artdeco-list__item")
        for item in skill_items:
            lines = [l.strip() for l in (await item.inner_text()).split("\n") if l.strip()]
            if lines:
                skill_name = lines[0]
                result.skills.append(Skill(
                    name=skill_name,
                    source=SourceType.LINKEDIN,
                    evidence="Listed on LinkedIn profile",
                    source_url=profile_url,
                ))

    async def _import_pdf(self, path: Path, result: ConnectorResult) -> ConnectorResult:
        """Parse LinkedIn profile exported via 'Save to PDF'."""
        try:
            import pypdf

            reader = pypdf.PdfReader(str(path))
            full_text = "\n".join(page.extract_text() or "" for page in reader.pages)

            lines = [l.strip() for l in full_text.split("\n") if l.strip()]

            # Look for contact details
            for i, line in enumerate(lines):
                if "@" in line and not result.profile.email:
                    result.profile.email = line
                if "linkedin.com/in/" in line.lower():
                    pass

            # Look for Summary section
            if "Summary" in lines:
                s_idx = lines.index("Summary")
                summary_lines = []
                for l in lines[s_idx + 1:]:
                    if l in ("Experience", "Top Skills", "Languages", "Certifications", "Education"):
                        break
                    summary_lines.append(l)
                result.profile.summary = " ".join(summary_lines).strip()

            result.success = True
            result.count_items()
        except Exception as e:
            result.success = False
            result.error = f"Failed to parse LinkedIn PDF: {e}"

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
