"""Add media size for lesson steps and completed steps counter."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "0007_lesson_media_progress"
down_revision: Union[str, None] = "0006_lesson_steps_and_progress"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        media_size = postgresql.ENUM("small", "medium", "large", name="media_size", create_type=False)
        media_size.create(bind, checkfirst=True)
    else:
        media_size = sa.Enum("small", "medium", "large", name="media_size")

    op.add_column(
        "lesson_steps",
        sa.Column("media_size", media_size, nullable=False, server_default="medium"),
    )

    op.add_column(
        "lesson_progress",
        sa.Column("completed_steps_count", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    bind = op.get_bind()

    op.drop_column("lesson_progress", "completed_steps_count")
    op.drop_column("lesson_steps", "media_size")

    if bind.dialect.name == "postgresql":
        media_size = postgresql.ENUM("small", "medium", "large", name="media_size", create_type=False)
        media_size.drop(bind, checkfirst=True)
