"""Add profile fields for student, teacher, admin."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0003_add_profile_fields"
down_revision: Union[str, None] = "0002_create_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("student_grade", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("teacher_subject", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("admin_note", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "admin_note")
    op.drop_column("users", "teacher_subject")
    op.drop_column("users", "student_grade")
    op.drop_column("users", "full_name")
