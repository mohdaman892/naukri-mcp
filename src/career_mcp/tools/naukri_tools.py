"""MCP tools for Naukri-specific operations."""

from __future__ import annotations

from ..services.synchronization import SynchronizationService


async def career_naukri_apply(change_ids: list[str] | None = None) -> dict:
    """Apply previously approved changes to Naukri profile.

    Args:
        change_ids: Optional list of specific change IDs to apply. If None, applies all approved changes.
    """
    service = SynchronizationService()
    results = await service.apply_approved_changes(change_ids)
    return {"results": results}


async def career_naukri_verify(change_ids: list[str] | None = None) -> dict:
    """Verify that applied changes appear on Naukri profile.

    Args:
        change_ids: Optional list of specific change IDs to verify. If None, verifies all applied changes.
    """
    service = SynchronizationService()
    results = await service.verify_changes(change_ids)
    return {"results": results}
