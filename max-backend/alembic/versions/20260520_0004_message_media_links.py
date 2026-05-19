"""message_media_links for multiple attachments per message

Revision ID: 20260520_0004
Revises: 20260519_0003
Create Date: 2026-05-20
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260520_0004"
down_revision: Union[str, None] = "20260519_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "message_media_links",
        sa.Column("message_primary_key", sa.Integer(), nullable=False),
        sa.Column("media_asset_id", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["message_primary_key"], ["messages.primary_key"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["media_asset_id"], ["media_assets.primary_key"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("message_primary_key", "media_asset_id"),
    )
    op.create_index(
        "ix_message_media_links_message_sort",
        "message_media_links",
        ["message_primary_key", "sort_order"],
    )
    op.execute(
        """
        INSERT INTO message_media_links (message_primary_key, media_asset_id, sort_order)
        SELECT primary_key, media_asset_id, 0
        FROM messages
        WHERE media_asset_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_index("ix_message_media_links_message_sort", table_name="message_media_links")
    op.drop_table("message_media_links")
