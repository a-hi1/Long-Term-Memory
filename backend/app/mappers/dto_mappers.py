
from typing import List, Dict, Any
from ..models import User, Conversation, Message, MessageRole, Memory, PersonaProfile
from ..schemas.user import UserResponse
from ..schemas.conversation import ConversationResponse
from ..schemas.message import MessageResponse
from ..schemas.retrieval import RetrievedMemory
from ..schemas.context_builder import ContextMemory
from ..schemas.persona import (
    PersonaResponse,
    PersonaPreferences,
    PersonaTechnicalDirection,
    PersonaCurrentProject,
    PersonaLongTermGoals,
    PersonaWorkHabits,
    PersonaActiveTasks
)


class DTOConverter:
    @staticmethod
    def to_user_response(user):
        return UserResponse(
            id=user.id,
            email=user.email,
            created_at=user.created_at,
            updated_at=user.updated_at
        )

    @staticmethod
    def to_conversation_response(conversation, include_messages=False):
        messages = []
        if include_messages and conversation.messages:
            messages = [DTOConverter.to_message_response(msg) for msg in conversation.messages]

        return ConversationResponse(
            id=conversation.id,
            user_id=conversation.user_id,
            title=conversation.title,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            messages=messages
        )

    @staticmethod
    def to_message_response(message):
        return MessageResponse(
            id=message.id,
            conversation_id=message.conversation_id,
            role=message.role,
            content=message.content,
            created_at=message.created_at
        )

    @staticmethod
    def to_chat_history(messages):
        return [
            {
                "role": msg.role.value,
                "content": msg.content
            }
            for msg in messages
        ]

    @staticmethod
    def to_retrieved_memory(memory):
        return RetrievedMemory(
            id=memory.id,
            user_id=memory.user_id,
            title=memory.title,
            content=memory.content,
            memory_type=memory.memory_type,
            category=memory.category,
            status=memory.status,
            importance=memory.importance,
            confidence=memory.confidence,
            usage_count=memory.usage_count,
            created_at=memory.created_at,
            updated_at=memory.updated_at,
            scores=None
        )

    @staticmethod
    def to_context_memory(memory):
        return ContextMemory(
            id=memory.id,
            title=memory.title,
            content=memory.content,
            memory_type=memory.memory_type,
            category=memory.category,
            importance=memory.importance,
            confidence=memory.confidence,
            status=memory.status,
            created_at=memory.created_at,
            source=f"conversation:{memory.conversation_id}" if memory.conversation_id else None
        )

    @staticmethod
    def to_persona_response(profile):
        technical_direction = None
        current_project = None
        active_tasks = None

        if profile.work_style:
            if "technical_direction" in profile.work_style:
                try:
                    technical_direction = PersonaTechnicalDirection(**profile.work_style["technical_direction"])
                except Exception:
                    pass

            if "current_project" in profile.work_style:
                try:
                    current_project = PersonaCurrentProject(**profile.work_style["current_project"])
                except Exception:
                    pass

            if "active_tasks" in profile.work_style:
                try:
                    active_tasks = PersonaActiveTasks(**profile.work_style["active_tasks"])
                except Exception:
                    pass

        persona_preferences = None
        if profile.preferences:
            try:
                persona_preferences = PersonaPreferences(**profile.preferences)
            except Exception:
                pass

        persona_goals = None
        if profile.goals:
            try:
                persona_goals = PersonaLongTermGoals(**profile.goals)
            except Exception:
                pass

        persona_work_habits = None
        if profile.work_style:
            try:
                work_style_data = {k: v for k, v in profile.work_style.items() if k not in ["technical_direction", "current_project", "active_tasks"]}
                persona_work_habits = PersonaWorkHabits(**work_style_data) if work_style_data else None
            except Exception:
                pass

        return PersonaResponse(
            id=profile.id,
            user_id=profile.user_id,
            name=profile.name,
            bio=profile.bio,
            preferences=persona_preferences,
            skills=profile.skills or [],
            goals=persona_goals,
            communication_style=profile.communication_style,
            work_style=persona_work_habits,
            technical_direction=technical_direction,
            current_project=current_project,
            active_tasks=active_tasks,
            last_updated=profile.last_updated,
            update_count=profile.update_count,
            created_at=profile.created_at,
            updated_at=profile.updated_at
        )

