
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta, timezone
from .interfaces import (
    IPersonaService,
    ILLMService
)
from .prompt_service import PromptService
from ..repositories.interfaces import (
    IPersonaProfileRepository,
    IMemoryRepository,
    ITaskRepository,
    ISummaryRepository,
    IConversationRepository,
    IMessageRepository
)
from ..models import PersonaProfile, Memory, Task, Summary, SummaryType, TaskStatus
from ..schemas import (
    PersonaResponse,
    PersonaUpdate,
    ReflectionResult,
    ContinuityCheck,
    PersonaPreferences,
    PersonaTechnicalDirection,
    PersonaCurrentProject,
    PersonaLongTermGoals,
    PersonaWorkHabits,
    PersonaActiveTasks
)
from ..mappers import DTOConverter

logger = logging.getLogger(__name__)


class PersonaService(IPersonaService):
    """Service for managing user persona profiles."""

    def __init__(
        self,
        persona_repo,
        memory_repo,
        task_repo,
        summary_repo,
        conversation_repo,
        message_repo,
        llm_service,
        prompt_service: PromptService
    ):
        self.persona_repo = persona_repo
        self.memory_repo = memory_repo
        self.task_repo = task_repo
        self.summary_repo = summary_repo
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo
        self.llm_service = llm_service
        self.prompt_service = prompt_service

        self.refresh_threshold_hours = 24

    async def get_persona(self, user_id):
        profile = await self.persona_repo.get_by_user_id(user_id)
        if not profile:
            return None
        return DTOConverter.to_persona_response(profile)

    async def update_persona(self, user_id, persona_update):
        profile = await self.persona_repo.get_by_user_id(user_id)
        if not profile:
            profile = PersonaProfile(user_id=user_id)

        if persona_update.name is not None:
            profile.name = persona_update.name
        if persona_update.bio is not None:
            profile.bio = persona_update.bio
        if persona_update.preferences is not None:
            profile.preferences = persona_update.preferences.model_dump()
        if persona_update.skills is not None:
            profile.skills = persona_update.skills
        if persona_update.goals is not None:
            profile.goals = persona_update.goals.model_dump()
        if persona_update.communication_style is not None:
            profile.communication_style = persona_update.communication_style
        if persona_update.work_style is not None:
            profile.work_style = persona_update.work_style.model_dump()

        extended_data = {}
        if persona_update.technical_direction is not None:
            extended_data["technical_direction"] = persona_update.technical_direction.model_dump()
        if persona_update.current_project is not None:
            extended_data["current_project"] = persona_update.current_project.model_dump()
        if persona_update.active_tasks is not None:
            extended_data["active_tasks"] = persona_update.active_tasks.model_dump()
        if extended_data:
            if not profile.work_style:
                profile.work_style = {}
            profile.work_style.update(extended_data)

        profile.update_count += 1
        profile.last_updated = datetime.now(timezone.utc)

        if not profile.id:
            profile = await self.persona_repo.create(profile)
        else:
            profile = await self.persona_repo.update(profile)

        return DTOConverter.to_persona_response(profile)

    async def refresh_persona(self, user_id, force=False):
        profile = await self.persona_repo.get_by_user_id(user_id)

        should_refresh = force
        if not should_refresh and profile:
            if profile.last_updated:
                time_since_update = datetime.now(timezone.utc) - profile.last_updated
                should_refresh = time_since_update > timedelta(hours=self.refresh_threshold_hours)
            else:
                should_refresh = True

        if not should_refresh and profile:
            return DTOConverter.to_persona_response(profile)

        reflection_result = await self.reflect_on_memories(user_id)

        if reflection_result.confidence_score >= 0.5:
            return await self.update_persona(user_id, reflection_result.persona_updates)

        if profile:
            return DTOConverter.to_persona_response(profile)

        empty_profile = PersonaProfile(user_id=user_id)
        created = await self.persona_repo.create(empty_profile)
        return DTOConverter.to_persona_response(created)

    async def reflect_on_memories(self, user_id, recent_memories=None):
        if recent_memories:
            memories = []
            for memory_id in recent_memories:
                memory = await self.memory_repo.get_by_id(memory_id)
                if memory and memory.user_id == user_id:
                    memories.append(memory)
        else:
            memories = await self.memory_repo.get_by_user_id(user_id, limit=50)

        memories_text = self._format_memories_for_prompt(memories)
        existing_persona = await self.get_persona(user_id)
        existing_persona_text = self._format_persona_for_prompt(existing_persona)

        reflection_prompt = await self.prompt_service.get_prompt("persona_reflection")
        prompt = reflection_prompt.replace("{{existing_persona}}", existing_persona_text)
        prompt = prompt.replace("{{recent_memories}}", memories_text)

        try:
            llm_response = await self.llm_service.chat_json([{"role": "user", "content": prompt}])
            reflection_result = self._parse_reflection_response(llm_response)
            return reflection_result
        except Exception as e:
            logger.error(f"Failed to reflect on memories: {e}", exc_info=True)
            return ReflectionResult(
                persona_updates=PersonaUpdate(),
                summary="Failed to generate reflection",
                key_insights=[],
                confidence_score=0.0
            )

    async def check_work_continuity(self, user_id):
        in_progress_tasks = await self.task_repo.get_by_user_id(user_id, TaskStatus.IN_PROGRESS)
        blocked_tasks = await self.task_repo.get_by_user_id(user_id, TaskStatus.BLOCKED)

        has_in_progress_tasks = len(in_progress_tasks) > 0 or len(blocked_tasks) > 0

        last_activity = None
        all_tasks = in_progress_tasks + blocked_tasks
        if all_tasks:
            all_tasks.sort(key=lambda t: t.updated_at or t.created_at, reverse=True)
            last_activity = all_tasks[0].updated_at or all_tasks[0].created_at

        suggested_continuation = None
        if has_in_progress_tasks:
            task_titles = [t.title for t in in_progress_tasks[:3]]
            suggested_continuation = f"继续之前的工作：{', '.join(task_titles)}"

        context_summary = None
        persona = await self.get_persona(user_id)
        if persona and persona.current_project:
            if persona.current_project.project_name:
                context_summary = f"当前项目：{persona.current_project.project_name}"
                if persona.current_project.description:
                    context_summary += f" - {persona.current_project.description[:100]}"

        return ContinuityCheck(
            has_active_project=persona is not None and persona.current_project is not None,
            has_in_progress_tasks=has_in_progress_tasks,
            last_activity=last_activity,
            suggested_continuation=suggested_continuation,
            context_summary=context_summary
        )

    async def check_project_continuity(self, user_id):
        persona = await self.get_persona(user_id)

        has_active_project = persona is not None and persona.current_project is not None

        in_progress_tasks = await self.task_repo.get_by_user_id(user_id, TaskStatus.IN_PROGRESS)
        has_in_progress_tasks = len(in_progress_tasks) > 0

        last_activity = None
        if has_in_progress_tasks:
            in_progress_tasks.sort(key=lambda t: t.updated_at or t.created_at, reverse=True)
            last_activity = in_progress_tasks[0].updated_at or in_progress_tasks[0].created_at

        suggested_continuation = None
        if has_active_project and persona and persona.current_project:
            suggested_continuation = f"继续{persona.current_project.project_name}项目"
            if persona.current_project.current_tasks:
                suggested_continuation += f"，当前任务：{persona.current_project.current_tasks[0]}"

        context_summary = None
        if persona and persona.current_project:
            project = persona.current_project
            context_summary = f"项目：{project.project_name}"
            if project.description:
                context_summary += f"\n{project.description}"
            if project.current_tasks:
                context_summary += f"\n待办：{', '.join(project.current_tasks[:3])}"

        return ContinuityCheck(
            has_active_project=has_active_project,
            has_in_progress_tasks=has_in_progress_tasks,
            last_activity=last_activity,
            suggested_continuation=suggested_continuation,
            context_summary=context_summary
        )

    def _format_memories_for_prompt(self, memories):
        if not memories:
            return "暂无记忆"

        lines = []
        for i, memory in enumerate(memories[:30], 1):
            lines.append(f"记忆 {i}:")
            if memory.title:
                lines.append(f"标题: {memory.title}")
            lines.append(f"内容: {memory.content}")
            lines.append(f"类型: {memory.memory_type.value}")
            lines.append(f"重要性: {memory.importance:.2f}")
            lines.append(f"创建时间: {memory.created_at}")
            lines.append("---")

        return "\n".join(lines)

    def _format_persona_for_prompt(self, persona):
        if not persona:
            return "暂无用户画像"

        lines = []
        if persona.name:
            lines.append(f"姓名: {persona.name}")
        if persona.bio:
            lines.append(f"简介: {persona.bio}")
        if persona.skills:
            lines.append(f"技能: {', '.join(persona.skills)}")
        if persona.preferences:
            lines.append(f"偏好: {str(persona.preferences.model_dump())}")

        return "\n".join(lines) if lines else "暂无用户画像"

    def _parse_reflection_response(self, llm_response):
        try:
            persona_updates_data = llm_response.get("persona_updates", {})
            persona_updates = PersonaUpdate(**persona_updates_data)

            return ReflectionResult(
                persona_updates=persona_updates,
                summary=llm_response.get("summary", ""),
                key_insights=llm_response.get("key_insights", []),
                confidence_score=float(llm_response.get("confidence_score", 0.5)),
                suggested_related_memories=llm_response.get("suggested_related_memories", [])
            )
        except Exception as e:
            logger.error(f"Failed to parse reflection response: {e}", exc_info=True)
            return ReflectionResult(
                persona_updates=PersonaUpdate(),
                summary="Failed to parse reflection result",
                key_insights=[],
                confidence_score=0.0
            )

