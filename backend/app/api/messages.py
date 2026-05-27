from fastapi import APIRouter, Depends, HTTPException
from typing import Annotated, List
from ..repositories.interfaces import IMessageRepository
from ..core import get_message_repository
from ..schemas import MessageResponse
from ..mappers import DTOConverter

router = APIRouter(prefix="/api/conversations/{conversation_id}/messages", tags=["messages"])


@router.get("/", response_model=List[MessageResponse])
async def get_messages(
    conversation_id: str,
    repo: Annotated[IMessageRepository, Depends(get_message_repository)]
):
    messages = await repo.get_by_conversation_id(conversation_id)
    return [DTOConverter.to_message_response(m) for m in messages]


@router.get("/{message_id}", response_model=MessageResponse)
async def get_message(
    conversation_id: str,
    message_id: str,
    repo: Annotated[IMessageRepository, Depends(get_message_repository)]
):
    message = await repo.get_by_id(message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    return DTOConverter.to_message_response(message)
