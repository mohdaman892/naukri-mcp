"""MCP tools for source management."""

from __future__ import annotations

from ..connectors import ConnectorRegistry
from ..connectors.registry import UnavailableConnector
from ..services.ingestion import IngestionService


async def career_sources_list() -> dict:
    """List all connected sources and their status."""
    sources = {}
    for name, connector in ConnectorRegistry.all().items():
        info = connector.status()
        info["available"] = await connector.is_available() if connector.supported else False
        sources[name] = info
    return {"sources": sources, "total": len(sources)}


async def career_sources_sync(source: str | None = None) -> dict:
    """Synchronize selected or all enabled sources.

    Args:
        source: Optional specific source name to sync. If None, syncs all enabled sources.
    """
    service = IngestionService()

    if source:
        record = await service.sync_source(source)
        return {
            "results": [{
                "source": record.source_name,
                "status": record.status,
                "items_found": record.items_found,
                "items_new": record.items_new,
                "items_updated": record.items_updated,
                "error": record.error,
            }]
        }

    records = await service.sync_all()
    return {
        "results": [
            {
                "source": r.source_name,
                "status": r.status,
                "items_found": r.items_found,
                "items_new": r.items_new,
                "items_updated": r.items_updated,
                "error": r.error,
            }
            for r in records
        ]
    }


async def career_add_source(name: str, source_type: str, description: str = "") -> dict:
    """Register an available source connector.

    Args:
        name: Name identifier for the source.
        source_type: Type of connector (e.g. 'linkedin', 'github', 'portfolio').
        description: Human-readable description.
    """
    existing = ConnectorRegistry.get(name)
    if existing and existing.supported:
        return {"status": "exists", "message": f"Source '{name}' is already registered and active."}

    # Register as unavailable placeholder
    ConnectorRegistry.register(name, UnavailableConnector(name, description or f"{name} ({source_type})"))
    return {
        "status": "registered",
        "message": f"Source '{name}' registered as type '{source_type}'. Implementation pending.",
        "note": "This source won't return data until a proper connector is implemented.",
    }
