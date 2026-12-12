import secrets
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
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
        raise ForbiddenError("Вы не участник этого пространства")

    res = await db.execute(
        select(Workspace)
        .where(Workspace.id == workspace_id)
        .options(selectinload(Workspace.members))
    )
    workspace = res.scalar_one_or_none()

    if not workspace:
        raise NotFoundError("Пространство не найдено")

    return workspace


async def create_workspace_service(
    db: AsyncSession,
    name: str,
    username: str,
    email: str,
) -> Workspace:
    workspace = Workspace(
        name=name,
        invite_code=secrets.token_hex(8).upper(),
        owner_id=username,
    )

    try:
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

        return workspace

    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "Не удалось создать пространство из-за конфликта данных"
        ) from exc

    except Exception:
        await db.rollback()
        raise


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
        raise NotFoundError("Недействительный код")

    check = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.username == username,
            )
        )
    )

    if check.scalar_one_or_none():
        raise ConflictError("Вы уже участвуете в этом пространстве")

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username=username,
        user_email=email,
        role=UserRole.EMPLOYEE,
    )

    try:
        db.add(member)
        await db.commit()

    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("Вы уже участвуете в этом пространстве") from exc

    except Exception:
        await db.rollback()
        raise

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
        raise ForbiddenError("Доступ запрещен")

    resource = Resource(
        workspace_id=workspace_id,
        name=name,
        type=resource_type,
    )

    try:
        db.add(resource)
        await db.commit()
        await db.refresh(resource)

        return resource

    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("Не удалось создать ресурс из-за конфликта данных") from exc

    except Exception:
        await db.rollback()
        raise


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
        raise ForbiddenError("Вы не участник этого пространства")

    res = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id)
    )

    return res.scalars().all()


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
        raise ForbiddenError("Вы не участник этого пространства")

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
        raise ForbiddenError("Доступ запрещен")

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
        raise NotFoundError("Пользователь не найден")

    if target_mem.role == UserRole.OWNER:
        raise ForbiddenError("Нельзя удалить владельца пространства")

    if username == current_username:
        raise BadRequestError("Нельзя удалить себя")

    try:
        await db.delete(target_mem)
        await db.commit()

    except Exception:
        await db.rollback()
        raise
