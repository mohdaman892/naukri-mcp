"""Reconciliation service - compares collected data against Naukri profile."""

from __future__ import annotations

from ..database.repository import ProfileRepository
from ..models import ProfessionalProfile, Skill, Project, Achievement, SourceType


class GapAnalysis:
    """Result of profile analysis."""

    def __init__(self):
        self.missing_skills: list[Skill] = []
        self.outdated_skills: list[dict] = []
        self.missing_projects: list[Project] = []
        self.outdated_projects: list[dict] = []
        self.missing_achievements: list[Achievement] = []
        self.summary_issues: list[str] = []
        self.headline_issues: list[str] = []
        self.employment_issues: list[dict] = []
        self.missing_keywords: list[str] = []
        self.duplicates: list[dict] = []

    def to_dict(self) -> dict:
        return {
            "missing_skills": [s.model_dump() for s in self.missing_skills],
            "outdated_skills": self.outdated_skills,
            "missing_projects": [p.model_dump() for p in self.missing_projects],
            "outdated_projects": self.outdated_projects,
            "missing_achievements": [a.model_dump() for a in self.missing_achievements],
            "summary_issues": self.summary_issues,
            "headline_issues": self.headline_issues,
            "employment_issues": self.employment_issues,
            "missing_keywords": self.missing_keywords,
            "duplicates": self.duplicates,
            "total_issues": self.total_issues,
        }

    @property
    def total_issues(self) -> int:
        return (
            len(self.missing_skills) + len(self.outdated_skills) +
            len(self.missing_projects) + len(self.outdated_projects) +
            len(self.missing_achievements) + len(self.summary_issues) +
            len(self.headline_issues) + len(self.employment_issues) +
            len(self.missing_keywords) + len(self.duplicates)
        )


class ReconciliationService:

    def __init__(self):
        self.repo = ProfileRepository()

    def analyze(self) -> GapAnalysis:
        """Compare all collected data against the Naukri baseline."""
        gaps = GapAnalysis()

        profile = self.repo.get_profile()
        all_skills = self.repo.get_skills()
        all_projects = self.repo.get_projects()
        all_achievements = self.repo.get_achievements()

        # Separate Naukri data from source data
        naukri_skills = {s.name.lower() for s in all_skills if s.source == SourceType.NAUKRI}
        source_skills = [s for s in all_skills if s.source != SourceType.NAUKRI]

        naukri_projects = {p.name.lower() for p in all_projects if p.source == SourceType.NAUKRI}
        source_projects = [p for p in all_projects if p.source != SourceType.NAUKRI]

        # Missing skills - present in sources but not in Naukri
        for skill in source_skills:
            if skill.name.lower() not in naukri_skills:
                gaps.missing_skills.append(skill)

        # Missing projects - significant projects not on Naukri
        for project in source_projects:
            if project.is_significant and project.name.lower() not in naukri_projects:
                gaps.missing_projects.append(project)

        # Missing achievements
        for achievement in all_achievements:
            if achievement.source != SourceType.NAUKRI:
                gaps.missing_achievements.append(achievement)

        # Summary analysis
        if not profile.summary:
            gaps.summary_issues.append("Professional summary is empty.")
        elif len(profile.summary) < 100:
            gaps.summary_issues.append("Professional summary is very short (under 100 chars).")

        # Headline analysis
        if not profile.headline:
            gaps.headline_issues.append("Resume headline is empty.")
        elif len(profile.headline) < 20:
            gaps.headline_issues.append("Resume headline is very short.")

        # Employment consistency
        naukri_employment = {
            (e.company.lower(), e.title.lower())
            for e in profile.employment
            if e.source == SourceType.NAUKRI
        }
        source_employment = [
            e for e in profile.employment
            if e.source != SourceType.NAUKRI
        ]
        # Also check DB employment records
        for emp in source_employment:
            key = (emp.company.lower(), emp.title.lower())
            if key not in naukri_employment and naukri_employment:
                gaps.employment_issues.append({
                    "type": "missing_on_naukri",
                    "company": emp.company,
                    "title": emp.title,
                    "source": emp.source.value,
                })

        # Missing technical keywords
        all_tech_keywords = set()
        for project in source_projects:
            for tech in project.technologies:
                all_tech_keywords.add(tech.lower())
        for skill in source_skills:
            all_tech_keywords.add(skill.name.lower())

        profile_text = f"{profile.headline} {profile.summary}".lower()
        for keyword in sorted(all_tech_keywords):
            if keyword not in profile_text and keyword not in naukri_skills:
                gaps.missing_keywords.append(keyword)

        # Detect duplicates
        seen_skills: dict[str, list[str]] = {}
        for skill in all_skills:
            key = skill.name.lower()
            if key in seen_skills:
                seen_skills[key].append(skill.source.value)
            else:
                seen_skills[key] = [skill.source.value]
        for name, sources in seen_skills.items():
            if len(sources) > 1 and sources.count(sources[0]) > 1:
                gaps.duplicates.append({"skill": name, "sources": sources})

        return gaps
