"""let the owner's feedback reshape a phase

Revision ID: d90b2f47ce16
Revises: c41a7be80d35
"""

import sqlalchemy as sa
from alembic import op

revision: str = "d90b2f47ce16"
down_revision: str | None = "c41a7be80d35"
branch_labels: str | None = None
depends_on: str | None = None

PREVIOUS_KEY = op.f("fk_lessons_previous_id_lessons")
PREVIOUS_INDEX = op.f("ix_lessons_previous_id")


def upgrade() -> None:
    op.add_column(
        "phases", sa.Column("feedback", sa.String(), server_default="", nullable=False)
    )
    op.add_column("phases", sa.Column("changes", sa.String(), nullable=True))
    op.add_column(
        "lessons", sa.Column("notes", sa.String(), server_default="", nullable=False)
    )
    op.add_column("lessons", sa.Column("previous_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        PREVIOUS_KEY,
        "lessons",
        "lessons",
        ["previous_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(PREVIOUS_INDEX, "lessons", ["previous_id"])


def downgrade() -> None:
    op.drop_index(PREVIOUS_INDEX, "lessons")
    op.drop_constraint(PREVIOUS_KEY, "lessons")
    op.drop_column("lessons", "previous_id")
    op.drop_column("lessons", "notes")
    op.drop_column("phases", "changes")
    op.drop_column("phases", "feedback")
