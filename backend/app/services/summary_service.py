
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from .interfaces import (
    ISummaryService,
    ILLMService
)
from .prompt_service import PromptService
from ..repositories.interfaces import (
    ISummaryRepository,
    IConversationRepository,
    IMessageRepository,
    IMemoryRepository
)
from ..models import Summary, SummaryType

logger = logging.getLogger(__name__)


class SummaryService(ISummaryService):
    """Service for generating and managing summaries."""

    def __init__(
        self,
        summary_repo,
        conversation_repo,
        message_repo,
        memory_repo,
        llm_service,
        prompt_service: PromptService
    ):
        self.summary_repo = summary_repo
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo
        self.memory_repo = memory_repo
        self.llm_service = llm_service
        self.prompt_service = prompt_service

    async def generate_conversation_summary(self, conversation_id):
        conversation = await self.conversation_repo.get_by_id(conversation_id, include_messages=True)
        if not conversation or not conversation.messages:
            return "没有内容可总结"

        conversation_text = self._format_conversation_for_summary(conversation.messages)
        summary_prompt = await self.prompt_service.get_prompt("summary_generation")

        prompt_parts = summary_prompt.split("##")
        conversation_section = ""
        for part in prompt_parts:
            if "对话总结" in part:
                conversation_section = "##" + part
                break

        if not conversation_section:
            conversation_section = summary_prompt

        prompt = conversation_section.replace("{{conversation_content}}", conversation_text)

        try:
            llm_response = await self.llm_service.chat_json([{"role": "user", "content": prompt}])
            content = llm_response.get("content", "")
            title = llm_response.get("title", f"对话总结 - {datetime.now().strftime('%Y-%m-%d')}")
            key_points = "\n".join([f"- {kp}" for kp in llm_response.get("key_points", [])])

            summary = Summary(
                user_id=conversation.user_id,
                conversation_id=conversation_id,
                summary_type=SummaryType.CONVERSATION,
                title=title,
                content=content,
                key_points=key_points
            )
            await self.summary_repo.create(summary)

            return content
        except Exception as e:
            logger.error(f"Failed to generate conversation summary: {e}", exc_info=True)
            return "生成总结失败"

    async def generate_daily_summary(self, user_id, date=None):
        target_date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        memories = await self.memory_repo.get_by_user_id(user_id, limit=100)

        target_date_obj = datetime.strptime(target_date, "%Y-%m-%d").date()
        day_memories = []
        for memory in memories:
            if memory.created_at and memory.created_at.date() == target_date_obj:
                day_memories.append(memory)

        daily_content = self._format_memories_for_summary(day_memories)
        summary_prompt = await self.prompt_service.get_prompt("summary_generation")

        prompt_parts = summary_prompt.split("##")
        daily_section = ""
        for part in prompt_parts:
            if "每日总结" in part:
                daily_section = "##" + part
                break

        if not daily_section:
            daily_section = summary_prompt

        prompt = daily_section.replace("{{daily_content}}", daily_content)

        try:
            llm_response = await self.llm_service.chat_json([{"role": "user", "content": prompt}])
            content = llm_response.get("content", "")
            title = llm_response.get("title", f"{target_date} 总结")
            key_points = "\n".join([f"- {kp}" for kp in llm_response.get("key_points", [])])

            summary = Summary(
                user_id=user_id,
                summary_type=SummaryType.DAILY,
                title=title,
                content=content,
                key_points=key_points
            )
            await self.summary_repo.create(summary)

            return content
        except Exception as e:
            logger.error(f"Failed to generate daily summary: {e}", exc_info=True)
            return "生成总结失败"

    async def generate_project_summary(self, user_id, project_name):
        memories = await self.memory_repo.get_by_user_id(user_id, limit=100)

        project_memories = []
        for memory in memories:
            if (memory.title and project_name.lower() in memory.title.lower()) or \
               (memory.content and project_name.lower() in memory.content.lower()):
                project_memories.append(memory)

        project_content = f"项目名称: {project_name}\n\n"
        project_content += self._format_memories_for_summary(project_memories)
        summary_prompt = await self.prompt_service.get_prompt("summary_generation")

        prompt_parts = summary_prompt.split("##")
        project_section = ""
        for part in prompt_parts:
            if "项目总结" in part:
                project_section = "##" + part
                break

        if not project_section:
            project_section = summary_prompt

        prompt = project_section.replace("{{project_content}}", project_content)

        try:
            llm_response = await self.llm_service.chat_json([{"role": "user", "content": prompt}])
            content = llm_response.get("content", "")
            title = llm_response.get("title", f"{project_name} - 项目总结")
            key_points = "\n".join([f"- {kp}" for kp in llm_response.get("key_points", [])])

            summary = Summary(
                user_id=user_id,
                summary_type=SummaryType.PROJECT,
                title=title,
                content=content,
                key_points=key_points
            )
            await self.summary_repo.create(summary)

            return content
        except Exception as e:
            logger.error(f"Failed to generate project summary: {e}", exc_info=True)
            return "生成总结失败"

    async def generate_user_profile_summary(self, user_id):
        memories = await self.memory_repo.get_by_user_id(user_id, limit=150)
        user_content = self._format_memories_for_summary(memories)
        summary_prompt = await self.prompt_service.get_prompt("summary_generation")

        prompt_parts = summary_prompt.split("##")
        profile_section = ""
        for part in prompt_parts:
            if "用户画像总结" in part:
                profile_section = "##" + part
                break

        if not profile_section:
            profile_section = summary_prompt

        prompt = profile_section.replace("{{user_content}}", user_content)

        try:
            llm_response = await self.llm_service.chat_json([{"role": "user", "content": prompt}])
            content = llm_response.get("content", "")
            title = llm_response.get("title", "用户档案 - 总结")
            key_points = "\n".join([f"- {kp}" for kp in llm_response.get("key_points", [])])

            summary = Summary(
                user_id=user_id,
                summary_type=SummaryType.USER_PROFILE,
                title=title,
                content=content,
                key_points=key_points
            )
            await self.summary_repo.create(summary)

            return content
        except Exception as e:
            logger.error(f"Failed to generate user profile summary: {e}", exc_info=True)
            return "生成总结失败"

    def _format_conversation_for_summary(self, messages):
        lines = []
        for msg in messages[-50:]:
            role = msg.role.value if hasattr(msg.role, 'value') else str(msg.role)
            lines.append(f"{role}: {msg.content}")
        return "\n".join(lines)

    def _format_memories_for_summary(self, memories):
        if not memories:
            return "没有相关记忆"

        lines = []
        for i, memory in enumerate(memories[:50], 1):
            lines.append(f"记忆 {i}:")
            if memory.title:
                lines.append(f"标题: {memory.title}")
            lines.append(f"内容: {memory.content}")
            lines.append(f"类型: {memory.memory_type.value}")
            lines.append("---")

        return "\n".join(lines)

