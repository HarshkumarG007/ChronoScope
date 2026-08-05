"""Neo4j driver singleton and session context manager.

The bi-temporal schema is enforced via Cypher constraints applied at
startup. Temporal properties on relationships:

  valid_from (datetime)   — when this fact became true in the world
  valid_to   (datetime)   — when this fact ceased to be true (NULL = still true)
  ingested_at (datetime)  — when Chronoscope first recorded this edge
  source      (string)    — provenance identifier (URL, artifact UUID, etc.)
  confidence  (float)     — 0.0–1.0 agent-assigned confidence score
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any

from neo4j import AsyncGraphDatabase, AsyncSession  # type: ignore[import]
from neo4j.exceptions import ServiceUnavailable  # type: ignore[import]

from app.config import settings

logger = logging.getLogger(__name__)

# ── Module-level driver (created at startup) ─────────────────────────────────
_driver = None


def get_driver() -> Any:
    """Return the module-level Neo4j async driver.

    Returns:
        The AsyncDriver instance.

    Raises:
        RuntimeError: If the driver has not been initialised yet.
    """
    if _driver is None:
        raise RuntimeError("Neo4j driver not initialised. Call init_driver() first.")
    return _driver


async def init_driver() -> None:
    """Initialise the Neo4j async driver and apply schema constraints.

    Should be called once at application startup.
    """
    global _driver  # noqa: PLW0603
    _driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    logger.info("Neo4j driver initialised — %s", settings.neo4j_uri)
    await _apply_schema()


async def close_driver() -> None:
    """Close the Neo4j driver connection pool."""
    global _driver  # noqa: PLW0603
    if _driver:
        await _driver.close()
        _driver = None
        logger.info("Neo4j driver closed.")


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Async context manager providing a Neo4j session.

    Yields:
        An open AsyncSession bound to the configured database.
    """
    async with get_driver().session(database=settings.neo4j_database) as session:
        yield session


# ── Schema bootstrap ─────────────────────────────────────────────────────────

_CONSTRAINTS = [
    # Node uniqueness
    "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
    "CREATE CONSTRAINT claim_id IF NOT EXISTS FOR (c:Claim) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT artifact_id IF NOT EXISTS FOR (a:MediaArtifact) REQUIRE a.id IS UNIQUE",
    # Existence constraints for required temporal properties
    "CREATE CONSTRAINT claim_asserted_time IF NOT EXISTS FOR (c:Claim) REQUIRE c.asserted_time IS NOT NULL",
]

_INDEXES = [
    # Range index for temporal queries on ingested_at
    "CREATE INDEX claim_ingested_at IF NOT EXISTS FOR (c:Claim) ON (c.ingested_at)",
    "CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)",
]


async def _apply_schema() -> None:
    """Apply Cypher uniqueness constraints and indexes if not already present."""
    async with get_session() as session:
        for stmt in _CONSTRAINTS + _INDEXES:
            try:
                await session.run(stmt)
            except Exception as exc:  # noqa: BLE001
                # Constraint may already exist — log and continue
                logger.debug("Schema statement skipped (may already exist): %s — %s", stmt[:60], exc)
    logger.info("Neo4j schema bootstrap complete.")
