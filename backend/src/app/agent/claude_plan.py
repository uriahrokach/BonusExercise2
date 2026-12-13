"""Claude through the Claude Code program, which uses its owner's Claude plan.

This is for running the app yourself. An app that serves other people needs an API key.
"""

import asyncio
import json
import os
import tempfile

from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelRateLimitError,
)
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    RetryFeedbackPart,
    TextPart,
    UserPromptPart,
)
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

TIMEOUT_SECONDS = 15 * 60


def build_plan_model(model: str, effort: str) -> Model:
    async def answer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        output = info.model_request_parameters.output_object
        assert output, "Every step asks for an object"
        arguments = [
            "--print",
            "--output-format=json",
            f"--json-schema={json.dumps(output.json_schema)}",
            f"--system-prompt={info.instructions}",
            f"--model={model}",
            f"--effort={effort}",
            # Only the model is wanted, without tools or the owner's own setup.
            "--tools=",
            "--safe-mode",
            "--no-session-persistence",
        ]
        try:
            result = await run_claude_code(arguments, describe_messages(messages))
        except (OSError, TimeoutError, ValueError) as error:
            raise ModelAPIError(model, f"Claude Code failed: {error!r}") from error
        check_result(model, result)
        return ModelResponse(
            parts=[TextPart(json.dumps(result["structured_output"]))],
            usage=read_usage(result),
        )

    # A name without a listed price, since the plan has no cost per request.
    return FunctionModel(answer, model_name=f"plan:{model}")


async def run_claude_code(arguments: list[str], prompt: str) -> dict:
    process = await asyncio.create_subprocess_exec(
        "claude",
        *arguments,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        cwd=tempfile.gettempdir(),
        # Nothing else is passed on, since an API key here would be charged instead.
        env={name: os.environ[name] for name in ("HOME", "PATH")},
    )
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            output, _ = await process.communicate(prompt.encode())
    finally:
        if process.returncode is None:
            process.kill()
    return json.loads(output)


def read_usage(result: dict) -> RequestUsage:
    """The tokens Claude Code reports, counted the way the API's are."""
    usage = result.get("usage", {})
    cache_read = usage.get("cache_read_input_tokens", 0)
    cache_write = usage.get("cache_creation_input_tokens", 0)
    return RequestUsage(
        input_tokens=usage.get("input_tokens", 0) + cache_read + cache_write,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        output_tokens=usage.get("output_tokens", 0),
    )


def check_result(model: str, result: dict) -> None:
    if not result["is_error"] and "structured_output" in result:
        return
    message = str(result.get("result"))
    status = result.get("api_error_status")
    if status in (401, 403) or result.get("api_error") == "no_credential":
        raise ModelAuthenticationError(model, message)
    if status == 429:
        raise ModelRateLimitError(model, message)
    raise ModelAPIError(model, message)


def describe_messages(messages: list[ModelMessage]) -> str:
    """The conversation as one text, since each call to Claude Code starts a new one."""
    parts = []
    for message in messages:
        speaker = "user" if isinstance(message, ModelRequest) else "assistant"
        for part in message.parts:
            if isinstance(part, RetryFeedbackPart):
                parts.append((speaker, part.model_response()))
            elif isinstance(part, UserPromptPart | TextPart):
                parts.append((speaker, str(part.content)))
    if len(parts) == 1:
        return parts[0][1]
    return "\n\n".join(f"<{speaker}>\n{text}\n</{speaker}>" for speaker, text in parts)
