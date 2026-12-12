from pydantic_ai.exceptions import (
    AgentRunError,
    ModelAuthenticationError,
    ModelQuotaExceededError,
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
        )
    )


def describe_failure(error: AgentRunError) -> str:
    if isinstance(error, ModelAuthenticationError):
        return "The AI isn't set up. Its API key is missing or wrong."
    if isinstance(error, ModelQuotaExceededError):
        return "The AI account has run out of credit."
    return "The AI couldn't finish this."
