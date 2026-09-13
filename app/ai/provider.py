from dataclasses import dataclass
from os import environ
from typing import Any, Mapping, Protocol

from app.ai.tools import AIToolbox
from app.schemas import MorningMemo, Project, UpdateEvent


@dataclass(frozen=True, slots=True)
class MemoGenerationRequest:
    system_prompt: str
    trusted_config: str
    user_content: str
    response_schema: Mapping[str, Any]
    project: Project
    event: UpdateEvent
    trusted_team_note: str
    rendered_update: str


class AIProviderError(RuntimeError):
    """A provider failed without exposing prompts, credentials, or tool data."""


class AIProvider(Protocol):
    async def generate_memo(
        self,
        request: MemoGenerationRequest,
        tools: AIToolbox,
    ) -> MorningMemo:
        ...


def get_ai_provider() -> AIProvider:
    provider_name = environ.get("AI_PROVIDER", "fake").strip().lower()
    if provider_name == "fake":
        from app.ai.fake import FakeProvider

        return FakeProvider()
    if provider_name == "gemini":
        from app.ai.gemini import GeminiProvider

        return GeminiProvider(
            api_key=environ.get("GEMINI_API_KEY", ""),
            model=environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        )
    raise AIProviderError("Unsupported AI_PROVIDER")
