"""Base connector interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from ..models import ProfessionalProfile, Skill, Project, Achievement


@dataclass
class ConnectorResult:
    """Standard result from any source connector."""
    source_name: str
    success: bool = True
    profile: ProfessionalProfile = field(default_factory=ProfessionalProfile)
    skills: list[Skill] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    achievements: list[Achievement] = field(default_factory=list)
    error: str = ""
    items_found: int = 0

    def count_items(self) -> int:
        n = len(self.skills) + len(self.projects) + len(self.achievements)
        n += len(self.profile.employment) + len(self.profile.education)
        n += len(self.profile.certifications)
        if self.profile.name or self.profile.headline or self.profile.summary:
            n += 1
        self.items_found = n
        return n


class BaseConnector(ABC):
    """Abstract base for all source connectors."""

    name: str = "base"
    description: str = ""
    supported: bool = True

    @abstractmethod
    async def fetch(self, **kwargs) -> ConnectorResult:
        """Fetch data from the source. Returns ConnectorResult."""
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if this connector can operate (credentials, URL set, etc)."""
        ...

    def status(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "supported": self.supported,
        }
