"""media_assets and message.media_asset_id

Revision ID: 20260519_0003
Revises: 20260507_0002
Create Date: 2026-05-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260519_0003"
down_revision: Union[str, None] = "20260507_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "media_assets",
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=127), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("max_upload_type", sa.String(length=16), nullable=False),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("primary_key"),
        sa.UniqueConstraint("file_path"),
    )
    op.add_column("messages", sa.Column("media_asset_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_messages_media_asset_id",
        "messages",
        "media_assets",
        ["media_asset_id"],
        ["primary_key"],
    )
    op.create_index(op.f("ix_messages_media_asset_id"), "messages", ["media_asset_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_messages_media_asset_id"), table_name="messages")
    op.drop_constraint("fk_messages_media_asset_id", "messages", type_="foreignkey")
    op.drop_column("messages", "media_asset_id")
    op.drop_table("media_assets")
