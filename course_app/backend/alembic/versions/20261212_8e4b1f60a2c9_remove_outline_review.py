"""remove outline review

Revision ID: 8e4b1f60a2c9
Revises: 5d92f0c4e1b7
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8e4b1f60a2c9"
down_revision: str | None = "5d92f0c4e1b7"
branch_labels: str | None = None
depends_on: str | None = None

STATUS_CHECK = op.f("ck_phases_status")


def upgrade() -> None:
    op.add_column(
        "courses",
        sa.Column("instructions", sa.String(), server_default="", nullable=False),
    )
    # Not sent straight to the AI, because that costs money the owner didn't agree to.
    op.execute(
        "UPDATE phases SET status = 'failed', "
        "error = 'Try again to have the lessons written.' WHERE status = 'review'"
    )
    op.drop_constraint(STATUS_CHECK, "phases")
    op.create_check_constraint(
        STATUS_CHECK,
        "phases",
        "status IN ('drafting', 'building', 'published', 'failed')",
    )
    op.drop_column("phases", "outline")
    op.drop_column("phases", "note")


def downgrade() -> None:
    op.add_column(
        "phases", sa.Column("note", sa.String(), server_default="", nullable=False)
    )
    op.alter_column("phases", "note", server_default=None)
    op.add_column("phases", sa.Column("outline", postgresql.JSONB(), nullable=True))
    op.drop_constraint(STATUS_CHECK, "phases")
    op.create_check_constraint(
        STATUS_CHECK,
        "phases",
        "status IN ('drafting', 'review', 'building', 'published', 'failed')",
    )
    op.drop_column("courses", "instructions")
