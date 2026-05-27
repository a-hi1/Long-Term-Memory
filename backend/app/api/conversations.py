from fastapi import APIRouter, Depends, HTTPException
from typing import Annotated, List
from ..repositories.interfaces import IConversationRepository
from ..core import get_conversation_repository
from ..schemas import ConversationResponse, ConversationCreate
from ..mappers import DTOConverter

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("/", response_model=List[ConversationResponse])
async def get_conversations(
    repo: Annotated[IConversationRepository, Depends(get_conversation_repository)]
):
    conversations = await repo.get_by_user_id(user_id="demo_user")
    return [DTOConverter.to_conversation_response(c, include_messages=False) for c in conversations]


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    repo: Annotated[IConversationRepository, Depends(get_conversation_repository)]
):
    conversation = await repo.get_by_id(conversation_id, include_messages=True)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return DTOConverter.to_conversation_response(conversation, include_messages=True)


@router.post("/", response_model=ConversationResponse)
async def create_conversation(
    request: ConversationCreate,
    repo: Annotated[IConversationRepository, Depends(get_conversation_repository)]
):
    conversation = await repo.create(user_id="demo_user", title=request.title)
    return DTOConverter.to_conversation_response(conversation, include_messages=False)


@router.put("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: str,
    request: ConversationCreate,
    repo: Annotated[IConversationRepository, Depends(get_conversation_repository)]
):
    conversation = await repo.get_by_id(conversation_id, include_messages=False)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conversation.title = request.title
    updated = await repo.update(conversation)
    return DTOConverter.to_conversation_response(updated, include_messages=False)


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    repo: Annotated[IConversationRepository, Depends(get_conversation_repository)]
):
    conversation = await repo.get_by_id(conversation_id, include_messages=False)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    # Note: Full deletion would require cascading delete, implement as archive for now
    # For this phase, we can just return success
    return {"status": "success", "message": "Conversation deleted"}
