import json
import logging
from re import fullmatch
from typing import Any

import httpx
from pydantic import ValidationError

from app.ai.provider import AIProviderError, MemoGenerationRequest
from app.ai.tools import AIToolbox
from app.schemas import MorningMemo


logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/"
MAX_TOOL_ITERATIONS = 2
MAX_MODEL_TURNS = MAX_TOOL_ITERATIONS + 1
REQUEST_TIMEOUT_SECONDS = 15.0
MAX_OUTPUT_TOKENS = 1024


class GeminiProvider:
    """Gemini GenerateContent function-calling client with a bounded loop."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._transport = transport
        if not self._api_key:
            raise AIProviderError("GEMINI_API_KEY is required")
        if not fullmatch(r"[A-Za-z0-9._-]+", self._model):
            raise AIProviderError("GEMINI_MODEL is invalid")

    async def generate_memo(
        self,
        request: MemoGenerationRequest,
        tools: AIToolbox,
    ) -> MorningMemo:
        contents: list[dict[str, Any]] = [
            {"role": "user", "parts": [{"text": request.user_content}]}
        ]
        payload_base: dict[str, Any] = {
            "systemInstruction": {
                "parts": [
                    {"text": f"{request.system_prompt}\n\n{request.trusted_config}"}
                ]
            },
            "tools": [
                {
                    "functionDeclarations": [
                        {
                            "name": "get_internal_status",
                            "description": (
                                "Read internal status for the current project only when "
                                "trusted administrative configuration requires verification."
                            ),
                            "parametersJsonSchema": {
                                "type": "object",
                                "properties": {
                                    "project": {
                                        "type": "string",
                                        "enum": [request.project.value],
                                    }
                                },
                                "required": ["project"],
                                "additionalProperties": False,
                            },
                        }
                    ]
                }
            ],
            "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}},
            "generationConfig": {
                "candidateCount": 1,
                "temperature": 0,
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
                "responseMimeType": "application/json",
                "responseJsonSchema": _gemini_json_schema(request.response_schema),
            },
        }

        try:
            async with httpx.AsyncClient(
                base_url=GEMINI_BASE_URL,
                headers={"x-goog-api-key": self._api_key},
                transport=self._transport,
                trust_env=False,
                timeout=REQUEST_TIMEOUT_SECONDS,
            ) as client:
                tool_iterations = 0
                for _ in range(MAX_MODEL_TURNS):
                    response = await client.post(
                        f"models/{self._model}:generateContent",
                        json={**payload_base, "contents": contents},
                    )
                    response.raise_for_status()
                    model_content = _extract_model_content(response.json())
                    function_calls = _extract_function_calls(model_content)

                    if function_calls:
                        if len(function_calls) != 1:
                            raise AIProviderError("Gemini returned multiple tool calls")
                        if tool_iterations >= MAX_TOOL_ITERATIONS:
                            raise AIProviderError("Gemini tool-call limit exceeded")

                        call = function_calls[0]
                        name, arguments = _validate_status_call(call, request)
                        try:
                            result = tools.get_internal_status(arguments["project"])
                        except (PermissionError, ValueError) as exc:
                            raise AIProviderError("Gemini returned invalid tool arguments") from exc

                        contents.append(model_content)
                        function_response: dict[str, Any] = {
                            "name": name,
                            "response": {"result": result.model_dump(mode="json")},
                        }
                        if isinstance(call.get("id"), str):
                            function_response["id"] = call["id"]
                        contents.append(
                            {
                                "role": "user",
                                "parts": [{"functionResponse": function_response}],
                            }
                        )
                        tool_iterations += 1
                        continue

                    return _parse_final_memo(model_content)
        except AIProviderError:
            raise
        except httpx.HTTPStatusError as exc:
            logger.warning("Gemini request failed with HTTP %s", exc.response.status_code)
            raise AIProviderError("Gemini request failed") from None
        except httpx.HTTPError as exc:
            logger.warning("Gemini transport failed (%s)", type(exc).__name__)
            raise AIProviderError("Gemini request failed") from None
        except (RuntimeError, TypeError, ValueError, ValidationError, json.JSONDecodeError):
            logger.warning("Gemini returned an unusable response")
            raise AIProviderError("Gemini response was invalid") from None

        raise AIProviderError("Gemini tool-call limit exceeded")


def _extract_model_content(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise AIProviderError("Gemini response was invalid")
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 1:
        raise AIProviderError("Gemini response was invalid")
    candidate = candidates[0]
    if not isinstance(candidate, dict):
        raise AIProviderError("Gemini response was invalid")
    if candidate.get("finishReason") not in (None, "STOP"):
        raise AIProviderError("Gemini did not complete generation")
    content = candidate.get("content")
    if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
        raise AIProviderError("Gemini response was invalid")
    return content


def _extract_function_calls(content: dict[str, Any]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for part in content["parts"]:
        if not isinstance(part, dict):
            raise AIProviderError("Gemini response was invalid")
        call = part.get("functionCall")
        if call is not None:
            if not isinstance(call, dict):
                raise AIProviderError("Gemini response was invalid")
            calls.append(call)
    return calls


def _validate_status_call(
    call: dict[str, Any],
    request: MemoGenerationRequest,
) -> tuple[str, dict[str, str]]:
    if call.get("name") != "get_internal_status":
        raise AIProviderError("Gemini requested an unknown tool")
    arguments = call.get("args")
    if not isinstance(arguments, dict) or set(arguments) != {"project"}:
        raise AIProviderError("Gemini returned invalid tool arguments")
    project = arguments.get("project")
    if project != request.project.value:
        raise AIProviderError("Gemini returned invalid tool arguments")
    return "get_internal_status", {"project": project}


def _parse_final_memo(content: dict[str, Any]) -> MorningMemo:
    text_parts = [
        part["text"]
        for part in content["parts"]
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ]
    if len(text_parts) != 1:
        raise AIProviderError("Gemini response was invalid")
    payload = json.loads(text_parts[0])
    return MorningMemo.model_validate(payload)


def _gemini_json_schema(value: Any) -> Any:
    """Drop Pydantic keywords outside Gemini's documented JSON subset."""

    if isinstance(value, dict):
        return {
            key: _gemini_json_schema(item)
            for key, item in value.items()
            if key not in {"minLength", "maxLength"}
        }
    if isinstance(value, list):
        return [_gemini_json_schema(item) for item in value]
    return value
