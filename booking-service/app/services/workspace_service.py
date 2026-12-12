import secrets
from collections.abc import Sequence
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.booking_models import (
    Resource,
    ResourceType,
    UserRole,
    Workspace,
    WorkspaceMember,
)


async def get_user_workspaces_service(
    db: AsyncSession,
    username: str,
) -> Sequence[Workspace]:
    res = await db.execute(
        select(Workspace)
        .join(WorkspaceMember)
        .where(WorkspaceMember.username == username)
        .options(selectinload(Workspace.members))
    )
    return res.scalars().unique().all()


async def get_workspace_details_service(
    db: AsyncSession,
    workspace_id: UUID,
    username: str,
) -> Workspace:
    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == username,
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

    return workspace


async def create_workspace_service(
    db: AsyncSession,
    name: str,
    username: str,
    email: str,
) -> dict:
    invite_code = secrets.token_hex(4).upper()

    workspace = Workspace(
        name=name,
        invite_code=invite_code,
        owner_id=username,
    )
    db.add(workspace)
    await db.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username=username,
        user_email=email,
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


async def join_workspace_service(
    db: AsyncSession,
    invite_code: str,
    username: str,
    email: str,
) -> Workspace:
    code = invite_code.strip().upper()

    res = await db.execute(select(Workspace).where(Workspace.invite_code == code))
    workspace = res.scalar_one_or_none()

    if not workspace:
        raise HTTPException(404, "Недействительный код")

    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.username == username,
            )
        )
    )
    if check.scalar_one_or_none():
        raise HTTPException(400, "Вы уже участвуете в этом пространстве")

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username=username,
        user_email=email,
        role=UserRole.EMPLOYEE,
    )
    db.add(member)
    await db.commit()

    return workspace


async def add_resource_service(
    db: AsyncSession,
    workspace_id: UUID,
    username: str,
    name: str,
    resource_type: ResourceType,
) -> Resource:
    res = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == username,
            )
        )
    )
    mem = res.scalar_one_or_none()

    if not mem or mem.role not in (UserRole.OWNER, UserRole.ADMIN):
        raise HTTPException(403, "Доступ запрещен")

    resource = Resource(
        workspace_id=workspace_id,
        name=name,
        type=resource_type,
    )
    db.add(resource)
    await db.commit()
    await db.refresh(resource)

    return resource


async def get_workspace_members_service(
    db: AsyncSession,
    workspace_id: UUID,
    username: str,
) -> Sequence[WorkspaceMember]:
    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == username,
            )
        )
    )
    if not check.scalar_one_or_none():
        raise HTTPException(403, "Вы не участник этого пространства")

    res = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id)
    )
    members = res.scalars().all()

    return members


async def get_workspace_status_service(
    db: AsyncSession,
    workspace_id: UUID,
    username: str,
) -> Sequence[Resource]:
    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == username,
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
    return res.scalars().all()


async def kick_member_service(
    db: AsyncSession,
    workspace_id: UUID,
    username: str,
    current_username: str,
) -> None:
    caller = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.username == current_username,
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

    if username == current_username:
        raise HTTPException(400, "Нельзя удалить себя")

    await db.delete(target_mem)
    await db.commit()
