from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import List, Optional
import uuid
from ..models import Task, TaskStatus
from .interfaces import ITaskRepository


class TaskRepository(ITaskRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, task_id: str) -> Optional[Task]:
        result = await self.db.execute(
            select(Task).where(Task.id == task_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_user_id(
        self, user_id: str, status: Optional[TaskStatus] = None
    ) -> List[Task]:
        filters = [Task.user_id == user_id]
        if status is not None:
            filters.append(Task.status == status)
        
        query = select(Task).where(and_(*filters)).order_by(Task.priority.desc(), Task.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def create(self, task: Task) -> Task:
        if not task.id:
            task.id = str(uuid.uuid4())
        self.db.add(task)
        await self.db.commit()
        await self.db.refresh(task)
        return task
    
    async def update(self, task: Task) -> Task:
        await self.db.commit()
        await self.db.refresh(task)
        return task
