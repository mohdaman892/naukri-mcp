"""FastMCP server definition with all 12 career tools."""

from __future__ import annotations

from fastmcp import FastMCP

from .connectors import init_connectors
from .tools.source_tools import career_sources_list, career_sources_sync, career_add_source
from .tools.profile_tools import (
    career_profile_overview,
    career_profile_analyze,
    career_generate_updates,
    career_changes_review,
    career_changes_approve,
    career_project_add,
    career_profile_export,
)
from .tools.naukri_tools import career_naukri_apply, career_naukri_verify


def create_server() -> FastMCP:
    """Create and configure the MCP server with all career tools."""

    mcp = FastMCP(
        "Career Profile MCP",
        instructions="Keeps your Naukri.com profile updated using LinkedIn, GitHub, and portfolio data.",
    )

    # Initialize connectors
    init_connectors()

    # --- Source Tools ---

    @mcp.tool(name="career_sources_list")
    async def tool_career_sources_list() -> dict:
        """List all connected sources and their current status."""
        return await career_sources_list()

    @mcp.tool(name="career_sources_sync")
    async def tool_career_sources_sync(source: str | None = None) -> dict:
        """Synchronize selected or all enabled sources. Pass a source name to sync only that source."""
        return await career_sources_sync(source)

    @mcp.tool(name="career_add_source")
    async def tool_career_add_source(name: str, source_type: str, description: str = "") -> dict:
        """Register a new source connector. Use for future integrations like LeetCode, Codeforces, etc."""
        return await career_add_source(name, source_type, description)

    # --- Profile Tools ---

    @mcp.tool(name="career_profile_overview")
    async def tool_career_profile_overview() -> dict:
        """Return the full consolidated professional profile with stats."""
        return await career_profile_overview()

    @mcp.tool(name="career_profile_analyze")
    async def tool_career_profile_analyze() -> dict:
        """Analyze gaps: compare collected data from all sources against Naukri profile."""
        return await career_profile_analyze()

    @mcp.tool(name="career_generate_updates")
    async def tool_career_generate_updates() -> dict:
        """Generate AI-powered proposed updates for your Naukri profile based on gap analysis."""
        return await career_generate_updates()

    @mcp.tool(name="career_changes_review")
    async def tool_career_changes_review() -> dict:
        """Review all proposed changes grouped by status (pending, approved, applied, etc)."""
        return await career_changes_review()

    @mcp.tool(name="career_changes_approve")
    async def tool_career_changes_approve(change_ids: list[str], action: str = "approve") -> dict:
        """Approve or reject proposed changes. Action must be 'approve' or 'reject'."""
        return await career_changes_approve(change_ids, action)

    @mcp.tool(name="career_project_add")
    async def tool_career_project_add(
        name: str,
        description: str = "",
        technologies: str = "",
        url: str = "",
        role: str = "",
    ) -> dict:
        """Manually add a project or contribution to your profile."""
        return await career_project_add(name, description, technologies, url, role)

    @mcp.tool(name="career_profile_export")
    async def tool_career_profile_export(format: str = "json") -> dict:
        """Export consolidated profile. Format: 'json' or 'summary' (markdown)."""
        return await career_profile_export(format)

    # --- Naukri Tools ---

    @mcp.tool(name="career_naukri_apply")
    async def tool_career_naukri_apply(change_ids: list[str] | None = None, wipe_stale: bool = True) -> dict:
        """Apply approved changes to Naukri. If wipe_stale is True (default), stale data is cleared first."""
        return await career_naukri_apply(change_ids, wipe_stale=wipe_stale)

    @mcp.tool(name="career_naukri_verify")
    async def tool_career_naukri_verify(change_ids: list[str] | None = None) -> dict:
        """Verify that applied changes appear on Naukri profile by re-reading it."""
        return await career_naukri_verify(change_ids)

    return mcp
