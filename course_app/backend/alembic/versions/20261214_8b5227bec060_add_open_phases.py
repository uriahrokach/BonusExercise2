"""add open phases

Revision ID: 8b5227bec060
Revises: 258a162bd786
"""

import sqlalchemy as sa
from alembic import op

revision: str = "8b5227bec060"
down_revision: str | None = "258a162bd786"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    # Phases learners already have stay open; new ones start locked.
    op.add_column(
        "phases",
        sa.Column("is_open", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.alter_column("phases", "is_open", server_default=sa.false())


def downgrade() -> None:
    op.drop_column("phases", "is_open")
