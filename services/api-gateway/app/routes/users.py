"""User management routes (case_admin only for mutations)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rbac import Role, require_role
from app.db import get_db
from app.models.user import User
from app.schemas.user import UserRead, UserUpdate

router = APIRouter()


@router.get("/me", response_model=UserRead)
async def get_me(
    current_user: UserRead = Depends(require_role(Role.VIEWER)),
) -> UserRead:
    """Return the currently authenticated user's profile.

    Returns:
        UserRead for the current user.
    """
    return current_user


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: UserRead = Depends(require_role(Role.CASE_ADMIN)),
) -> UserRead:
    """Update a user's role or active status. Requires case_admin.

    Args:
        user_id: UUID of the target user.
        payload: UserUpdate with fields to update.
        db: Database session.
        _admin: Authenticated case_admin (dependency enforced, unused).

    Returns:
        Updated UserRead.

    Raises:
        HTTPException 404: If user not found.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    await db.flush()
    await db.refresh(user)
    return UserRead.model_validate(user)
