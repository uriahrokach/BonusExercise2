from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from app.api.deps import CurrentUserDep, OwnerDep
from app.db.models import Course, Invite
from app.db.session import SessionDep
from app.domain import invites

router = APIRouter(tags=["invites"])


class InviteOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    token: str
    expires_at: datetime


class InvitedCourse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str


@router.get("/courses/{course_id}/invites", response_model=InviteOutput | None)
async def get_invite(db: SessionDep, owner: OwnerDep) -> Invite | None:
    return await invites.find_invite(db, owner.course_id)


@router.post(
    "/courses/{course_id}/invites", status_code=201, response_model=InviteOutput
)
async def create_invite(db: SessionDep, owner: OwnerDep) -> Invite:
    invite = await invites.replace_invite(db, owner.course_id)
    await db.commit()
    return invite


@router.delete("/courses/{course_id}/invites", status_code=204)
async def cancel_invite(db: SessionDep, owner: OwnerDep) -> None:
    await invites.cancel_invite(db, owner.course_id)
    await db.commit()


async def get_invited_course(
    token: str, db: SessionDep, _user: CurrentUserDep
) -> Course:
    course = await invites.find_invited_course(db, token)
    if not course:
        raise HTTPException(404, "Invite not found or expired")
    return course


InvitedCourseDep = Annotated[Course, Depends(get_invited_course)]


@router.get("/invites/{token}", response_model=InvitedCourse)
async def preview_invite(course: InvitedCourseDep) -> Course:
    return course


@router.post("/invites/{token}/accept", response_model=InvitedCourse)
async def accept_invite(
    db: SessionDep, user: CurrentUserDep, course: InvitedCourseDep
) -> Course:
    await invites.join_course(db, course.id, user.id)
    await db.commit()
    return course
