from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionDep

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]


@router.get("/health", responses={503: {"description": "Database unavailable"}})
async def get_health(session: SessionDep) -> Health:
    try:
        await session.execute(text("SELECT 1"))
    # asyncpg raises a plain OSError when it cannot connect at all.
    except (SQLAlchemyError, OSError) as error:
        raise HTTPException(503, "Database unavailable") from error
    return Health(status="ok")
