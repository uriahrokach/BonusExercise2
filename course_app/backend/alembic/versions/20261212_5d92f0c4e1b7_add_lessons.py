"""add lessons

Revision ID: 5d92f0c4e1b7
Revises: c3e8b15f7a06
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "5d92f0c4e1b7"
down_revision: str | None = "c3e8b15f7a06"
branch_labels: str | None = None
depends_on: str | None = None

STATUS_CHECK = op.f("ck_phases_status")


def upgrade() -> None:
    op.drop_constraint(STATUS_CHECK, "phases")
    # Approved outlines came from a placeholder, so the owner should look again.
    op.execute("UPDATE phases SET status = 'review' WHERE status = 'approved'")
    op.alter_column("phases", "status", type_=sa.String(length=9))
    op.create_check_constraint(
        STATUS_CHECK,
        "phases",
        "status IN ('drafting', 'review', 'building', 'published', 'failed')",
    )
    op.add_column("phases", sa.Column("error", sa.String(), nullable=True))
    op.create_table(
        "units",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("phase_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["phase_id"],
            ["phases.id"],
            name=op.f("fk_units_phase_id_phases"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_units")),
        sa.UniqueConstraint("phase_id", "position", name=op.f("uq_units_phase_id")),
    )
    op.create_table(
        "lessons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("goal", sa.String(), nullable=False),
        sa.Column("concept_tags", sa.ARRAY(sa.String()), nullable=False),
        sa.Column("source_chunk_ids", sa.ARRAY(sa.Uuid()), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "waiting",
                "ready",
                "failed",
                name="status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("concept_card", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_lessons_unit_id_units"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lessons")),
        sa.UniqueConstraint("unit_id", "position", name=op.f("uq_lessons_unit_id")),
    )
    op.create_table(
        "exercises",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("answer", postgresql.JSONB(), nullable=False),
        sa.Column("explanation", sa.String(), nullable=False),
        sa.Column("source_chunk_ids", sa.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("problem", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lessons.id"],
            name=op.f("fk_exercises_lesson_id_lessons"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercises")),
        sa.UniqueConstraint(
            "lesson_id", "position", name=op.f("uq_exercises_lesson_id")
        ),
    )
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("phase_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("prompt_version", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Numeric(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_agent_runs_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["phase_id"],
            ["phases.id"],
            name=op.f("fk_agent_runs_phase_id_phases"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_runs")),
    )
    op.create_index(op.f("ix_agent_runs_course_id"), "agent_runs", ["course_id"])
    op.create_index(op.f("ix_agent_runs_phase_id"), "agent_runs", ["phase_id"])


def downgrade() -> None:
    op.drop_table("agent_runs")
    op.drop_table("exercises")
    op.drop_table("lessons")
    op.drop_table("units")
    op.drop_column("phases", "error")
    op.drop_constraint(STATUS_CHECK, "phases")
    op.execute("UPDATE phases SET status = 'review' WHERE status <> 'drafting'")
    op.alter_column("phases", "status", type_=sa.String(length=8))
    op.create_check_constraint(
        STATUS_CHECK, "phases", "status IN ('drafting', 'review', 'approved')"
    )
