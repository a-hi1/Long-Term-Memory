from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ChatRequest(BaseModel):
    message: str = Field(..., description="User message content")
    conversation_id: Optional[str] = Field(None, description="Conversation ID (optional)")
    user_id: str = Field(default="demo_user", description="User ID")


class ChatMessage(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class StreamEvent(BaseModel):
    type: str = Field(..., description="Event type (delta, message, done, error)")
    content: Optional[str] = Field(None, description="Content for delta or message event")
    conversation_id: Optional[str] = Field(None, description="Conversation ID")
    message_id: Optional[str] = Field(None, description="Message ID")
    done: bool = Field(False, description="Stream complete flag")


class ChatResponse(BaseModel):
    message_id: str
    content: str
    conversation_id: str
    
    class Config:
        from_attributes = True
