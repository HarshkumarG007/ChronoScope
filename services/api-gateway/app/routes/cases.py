"""Case CRUD routes with RBAC enforcement."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rbac import Role, require_role
from app.db import get_db
from app.models.case import Case
from app.schemas.case import CaseCreate, CaseList, CaseRead, CaseUpdate
from app.schemas.user import UserRead

router = APIRouter()


@router.post("", response_model=CaseRead, status_code=status.HTTP_201_CREATED)
async def create_case(
    payload: CaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: UserRead = Depends(require_role(Role.ANALYST)),
) -> CaseRead:
    """Create a new investigation case.

    Requires: analyst or higher role.

    Args:
        payload: CaseCreate schema.
        db: Database session.
        current_user: Authenticated user (must be analyst+).

    Returns:
        The created CaseRead.
    """
    case = Case(
        title=payload.title,
        description=payload.description,
        team_id=payload.team_id,
        owner_id=current_user.id,
    )
    db.add(case)
    await db.flush()
    await db.refresh(case)
    return CaseRead.model_validate(case)


@router.get("", response_model=CaseList)
async def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
    current_user: UserRead = Depends(require_role(Role.VIEWER)),
) -> CaseList:
    """List cases the current user has access to (paginated).

    Requires: viewer or higher role.

    Args:
        page: Page number (1-indexed).
        page_size: Items per page (max 100).
        status_filter: Optional status to filter by.
        db: Database session.
        current_user: Authenticated user.

    Returns:
        Paginated CaseList.
    """
    query = select(Case).where(Case.owner_id == current_user.id)
    if status_filter:
        query = query.where(Case.status == status_filter)

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar_one()

    # Paginate
    offset = (page - 1) * page_size
    query = query.order_by(Case.created_at.desc()).offset(offset).limit(page_size)
    rows = (await db.execute(query)).scalars().all()

    return CaseList(
        items=[CaseRead.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{case_id}", response_model=CaseRead)
async def get_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: UserRead = Depends(require_role(Role.VIEWER)),
) -> CaseRead:
    """Retrieve a single case by ID.

    Requires: viewer or higher role.

    Args:
        case_id: UUID of the case.
        db: Database session.
        current_user: Authenticated user.

    Returns:
        CaseRead.

    Raises:
        HTTPException 404: If case not found or not accessible.
    """
    result = await db.execute(
        select(Case).where(Case.id == case_id, Case.owner_id == current_user.id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    return CaseRead.model_validate(case)


@router.patch("/{case_id}", response_model=CaseRead)
async def update_case(
    case_id: str,
    payload: CaseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: UserRead = Depends(require_role(Role.ANALYST)),
) -> CaseRead:
    """Partially update a case.

    Requires: analyst or higher role.

    Args:
        case_id: UUID of the case.
        payload: CaseUpdate with fields to update.
        db: Database session.
        current_user: Authenticated user (must be analyst+).

    Returns:
        Updated CaseRead.

    Raises:
        HTTPException 404: If case not found or not accessible.
    """
    result = await db.execute(
        select(Case).where(Case.id == case_id, Case.owner_id == current_user.id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(case, field, value)

    await db.flush()
    await db.refresh(case)
    return CaseRead.model_validate(case)
