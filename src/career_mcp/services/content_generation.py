"""Content generation service - uses OpenAI-compatible LLM API."""

from __future__ import annotations

from openai import AsyncOpenAI

from ..config import load_config
from ..database.repository import ProfileRepository
from ..models import ProposedChange
from ..services.reconciliation import GapAnalysis


# Naukri field character limits (approximate)
FIELD_LIMITS = {
    "headline": 250,
    "summary": 4000,
    "skill": 100,
    "project_description": 2000,
    "employment_description": 4000,
}


class ContentGenerationService:

    def __init__(self):
        cfg = load_config()
        self.repo = ProfileRepository()
        self._client = AsyncOpenAI(
            api_key=cfg.ai.api_key or "not-set",
            base_url=cfg.ai.base_url,
        )
        self._model = cfg.ai.model

    async def generate_updates(self, analysis: GapAnalysis) -> list[ProposedChange]:
        """Generate proposed changes based on gap analysis."""
        changes: list[ProposedChange] = []

        profile = self.repo.get_profile()
        all_skills = self.repo.get_skills()
        all_projects = self.repo.get_projects()

        # Generate headline if needed
        if analysis.headline_issues:
            headline = await self._generate_headline(profile, all_skills, all_projects)
            if headline:
                changes.append(ProposedChange(
                    field_name="headline",
                    current_value=profile.headline,
                    proposed_value=headline,
                    reason="; ".join(analysis.headline_issues),
                    evidence="Based on skills, projects, and employment from connected sources.",
                    confidence=0.85,
                ))

        # Generate summary if needed
        if analysis.summary_issues:
            summary = await self._generate_summary(profile, all_skills, all_projects)
            if summary:
                changes.append(ProposedChange(
                    field_name="summary",
                    current_value=profile.summary,
                    proposed_value=summary,
                    reason="; ".join(analysis.summary_issues),
                    evidence="Consolidated from LinkedIn, GitHub, and portfolio sources.",
                    confidence=0.80,
                ))

        # Add missing skills
        if analysis.missing_skills:
            skill_names = list({s.name for s in analysis.missing_skills})
            refined = await self._refine_skills(skill_names)
            changes.append(ProposedChange(
                field_name="skills",
                current_value="(existing skills preserved)",
                proposed_value=", ".join(refined),
                reason=f"Found {len(refined)} skills from connected sources not on Naukri.",
                evidence="; ".join(
                    f"{s.name} ({s.source.value}: {s.evidence})"
                    for s in analysis.missing_skills[:10]
                ),
                confidence=0.90,
            ))

        # Generate project descriptions
        for project in analysis.missing_projects[:5]:
            desc = await self._generate_project_description(project)
            if desc:
                changes.append(ProposedChange(
                    field_name=f"project:{project.name}",
                    current_value="(not on Naukri)",
                    proposed_value=desc,
                    reason=f"Significant project from {project.source.value} not listed on Naukri.",
                    evidence=f"Source: {project.source_url or project.url}; "
                             f"Technologies: {', '.join(project.technologies[:5])}",
                    confidence=0.75,
                ))

        # Generate employment descriptions for missing entries
        for issue in analysis.employment_issues[:5]:
            if issue["type"] == "missing_on_naukri":
                desc = await self._generate_employment_description(
                    issue["company"], issue["title"]
                )
                if desc:
                    changes.append(ProposedChange(
                        field_name=f"employment:{issue['company']}",
                        current_value="(not on Naukri)",
                        proposed_value=desc,
                        reason=f"Employment at {issue['company']} found on {issue['source']} but not on Naukri.",
                        evidence=f"Source: {issue['source']}",
                        confidence=0.70,
                    ))

        # Save all changes
        for change in changes:
            self.repo.save_change(change)

        return changes

    async def _generate_headline(self, profile, skills, projects) -> str:
        top_skills = [s.name for s in skills[:10]]
        prompt = (
            f"Write a professional Naukri resume headline (max {FIELD_LIMITS['headline']} chars). "
            f"Current name: {profile.name}. "
            f"Current employment: {', '.join(e.title + ' at ' + e.company for e in profile.employment[:3])}. "
            f"Top skills: {', '.join(top_skills)}. "
            f"Key projects: {', '.join(p.name for p in projects[:5] if p.is_significant)}. "
            "Make it concise, professional, technically specific, and recruiter-friendly. "
            "Use only verified information. Do not invent or exaggerate. "
            "Return ONLY the headline text, no quotes or explanation."
        )
        return await self._call_llm(prompt, max_tokens=100)

    async def _generate_summary(self, profile, skills, projects) -> str:
        top_skills = [s.name for s in skills[:15]]
        prompt = (
            f"Write a professional summary for a Naukri profile (max {FIELD_LIMITS['summary']} chars). "
            f"Name: {profile.name}. "
            f"Employment: {'; '.join(e.title + ' at ' + e.company + (' (current)' if e.is_current else '') for e in profile.employment[:5])}. "
            f"Technical skills: {', '.join(top_skills)}. "
            f"Notable projects: {', '.join(p.name + ': ' + p.description[:100] for p in projects[:5] if p.is_significant)}. "
            "Write in first person. Be professional, concise, and technically accurate. "
            "Highlight real achievements and skills. Do not invent metrics or impact. "
            "Return ONLY the summary text."
        )
        return await self._call_llm(prompt, max_tokens=800)

    async def _refine_skills(self, skill_names: list[str]) -> list[str]:
        prompt = (
            "Given these technical skills extracted from GitHub and LinkedIn, "
            "return a clean, deduplicated, professionally-formatted list. "
            "Remove duplicates, normalize casing, remove trivial entries. "
            f"Skills: {', '.join(skill_names[:50])}\n"
            "Return ONLY a comma-separated list of skill names."
        )
        result = await self._call_llm(prompt, max_tokens=300)
        if result:
            return [s.strip() for s in result.split(",") if s.strip()]
        return skill_names[:20]

    async def _generate_project_description(self, project) -> str:
        prompt = (
            f"Write a concise Naukri project description (max {FIELD_LIMITS['project_description']} chars). "
            f"Project: {project.name}. "
            f"Original description: {project.description[:500]}. "
            f"Technologies: {', '.join(project.technologies[:10])}. "
            f"Role: {project.role}. "
            f"Highlights: {'; '.join(project.highlights[:5])}. "
            "Be professional and technically accurate. Do not invent features or impact. "
            "Return ONLY the description text."
        )
        return await self._call_llm(prompt, max_tokens=400)

    async def _generate_employment_description(self, company: str, title: str) -> str:
        prompt = (
            f"Write a brief employment description for Naukri (max {FIELD_LIMITS['employment_description']} chars). "
            f"Company: {company}. Title: {title}. "
            "Note: We only know the company and title from LinkedIn. "
            "Write a general, honest description suitable as a placeholder that "
            "the user can later fill in with specifics. Do not invent responsibilities or metrics. "
            "Return ONLY the description text."
        )
        return await self._call_llm(prompt, max_tokens=300)

    async def _call_llm(self, prompt: str, max_tokens: int = 500) -> str:
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": "You are a professional career content writer. Write concise, honest, technically accurate content for job profiles. Never invent or exaggerate."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=max_tokens,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("LLM generation failed with model %s: %s", self._model, e)
            return ""
