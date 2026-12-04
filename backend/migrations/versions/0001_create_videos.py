"""create videos table

Revision ID: 0001
Revises:
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "videos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("youtube_video_id", sa.String(32), nullable=False),
        sa.Column("url", sa.String(512), nullable=False),
        sa.Column("title", sa.String(512)),
        sa.Column("channel", sa.String(256)),
        sa.Column("duration_seconds", sa.Integer()),
        sa.Column("thumbnail_url", sa.String(512)),
        sa.Column("language", sa.String(16)),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_videos_youtube_video_id", "videos", ["youtube_video_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_videos_youtube_video_id", table_name="videos")
    op.drop_table("videos")
