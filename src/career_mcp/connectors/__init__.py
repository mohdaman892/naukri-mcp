"""Connectors package."""

from .base import BaseConnector, ConnectorResult
from .registry import ConnectorRegistry, register_future_connectors
from .linkedin import LinkedInConnector
from .github import GitHubConnector
from .portfolio import PortfolioConnector
from .naukri import NaukriConnector


def init_connectors():
    """Register all built-in connectors."""
    ConnectorRegistry.register("linkedin", LinkedInConnector())
    ConnectorRegistry.register("github", GitHubConnector())
    ConnectorRegistry.register("portfolio", PortfolioConnector())
    ConnectorRegistry.register("naukri", NaukriConnector())
    register_future_connectors()


__all__ = [
    "BaseConnector",
    "ConnectorResult",
    "ConnectorRegistry",
    "LinkedInConnector",
    "GitHubConnector",
    "PortfolioConnector",
    "NaukriConnector",
    "init_connectors",
]

# Auto-initialize connectors on package import
init_connectors()
