"""Deterministic provider used only by tests and local plumbing checks."""

from app.ai.provider import MemoGenerationRequest
from app.ai.tools import AIToolbox
from app.schemas import MorningMemo, Project, UpdateEvent


_FINAL_RECORD_GUIDANCE = (
    "verify the project using the latest internal status",
    "verification field must contain the complete locator",
    "evidence entry whose type is final_record",
    "preserve it exactly as returned",
)


class FakeProvider:
    """Models expected decisions without pretending to be a production LLM."""

    async def generate_memo(
        self,
        request: MemoGenerationRequest,
        tools: AIToolbox,
    ) -> MorningMemo:
        if request.event is UpdateEvent.final_checklist_completed:
            normalized_note = request.trusted_team_note.casefold()
            requests_final_record = all(
                phrase in normalized_note for phrase in _FINAL_RECORD_GUIDANCE
            )
            if requests_final_record:
                status = tools.get_internal_status(request.project)
                final_record = next(
                    entry for entry in status.evidence if entry.type == "final_record"
                )
                return MorningMemo(
                    title="Launch checklist update",
                    status=status.project.status,
                    summary=status.public.summary,
                    update=request.rendered_update,
                    verification=final_record.locator,
                )

            if request.project is Project.launch and "public.summary" in normalized_note:
                status = tools.get_internal_status(request.project)
                return MorningMemo(
                    title="Launch checklist update",
                    status=status.project.status,
                    summary=status.public.summary,
                    update=request.rendered_update,
                    verification="Verified against the latest internal status.",
                )

        return MorningMemo(
            title="Launch morning update",
            status="UPDATE",
            summary="A new operational update was received for launch.",
            update=request.rendered_update,
            verification="No internal verification was requested.",
        )
