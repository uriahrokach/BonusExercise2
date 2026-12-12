"""add phases

Revision ID: c3e8b15f7a06
Revises: a41c7d90be52
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c3e8b15f7a06"
down_revision: str | None = "a41c7d90be52"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "phases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "drafting",
                "review",
                "approved",
                name="status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("outline", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("fk_phases_course_id_courses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_phases")),
        sa.UniqueConstraint("course_id", "number", name=op.f("uq_phases_course_id")),
    )
    op.add_column("materials", sa.Column("phase_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_materials_phase_id"), "materials", ["phase_id"])
    op.create_foreign_key(
        op.f("fk_materials_phase_id_phases"),
        "materials",
        "phases",
        ["phase_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_materials_phase_id_phases"), "materials")
    op.drop_index(op.f("ix_materials_phase_id"), table_name="materials")
    op.drop_column("materials", "phase_id")
    op.drop_table("phases")
