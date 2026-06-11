import secrets
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from redis import Redis
from fastapi import HTTPException, status

from app.models.booking import Workspace, WorkspaceMember, Resource, Booking, UserRole, ResourceType
from app.tasks import send_booking_notification_task

class BookingService:
    
    @staticmethod
    async def create_workspace(db: AsyncSession, name: str, user_id: UUID, user_email: str) -> Workspace:
        invite_code = secrets.token_hex(4).upper()  
        
        workspace = Workspace(name=name, invite_code=invite_code)
        db.add(workspace)
        await db.flush()  
        
        member = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user_id,
            user_email=user_email,
            role=UserRole.OWNER
        )
        db.add(member)
        await db.commit()
        await db.refresh(workspace)
        return workspace

    @staticmethod
    async def join_workspace_by_invite(db: AsyncSession, invite_code: str, user_id: UUID, user_email: str) -> dict:
        query = await db.execute(select(Workspace).where(Workspace.invite_code == invite_code))
        workspace = query.scalar_one_or_none()
        if not workspace:
            raise HTTPException(status_code=404, detail="Неверный инвайт-код")
            
        check_query = await db.execute(select(WorkspaceMember).where(
            and_(WorkspaceMember.workspace_id == workspace.id, WorkspaceMember.user_id == user_id)
        ))
        if check_query.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Вы уже являетесь участником этого офиса")
            
        member = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user_id,
            user_email=user_email,
            role=UserRole.EMPLOYEE
        )
        db.add(member)
        await db.commit()
        return {"status": "joined", "workspace_name": workspace.name, "workspace_id": workspace.id}

    @staticmethod
    async def add_resource(db: AsyncSession, workspace_id: UUID, name: str, res_type: ResourceType, user_id: UUID) -> Resource:
        member_query = await db.execute(select(WorkspaceMember).where(
            and_(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id)
        ))
        member = member_query.scalar_one_or_none()
        if not member or member.role not in [UserRole.OWNER, UserRole.ADMIN]:
            raise HTTPException(status_code=403, detail="Только владелец или админ могут добавлять ресурсы")
            
        resource = Resource(workspace_id=workspace_id, name=name, type=res_type)
        db.add(resource)
        await db.commit()
        await db.refresh(resource)
        return resource

    @staticmethod
    async def get_workspace_resources_status(db: AsyncSession, workspace_id: UUID, user_id: UUID) -> list:
        member_query = await db.execute(select(WorkspaceMember).where(
            and_(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id)
        ))
        if not member_query.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="У вас нет доступа к этому офисному пространству")
            
        query = select(Resource).where(Resource.workspace_id == workspace_id)
        result = await db.execute(query)
        resources = result.scalars().all()
        
        response_data = []
        for r in resources:
            bookings_query = await db.execute(select(Booking).where(Booking.resource_id == r.id))
            bookings = bookings_query.scalars().all()
            
            response_data.append({
                "resource_id": r.id,
                "name": r.name,
                "type": r.type,
                "bookings": [
                    {
                        "booking_id": b.id,
                        "start_time": b.start_time,
                        "end_time": b.end_time,
                        "created_by_user": b.user_id,
                        "created_by_email": b.user_email
                    } for b in bookings
                ]
            })
        return response_data

    @staticmethod
    async def create_booking(db: AsyncSession, redis_client: Redis, user: dict, resource_id: UUID, start_time: datetime, end_time: datetime) -> dict:
        if start_time >= end_time:
            raise HTTPException(status_code=400, detail="Время начала не может быть больше или равно времени окончания")

        res_query = await db.execute(select(Resource).where(Resource.id == resource_id))
        resource = res_query.scalar_one_or_none()
        if not resource:
            raise HTTPException(status_code=404, detail="Указанный ресурс не найден")

        mem_query = await db.execute(select(WorkspaceMember).where(
            and_(WorkspaceMember.workspace_id == resource.workspace_id, WorkspaceMember.user_id == user["id"])
        ))
        if not mem_query.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Вы должны вступить в офис, прежде чем бронировать его ресурсы")

        lock_key = f"lock:resource:{resource.id}:{start_time.strftime('%Y%m%d%H%M')}"
        lock = redis_client.lock(lock_key, timeout=5)  
        
        if not lock.acquire(blocking=False):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Этот временной слот для ресурса прямо сейчас оформляется другим пользователем. Повторите попытку."
            )
            
        try:
            overlap_query = await db.execute(select(Booking).where(
                and_(
                    Booking.resource_id == resource_id,
                    Booking.start_time < end_time,
                    Booking.end_time > start_time
                )
            ))
            if overlap_query.scalar_one_or_none():
                raise HTTPException(status_code=400, detail="Этот временной интервал уже занят")

            new_booking = Booking(
                resource_id=resource_id,
                user_id=user["id"],
                user_email=user["email"],
                start_time=start_time,
                end_time=end_time
            )
            db.add(new_booking)
            await db.commit()
            await db.refresh(new_booking)

            emails_query = await db.execute(
                select(WorkspaceMember.user_email).where(WorkspaceMember.workspace_id == resource.workspace_id)
            )
            workspace_emails = list(emails_query.scalars().all())
            
            send_booking_notification_task.delay(
                recipients=workspace_emails,
                creator_email=user["email"],
                resource_name=resource.name,
                time_slot=f"{start_time.strftime('%Y-%m-%d %H:%M')} - {end_time.strftime('%H:%M')}"
            )

            return {"status": "success", "booking_id": new_booking.id}
            
        finally:
            lock.release()