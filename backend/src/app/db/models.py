from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Enum, ForeignKey, Index, UniqueConstraint, func, text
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


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str]
    language: Mapped[str]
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
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    course: Mapped[Course] = relationship()
    user: Mapped[User] = relationship()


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
    REVIEW = "review"
    APPROVED = "approved"


class Phase(Base):
    """A batch of lessons built from one round of uploads.

    Rows with the drafting status are the worker's queue.
    """

    __tablename__ = "phases"
    __table_args__ = (UniqueConstraint("course_id", "number"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE")
    )
    number: Mapped[int]
    status: Mapped[PhaseStatus] = mapped_column(
        text_enum(PhaseStatus, "status"), default=PhaseStatus.DRAFTING
    )
    # The owner's wishes for the AI.
    note: Mapped[str]
    # An app.agent.outline.Outline. The owner edits it as a whole until approval.
    outline: Mapped[dict | None] = mapped_column(JSONB)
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
    # Set once the file is used in a phase.
    phase_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("phases.id", ondelete="SET NULL"), index=True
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
