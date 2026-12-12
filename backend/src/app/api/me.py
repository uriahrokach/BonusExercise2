from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.deps import CurrentUserDep
from app.db.models import User

router = APIRouter(tags=["me"])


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
