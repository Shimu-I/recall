"""create notes, resources and jobs tables

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-19
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _fk(target: str, ondelete: str = "CASCADE") -> sa.ForeignKey:
    return sa.ForeignKey(target, ondelete=ondelete)


def upgrade() -> None:
    op.create_table(
        "notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("video_id", sa.Integer(), _fk("videos.id"), nullable=False),
        sa.Column("generation_mode", sa.String(16), nullable=False),
        sa.Column("detail_level", sa.String(16), nullable=False),
        sa.Column("content_json", sa.Text(), nullable=False),
        sa.Column("markdown_content", sa.Text()),
        sa.Column("verification_status", sa.String(24), nullable=False),
        sa.Column("model_name", sa.String(128), nullable=False),
        sa.Column("prompt_version", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notes_video_id", "notes", ["video_id"])
    op.create_table(
        "resources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("video_id", sa.Integer(), _fk("videos.id"), nullable=False),
        sa.Column("note_id", sa.Integer(), _fk("notes.id")),
        sa.Column("name", sa.String(255)),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("source_type", sa.String(16), nullable=False),
        sa.Column("timestamp_seconds", sa.Float()),
        sa.Column("source_segment_index", sa.Integer()),
    )
    op.create_index("ix_resources_video_id", "resources", ["video_id"])
    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("video_id", sa.Integer(), _fk("videos.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("stage", sa.String(64)),
        sa.Column("error_message", sa.Text()),
        sa.Column("params", sa.Text(), nullable=False),
        sa.Column("checkpoint", sa.Text()),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_current", sa.Integer()),
        sa.Column("progress_total", sa.Integer()),
        sa.Column("note_id", sa.Integer(), _fk("notes.id", "SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_jobs_video_id", "jobs", ["video_id"])
    op.create_index("ix_jobs_status", "jobs", ["status"])


def downgrade() -> None:
    op.drop_table("jobs")
    op.drop_table("resources")
    op.drop_table("notes")
