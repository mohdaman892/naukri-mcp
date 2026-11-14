"""Portfolio website connector - scrapes a personal portfolio site."""

from __future__ import annotations

import httpx
from bs4 import BeautifulSoup

from .base import BaseConnector, ConnectorResult
from ..models import Skill, Project, Achievement, SourceType, ProfessionalProfile
from ..config import load_config


class PortfolioConnector(BaseConnector):
    name = "portfolio"
    description = "Personal portfolio website"

    def __init__(self):
        self._config = load_config()

    async def is_available(self) -> bool:
        return bool(self._config.portfolio_url)

    async def fetch(self, **kwargs) -> ConnectorResult:
        result = ConnectorResult(source_name=self.name)
        url = kwargs.get("url") or self._config.portfolio_url

        if not url:
            result.success = False
            result.error = "PORTFOLIO_URL not configured."
            return result

        async with httpx.AsyncClient(
            timeout=30,
            follow_redirects=True,
            headers={"User-Agent": "CareerMCP/1.0 (profile-sync)"},
        ) as client:
            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    result.success = False
                    result.error = f"Portfolio returned HTTP {resp.status_code}"
                    return result

                # Check robots.txt
                robots_resp = await client.get(f"{url.rstrip('/')}/robots.txt")
                if robots_resp.status_code == 200:
                    robots_text = robots_resp.text.lower()
                    if "disallow: /" in robots_text and "user-agent: *" in robots_text:
                        result.success = False
                        result.error = "Portfolio robots.txt disallows crawling."
                        return result

                soup = BeautifulSoup(resp.text, "lxml")

                # Extract name from title or h1
                title = soup.find("title")
                h1 = soup.find("h1")
                result.profile = ProfessionalProfile(
                    name=(h1.get_text(strip=True) if h1 else "") or (title.get_text(strip=True) if title else ""),
                )

                # Extract meta description
                meta_desc = soup.find("meta", attrs={"name": "description"})
                if meta_desc and meta_desc.get("content"):
                    result.profile.summary = meta_desc["content"]

                # Look for projects section
                result.projects.extend(self._extract_projects(soup, url))

                # Look for skills section
                result.skills.extend(self._extract_skills(soup))

                # Look for achievements / experience
                result.achievements.extend(self._extract_achievements(soup))

                # Follow internal links for project pages
                internal_links = self._find_section_links(soup, url, ["project", "work", "portfolio"])
                for link in internal_links[:5]:
                    try:
                        sub_resp = await client.get(link)
                        if sub_resp.status_code == 200:
                            sub_soup = BeautifulSoup(sub_resp.text, "lxml")
                            result.projects.extend(self._extract_projects(sub_soup, link))
                    except Exception:
                        pass

                result.success = True
                result.count_items()

            except httpx.TimeoutException:
                result.success = False
                result.error = "Portfolio request timed out."
            except Exception as e:
                result.success = False
                result.error = f"Portfolio fetch error: {e}"

        return result

    def _extract_projects(self, soup: BeautifulSoup, base_url: str) -> list[Project]:
        projects = []

        # Look for common project section patterns
        project_sections = (
            soup.find_all(class_=lambda c: c and "project" in str(c).lower()) +
            soup.find_all(id=lambda i: i and "project" in str(i).lower()) +
            soup.find_all("section", id=lambda i: i and any(k in str(i).lower() for k in ["project", "work", "portfolio"]))
        )

        for section in project_sections:
            # Find project cards or items within the section
            cards = (
                section.find_all(class_=lambda c: c and any(k in str(c).lower() for k in ["card", "item", "entry"])) or
                section.find_all(["article", "div"], recursive=False)
            )

            for card in cards:
                title_el = card.find(["h2", "h3", "h4"])
                if not title_el:
                    continue
                title = title_el.get_text(strip=True)
                if not title or len(title) < 2:
                    continue

                desc_el = card.find("p")
                desc = desc_el.get_text(strip=True) if desc_el else ""

                # Find link
                link_el = card.find("a", href=True)
                link = link_el["href"] if link_el else ""
                if link and not link.startswith("http"):
                    link = f"{base_url.rstrip('/')}/{link.lstrip('/')}"

                # Find tech tags
                tech_tags = card.find_all(class_=lambda c: c and any(k in str(c).lower() for k in ["tag", "tech", "skill", "badge", "chip"]))
                techs = [t.get_text(strip=True) for t in tech_tags if t.get_text(strip=True)]

                projects.append(Project(
                    name=title,
                    description=desc,
                    url=link,
                    technologies=techs,
                    source=SourceType.PORTFOLIO,
                    source_url=base_url,
                ))

        return projects

    def _extract_skills(self, soup: BeautifulSoup) -> list[Skill]:
        skills = []

        skill_sections = (
            soup.find_all(class_=lambda c: c and "skill" in str(c).lower()) +
            soup.find_all(id=lambda i: i and "skill" in str(i).lower()) +
            soup.find_all("section", id=lambda i: i and "tech" in str(i).lower())
        )

        for section in skill_sections:
            items = (
                section.find_all(class_=lambda c: c and any(k in str(c).lower() for k in ["tag", "item", "badge", "chip", "skill"])) or
                section.find_all("li")
            )
            for item in items:
                text = item.get_text(strip=True)
                if text and 1 < len(text) < 50:
                    skills.append(Skill(
                        name=text,
                        source=SourceType.PORTFOLIO,
                        evidence="Listed on personal portfolio",
                    ))

        return skills

    def _extract_achievements(self, soup: BeautifulSoup) -> list[Achievement]:
        achievements = []

        achievement_sections = (
            soup.find_all(class_=lambda c: c and any(k in str(c).lower() for k in ["achievement", "award", "honor"])) +
            soup.find_all(id=lambda i: i and any(k in str(i).lower() for k in ["achievement", "award"]))
        )

        for section in achievement_sections:
            items = section.find_all("li") or section.find_all(["div", "article"], recursive=False)
            for item in items:
                text = item.get_text(strip=True)
                if text and len(text) > 5:
                    achievements.append(Achievement(
                        title=text[:200],
                        source=SourceType.PORTFOLIO,
                        evidence="Listed on personal portfolio",
                    ))

        return achievements

    def _find_section_links(self, soup: BeautifulSoup, base_url: str, keywords: list[str]) -> list[str]:
        links = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            text = a.get_text(strip=True).lower()
            if any(k in text or k in href.lower() for k in keywords):
                if not href.startswith("http"):
                    href = f"{base_url.rstrip('/')}/{href.lstrip('/')}"
                if href.startswith("http"):
                    links.append(href)
        return links

    def status(self) -> dict:
        base = super().status()
        base["url"] = self._config.portfolio_url
        return base
