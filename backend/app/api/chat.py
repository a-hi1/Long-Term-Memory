from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from typing import Annotated
import json
from ..services.interfaces import IChatApplicationService
from ..core import get_chat_application_service
from ..schemas import ChatRequest

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    chat_app_service: Annotated[IChatApplicationService, Depends(get_chat_application_service)]
):
    try:
        async def generate():
            async for result in chat_app_service.process_chat_stream(
                user_id=request.user_id,
                message=request.message,
                conversation_id=request.conversation_id
            ):
                event_data = {
                    "type": result.type,
                    "content": result.content,
                    "conversation_id": result.conversation_id,
                    "message_id": result.message_id,
                    "done": result.done,
                }
                if result.debug_info:
                    event_data["debug_info"] = result.debug_info
                yield f"data: {json.dumps(event_data)}\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")
