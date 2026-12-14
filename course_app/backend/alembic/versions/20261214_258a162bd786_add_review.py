"""add review

Revision ID: 258a162bd786
Revises: d16160b2c37f
"""

import sqlalchemy as sa
from alembic import op

revision: str = "258a162bd786"
down_revision: str | None = "d16160b2c37f"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "mastery",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("concept_tag", sa.String(), nullable=False),
        sa.Column("box", sa.Integer(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_mastery_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_mastery_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id", "course_id", "concept_tag", name=op.f("pk_mastery")
        ),
    )
    op.add_column("lesson_runs", sa.Column("course_id", sa.Uuid(), nullable=True))
    op.add_column(
        "lesson_runs", sa.Column("exercise_ids", sa.ARRAY(sa.Uuid()), nullable=True)
    )
    op.alter_column("lesson_runs", "lesson_id", existing_type=sa.UUID(), nullable=True)
    op.create_index(
        op.f("ix_lesson_runs_course_id"), "lesson_runs", ["course_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_lesson_runs_course_id_courses"),
        "lesson_runs",
        "courses",
        ["course_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        op.f("ck_lesson_runs_lesson_or_review"),
        "lesson_runs",
        "(lesson_id is null) = (course_id is not null and exercise_ids is not null)",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_lesson_runs_lesson_or_review"), "lesson_runs", type_="check"
    )
    op.drop_constraint(
        op.f("fk_lesson_runs_course_id_courses"), "lesson_runs", type_="foreignkey"
    )
    op.drop_index(op.f("ix_lesson_runs_course_id"), table_name="lesson_runs")
    op.alter_column("lesson_runs", "lesson_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("lesson_runs", "exercise_ids")
    op.drop_column("lesson_runs", "course_id")
    op.drop_table("mastery")
