"""MCP tools for profile management."""

from __future__ import annotations

import json
from datetime import datetime

from ..database.repository import ProfileRepository
from ..services.reconciliation import ReconciliationService
from ..services.content_generation import ContentGenerationService
from ..models import ProposedChange, ApprovalStatus, Project, SourceType


async def career_profile_overview() -> dict:
    """Return the consolidated professional profile."""
    repo = ProfileRepository()
    profile = repo.get_profile()
    skills = repo.get_skills()
    projects = repo.get_projects()
    achievements = repo.get_achievements()
    sync_history = repo.get_sync_history(limit=20)

    return {
        "profile": profile.model_dump(),
        "skills": [s.model_dump() for s in skills],
        "projects": [p.model_dump() for p in projects if p.is_significant],
        "achievements": [a.model_dump() for a in achievements],
        "stats": {
            "total_skills": len(skills),
            "total_projects": len(projects),
            "significant_projects": len([p for p in projects if p.is_significant]),
            "total_achievements": len(achievements),
        },
        "recent_syncs": [s.model_dump() for s in sync_history[:5]],
    }


async def career_profile_analyze() -> dict:
    """Compare Naukri profile against all collected information."""
    service = ReconciliationService()
    analysis = service.analyze()
    return {
        "analysis": analysis.to_dict(),
        "summary": (
            f"Found {analysis.total_issues} potential improvements: "
            f"{len(analysis.missing_skills)} missing skills, "
            f"{len(analysis.missing_projects)} missing projects, "
            f"{len(analysis.missing_achievements)} missing achievements, "
            f"{len(analysis.summary_issues)} summary issues, "
            f"{len(analysis.headline_issues)} headline issues, "
            f"{len(analysis.employment_issues)} employment issues, "
            f"{len(analysis.missing_keywords)} missing keywords."
        ),
    }


async def career_generate_updates() -> dict:
    """Generate proposed profile updates using AI."""
    recon = ReconciliationService()
    analysis = recon.analyze()

    if analysis.total_issues == 0:
        return {"message": "No issues found. Profile appears up to date."}

    gen = ContentGenerationService()
    changes = await gen.generate_updates(analysis)

    return {
        "changes_generated": len(changes),
        "changes": [
            {
                "change_id": c.change_id,
                "field": c.field_name,
                "current": c.current_value[:100] + "..." if len(c.current_value) > 100 else c.current_value,
                "proposed": c.proposed_value[:200] + "..." if len(c.proposed_value) > 200 else c.proposed_value,
                "reason": c.reason,
                "confidence": c.confidence,
                "status": c.status.value if isinstance(c.status, ApprovalStatus) else c.status,
            }
            for c in changes
        ],
    }


async def career_changes_review() -> dict:
    """Display all proposed changes awaiting review."""
    repo = ProfileRepository()
    all_changes = repo.get_changes()

    by_status = {}
    for c in all_changes:
        status = c.status.value if isinstance(c.status, ApprovalStatus) else c.status
        by_status.setdefault(status, []).append({
            "change_id": c.change_id,
            "field": c.field_name,
            "current_value": c.current_value,
            "proposed_value": c.proposed_value,
            "reason": c.reason,
            "evidence": c.evidence,
            "confidence": c.confidence,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })

    return {
        "changes_by_status": by_status,
        "total": len(all_changes),
        "pending": len(by_status.get("pending", [])),
        "approved": len(by_status.get("approved", [])),
        "applied": len(by_status.get("applied", [])),
    }


async def career_changes_approve(change_ids: list[str], action: str = "approve") -> dict:
    """Approve or reject selected changes.

    Args:
        change_ids: List of change IDs to approve or reject.
        action: Either 'approve' or 'reject'.
    """
    repo = ProfileRepository()
    results = []

    status = ApprovalStatus.APPROVED if action == "approve" else ApprovalStatus.REJECTED

    for cid in change_ids:
        change = repo.get_change(cid)
        if not change:
            results.append({"change_id": cid, "result": "not_found"})
            continue

        current_status = change.status.value if isinstance(change.status, ApprovalStatus) else change.status
        if current_status not in ("pending",):
            results.append({"change_id": cid, "result": f"cannot_{action}", "current_status": current_status})
            continue

        repo.update_change_status(cid, status.value)
        results.append({"change_id": cid, "result": f"{action}d"})

    return {"results": results}


async def career_project_add(
    name: str,
    description: str = "",
    technologies: str = "",
    url: str = "",
    role: str = "",
) -> dict:
    """Manually add a project or contribution.

    Args:
        name: Project name.
        description: Project description.
        technologies: Comma-separated list of technologies used.
        url: Project URL.
        role: Your role in the project.
    """
    repo = ProfileRepository()
    tech_list = [t.strip() for t in technologies.split(",") if t.strip()] if technologies else []

    project = Project(
        name=name,
        description=description,
        technologies=tech_list,
        url=url,
        role=role,
        source=SourceType.MANUAL,
        is_significant=True,
    )

    is_new = repo.add_project(project)
    return {
        "status": "added" if is_new else "updated",
        "project": project.model_dump(),
    }


async def career_profile_export(format: str = "json") -> dict:
    """Export the consolidated professional profile.

    Args:
        format: Export format - 'json' or 'summary'.
    """
    repo = ProfileRepository()
    profile = repo.get_profile()
    skills = repo.get_skills()
    projects = repo.get_projects()
    achievements = repo.get_achievements()

    if format == "summary":
        lines = []
        lines.append(f"# {profile.name}")
        lines.append(f"**{profile.headline}**\n")
        lines.append(f"{profile.summary}\n")

        if profile.employment:
            lines.append("## Experience")
            for e in profile.employment:
                current = " (Current)" if e.is_current else ""
                lines.append(f"- **{e.title}** at {e.company}{current}")
                if e.description:
                    lines.append(f"  {e.description[:200]}")

        if skills:
            lines.append("\n## Skills")
            skill_names = sorted(set(s.name for s in skills))
            lines.append(", ".join(skill_names))

        if projects:
            lines.append("\n## Projects")
            for p in projects:
                if p.is_significant:
                    lines.append(f"- **{p.name}**: {p.description[:200]}")
                    if p.technologies:
                        lines.append(f"  Technologies: {', '.join(p.technologies[:10])}")

        if achievements:
            lines.append("\n## Achievements")
            for a in achievements:
                lines.append(f"- {a.title}: {a.description[:200]}")

        return {"format": "summary", "content": "\n".join(lines)}

    # JSON format
    return {
        "format": "json",
        "data": {
            "profile": profile.model_dump(),
            "skills": [s.model_dump() for s in skills],
            "projects": [p.model_dump() for p in projects],
            "achievements": [a.model_dump() for a in achievements],
            "exported_at": datetime.utcnow().isoformat(),
        },
    }
