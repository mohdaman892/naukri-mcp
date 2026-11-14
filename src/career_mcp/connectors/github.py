"""GitHub connector - uses GitHub REST API."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

import httpx

from .base import BaseConnector, ConnectorResult
from ..models import Skill, Project, Achievement, SourceType, ProfessionalProfile
from ..config import load_config

# Patterns to detect trivial / bot commits
TRIVIAL_PATTERNS = [
    r"^merge\s", r"^bump\s", r"^update\sdependenc", r"^chore\(deps\)",
    r"^auto-generated", r"dependabot", r"renovate",
]
TRIVIAL_RE = [re.compile(p, re.IGNORECASE) for p in TRIVIAL_PATTERNS]

MIN_SIGNIFICANT_STARS = 0
MIN_SIGNIFICANT_COMMITS = 3


class GitHubConnector(BaseConnector):
    name = "github"
    description = "GitHub profile, repositories, and contributions"

    def __init__(self):
        self._config = load_config()

    async def is_available(self) -> bool:
        return bool(self._config.github_username)

    async def fetch(self, **kwargs) -> ConnectorResult:
        result = ConnectorResult(source_name=self.name)
        username = kwargs.get("username") or self._config.github_username

        if not username:
            result.success = False
            result.error = "GITHUB_USERNAME not configured."
            return result

        headers = {"Accept": "application/vnd.github.v3+json"}
        token = self._config.github_token
        if token:
            headers["Authorization"] = f"token {token}"

        async with httpx.AsyncClient(headers=headers, timeout=30) as client:
            try:
                # User profile
                resp = await client.get(f"https://api.github.com/users/{username}")
                if resp.status_code != 200:
                    result.success = False
                    result.error = f"GitHub API error {resp.status_code}: {resp.text[:200]}"
                    return result

                user = resp.json()
                result.profile = ProfessionalProfile(
                    name=user.get("name", "") or "",
                    headline=user.get("bio", "") or "",
                    location=user.get("location", "") or "",
                    email=user.get("email", "") or "",
                )

                # Repositories
                repos = []
                page = 1
                while True:
                    resp = await client.get(
                        f"https://api.github.com/users/{username}/repos",
                        params={"per_page": 100, "page": page, "sort": "updated", "type": "owner"},
                    )
                    if resp.status_code != 200:
                        break
                    batch = resp.json()
                    if not batch:
                        break
                    repos.extend(batch)
                    page += 1
                    if len(batch) < 100:
                        break

                language_usage: dict[str, int] = {}
                topics_seen: set[str] = set()

                for repo in repos:
                    if repo.get("fork"):
                        continue

                    name = repo["name"]
                    desc = repo.get("description", "") or ""
                    lang = repo.get("language", "") or ""
                    stars = repo.get("stargazers_count", 0)
                    forks = repo.get("forks_count", 0)
                    topics = repo.get("topics", []) or []
                    url = repo.get("html_url", "")

                    # Track languages
                    if lang:
                        language_usage[lang] = language_usage.get(lang, 0) + 1

                    for t in topics:
                        topics_seen.add(t)

                    # Determine significance
                    is_significant = (
                        stars >= MIN_SIGNIFICANT_STARS
                        and not repo.get("archived", False)
                        and desc  # has a description
                    )

                    # Fetch README for significant repos
                    readme_content = ""
                    if is_significant:
                        readme_resp = await client.get(
                            f"https://api.github.com/repos/{username}/{name}/readme",
                            headers={"Accept": "application/vnd.github.raw"},
                        )
                        if readme_resp.status_code == 200:
                            readme_content = readme_resp.text[:2000]

                    # Fetch repo languages for detailed tech info
                    tech_list = [lang] if lang else []
                    if is_significant:
                        lang_resp = await client.get(
                            f"https://api.github.com/repos/{username}/{name}/languages"
                        )
                        if lang_resp.status_code == 200:
                            tech_list = list(lang_resp.json().keys())

                    highlights = []
                    if stars > 0:
                        highlights.append(f"{stars} stars")
                    if forks > 0:
                        highlights.append(f"{forks} forks")
                    if readme_content:
                        # Extract first meaningful line from README
                        for line in readme_content.split("\n"):
                            line = line.strip().lstrip("#").strip()
                            if line and len(line) > 10 and not line.startswith("!") and not line.startswith("["):
                                highlights.append(line[:200])
                                break

                    result.projects.append(Project(
                        name=name,
                        description=desc,
                        url=url,
                        technologies=tech_list + topics,
                        role="Owner",
                        highlights=highlights,
                        source=SourceType.GITHUB,
                        source_url=url,
                        stars=stars,
                        forks=forks,
                        is_significant=is_significant,
                    ))

                # Skills from languages
                for lang_name, count in sorted(language_usage.items(), key=lambda x: -x[1]):
                    prof = "advanced" if count >= 5 else "intermediate" if count >= 2 else "beginner"
                    result.skills.append(Skill(
                        name=lang_name,
                        category="programming_language",
                        proficiency=prof,
                        source=SourceType.GITHUB,
                        evidence=f"Used in {count} repositories",
                        source_url=f"https://github.com/{username}",
                    ))

                # Skills from topics
                for topic in sorted(topics_seen):
                    result.skills.append(Skill(
                        name=topic,
                        category="technology",
                        source=SourceType.GITHUB,
                        evidence=f"Tagged in GitHub repository topics",
                        source_url=f"https://github.com/{username}",
                    ))

                # Fetch recent meaningful merged PRs
                pr_resp = await client.get(
                    f"https://api.github.com/search/issues",
                    params={
                        "q": f"author:{username} type:pr is:merged",
                        "sort": "updated",
                        "per_page": 20,
                    },
                )
                if pr_resp.status_code == 200:
                    prs = pr_resp.json().get("items", [])
                    meaningful_prs = []
                    for pr in prs:
                        title = pr.get("title", "")
                        if not any(p.search(title) for p in TRIVIAL_RE):
                            meaningful_prs.append(title)
                    if meaningful_prs:
                        result.achievements.append(Achievement(
                            title="Open Source Contributions",
                            description=f"Merged {len(meaningful_prs)} meaningful PRs including: {'; '.join(meaningful_prs[:5])}",
                            source=SourceType.GITHUB,
                            evidence=f"GitHub merged PRs for {username}",
                        ))

                # Releases
                for repo in repos[:10]:  # check top repos for releases
                    if repo.get("fork"):
                        continue
                    rel_resp = await client.get(
                        f"https://api.github.com/repos/{username}/{repo['name']}/releases",
                        params={"per_page": 5},
                    )
                    if rel_resp.status_code == 200:
                        releases = rel_resp.json()
                        for rel in releases:
                            if not rel.get("draft"):
                                result.achievements.append(Achievement(
                                    title=f"Released {repo['name']} {rel.get('tag_name', '')}",
                                    description=rel.get("name", "") or "",
                                    date=rel.get("published_at", ""),
                                    source=SourceType.GITHUB,
                                    evidence=f"GitHub release: {rel.get('html_url', '')}",
                                ))

                result.success = True
                result.count_items()

            except httpx.TimeoutException:
                result.success = False
                result.error = "GitHub API request timed out."
            except Exception as e:
                result.success = False
                result.error = f"GitHub fetch error: {e}"

        return result

    def status(self) -> dict:
        base = super().status()
        base["username"] = self._config.github_username
        base["has_token"] = bool(self._config.github_token)
        return base
