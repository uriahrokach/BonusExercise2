"""Background worker. Run with `uv run python -m app.workers.main`."""

import asyncio
import logging

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.agent.stub import propose_outline
from app.config import Settings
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
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    logger.info("Waiting for work")

    while True:
        try:
            async with session_factory() as db:
                found_work = await process_next_material(
                    db, storage, embedder.embed
                ) or await process_next_phase(db, propose_outline)
        # The database or storage is briefly unavailable. The work stays queued.
        except (SQLAlchemyError, BotoCoreError, ClientError, OSError):
            logger.exception("Could not finish the work, will try again")
            found_work = False
        if not found_work:
            await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker())
