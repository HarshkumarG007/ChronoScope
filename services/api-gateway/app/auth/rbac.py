"""RBAC role definitions and permission enforcement.

Roles (lowest to highest privilege):
  viewer     — read-only access to cases/evidence they are assigned to
  analyst    — can create/update cases and upload evidence
  case_admin — full access including audit log and user management
"""

from enum import Enum
from typing import Callable

from fastapi import Depends, HTTPException, status

from app.auth.dependencies import get_current_user
from app.schemas.user import UserRead


class Role(str, Enum):
    """RBAC roles ordered by privilege level."""

    VIEWER = "viewer"
    ANALYST = "analyst"
    CASE_ADMIN = "case_admin"


# Privilege ordering for comparisons
_ROLE_ORDER: dict[Role, int] = {
    Role.VIEWER: 0,
    Role.ANALYST: 1,
    Role.CASE_ADMIN: 2,
}


def require_role(minimum_role: Role) -> Callable:
    """FastAPI dependency factory: raises 403 if user's role is below minimum.

    Args:
        minimum_role: The lowest Role that is permitted.

    Returns:
        A FastAPI dependency function.

    Example:
        @router.post("/cases", dependencies=[Depends(require_role(Role.ANALYST))])
    """

    def _check(current_user: UserRead = Depends(get_current_user)) -> UserRead:
        user_role = Role(current_user.role)
        if _ROLE_ORDER[user_role] < _ROLE_ORDER[minimum_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role '{minimum_role.value}' or higher; "
                f"your role is '{current_user.role}'.",
            )
        return current_user

    return _check


# Convenience dependency shortcuts
RequireViewer = Depends(require_role(Role.VIEWER))
RequireAnalyst = Depends(require_role(Role.ANALYST))
RequireCaseAdmin = Depends(require_role(Role.CASE_ADMIN))
