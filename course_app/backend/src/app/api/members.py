from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import MembershipDep, OwnerDep
from app.db.models import Membership, Role
from app.db.session import SessionDep
from app.domain.courses import find_membership, list_members
from app.domain.invites import cancel_invite

router = APIRouter(prefix="/courses/{course_id}", tags=["members"])


class Member(BaseModel):
    user_id: UUID
    display_name: str
    role: Role


class RoleInput(BaseModel):
    # Ownership cannot be handed over, so a course always has exactly one owner.
    role: Literal[Role.EDITOR, Role.LEARNER]


async def get_other_member(
    user_id: UUID, db: SessionDep, owner: OwnerDep
) -> Membership:
    member = await find_membership(db, owner.course_id, user_id)
    if not member:
        raise HTTPException(404, "Member not found")
    if member.role == Role.OWNER:
        raise HTTPException(409, "The owner cannot be changed or removed")
    return member


OtherMemberDep = Annotated[Membership, Depends(get_other_member)]


@router.get("/members")
async def get_members(db: SessionDep, owner: OwnerDep) -> list[Member]:
    return [to_output(member) for member in await list_members(db, owner.course_id)]


@router.patch("/members/{user_id}")
async def update_member(
    data: RoleInput, db: SessionDep, member: OtherMemberDep
) -> Member:
    member.role = data.role
    await db.commit()
    return to_output(member)


@router.delete("/members/{user_id}", status_code=204)
async def remove_member(db: SessionDep, member: OtherMemberDep) -> None:
    await db.delete(member)
    # Otherwise the removed person could rejoin with the link they already have.
    await cancel_invite(db, member.course_id)
    await db.commit()


@router.post("/leave", status_code=204)
async def leave_course(db: SessionDep, membership: MembershipDep) -> None:
    if membership.role == Role.OWNER:
        raise HTTPException(409, "The owner cannot leave the course")
    await db.delete(membership)
    await db.commit()


def to_output(member: Membership) -> Member:
    return Member(
        user_id=member.user_id,
        display_name=member.user.display_name,
        role=member.role,
    )
