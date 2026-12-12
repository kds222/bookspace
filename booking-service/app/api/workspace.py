import json
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.database import get_db
from app.models.booking_models import Booking
from app.schemas.booking_schemas import (
    ResourceCreate,
    ResourceStatusResponse,
    WorkspaceCreate,
    WorkspaceJoin,
)
from app.services.workspace_service import (
    add_resource_service,
    create_workspace_service,
    get_user_workspaces_service,
    get_workspace_details_service,
    get_workspace_members_service,
    get_workspace_status_service,
    join_workspace_service,
    kick_member_service,
)

router = APIRouter(prefix="/api/v1", tags=["Workspaces"])


def _to_view(b: Booking) -> dict:
    return {
        "id": b.id,
        "start_time": b.start_time,
        "end_time": b.end_time,
        "username": b.username,
        "user_email": b.user_email,
        "title": b.title,
        "participants": _unpack(b.participants),
    }


def _unpack(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


@router.get("/workspaces")
async def get_my_workspaces(
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    workspaces = await get_user_workspaces_service(
        db,
        current_user.username,
    )

    return [
        {
            "id": str(ws.id),
            "name": ws.name,
            "invite_code": ws.invite_code,
            "members_count": len(ws.members),
        }
        for ws in workspaces
    ]


@router.get("/workspaces/{workspace_id}")
async def get_workspace(
    workspace_id: UUID,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await get_workspace_details_service(
        db,
        workspace_id,
        current_user.username,
    )


@router.post("/workspaces", status_code=201)
async def create_workspace(
    payload: WorkspaceCreate,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await create_workspace_service(
        db=db,
        name=payload.name,
        username=current_user.username,
        email=current_user.email,
    )


@router.post("/workspaces/join")
async def join_workspace(
    payload: WorkspaceJoin,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await join_workspace_service(
        db=db,
        invite_code=payload.invite_code,
        username=current_user.username,
        email=current_user.email,
    )


@router.post("/workspaces/{workspace_id}/resources", status_code=201)
async def add_resource(
    workspace_id: UUID,
    payload: ResourceCreate,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await add_resource_service(
        db=db,
        workspace_id=workspace_id,
        username=current_user.username,
        name=payload.name,
        resource_type=payload.type,
    )


@router.get("/workspaces/{workspace_id}/members")
async def get_members(
    workspace_id: UUID,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await get_workspace_members_service(
        db=db,
        workspace_id=workspace_id,
        username=current_user.username,
    )


@router.get(
    "/workspaces/{workspace_id}/status",
    response_model=list[ResourceStatusResponse],
)
async def view_status(
    workspace_id: UUID,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    resources = await get_workspace_status_service(
        db=db,
        workspace_id=workspace_id,
        username=current_user.username,
    )

    return [
        {
            "resource_id": str(r.id),
            "name": r.name,
            "type": r.type,
            "bookings": [_to_view(b) for b in r.bookings],
        }
        for r in resources
    ]


@router.delete(
    "/workspaces/{workspace_id}/members/{username}",
    status_code=204,
)
async def kick_member(
    workspace_id: UUID,
    username: str,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await kick_member_service(
        db=db,
        workspace_id=workspace_id,
        username=username,
        current_username=current_user.username,
    )
