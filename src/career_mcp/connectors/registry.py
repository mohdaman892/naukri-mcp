"""Connector registry - extensible connector management."""

from __future__ import annotations

from .base import BaseConnector


class ConnectorRegistry:
    """Registry for all source connectors."""

    _connectors: dict[str, BaseConnector] = {}

    @classmethod
    def register(cls, name: str, connector: BaseConnector) -> None:
        cls._connectors[name] = connector

    @classmethod
    def get(cls, name: str) -> BaseConnector | None:
        return cls._connectors.get(name)

    @classmethod
    def all(cls) -> dict[str, BaseConnector]:
        return dict(cls._connectors)

    @classmethod
    def available(cls) -> dict[str, BaseConnector]:
        return {k: v for k, v in cls._connectors.items() if v.supported}

    @classmethod
    def names(cls) -> list[str]:
        return list(cls._connectors.keys())


class UnavailableConnector(BaseConnector):
    """Placeholder for connectors that are not yet implemented."""

    supported = False

    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description or f"{name} connector (not yet implemented)"

    async def fetch(self, **kwargs):
        from .base import ConnectorResult
        return ConnectorResult(
            source_name=self.name,
            success=False,
            error=f"{self.name} connector is not yet implemented.",
        )

    async def is_available(self) -> bool:
        return False

    def status(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "supported": False,
            "status": "not_implemented",
        }


def register_future_connectors():
    """Register placeholders for future integrations."""
    future = {
        "leetcode": "LeetCode competitive programming profile",
        "codeforces": "Codeforces competitive programming profile",
        "gitlab": "GitLab development profile and repositories",
        "kaggle": "Kaggle data science profile and competitions",
    }
    for name, desc in future.items():
        if not ConnectorRegistry.get(name):
            ConnectorRegistry.register(name, UnavailableConnector(name, desc))
