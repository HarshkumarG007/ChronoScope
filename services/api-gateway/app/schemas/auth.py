"""Pydantic schemas for authentication endpoints."""

from pydantic import BaseModel, EmailStr


class TokenPayload(BaseModel):
    """JWT token payload claims."""

    sub: str
    type: str = "access"


class Token(BaseModel):
    """OAuth2 token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    """Login credentials."""

    email: EmailStr
    password: str
