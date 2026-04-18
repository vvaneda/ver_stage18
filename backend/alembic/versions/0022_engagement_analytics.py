"""Add event-based engagement analytics tables."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0022_engagement_analytics"
down_revision: Union[str, None] = "0021_level_current_xp"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "engagement_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("group_id", sa.Integer(), nullable=True),
        sa.Column("course_id", sa.Integer(), nullable=True),
        sa.Column("lesson_id", sa.Integer(), nullable=True),
        sa.Column("step_id", sa.Integer(), nullable=True),
        sa.Column("quiz_id", sa.Integer(), nullable=True),
        sa.Column("submission_id", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["quiz_id"], ["lesson_quizzes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["step_id"], ["lesson_steps.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["submission_id"], ["scratch_submissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_engagement_events_id"), "engagement_events", ["id"], unique=False)
    op.create_index(op.f("ix_engagement_events_user_id"), "engagement_events", ["user_id"], unique=False)
    op.create_index(op.f("ix_engagement_events_event_type"), "engagement_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_engagement_events_occurred_at"), "engagement_events", ["occurred_at"], unique=False)
    op.create_index(op.f("ix_engagement_events_group_id"), "engagement_events", ["group_id"], unique=False)
    op.create_index(op.f("ix_engagement_events_course_id"), "engagement_events", ["course_id"], unique=False)
    op.create_index(op.f("ix_engagement_events_lesson_id"), "engagement_events", ["lesson_id"], unique=False)
    op.create_index(op.f("ix_engagement_events_step_id"), "engagement_events", ["step_id"], unique=False)
    op.create_index(op.f("ix_engagement_events_quiz_id"), "engagement_events", ["quiz_id"], unique=False)
    op.create_index(op.f("ix_engagement_events_submission_id"), "engagement_events", ["submission_id"], unique=False)

    op.create_table(
        "engagement_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("group_id", sa.Integer(), nullable=True),
        sa.Column("window_start", sa.Date(), nullable=False),
        sa.Column("window_end", sa.Date(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("b_value", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("c_value", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("e_value", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("m_lin", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("m_f", sa.Numeric(precision=8, scale=3), nullable=False),
        sa.Column("b1", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("b2", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("b3", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("c1", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("c2", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("c3", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("e1", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("e2", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("e3", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("engagement_category", sa.String(length=32), nullable=False),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column("risk_flags", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "window_start", "window_end", name="uq_engagement_snapshot_user_window"),
    )
    op.create_index(op.f("ix_engagement_snapshots_id"), "engagement_snapshots", ["id"], unique=False)
    op.create_index(op.f("ix_engagement_snapshots_user_id"), "engagement_snapshots", ["user_id"], unique=False)
    op.create_index(op.f("ix_engagement_snapshots_group_id"), "engagement_snapshots", ["group_id"], unique=False)
    op.create_index(op.f("ix_engagement_snapshots_window_start"), "engagement_snapshots", ["window_start"], unique=False)
    op.create_index(op.f("ix_engagement_snapshots_window_end"), "engagement_snapshots", ["window_end"], unique=False)
    op.create_index(op.f("ix_engagement_snapshots_computed_at"), "engagement_snapshots", ["computed_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_engagement_snapshots_computed_at"), table_name="engagement_snapshots")
    op.drop_index(op.f("ix_engagement_snapshots_window_end"), table_name="engagement_snapshots")
    op.drop_index(op.f("ix_engagement_snapshots_window_start"), table_name="engagement_snapshots")
    op.drop_index(op.f("ix_engagement_snapshots_group_id"), table_name="engagement_snapshots")
    op.drop_index(op.f("ix_engagement_snapshots_user_id"), table_name="engagement_snapshots")
    op.drop_index(op.f("ix_engagement_snapshots_id"), table_name="engagement_snapshots")
    op.drop_table("engagement_snapshots")

    op.drop_index(op.f("ix_engagement_events_submission_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_quiz_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_step_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_lesson_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_course_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_group_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_occurred_at"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_event_type"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_user_id"), table_name="engagement_events")
    op.drop_index(op.f("ix_engagement_events_id"), table_name="engagement_events")
    op.drop_table("engagement_events")
