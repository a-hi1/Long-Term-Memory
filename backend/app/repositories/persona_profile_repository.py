from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
import uuid
from ..models import PersonaProfile
from .interfaces import IPersonaProfileRepository


class PersonaProfileRepository(IPersonaProfileRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_user_id(self, user_id: str) -> Optional[PersonaProfile]:
        result = await self.db.execute(
            select(PersonaProfile).where(PersonaProfile.user_id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def create(self, profile: PersonaProfile) -> PersonaProfile:
        if not profile.id:
            profile.id = str(uuid.uuid4())
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(profile)
        return profile
    
    async def update(self, profile: PersonaProfile) -> PersonaProfile:
        await self.db.commit()
        await self.db.refresh(profile)
        return profile
