from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.api.deps import CurrentUserDep, OwnerDep
from app.db.models import Membership, Role
from app.db.session import SessionDep
from app.domain import courses

router = APIRouter(prefix="/courses", tags=["courses"])

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Language = Literal["en", "he"]
Instructions = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class CourseInput(BaseModel):
    title: Title
    language: Language
    instructions: Instructions = ""


class CourseOutput(BaseModel):
    id: UUID
    title: str
    language: Language
    instructions: str
    # The signed-in user's role in the course.
    role: Role


@router.get("")
async def list_courses(db: SessionDep, user: CurrentUserDep) -> list[CourseOutput]:
    memberships = await courses.list_memberships(db, user.id)
    return [to_output(membership) for membership in memberships]


@router.post("", status_code=201)
async def create_course(
    data: CourseInput, db: SessionDep, user: CurrentUserDep
) -> CourseOutput:
    membership = await courses.create_course(
        db, user, data.title, data.language, data.instructions
    )
    await db.commit()
    return to_output(membership)


@router.patch("/{course_id}")
async def update_course(
    data: CourseInput, db: SessionDep, membership: OwnerDep
) -> CourseOutput:
    membership.course.title = data.title
    membership.course.language = data.language
    membership.course.instructions = data.instructions
    await db.commit()
    return to_output(membership)


def to_output(membership: Membership) -> CourseOutput:
    return CourseOutput.model_validate(
        {
            "id": membership.course.id,
            "title": membership.course.title,
            "language": membership.course.language,
            "instructions": membership.course.instructions,
            "role": membership.role,
        }
    )
