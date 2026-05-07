"""initial schema

Revision ID: 20260507_0001
Revises:
Create Date: 2026-05-07 14:55:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260507_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chats",
        sa.Column("max_chat_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("primary_key"),
    )
    op.create_index(op.f("ix_chats_max_chat_id"), "chats", ["max_chat_id"], unique=True)

    op.create_table(
        "users",
        sa.Column("max_user_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("primary_key"),
    )
    op.create_index(op.f("ix_users_max_user_id"), "users", ["max_user_id"], unique=True)

    op.create_table(
        "messages",
        sa.Column("author_primary_key", sa.Integer(), nullable=True),
        sa.Column("text", sa.String(length=4000), nullable=False),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["author_primary_key"], ["users.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
    )
    op.create_index(op.f("ix_messages_author_primary_key"), "messages", ["author_primary_key"], unique=False)

    op.create_table(
        "broadcast_logs",
        sa.Column("initiated_by", sa.BigInteger(), nullable=False),
        sa.Column("message_primary_key", sa.Integer(), nullable=True),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("sent", sa.Integer(), nullable=False),
        sa.Column("failed", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["message_primary_key"], ["messages.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
    )
    op.create_index(
        op.f("ix_broadcast_logs_message_primary_key"),
        "broadcast_logs",
        ["message_primary_key"],
        unique=False,
    )

    op.create_table(
        "delivery_queues",
        sa.Column("message_primary_key", sa.Integer(), nullable=False),
        sa.Column("chat_primary_key", sa.Integer(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=1000), nullable=True),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chat_primary_key"], ["chats.primary_key"]),
        sa.ForeignKeyConstraint(["message_primary_key"], ["messages.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
        sa.UniqueConstraint("message_primary_key", "chat_primary_key", name="uq_delivery_queue_message_chat"),
    )
    op.create_index(op.f("ix_delivery_queues_chat_primary_key"), "delivery_queues", ["chat_primary_key"], unique=False)
    op.create_index(
        op.f("ix_delivery_queues_message_primary_key"),
        "delivery_queues",
        ["message_primary_key"],
        unique=False,
    )
    op.create_index(op.f("ix_delivery_queues_scheduled_at"), "delivery_queues", ["scheduled_at"], unique=False)
    op.create_index(op.f("ix_delivery_queues_status"), "delivery_queues", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_delivery_queues_status"), table_name="delivery_queues")
    op.drop_index(op.f("ix_delivery_queues_scheduled_at"), table_name="delivery_queues")
    op.drop_index(op.f("ix_delivery_queues_message_primary_key"), table_name="delivery_queues")
    op.drop_index(op.f("ix_delivery_queues_chat_primary_key"), table_name="delivery_queues")
    op.drop_table("delivery_queues")

    op.drop_index(op.f("ix_broadcast_logs_message_primary_key"), table_name="broadcast_logs")
    op.drop_table("broadcast_logs")

    op.drop_index(op.f("ix_messages_author_primary_key"), table_name="messages")
    op.drop_table("messages")

    op.drop_index(op.f("ix_users_max_user_id"), table_name="users")
    op.drop_table("users")

    op.drop_index(op.f("ix_chats_max_chat_id"), table_name="chats")
    op.drop_table("chats")
