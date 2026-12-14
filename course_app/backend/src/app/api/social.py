from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import CurrentUserDep, MembershipDep
from app.db.models import Friendship, FriendshipStatus, User, Visibility
from app.db.session import SessionDep
from app.domain import social
from app.domain.courses import list_members

router = APIRouter(tags=["social"])

# Requests are rate limited, so that nobody can flood a course with them.
MAX_REQUESTS_PER_DAY = 20

Relation = Literal["friend", "incoming", "outgoing", "blocked", "none"]


class Person(BaseModel):
    user_id: UUID
    display_name: str
    relation: Relation


class FriendInput(BaseModel):
    user_id: UUID


class VisibilityInput(BaseModel):
    visibility: Visibility


class VisibilityOutput(BaseModel):
    visibility: Visibility


class Standing(BaseModel):
    user_id: UUID
    display_name: str
    xp: int
    is_you: bool


class Leaderboard(BaseModel):
    week_start: date
    standings: list[Standing]
    # Members whose progress is hidden from you.
    hidden: int


class Activity(BaseModel):
    user_id: UUID
    display_name: str
    is_you: bool
    lesson_goal: str
    unit_title: str
    is_perfect: bool
    finished_at: datetime
    # Set for a finished weekly challenge, whose title is then in lesson_goal.
    challenge_score: int | None


def describe_relation(friendship: Friendship | None, user_id: UUID) -> Relation | None:
    """How the user sees the other person, or None if the other person blocked them."""
    if not friendship:
        return "none"
    is_theirs = friendship.user_id == user_id
    match friendship.status:
        case FriendshipStatus.ACCEPTED:
            return "friend"
        case FriendshipStatus.PENDING:
            return "outgoing" if is_theirs else "incoming"
        case FriendshipStatus.BLOCKED:
            return "blocked" if is_theirs else None


async def get_other_user(user_id: UUID, db: SessionDep, user: CurrentUserDep) -> User:
    other = await db.get(User, user_id)
    if not other or other.id == user.id:
        raise HTTPException(404, "User not found")
    return other


OtherUserDep = Annotated[User, Depends(get_other_user)]


@router.get("/friends")
async def get_friends(db: SessionDep, user: CurrentUserDep) -> list[Person]:
    """Friends, requests and blocks, without the people who blocked you."""
    people = []
    for friendship in await social.list_friendships(db, user.id):
        relation = describe_relation(friendship, user.id)
        if relation:
            other = await db.get_one(User, social.other_side(friendship, user.id))
            people.append(to_person(other, relation))
    return sorted(people, key=lambda person: person.display_name)


@router.post("/friends", status_code=201)
async def ask_friend(data: FriendInput, db: SessionDep, user: CurrentUserDep) -> Person:
    """Ask someone from one of your courses to be friends, or accept their request."""
    other = await get_other_user(data.user_id, db, user)
    if not await social.share_a_course(db, user.id, other.id):
        raise HTTPException(404, "User not found")
    friendship = await social.find_friendship(db, user.id, other.id)
    relation = describe_relation(friendship, user.id)
    if relation is None:
        raise HTTPException(404, "User not found")
    if relation == "blocked":
        raise HTTPException(409, "Unblock them first")
    if friendship and relation == "incoming":
        friendship.status = FriendshipStatus.ACCEPTED
        relation = "friend"
    if relation == "none":
        if await social.count_recent_requests(db, user.id) >= MAX_REQUESTS_PER_DAY:
            raise HTTPException(429, "Too many friend requests today")
        db.add(
            Friendship(
                user_id=user.id, other_id=other.id, status=FriendshipStatus.PENDING
            )
        )
        relation = "outgoing"
    await db.commit()
    return to_person(other, relation)


@router.post("/friends/{user_id}/accept")
async def accept_friend(
    db: SessionDep, user: CurrentUserDep, other: OtherUserDep
) -> Person:
    friendship = await social.find_friendship(db, user.id, other.id)
    if describe_relation(friendship, user.id) != "incoming":
        raise HTTPException(404, "Request not found")
    assert friendship
    friendship.status = FriendshipStatus.ACCEPTED
    await db.commit()
    return to_person(other, "friend")


@router.delete("/friends/{user_id}", status_code=204)
async def remove_friend(
    db: SessionDep, user: CurrentUserDep, other: OtherUserDep
) -> None:
    """Unfriend, decline or cancel a request, or unblock."""
    friendship = await social.find_friendship(db, user.id, other.id)
    if describe_relation(friendship, user.id) in (None, "none"):
        raise HTTPException(404, "Not found")
    await db.delete(friendship)
    await db.commit()


@router.post("/friends/{user_id}/block", status_code=204)
async def block(db: SessionDep, user: CurrentUserDep, other: OtherUserDep) -> None:
    """Hide your progress from them and stop their requests."""
    friendship = await social.find_friendship(db, user.id, other.id)
    relation = describe_relation(friendship, user.id)
    if relation is None:
        raise HTTPException(404, "User not found")
    if relation == "none" and not await social.share_a_course(db, user.id, other.id):
        raise HTTPException(404, "User not found")
    if friendship:
        await db.delete(friendship)
        await db.flush()
    db.add(
        Friendship(user_id=user.id, other_id=other.id, status=FriendshipStatus.BLOCKED)
    )
    await db.commit()


@router.get("/courses/{course_id}/people")
async def get_people(db: SessionDep, membership: MembershipDep) -> list[Person]:
    """The other members, to make friends with."""
    user_id = membership.user_id
    friendships = {
        social.other_side(friendship, user_id): friendship
        for friendship in await social.list_friendships(db, user_id)
    }
    people = []
    for member in await list_members(db, membership.course_id):
        relation = describe_relation(friendships.get(member.user_id), user_id)
        if member.user_id != user_id and relation:
            people.append(to_person(member.user, relation))
    return sorted(people, key=lambda person: person.display_name)


@router.get("/courses/{course_id}/visibility")
async def get_visibility(membership: MembershipDep) -> VisibilityOutput:
    return VisibilityOutput(visibility=membership.visibility)


@router.put("/courses/{course_id}/visibility")
async def set_visibility(
    data: VisibilityInput, db: SessionDep, membership: MembershipDep
) -> VisibilityOutput:
    membership.visibility = data.visibility
    await db.commit()
    return VisibilityOutput(visibility=membership.visibility)


@router.get("/courses/{course_id}/leaderboard")
async def get_leaderboard(
    db: SessionDep, user: CurrentUserDep, membership: MembershipDep
) -> Leaderboard:
    """XP earned in the course this week, by the members you may see."""
    zone = ZoneInfo(user.timezone)
    week_start = social.find_week_start(datetime.now(zone).date())
    since = datetime.combine(week_start, datetime.min.time(), zone)
    users, hidden = await social.find_visible_members(db, membership.course_id, user.id)
    standings = await social.rank_week(db, membership.course_id, users, since)
    return Leaderboard(
        week_start=week_start,
        standings=[
            Standing(
                user_id=item.user.id,
                display_name=item.user.display_name,
                xp=item.xp,
                is_you=item.user.id == user.id,
            )
            for item in standings
        ],
        hidden=hidden,
    )


@router.get("/courses/{course_id}/feed")
async def get_feed(
    db: SessionDep, user: CurrentUserDep, membership: MembershipDep
) -> list[Activity]:
    users, _ = await social.find_visible_members(db, membership.course_id, user.id)
    return [
        Activity(
            user_id=item.user.id,
            display_name=item.user.display_name,
            is_you=item.user.id == user.id,
            lesson_goal=item.lesson_goal,
            unit_title=item.unit_title,
            is_perfect=item.is_perfect,
            finished_at=item.finished_at,
            challenge_score=item.challenge_score,
        )
        for item in await social.list_activity(db, membership.course_id, users)
    ]


def to_person(other: User, relation: Relation) -> Person:
    return Person(user_id=other.id, display_name=other.display_name, relation=relation)
