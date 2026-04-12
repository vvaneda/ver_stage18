"""Add scratch projects table for student lesson work."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0011_scratch_projects"
down_revision: Union[str, None] = "0010_quiz_image"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scratch_projects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("project_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lesson_id", "student_id", name="uq_scratch_projects_lesson_student"),
    )
    op.create_index(op.f("ix_scratch_projects_id"), "scratch_projects", ["id"], unique=False)
    op.create_index(op.f("ix_scratch_projects_lesson_id"), "scratch_projects", ["lesson_id"], unique=False)
    op.create_index(op.f("ix_scratch_projects_student_id"), "scratch_projects", ["student_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_scratch_projects_student_id"), table_name="scratch_projects")
    op.drop_index(op.f("ix_scratch_projects_lesson_id"), table_name="scratch_projects")
    op.drop_index(op.f("ix_scratch_projects_id"), table_name="scratch_projects")
    op.drop_table("scratch_projects")
