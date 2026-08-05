"""Pydantic schemas for Case CRUD operations."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


CaseStatus = Literal["OPEN", "CONTESTED", "RESOLVED"]


class CaseCreate(BaseModel):
    """Fields required to create a new investigation case."""

    title: str
    description: str = ""
    team_id: str | None = None


class CaseUpdate(BaseModel):
    """Updatable fields on an existing case."""

    title: str | None = None
    description: str | None = None
    status: CaseStatus | None = None
    team_id: str | None = None


class CaseRead(BaseModel):
    """Full case representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    status: str
    owner_id: str
    team_id: str | None
    created_at: datetime
    updated_at: datetime


class CaseList(BaseModel):
    """Paginated list of cases."""

    items: list[CaseRead]
    total: int
    page: int
    page_size: int
