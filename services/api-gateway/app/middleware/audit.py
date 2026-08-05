"""Audit log middleware — appends an entry for every mutating request.

Mutating methods logged: POST, PUT, PATCH, DELETE.
GET/HEAD/OPTIONS are not logged (read-only, high-volume).
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.db import AsyncSessionLocal
from app.models.audit_log import AuditLog

_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _extract_actor(request: Request) -> tuple[str | None, str | None]:
    """Extract actor info from request state (set by auth dependency).

    Args:
        request: The incoming FastAPI request.

    Returns:
        Tuple of (user_id, email) or (None, None) if unauthenticated.
    """
    user = getattr(request.state, "current_user", None)
    if user:
        return getattr(user, "id", None), getattr(user, "email", None)
    return None, None


class AuditMiddleware(BaseHTTPMiddleware):
    """Starlette middleware that writes an audit log entry for mutating requests."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Process request and log if mutating.

        Args:
            request: Incoming request.
            call_next: Next middleware/handler.

        Returns:
            Response from downstream.
        """
        response = await call_next(request)

        if request.method not in _MUTATING_METHODS:
            return response

        # Only log successful-ish mutations (2xx, 4xx — not 5xx noise)
        if response.status_code >= 500:
            return response

        try:
            body_bytes = b""
            if hasattr(request, "_body"):
                body_bytes = request._body  # type: ignore[attr-defined]
            request_hash = hashlib.sha256(body_bytes).hexdigest() if body_bytes else None

            actor_id, actor_email = _extract_actor(request)

            # Derive action from method + path
            method = request.method
            path = request.url.path
            action = f"{method}:{path}"

            # Extract resource type/id from path (e.g., /cases/{id})
            parts = [p for p in path.strip("/").split("/") if p]
            resource_type = parts[0] if parts else None
            resource_id = parts[1] if len(parts) > 1 else None

            entry = AuditLog(
                id=str(uuid.uuid4()),
                actor_id=actor_id,
                actor_email=actor_email,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                request_hash=request_hash,
                timestamp=datetime.now(timezone.utc),
            )

            async with AsyncSessionLocal() as session:
                session.add(entry)
                await session.commit()
        except Exception:
            # Audit log failures must never break the primary request
            pass

        return response
