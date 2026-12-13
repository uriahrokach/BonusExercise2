from dataclasses import asdict

from pydantic_ai.exceptions import (
    AgentRunError,
    ModelAuthenticationError,
    ModelQuotaExceededError,
    ModelRateLimitError,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.result import AgentResult
from app.db.models import AgentRun, Phase


def record_run[Output](
    db: AsyncSession, phase: Phase, kind: str, result: AgentResult[Output]
) -> None:
    db.add(
        AgentRun(
            course_id=phase.course_id,
            phase_id=phase.id,
            kind=kind,
            model=result.model,
            prompt_version=result.prompt_version,
            cost_usd=result.cost_usd,
            calls=[asdict(call) for call in result.calls],
        )
    )


def describe_failure(error: AgentRunError) -> str:
    if isinstance(error, ModelAuthenticationError):
        return (
            "The AI isn't set up. Check its API key, or sign in to Claude Code again "
            "if it uses your Claude plan."
        )
    if isinstance(error, ModelQuotaExceededError):
        return "The AI account has run out of credit."
    if isinstance(error, ModelRateLimitError):
        return "The AI has reached its usage limit. Try again after it resets."
    return "The AI couldn't finish this."
