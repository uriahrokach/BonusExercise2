"""let a phase replace another, sharing its files

Revision ID: c41a7be80d35
Revises: b7d3c05e91f4
"""

import sqlalchemy as sa
from alembic import op

revision: str = "c41a7be80d35"
down_revision: str | None = "b7d3c05e91f4"
branch_labels: str | None = None
depends_on: str | None = None

STATUS_CHECK = op.f("ck_phases_status")
MATERIALS_INDEX = op.f("ix_materials_phase_id")
PHASE_KEY = op.f("fk_materials_phase_id_phases")


def upgrade() -> None:
    op.create_table(
        "phase_materials",
        sa.Column("phase_id", sa.Uuid(), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["phase_id"],
            ["phases.id"],
            name=op.f("fk_phase_materials_phase_id_phases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["materials.id"],
            name=op.f("fk_phase_materials_material_id_materials"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "phase_id", "material_id", name=op.f("pk_phase_materials")
        ),
    )
    op.create_index(
        op.f("ix_phase_materials_material_id"), "phase_materials", ["material_id"]
    )
    op.execute(
        "INSERT INTO phase_materials (phase_id, material_id) "
        "SELECT phase_id, id FROM materials WHERE phase_id IS NOT NULL"
    )
    op.drop_column("materials", "phase_id")

    op.drop_constraint(STATUS_CHECK, "phases")
    op.create_check_constraint(
        STATUS_CHECK,
        "phases",
        "status IN ('drafting', 'building', 'published', 'failed', 'archived')",
    )
    op.drop_constraint(op.f("uq_phases_course_id"), "phases")
    op.create_index(
        "uq_phases_published",
        "phases",
        ["course_id", "number"],
        unique=True,
        postgresql_where=sa.text("status = 'published'"),
    )


def downgrade() -> None:
    op.drop_index("uq_phases_published", "phases")
    # There is no place for these in the old structure.
    op.execute("DELETE FROM phases WHERE status = 'archived'")
    op.execute(
        "DELETE FROM phases newer USING phases published "
        "WHERE published.status = 'published' AND newer.status <> 'published' "
        "AND newer.course_id = published.course_id "
        "AND newer.number = published.number"
    )
    op.create_unique_constraint(
        op.f("uq_phases_course_id"), "phases", ["course_id", "number"]
    )
    op.drop_constraint(STATUS_CHECK, "phases")
    op.create_check_constraint(
        STATUS_CHECK,
        "phases",
        "status IN ('drafting', 'building', 'published', 'failed')",
    )
    op.add_column("materials", sa.Column("phase_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        PHASE_KEY, "materials", "phases", ["phase_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index(MATERIALS_INDEX, "materials", ["phase_id"])
    op.execute(
        "UPDATE materials SET phase_id = used.phase_id FROM phase_materials used "
        "WHERE used.material_id = materials.id"
    )
    op.drop_table("phase_materials")
