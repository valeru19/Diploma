"""student contour schema + seed certificate catalog

Revision ID: 20260604_0006
Revises: 20260520_0005
Create Date: 2026-06-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260604_0006"
down_revision: Union[str, None] = "20260520_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_roster",
        sa.Column("external_student_id", sa.String(length=64), nullable=False),
        sa.Column("external_student_id_normalized", sa.String(length=64), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("full_name_normalized", sa.String(length=255), nullable=False),
        sa.Column("study_group", sa.String(length=32), nullable=False),
        sa.Column("gender", sa.String(length=16), nullable=False),
        sa.Column("study_form", sa.String(length=32), nullable=False),
        sa.Column("user_primary_key", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="import"),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_primary_key"], ["users.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
        sa.UniqueConstraint(
            "external_student_id_normalized",
            name="uq_student_roster_id_norm",
        ),
    )
    op.create_index(
        op.f("ix_student_roster_study_group"),
        "student_roster",
        ["study_group"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_roster_user_primary_key"),
        "student_roster",
        ["user_primary_key"],
        unique=False,
    )

    op.create_table(
        "certificate_types",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("short_title", sa.String(length=255), nullable=False),
        sa.Column("full_title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("requires_variant", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("required_study_form", sa.String(length=32), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("primary_key"),
        sa.UniqueConstraint("code", name="uq_certificate_types_code"),
    )

    op.create_table(
        "certificate_variants",
        sa.Column("certificate_type_id", sa.Integer(), nullable=False),
        sa.Column("variant_code", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["certificate_type_id"], ["certificate_types.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
        sa.UniqueConstraint(
            "certificate_type_id",
            "variant_code",
            name="uq_certificate_variant_code",
        ),
    )
    op.create_index(
        op.f("ix_certificate_variants_certificate_type_id"),
        "certificate_variants",
        ["certificate_type_id"],
        unique=False,
    )

    op.create_table(
        "certificate_requests",
        sa.Column("student_roster_id", sa.Integer(), nullable=False),
        sa.Column("certificate_type_id", sa.Integer(), nullable=False),
        sa.Column("variant_code", sa.String(length=64), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="ru"),
        sa.Column("copies_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="accepted"),
        sa.Column("assigned_operator_user_pk", sa.Integer(), nullable=True),
        sa.Column("dean_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("student_last_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["assigned_operator_user_pk"], ["users.primary_key"]),
        sa.ForeignKeyConstraint(["certificate_type_id"], ["certificate_types.primary_key"]),
        sa.ForeignKeyConstraint(["student_roster_id"], ["student_roster.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
    )
    op.create_index(
        op.f("ix_certificate_requests_certificate_type_id"),
        "certificate_requests",
        ["certificate_type_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_certificate_requests_status"),
        "certificate_requests",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_certificate_requests_student_roster_id"),
        "certificate_requests",
        ["student_roster_id"],
        unique=False,
    )

    op.create_table(
        "certificate_events",
        sa.Column("certificate_request_id", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("actor_user_pk", sa.Integer(), nullable=True),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_pk"], ["users.primary_key"]),
        sa.ForeignKeyConstraint(["certificate_request_id"], ["certificate_requests.primary_key"]),
        sa.PrimaryKeyConstraint("primary_key"),
    )
    op.create_index(
        op.f("ix_certificate_events_certificate_request_id"),
        "certificate_events",
        ["certificate_request_id"],
        unique=False,
    )

    op.create_table(
        "student_info_blocks",
        sa.Column("block_key", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content_html", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("primary_key", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("primary_key"),
        sa.UniqueConstraint("block_key", name="uq_student_info_blocks_block_key"),
    )

    op.execute(
        """
        INSERT INTO certificate_types
            (code, short_title, full_title, description, requires_variant, required_study_form, sort_order, is_active)
        VALUES
            (
                'study_place',
                'Справка с места учебы',
                'Справка с места учебы',
                'Подтверждает факт обучения; развёрнутая форма — для военкомата с указанием формы обучения и курса.',
                true,
                NULL,
                10,
                true
            ),
            (
                'study_call',
                'Справка-вызов',
                'Справка-вызов для работодателя',
                'Выдаётся заочникам для представления работодателю и оформления оплачиваемого учебного отпуска.',
                false,
                'part_time',
                20,
                true
            ),
            (
                'payments',
                'Справка о выплатах / стипендии',
                'Справка о выплатах и академической стипендии',
                'Требуется для оформления социальных пособий или подтверждения дохода.',
                false,
                NULL,
                30,
                true
            ),
            (
                'academic_transcript',
                'Академическая справка',
                'Академическая справка о периоде обучения',
                'Содержит перечень изученных дисциплин и оценок; нужна при переводе, в военкомат или в органы соцзащиты.',
                false,
                NULL,
                40,
                true
            )
        """
    )

    op.execute(
        """
        INSERT INTO certificate_variants (certificate_type_id, variant_code, title, description)
        SELECT primary_key, 'standard', 'Стандартная', 'Подтверждает, что вы студент.'
        FROM certificate_types WHERE code = 'study_place'
        """
    )
    op.execute(
        """
        INSERT INTO certificate_variants (certificate_type_id, variant_code, title, description)
        SELECT primary_key, 'extended_military', 'Развёрнутая (для военкомата)', 'С указанием формы обучения и курса.'
        FROM certificate_types WHERE code = 'study_place'
        """
    )

    op.execute(
        """
        INSERT INTO student_info_blocks (block_key, title, content_html, sort_order, is_active)
        VALUES
            (
                'dean_hours',
                'Режим работы деканата',
                '<p>Уточняйте актуальные часы приёма на сайте факультета или по телефону деканата.</p>',
                10,
                true
            ),
            (
                'contacts',
                'Контакты деканата',
                '<p>Телефон и e-mail дежурного сотрудника деканата — см. официальный сайт факультета.</p>',
                20,
                true
            ),
            (
                'how_to_order',
                'Как заказать справку',
                '<p>Выберите вид справки в разделе «Заказ справки», укажите язык и число экземпляров. Статус заявки — в разделе «Мои заявки».</p>',
                30,
                true
            )
        """
    )


def downgrade() -> None:
    op.drop_table("student_info_blocks")
    op.drop_table("certificate_events")
    op.drop_table("certificate_requests")
    op.drop_table("certificate_variants")
    op.drop_table("certificate_types")
    op.drop_table("student_roster")
