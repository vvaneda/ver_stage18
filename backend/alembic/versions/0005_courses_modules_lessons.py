"""Add courses, modules and lessons hierarchy."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "0005_courses_modules_lessons"
down_revision: Union[str, None] = "0004_groups_membership"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        status_type = postgresql.ENUM(
            "draft",
            "published",
            name="content_status",
            create_type=False,
        )
        status_type.create(bind, checkfirst=True)
    else:
        status_type = sa.Enum("draft", "published", name="content_status")

    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", status_type, nullable=False, server_default="draft"),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_courses_id", "courses", ["id"], unique=False)
    op.create_index("ix_courses_author_id", "courses", ["author_id"], unique=False)

    op.create_table(
        "course_modules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", status_type, nullable=False, server_default="draft"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_course_modules_id", "course_modules", ["id"], unique=False)
    op.create_index("ix_course_modules_course_id", "course_modules", ["course_id"], unique=False)

    op.create_table(
        "lessons",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("module_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", status_type, nullable=False, server_default="draft"),
        sa.ForeignKeyConstraint(["module_id"], ["course_modules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lessons_id", "lessons", ["id"], unique=False)
    op.create_index("ix_lessons_module_id", "lessons", ["module_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()

    op.drop_index("ix_lessons_module_id", table_name="lessons")
    op.drop_index("ix_lessons_id", table_name="lessons")
    op.drop_table("lessons")

    op.drop_index("ix_course_modules_course_id", table_name="course_modules")
    op.drop_index("ix_course_modules_id", table_name="course_modules")
    op.drop_table("course_modules")

    op.drop_index("ix_courses_author_id", table_name="courses")
    op.drop_index("ix_courses_id", table_name="courses")
    op.drop_table("courses")

    if bind.dialect.name == "postgresql":
        status_type = postgresql.ENUM(
            "draft",
            "published",
            name="content_status",
            create_type=False,
        )
        status_type.drop(bind, checkfirst=True)
