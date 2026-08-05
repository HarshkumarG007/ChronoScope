"""Pydantic schemas for User."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class UserCreate(BaseModel):
    """Fields required to register a new user."""

    email: EmailStr
    password: str
    role: str = "viewer"


class UserRead(BaseModel):
    """Safe user representation (no password)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class UserUpdate(BaseModel):
    """Updatable user fields."""

    role: str | None = None
    is_active: bool | None = None
