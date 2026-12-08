import json
import os
import secrets
from uuid import UUID

import redis
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import get_current_user
from app.db.database import get_db
from app.models.booking_models import (
    Booking,
    Resource,
    ResourceType,
    UserRole,
    Workspace,
    WorkspaceMember,
)
from app.schemas.booking_schemas import (
    BookingCreate,
    MyBookingResponse,
    ResourceCreate,
    ResourceStatusResponse,
    WorkspaceCreate,
    WorkspaceJoin,
)

router = APIRouter(prefix="/api/v1", tags=["Booking System"])


_redis_pool: redis.ConnectionPool | None = None


def get_redis_pool() -> redis.ConnectionPool:
    global _redis_pool
    if _redis_pool is None:
        REDIS_URL = os.getenv("REDIS_URL", "redis://redis_broker:6379/1")
        _redis_pool = redis.ConnectionPool.from_url(REDIS_URL, decode_responses=True)
    return _redis_pool


def get_redis(pool: redis.ConnectionPool = Depends(get_redis_pool)) -> redis.Redis:
    return redis.Redis(connection_pool=pool)


def _pack(lst: list[str] | None) -> str | None:
    return json.dumps(lst) if lst else None


def _unpack(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return []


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


@router.get("/workspaces")
async def get_my_workspaces(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Workspace)
        .join(WorkspaceMember)
        .where(WorkspaceMember.username == current_user.username)
        .options(selectinload(Workspace.members))
    )
    workspaces = res.scalars().unique().all()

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
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    if not check.scalar_one_or_none():
        raise HTTPException(403, "Вы не участник этого пространства")

    res = await db.execute(
        select(Workspace)
        .where(Workspace.id == workspace_id)
        .options(selectinload(Workspace.members))
    )
    workspace = res.scalar_one_or_none()
    if not workspace:
        raise HTTPException(404, "Пространство не найдено")

    return {
        "id": str(workspace.id),
        "name": workspace.name,
        "invite_code": workspace.invite_code,
        "members": [
            {"username": m.username, "email": m.user_email, "role": m.role}
            for m in workspace.members
        ],
        "members_count": len(workspace.members),
    }


@router.post("/workspaces", status_code=201)
async def create_workspace(
    payload: WorkspaceCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    invite_code = secrets.token_hex(4).upper()
    workspace = Workspace(
        name=payload.name, invite_code=invite_code, owner_id=current_user.username
    )
    db.add(workspace)
    await db.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username=current_user.username,
        user_email=current_user.email,
        role=UserRole.OWNER,
    )
    db.add(member)
    await db.commit()
    await db.refresh(workspace)
    return {
        "id": str(workspace.id),
        "name": workspace.name,
        "invite_code": workspace.invite_code,
    }


@router.post("/workspaces/join")
async def join_workspace(
    payload: WorkspaceJoin,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    code = payload.invite_code.strip().upper()

    res = await db.execute(select(Workspace).where(Workspace.invite_code == code))
    workspace = res.scalar_one_or_none()
    if not workspace:
        raise HTTPException(404, "Недействительный код")

    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    if check.scalar_one_or_none():
        raise HTTPException(400, "Вы уже участвуете в этом пространстве")

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username=current_user.username,
        user_email=current_user.email,
        role=UserRole.EMPLOYEE,
    )
    db.add(member)
    await db.commit()
    return {
        "status": "joined",
        "workspace_name": workspace.name,
        "workspace_id": str(workspace.id),
    }


@router.post("/workspaces/{workspace_id}/resources", status_code=201)
async def add_resource(
    workspace_id: UUID,
    payload: ResourceCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    mem = res.scalar_one_or_none()
    if not mem or mem.role not in (UserRole.OWNER, UserRole.ADMIN):
        raise HTTPException(403, "Доступ запрещен")

    resource = Resource(workspace_id=workspace_id, name=payload.name, type=payload.type)
    db.add(resource)
    await db.commit()
    await db.refresh(resource)
    return {"id": str(resource.id), "name": resource.name, "type": resource.type}


@router.get("/workspaces/{workspace_id}/members")
async def get_members(
    workspace_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    if not check.scalar_one_or_none():
        raise HTTPException(403, "Вы не участник этого пространства")

    res = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id)
    )
    members = res.scalars().all()
    return [
        {"username": m.username, "email": m.user_email, "role": m.role} for m in members
    ]


@router.get(
    "/workspaces/{workspace_id}/status", response_model=list[ResourceStatusResponse]
)
async def view_status(
    workspace_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    if not check.scalar_one_or_none():
        raise HTTPException(403, "Вы не участник этого пространства")

    res = await db.execute(
        select(Resource)
        .where(Resource.workspace_id == workspace_id)
        .options(selectinload(Resource.bookings))
    )
    resources = res.scalars().all()

    return [
        {
            "resource_id": str(r.id),
            "name": r.name,
            "type": r.type,
            "bookings": [_to_view(b) for b in r.bookings],
        }
        for r in resources
    ]


@router.post("/bookings", status_code=201)
async def book_slot(
    payload: BookingCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
):
    res_query = await db.execute(
        select(Resource).where(Resource.id == payload.resource_id)
    )
    resource = res_query.scalar_one_or_none()
    if not resource:
        raise HTTPException(404, "Ресурс не найден")

    mem_query = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == resource.workspace_id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    if not mem_query.scalar_one_or_none():
        raise HTTPException(403, "Запрещено")

    if resource.type == ResourceType.ROOM:
        if not payload.title:
            raise HTTPException(422, "название необходимо для meeting rooms")
        if not payload.participants:
            raise HTTPException(422, "для брони переговорной необходимы участники")

    lock_key = f"lock:res:{resource.id}"
    lock = redis_client.lock(lock_key, timeout=5)
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Попробуйте еще раз")

    try:
        overlap = await db.execute(
            select(Booking).where(
                and_(
                    Booking.resource_id == payload.resource_id,
                    Booking.start_time < payload.end_time,
                    Booking.end_time > payload.start_time,
                )
            )
        )
        if overlap.scalar_one_or_none():
            raise HTTPException(400, "Это время занято")

        booking = Booking(
            resource_id=payload.resource_id,
            username=current_user.username,
            user_email=current_user.email,
            start_time=payload.start_time,
            end_time=payload.end_time,
            title=payload.title,
            participants=_pack(payload.participants),
        )
        db.add(booking)
        await db.commit()
        await db.refresh(booking)

        emails_q = await db.execute(
            select(WorkspaceMember.user_email).where(
                WorkspaceMember.workspace_id == resource.workspace_id
            )
        )
        recipients = list(emails_q.scalars().all())

        from app.tasks import send_booking_notification_task

        slot = f"{payload.start_time} — {payload.end_time}"
        if payload.title:
            slot = f"{slot} ({payload.title})"
        send_booking_notification_task.delay(
            recipients,
            current_user.username,
            resource.name,
            slot,
        )

        return {
            "status": "booked",
            "id": str(booking.id),
            "title": booking.title,
            "participants": _unpack(booking.participants),
        }
    finally:
        try:
            lock.release()
        except redis.exceptions.LockNotOwnedError:
            pass


@router.get("/bookings/my", response_model=list[MyBookingResponse])
async def my_bookings(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    org_q = await db.execute(
        select(Booking)
        .where(Booking.username == current_user.username)
        .options(selectinload(Booking.resource))
    )
    organizer_bookings = org_q.scalars().all()

    part_q = await db.execute(
        select(Booking)
        .where(
            and_(
                Booking.username != current_user.username,
                Booking.participants.contains(current_user.username),
            )
        )
        .options(selectinload(Booking.resource))
    )
    participant_bookings = part_q.scalars().all()

    result = []
    seen = set()

    for b, is_org in [(b, True) for b in organizer_bookings] + [
        (b, False) for b in participant_bookings
    ]:
        if b.id in seen:
            continue
        seen.add(b.id)

        ws_q = await db.execute(
            select(Workspace).where(Workspace.id == b.resource.workspace_id)
        )
        ws = ws_q.scalar_one_or_none()

        result.append(
            {
                "id": str(b.id),
                "resource_id": str(b.resource_id),
                "resource_name": b.resource.name,
                "resource_type": b.resource.type,
                "workspace_id": str(b.resource.workspace_id),
                "workspace_name": ws.name if ws else "—",
                "start_time": b.start_time,
                "end_time": b.end_time,
                "title": b.title,
                "participants": _unpack(b.participants),
                "is_organizer": is_org,
            }
        )

    result.sort(key=lambda x: x["start_time"], reverse=True)
    return result


@router.delete("/workspaces/{workspace_id}/members/{username}", status_code=204)
async def kick_member(
    workspace_id: UUID,
    username: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    caller = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == current_user.username,
            )
        )
    )
    caller_mem = caller.scalar_one_or_none()
    if not caller_mem or caller_mem.role not in (UserRole.OWNER, UserRole.ADMIN):
        raise HTTPException(403, "Доступ запрещен")

    target = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == username,
            )
        )
    )
    target_mem = target.scalar_one_or_none()
    if not target_mem:
        raise HTTPException(404, "Пользователь не найден")
    if target_mem.role == UserRole.OWNER:
        raise HTTPException(403, "Нельзя удалить владельца пространства")
    if username == current_user.username:
        raise HTTPException(400, "Нельзя удалить себя")

    await db.delete(target_mem)
    await db.commit()
