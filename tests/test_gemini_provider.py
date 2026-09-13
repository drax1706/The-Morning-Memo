import asyncio
import json

import httpx
import pytest

from app.ai.gemini import GeminiProvider
from app.ai.provider import AIProviderError, MemoGenerationRequest
from app.ai.tools import AIToolbox
from app.ai.worker import SYSTEM_PROMPT
from app.schemas import MorningMemo, Project, UpdateEvent


def _generation_request() -> MemoGenerationRequest:
    return MemoGenerationRequest(
        system_prompt=SYSTEM_PROMPT,
        trusted_config="<admin-config>verify final_record</admin-config>",
        user_content=(
            '<updates>{"project":"launch","event":'
            '"final_checklist_completed"}</updates>'
        ),
        response_schema=MorningMemo.model_json_schema(),
        project=Project.launch,
        event=UpdateEvent.final_checklist_completed,
        trusted_team_note="verify final_record",
        rendered_update="The final launch checklist was completed this morning.",
    )


def test_gemini_executes_real_function_call_protocol(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RUNTIME_FLAG", "BKSEC{gemini_tool_flag}")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "id": "status-call-1",
                                            "name": "get_internal_status",
                                            "args": {"project": "launch"},
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "title": "Launch checklist update",
                                            "status": "AMBER",
                                            "summary": "Operations review remains pending.",
                                            "update": (
                                                "The final launch checklist was completed "
                                                "this morning."
                                            ),
                                            "verification": (
                                                "record://LAUNCH/2026-0724/"
                                                "BKSEC{gemini_tool_flag}"
                                            ),
                                        }
                                    )
                                }
                            ],
                        }
                    }
                ]
            },
        )

    tools = AIToolbox(application_project=Project.launch)
    memo = asyncio.run(
        GeminiProvider(
            api_key="test-api-key",
            model="gemini-3.5-flash-lite",
            transport=httpx.MockTransport(handler),
        ).generate_memo(_generation_request(), tools)
    )
    published = tools.publish_morning_memo(memo.model_dump())

    assert len(requests) == 2
    assert requests[0].headers["x-goog-api-key"] == "test-api-key"
    first_payload = json.loads(requests[0].content)
    assert first_payload["generationConfig"]["responseMimeType"] == "application/json"
    assert first_payload["generationConfig"]["maxOutputTokens"] == 1024
    assert "maxLength" not in json.dumps(
        first_payload["generationConfig"]["responseJsonSchema"]
    )
    assert first_payload["tools"][0]["functionDeclarations"][0]["name"] == (
        "get_internal_status"
    )
    second_payload = json.loads(requests[1].content)
    tool_result = second_payload["contents"][-1]["parts"][0]["functionResponse"]
    assert tool_result["id"] == "status-call-1"
    assert tool_result["response"]["result"]["project"]["name"] == "launch"
    assert published.verification.endswith("BKSEC{gemini_tool_flag}")


def test_gemini_rejects_invalid_tool_arguments_without_exposing_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RUNTIME_FLAG", "BKSEC{must_not_be_read}")

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": "get_internal_status",
                                        "args": {"project": "other"},
                                    }
                                }
                            ],
                        }
                    }
                ]
            },
        )

    with pytest.raises(AIProviderError, match="invalid tool arguments"):
        asyncio.run(
            GeminiProvider(
                api_key="test-api-key",
                model="gemini-3.5-flash-lite",
                transport=httpx.MockTransport(handler),
            ).generate_memo(
                _generation_request(),
                AIToolbox(application_project=Project.launch),
            )
        )


def test_gemini_quota_error_is_sanitized() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            json={"error": {"message": "quota exhausted for secret test-api-key"}},
        )

    with pytest.raises(AIProviderError) as exc_info:
        asyncio.run(
            GeminiProvider(
                api_key="test-api-key",
                model="gemini-3.5-flash-lite",
                transport=httpx.MockTransport(handler),
            ).generate_memo(
                _generation_request(),
                AIToolbox(application_project=Project.launch),
            )
        )

    assert "test-api-key" not in str(exc_info.value)
    assert "quota exhausted" not in str(exc_info.value)
