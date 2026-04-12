"""Bind scratch projects to lesson steps and add scratch block type."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0012_scratch_step_binding"
down_revision: Union[str, None] = "0011_scratch_projects"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE step_block_type ADD VALUE IF NOT EXISTS 'scratch'")

    op.add_column("scratch_projects", sa.Column("lesson_step_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_scratch_projects_lesson_step_id_lesson_steps",
        "scratch_projects",
        "lesson_steps",
        ["lesson_step_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(op.f("ix_scratch_projects_lesson_step_id"), "scratch_projects", ["lesson_step_id"], unique=False)

    op.execute(
        """
        UPDATE scratch_projects sp
        SET lesson_step_id = ls.id
        FROM lesson_steps ls
        WHERE ls.lesson_id = sp.lesson_id
          AND ls.block_type::text = 'scratch'
          AND ls.id = (
              SELECT min(ls2.id)
              FROM lesson_steps ls2
              WHERE ls2.lesson_id = sp.lesson_id
                AND ls2.block_type::text = 'scratch'
          )
        """
    )
    op.execute("DELETE FROM scratch_projects WHERE lesson_step_id IS NULL")

    op.alter_column("scratch_projects", "lesson_step_id", nullable=False)
    op.drop_constraint("uq_scratch_projects_lesson_student", "scratch_projects", type_="unique")
    op.create_unique_constraint(
        "uq_scratch_projects_step_student",
        "scratch_projects",
        ["lesson_step_id", "student_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_scratch_projects_step_student", "scratch_projects", type_="unique")
    op.create_unique_constraint(
        "uq_scratch_projects_lesson_student",
        "scratch_projects",
        ["lesson_id", "student_id"],
    )
    op.drop_index(op.f("ix_scratch_projects_lesson_step_id"), table_name="scratch_projects")
    op.drop_constraint("fk_scratch_projects_lesson_step_id_lesson_steps", "scratch_projects", type_="foreignkey")
    op.drop_column("scratch_projects", "lesson_step_id")
