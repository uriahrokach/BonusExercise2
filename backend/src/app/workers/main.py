"""Background worker. Run with `uv run python -m app.workers.main`."""

import asyncio
import logging
from typing import NoReturn

from botocore.exceptions import BotoCoreError, ClientError
from pydantic_ai.exceptions import ModelAuthenticationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.agent.challenge import ChallengeRequest, WriteChallenge
from app.agent.claude import (
    MODEL,
    build_challenge_step,
    build_lesson_step,
    build_model,
    build_outline_step,
)
from app.agent.lesson import LessonRequest, WriteLesson
from app.agent.outline import OutlineRequest, ProposeOutline
from app.config import Settings
from app.domain.challenges import process_next_challenge
from app.domain.lessons import process_next_lesson
from app.domain.materials import process_next_material
from app.domain.phases import process_next_phase
from app.embedding import Embedder
from app.storage import Storage

POLL_SECONDS = 2

logger = logging.getLogger(__name__)


async def run_worker() -> None:
    settings = Settings()
    storage = Storage(settings)
    await asyncio.to_thread(storage.create_bucket_if_missing)
    logger.info("Loading the embedding model (about 2.3 GB to download the first time)")
    embedder = await asyncio.to_thread(Embedder)
    propose_outline, write_lesson, write_challenge = build_agent_steps(settings)
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    logger.info("Waiting for work")

    while True:
        try:
            async with session_factory() as db:
                found_work = (
                    await process_next_material(db, storage, embedder.embed)
                    or await process_next_phase(db, propose_outline)
                    or await process_next_lesson(db, write_lesson)
                    or await process_next_challenge(db, write_challenge)
                )
        # The database or storage is briefly unavailable. The work stays queued.
        except (SQLAlchemyError, BotoCoreError, ClientError, OSError):
            logger.exception("Could not finish the work, will try again")
            found_work = False
        if not found_work:
            await asyncio.sleep(POLL_SECONDS)


def build_agent_steps(
    settings: Settings,
) -> tuple[ProposeOutline, WriteLesson, WriteChallenge]:
    api_key = settings.anthropic_api_key.get_secret_value()
    if api_key or settings.claude_billing == "plan":
        model = build_model(settings.claude_billing, api_key)
        return (
            build_outline_step(model),
            build_lesson_step(model),
            build_challenge_step(model),
        )

    # Fails the same way as a wrong key, without sending course material anywhere.
    async def refuse(
        _request: OutlineRequest | LessonRequest | ChallengeRequest,
    ) -> NoReturn:
        raise ModelAuthenticationError(MODEL, "ANTHROPIC_API_KEY is not set")

    return refuse, refuse, refuse


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker())
