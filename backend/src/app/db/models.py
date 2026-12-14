from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# The size BGE-M3 produces. Another model may need a new column and re-indexing.
EMBEDDING_DIMENSIONS = 1024


def text_enum(enum_class: type[StrEnum], name: str) -> Enum:
    """Store an enum's values as text with a check constraint."""
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # Google's permanent account ID; a person's email address can change.
    # Nullable because magic-link users will not have one.
    google_id: Mapped[str | None] = mapped_column(unique=True)
    email: Mapped[str] = mapped_column(unique=True)
    display_name: Mapped[str]
    avatar_url: Mapped[str | None]
    timezone: Mapped[str] = mapped_column(server_default="UTC")
    locale: Mapped[str] = mapped_column(server_default="en")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class UserSession(Base):
    __tablename__ = "sessions"

    # Only a hash is stored, so a leaked database does not expose usable sessions.
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Role(StrEnum):
    OWNER = "owner"
    EDITOR = "editor"
    LEARNER = "learner"


class Visibility(StrEnum):
    """Who in a course sees a member's progress, besides the member."""

    PRIVATE = "private"
    FRIENDS = "friends"
    COURSE = "course"


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str]
    language: Mapped[str]
    # The owner's optional wishes for the AI, used for every phase.
    instructions: Mapped[str] = mapped_column(server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Membership(Base):
    """A user's place in a course. The owner is the member with the owner role."""

    __tablename__ = "memberships"
    __table_args__ = (
        Index(
            "uq_memberships_course_id_owner",
            "course_id",
            unique=True,
            postgresql_where=text("role = 'owner'"),
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[Role] = mapped_column(text_enum(Role, "role"))
    # Courses are for studying together, so members see each other unless they opt out.
    visibility: Mapped[Visibility] = mapped_column(
        text_enum(Visibility, "visibility"), server_default=Visibility.COURSE.value
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    course: Mapped[Course] = relationship()
    user: Mapped[User] = relationship()


class FriendshipStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    BLOCKED = "blocked"


class Friendship(Base):
    """What is between two users: a request, a friendship, or a block.

    user_id made the request or the block. A pair has at most one row.
    """

    __tablename__ = "friendships"
    __table_args__ = (
        Index(
            "uq_friendships_pair",
            text("least(user_id, other_id)"),
            text("greatest(user_id, other_id)"),
            unique=True,
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    other_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    status: Mapped[FriendshipStatus] = mapped_column(
        text_enum(FriendshipStatus, "friendship_status")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Invite(Base):
    """A course's invite link. The course is the key, so it has at most one."""

    __tablename__ = "invites"

    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    # Stored as is, unlike session tokens, so the owner can copy the link again.
    token: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PhaseStatus(StrEnum):
    DRAFTING = "drafting"
    BUILDING = "building"
    PUBLISHED = "published"
    FAILED = "failed"
    # Replaced or discarded. Kept because the XP learners earned points to it.
    ARCHIVED = "archived"


# A phase shares files with the one that replaces it.
phase_materials = Table(
    "phase_materials",
    Base.metadata,
    Column("phase_id", ForeignKey("phases.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "material_id",
        ForeignKey("materials.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Phase(Base):
    """A part of the course, built from some of its files.

    Rows with the drafting status are the worker's queue. Once published, a phase and
    its lessons never change. A new phase with the same number replaces it.
    """

    __tablename__ = "phases"
    __table_args__ = (
        Index(
            "uq_phases_published",
            "course_id",
            "number",
            unique=True,
            postgresql_where=text("status = 'published'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE")
    )
    number: Mapped[int]
    status: Mapped[PhaseStatus] = mapped_column(
        text_enum(PhaseStatus, "status"), default=PhaseStatus.DRAFTING
    )
    # Learners can play only open phases. The owner opens a new one when it's time.
    is_open: Mapped[bool] = mapped_column(server_default=false())
    # Why the AI's work failed, worded for the owner.
    error: Mapped[str | None]
    # What the owner wanted to change in the phase that this one replaces.
    feedback: Mapped[str] = mapped_column(server_default="")
    # What the AI changed because of the feedback, worded for the owner.
    changes: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    materials: Mapped[list["Material"]] = relationship(secondary=phase_materials)


class Unit(Base):
    """One topic, usually a course week."""

    __tablename__ = "units"
    __table_args__ = (UniqueConstraint("phase_id", "position"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    phase_id: Mapped[UUID] = mapped_column(ForeignKey("phases.id", ondelete="CASCADE"))
    position: Mapped[int]
    title: Mapped[str]

    phase: Mapped[Phase] = relationship()
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="unit", order_by="Lesson.position"
    )


class LessonStatus(StrEnum):
    WAITING = "waiting"
    READY = "ready"
    FAILED = "failed"


class Lesson(Base):
    """A few minutes of exercises. Waiting rows are the worker's queue."""

    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("unit_id", "position"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    unit_id: Mapped[UUID] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"))
    position: Mapped[int]
    goal: Mapped[str]
    concept_tags: Mapped[list[str]] = mapped_column(ARRAY(String))
    source_chunk_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    status: Mapped[LessonStatus] = mapped_column(
        text_enum(LessonStatus, "status"), default=LessonStatus.WAITING
    )
    # The idea shown before the exercises. Missing until the lesson is written.
    concept_card: Mapped[str | None]
    # What the writer should do, when the owner's feedback led to this lesson.
    notes: Mapped[str] = mapped_column(server_default="")
    # The lesson this is a new version of. Who finished that one has finished this one.
    previous_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lessons.id", ondelete="SET NULL"), index=True
    )

    unit: Mapped[Unit] = relationship(back_populates="lessons")


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (UniqueConstraint("lesson_id", "position"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    lesson_id: Mapped[UUID] = mapped_column(
        ForeignKey("lessons.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    type: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSONB)
    # Must never reach a learner before they answer, and neither must explanation.
    answer: Mapped[dict] = mapped_column(JSONB)
    explanation: Mapped[str]
    source_chunk_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    # Set when the exercise failed its checks. Learners must never get such a one.
    problem: Mapped[str | None]


class LessonRun(Base):
    """One time a user plays a lesson, or a review of exercises from several."""

    __tablename__ = "lesson_runs"
    __table_args__ = (
        CheckConstraint(
            "(lesson_id is null) = "
            "(course_id is not null and exercise_ids is not null)",
            name="lesson_or_review",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Missing for a review, which has course_id and exercise_ids instead.
    lesson_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lessons.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    exercise_ids: Mapped[list[UUID] | None] = mapped_column(ARRAY(Uuid))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    xp: Mapped[int] = mapped_column(default=0)

    lesson: Mapped[Lesson | None] = relationship()


class Attempt(Base):
    """One answer to one exercise. Rows are only ever added."""

    __tablename__ = "attempts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("lesson_runs.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[UUID] = mapped_column(
        ForeignKey("exercises.id", ondelete="CASCADE"), index=True
    )
    response: Mapped[dict] = mapped_column(JSONB)
    is_correct: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    exercise: Mapped["Exercise"] = relationship()


class Claim(Base):
    """A learner saying that their rejected answer was right, for the owner to check."""

    __tablename__ = "claims"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("attempts.id", ondelete="CASCADE"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    attempt: Mapped[Attempt] = relationship()


class AgentRun(Base):
    """One finished piece of AI work and its price."""

    __tablename__ = "agent_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    # The cost still counts for the course after its phase is discarded.
    phase_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("phases.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[str]
    model: Mapped[str]
    prompt_version: Mapped[int]
    cost_usd: Mapped[Decimal | None]
    # The tokens of each call to Claude, as CallTokens fields.
    calls: Mapped[list[dict]] = mapped_column(JSONB, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class MaterialKind(StrEnum):
    LECTURE = "lecture"
    TIRGUL = "tirgul"
    HOMEWORK = "homework"
    EXAM = "exam"
    NOTES = "notes"


class MaterialStatus(StrEnum):
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Material(Base):
    """An uploaded file. Rows with the processing status are the worker's queue."""

    __tablename__ = "materials"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str]
    size_bytes: Mapped[int]
    kind: Mapped[MaterialKind] = mapped_column(text_enum(MaterialKind, "kind"))
    week: Mapped[int]
    status: Mapped[MaterialStatus] = mapped_column(
        text_enum(MaterialStatus, "status"), default=MaterialStatus.UPLOADING
    )
    # Why processing failed, worded for the person who uploaded the file.
    error: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def storage_key(self) -> str:
        return f"{self.course_id}/{self.id}"


class Chunk(Base):
    """A passage of a material, small enough to search for and cite."""

    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("material_id", "position"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    material_id: Mapped[UUID] = mapped_column(
        ForeignKey("materials.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    # The PDF page or slide number. Word and text files have no fixed pages.
    page: Mapped[int | None]
    text: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))


class ChallengeStatus(StrEnum):
    WAITING = "waiting"
    READY = "ready"
    FAILED = "failed"


class Challenge(Base):
    """A course's problems for one week. Waiting rows are the worker's queue.

    Once ready, a challenge never changes.
    """

    __tablename__ = "challenges"
    __table_args__ = (UniqueConstraint("course_id", "opens_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[ChallengeStatus] = mapped_column(
        text_enum(ChallengeStatus, "challenge_status"), default=ChallengeStatus.WAITING
    )
    title: Mapped[str | None]
    # Each with its steps' answer keys, which must never reach a learner before the
    # challenge closes. See domain.challenges for the shape.
    problems: Mapped[list[dict]] = mapped_column(JSONB, server_default="[]")
    error: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ChallengeEntry(Base):
    """One user's only attempt at a challenge."""

    __tablename__ = "challenge_entries"

    challenge_id: Mapped[UUID] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # By "problem.step", such as "0.1": whether it was answered right and whether
    # its hint was taken.
    steps: Mapped[dict[str, dict]] = mapped_column(JSONB, server_default="{}")
    score: Mapped[int] = mapped_column(default=0)
    xp: Mapped[int] = mapped_column(default=0)


class Mastery(Base):
    """How well a user knows one concept tag of a course, and when to review it.

    box goes from 1, due the next day, to 5, due a month later.
    """

    __tablename__ = "mastery"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    concept_tag: Mapped[str] = mapped_column(primary_key=True)
    box: Mapped[int]
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
