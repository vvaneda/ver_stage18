"""Add lesson steps and lesson progress state."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "0006_lesson_steps_and_progress"
down_revision: Union[str, None] = "0005_courses_modules_lessons"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        step_block_type = postgresql.ENUM("text", "image", "video", name="step_block_type", create_type=False)
        step_block_type.create(bind, checkfirst=True)

        progress_status = postgresql.ENUM(
            "in_progress",
            "completed",
            name="lesson_progress_status",
            create_type=False,
        )
        progress_status.create(bind, checkfirst=True)
    else:
        step_block_type = sa.Enum("text", "image", "video", name="step_block_type")
        progress_status = sa.Enum("in_progress", "completed", name="lesson_progress_status")

    op.create_table(
        "lesson_steps",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("block_type", step_block_type, nullable=False, server_default="text"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("media_url", sa.String(length=2048), nullable=True),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lesson_steps_id", "lesson_steps", ["id"], unique=False)
    op.create_index("ix_lesson_steps_lesson_id", "lesson_steps", ["lesson_id"], unique=False)

    op.create_table(
        "lesson_progress",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("status", progress_status, nullable=False, server_default="in_progress"),
        sa.Column("current_step_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lesson_id", "student_id", name="uq_lesson_progress_lesson_student"),
    )
    op.create_index("ix_lesson_progress_id", "lesson_progress", ["id"], unique=False)
    op.create_index("ix_lesson_progress_lesson_id", "lesson_progress", ["lesson_id"], unique=False)
    op.create_index("ix_lesson_progress_student_id", "lesson_progress", ["student_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()

    op.drop_index("ix_lesson_progress_student_id", table_name="lesson_progress")
    op.drop_index("ix_lesson_progress_lesson_id", table_name="lesson_progress")
    op.drop_index("ix_lesson_progress_id", table_name="lesson_progress")
    op.drop_table("lesson_progress")

    op.drop_index("ix_lesson_steps_lesson_id", table_name="lesson_steps")
    op.drop_index("ix_lesson_steps_id", table_name="lesson_steps")
    op.drop_table("lesson_steps")

    if bind.dialect.name == "postgresql":
        progress_status = postgresql.ENUM(
            "in_progress",
            "completed",
            name="lesson_progress_status",
            create_type=False,
        )
        progress_status.drop(bind, checkfirst=True)

        step_block_type = postgresql.ENUM("text", "image", "video", name="step_block_type", create_type=False)
        step_block_type.drop(bind, checkfirst=True)
