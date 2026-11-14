"""Configuration management."""

from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass, field

import yaml
from dotenv import load_dotenv


load_dotenv()


@dataclass
class SourceConfig:
    name: str
    enabled: bool
    priority: int
    type: str
    description: str
    url: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class AIConfig:
    provider: str = "openai"
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"


@dataclass
class AppConfig:
    linkedin_url: str = ""
    github_username: str = ""
    github_token: str = ""
    portfolio_url: str = ""
    naukri_url: str = ""
    linkedin_export_path: str = ""
    database_url: str = "sqlite:///career_mcp.db"
    ai: AIConfig = field(default_factory=AIConfig)
    sources: dict[str, SourceConfig] = field(default_factory=dict)


def load_config() -> AppConfig:
    ai_provider = os.getenv("AI_PROVIDER", "").lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    ai_api_key = os.getenv("AI_API_KEY", "")

    # Auto-detect Gemini if GEMINI_API_KEY is present or AI_PROVIDER is gemini/google
    if ai_provider in ("gemini", "google") or (gemini_key and not ai_api_key):
        resolved_provider = "gemini"
        resolved_api_key = gemini_key or ai_api_key
        default_model = "gemini-2.5-flash"
        default_base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
    else:
        resolved_provider = ai_provider or "openai"
        resolved_api_key = ai_api_key or gemini_key
        default_model = "gpt-4o"
        default_base_url = "https://api.openai.com/v1"

    config = AppConfig(
        linkedin_url=os.getenv("LINKEDIN_PROFILE_URL", ""),
        github_username=os.getenv("GITHUB_USERNAME", ""),
        github_token=os.getenv("GITHUB_TOKEN", ""),
        portfolio_url=os.getenv("PORTFOLIO_URL", ""),
        naukri_url=os.getenv("NAUKRI_PROFILE_URL", "https://www.naukri.com/mnjuser/profile"),
        linkedin_export_path=os.getenv("LINKEDIN_EXPORT_PATH", ""),
        database_url=os.getenv("DATABASE_URL", "sqlite:///career_mcp.db"),
        ai=AIConfig(
            provider=resolved_provider,
            model=os.getenv("AI_MODEL", default_model),
            api_key=resolved_api_key,
            base_url=os.getenv("AI_BASE_URL", default_base_url),
        ),
    )

    sources_path = Path(__file__).parent.parent.parent / "config" / "sources.yaml"
    if sources_path.exists():
        with open(sources_path) as f:
            sources_data = yaml.safe_load(f) or {}
        for name, src in sources_data.get("sources", {}).items():
            config.sources[name] = SourceConfig(
                name=name,
                enabled=src.get("enabled", False),
                priority=src.get("priority", 99),
                type=src.get("type", name),
                description=src.get("description", ""),
            )

    # Wire URLs into source configs
    if "linkedin" in config.sources:
        config.sources["linkedin"].url = config.linkedin_url
    if "github" in config.sources:
        config.sources["github"].url = f"https://github.com/{config.github_username}" if config.github_username else ""
    if "portfolio" in config.sources:
        config.sources["portfolio"].url = config.portfolio_url
    if "naukri" in config.sources:
        config.sources["naukri"].url = config.naukri_url

    return config
