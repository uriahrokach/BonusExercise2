"""Running the AI steps on a Claude plan, with a stand-in for Claude Code."""

import asyncio
import json
from pathlib import Path

import pytest
from pydantic import BaseModel
from pydantic_ai import Agent, ModelRetry, NativeOutput
from pydantic_ai.exceptions import (
    AgentRunError,
    ModelAPIError,
    ModelAuthenticationError,
    ModelRateLimitError,
)

from app.agent.claude import MODEL
from app.agent.claude_plan import build_plan_model

# Saves what it was given, then prints the prepared result.
PROGRAM = """#!/bin/sh
cd "$(dirname "$0")"
cat > prompt
printf '%s\\n' "$@" > arguments
env > environment
cat result
"""


class Sum(BaseModel):
    total: int


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    program = tmp_path / "claude"
    program.write_text(PROGRAM)
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-be-charged")
    return tmp_path


def build_agent() -> Agent[None, Sum]:
    return Agent(
        build_plan_model(MODEL, "medium"),
        output_type=NativeOutput(Sum),
        instructions="Add the numbers",
    )


def test_answer_comes_from_claude_code_without_the_api_key(folder: Path) -> None:
    result = {"is_error": False, "structured_output": {"total": 5}}
    (folder / "result").write_text(json.dumps(result))

    run = asyncio.run(build_agent().run("שתיים ועוד 3"))

    assert run.output == Sum(total=5)
    assert run.usage.cost is None
    assert (folder / "prompt").read_text() == "שתיים ועוד 3"
    arguments = (folder / "arguments").read_text()
    assert "--system-prompt=Add the numbers" in arguments
    assert '"total"' in arguments
    assert "must-not-be-charged" not in (folder / "environment").read_text()


def test_tokens_are_counted_like_the_api_counts_them(folder: Path) -> None:
    usage = {
        "input_tokens": 10,
        "cache_read_input_tokens": 300,
        "cache_creation_input_tokens": 50,
        "output_tokens": 40,
    }
    result = {"is_error": False, "structured_output": {"total": 5}, "usage": usage}
    (folder / "result").write_text(json.dumps(result))

    run = asyncio.run(build_agent().run("2 and 3"))

    assert run.usage.input_tokens == 360
    assert run.usage.cache_read_tokens == 300
    assert run.usage.cache_write_tokens == 50
    assert run.usage.output_tokens == 40


def test_earlier_messages_are_sent_again(folder: Path) -> None:
    result = {"is_error": False, "structured_output": {"total": 5}}
    (folder / "result").write_text(json.dumps(result))
    agent = build_agent()
    rejected = []

    @agent.output_validator
    def reject_once(output: Sum) -> Sum:
        if not rejected:
            rejected.append(output)
            raise ModelRetry("Add them again")
        return output

    asyncio.run(agent.run("2 and 3"))

    prompt = (folder / "prompt").read_text()
    assert "<user>\n2 and 3\n</user>" in prompt
    assert '<assistant>\n{"total": 5}\n</assistant>' in prompt
    assert "Add them again" in prompt


@pytest.mark.parametrize(
    ("result", "error"),
    [
        ({"is_error": True, "api_error": "no_credential"}, ModelAuthenticationError),
        ({"is_error": True, "api_error_status": 401}, ModelAuthenticationError),
        ({"is_error": True, "api_error_status": 429}, ModelRateLimitError),
        ({"is_error": True, "api_error_status": 500}, ModelAPIError),
        # It gave up on matching the format.
        ({"is_error": False}, ModelAPIError),
    ],
)
def test_failures_are_told_apart(
    folder: Path, result: dict, error: type[AgentRunError]
) -> None:
    (folder / "result").write_text(json.dumps(result))

    with pytest.raises(error):
        asyncio.run(build_agent().run("2 and 3"))


def test_missing_program_fails_the_step(folder: Path) -> None:
    (folder / "claude").unlink()

    with pytest.raises(ModelAPIError):
        asyncio.run(build_agent().run("2 and 3"))
