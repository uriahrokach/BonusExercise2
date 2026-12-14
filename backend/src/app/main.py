from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api import (
    auth,
    challenges,
    courses,
    health,
    invites,
    learning,
    materials,
    me,
    members,
    phases,
    review,
    social,
)
from app.config import Settings
from app.storage import Storage


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = create_async_engine(settings.database_url, pool_pre_ping=True)
        app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
        yield
        await engine.dispose()

    app = FastAPI(
        title="Course-learning app",
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
    )
    app.state.settings = settings
    app.state.storage = Storage(settings)
    for area in (
        health,
        auth,
        me,
        courses,
        members,
        invites,
        materials,
        phases,
        learning,
        review,
        social,
        challenges,
    ):
        app.include_router(area.router, prefix="/api/v1")
    return app


app = create_app()
