"""Health check route."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str


@router.get("/health", response_model=HealthResponse, include_in_schema=True)
async def health() -> HealthResponse:
    """Return service health status.

    Returns:
        HealthResponse with status "ok".
    """
    return HealthResponse(status="ok", service="api-gateway")
