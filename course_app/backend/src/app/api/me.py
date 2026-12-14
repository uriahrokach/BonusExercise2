from typing import Annotated
from uuid import UUID
from zoneinfo import available_timezones

from fastapi import APIRouter
from pydantic import AfterValidator, BaseModel, ConfigDict

from app.api.deps import CurrentUserDep
from app.db.models import User
from app.db.session import SessionDep
from app.domain import learning

router = APIRouter(tags=["me"])


def check_timezone(name: str) -> str:
    if name not in available_timezones():
        raise ValueError("Unknown time zone")
    return name


class Me(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    avatar_url: str | None
    timezone: str
    locale: str


@router.get("/me", response_model=Me, responses={401: {"description": "Not signed in"}})
async def get_me(user: CurrentUserDep) -> User:
    return user


class TimezoneInput(BaseModel):
    timezone: Annotated[str, AfterValidator(check_timezone)]


class Stats(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    xp: int
    streak: int


@router.put("/me/timezone", response_model=Me)
async def set_timezone(
    data: TimezoneInput, db: SessionDep, user: CurrentUserDep
) -> User:
    user.timezone = data.timezone
    await db.commit()
    return user


@router.get("/me/stats", response_model=Stats)
async def get_stats(db: SessionDep, user: CurrentUserDep) -> learning.Stats:
    return await learning.get_stats(db, user)
