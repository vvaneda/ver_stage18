"""Add task progress and course progress tracking."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "0009_progress_tracking"
down_revision: Union[str, None] = "0008_quiz_flow"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        task_progress_status = postgresql.ENUM("in_progress", "completed", name="task_progress_status", create_type=False)
        task_progress_status.create(bind, checkfirst=True)

        course_progress_status = postgresql.ENUM("in_progress", "completed", name="course_progress_status", create_type=False)
        course_progress_status.create(bind, checkfirst=True)
    else:
        task_progress_status = sa.Enum("in_progress", "completed", name="task_progress_status")
        course_progress_status = sa.Enum("in_progress", "completed", name="course_progress_status")

    op.add_column("lesson_progress", sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "task_progress",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("quiz_id", sa.Integer(), nullable=False),
        sa.Column("status", task_progress_status, nullable=False, server_default="in_progress"),
        sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["quiz_id"], ["lesson_quizzes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lesson_id", "student_id", "quiz_id", name="uq_task_progress_lesson_student_quiz"),
    )
    op.create_index(op.f("ix_task_progress_id"), "task_progress", ["id"], unique=False)
    op.create_index(op.f("ix_task_progress_lesson_id"), "task_progress", ["lesson_id"], unique=False)
    op.create_index(op.f("ix_task_progress_student_id"), "task_progress", ["student_id"], unique=False)
    op.create_index(op.f("ix_task_progress_quiz_id"), "task_progress", ["quiz_id"], unique=False)

    op.create_table(
        "course_progress",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("status", course_progress_status, nullable=False, server_default="in_progress"),
        sa.Column("completed_lessons_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_lessons_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("course_id", "student_id", name="uq_course_progress_course_student"),
    )
    op.create_index(op.f("ix_course_progress_id"), "course_progress", ["id"], unique=False)
    op.create_index(op.f("ix_course_progress_course_id"), "course_progress", ["course_id"], unique=False)
    op.create_index(op.f("ix_course_progress_student_id"), "course_progress", ["student_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()

    op.drop_index(op.f("ix_course_progress_student_id"), table_name="course_progress")
    op.drop_index(op.f("ix_course_progress_course_id"), table_name="course_progress")
    op.drop_index(op.f("ix_course_progress_id"), table_name="course_progress")
    op.drop_table("course_progress")

    op.drop_index(op.f("ix_task_progress_quiz_id"), table_name="task_progress")
    op.drop_index(op.f("ix_task_progress_student_id"), table_name="task_progress")
    op.drop_index(op.f("ix_task_progress_lesson_id"), table_name="task_progress")
    op.drop_index(op.f("ix_task_progress_id"), table_name="task_progress")
    op.drop_table("task_progress")

    op.drop_column("lesson_progress", "progress_percent")

    if bind.dialect.name == "postgresql":
        course_progress_status = postgresql.ENUM("in_progress", "completed", name="course_progress_status", create_type=False)
        task_progress_status = postgresql.ENUM("in_progress", "completed", name="task_progress_status", create_type=False)
        course_progress_status.drop(bind, checkfirst=True)
        task_progress_status.drop(bind, checkfirst=True)
