#!/usr/bin/env python3
"""
Генератор логической схемы PostgreSQL (13 таблиц) для draw.io / diagrams.net.

Использование:
  python generate_drawio_schema.py
  python generate_drawio_schema.py --stdout   # только XML фрагмент mxGraphModel для вставки
  python generate_drawio_schema.py -o custom.drawio

Вставка в draw.io без файла:
  1. Откройте https://app.diagrams.net/
  2. Меню «Дополнительно» → «Редактировать диаграмму…»
  3. Вставьте вывод с флагом --stdout (блок <mxGraphModel>…</mxGraphModel>)
  4. «Применить» → экспорт PNG/SVG для рис. 3 ВКР

Имена таблиц — по табл. 7 отчёта ВКР; в скобках указаны фактические имена ORM, если отличаются.
"""

from __future__ import annotations

import argparse
import html
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

ROW_H = 26
HEADER_H = 28
TABLE_W = 300


@dataclass
class Column:
    text: str


@dataclass
class Table:
    id: str
    name: str
    subtitle: str = ""
    fill: str = "#DBEAFE"
    stroke: str = "#2563EB"
    font_color: str = "#1E3A8A"
    x: int = 0
    y: int = 0
    width: int = TABLE_W
    columns: list[Column] = field(default_factory=list)

    @property
    def height(self) -> int:
        return HEADER_H + len(self.columns) * ROW_H

    @property
    def label(self) -> str:
        if self.subtitle:
            return f"{self.name}<br><font style=\"font-size:10px\">{self.subtitle}</font>"
        return self.name


@dataclass
class Relation:
    id: str
    source: str
    target: str
    label: str = ""
    stroke: str = "#64748B"
    dashed: bool = False
    source_exit: tuple[float, float] = (0.5, 1.0)
    target_entry: tuple[float, float] = (0.5, 0.0)


ROW_STYLE = (
    "text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;"
    "fontFamily=Consolas;fontSize=11;spacingLeft=10;spacingRight=4;"
    "overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];"
    "portConstraint=eastwest;whiteSpace=wrap;html=1;"
)

SWIMLANE_STYLE = (
    "swimlane;startSize=28;rounded=1;shadow=1;fontStyle=1;html=1;align=left;"
    "childLayout=stackLayout;horizontal=1;resizeParent=1;resizeParentMax=0;"
    "collapsible=0;marginBottom=0;swimlaneFillColor=#FFFFFF;"
)

EDGE_STYLE = (
    "edgeStyle=orthogonalEdgeStyle;rounded=1;strokeWidth=2;html=1;"
    "endArrow=ERmany;startArrow=ERone;endFill=0;startFill=0;"
)

# --- Схема: 7 рассылок + 6 студенческих (табл. 7 ВКР) ---

TABLES: list[Table] = [
    Table(
        id="t_users",
        name="users",
        subtitle="общий якорь MAX",
        fill="#DBEAFE",
        stroke="#2563EB",
        font_color="#1E3A8A",
        x=40,
        y=80,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>UQ</b> max_user_id — BIGINT, NOT NULL"),
            Column("username, display_name — VARCHAR(255), NULL"),
            Column("password_verified — BOOLEAN, NOT NULL"),
            Column("password_verified_at, last_login_at — TIMESTAMPTZ"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_chats",
        name="chats",
        subtitle="рассылки",
        fill="#EDE9FE",
        stroke="#7C3AED",
        font_color="#4C1D95",
        x=380,
        y=80,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>UQ</b> max_chat_id — BIGINT, NOT NULL"),
            Column("title — VARCHAR(255), NULL"),
            Column("is_active — BOOLEAN, NOT NULL, DEFAULT true"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_media",
        name="media_files",
        subtitle="ORM: media_assets",
        fill="#E0F2FE",
        stroke="#0284C7",
        font_color="#0C4A6E",
        x=720,
        y=80,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>UQ</b> file_path — VARCHAR(512), NOT NULL"),
            Column("original_filename — VARCHAR(255), NOT NULL"),
            Column("mime_type — VARCHAR(127), NOT NULL"),
            Column("file_size_bytes — BIGINT, NOT NULL"),
            Column("max_upload_type — VARCHAR(16), NOT NULL"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_messages",
        name="messages",
        subtitle="рассылки",
        fill="#D1FAE5",
        stroke="#059669",
        font_color="#064E3B",
        x=40,
        y=340,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>FK</b> author_primary_key → users.primary_key, NULL"),
            Column("<b>FK</b> media_asset_id → media_files.primary_key, NULL"),
            Column("text — VARCHAR(4000), NOT NULL"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_mml",
        name="message_media",
        subtitle="ORM: message_media_links",
        fill="#CCFBF1",
        stroke="#0D9488",
        font_color="#134E4A",
        x=380,
        y=340,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>FK</b> message_primary_key → messages.primary_key"),
            Column("<b>FK</b> media_asset_id → media_files.primary_key"),
            Column("sort_order — INTEGER, NOT NULL, DEFAULT 0"),
            Column("<b>UQ</b> (message_primary_key, media_asset_id)"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_dq",
        name="delivery_queue",
        subtitle="ORM: delivery_queues",
        fill="#FFEDD5",
        stroke="#EA580C",
        font_color="#7C2D12",
        x=720,
        y=320,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>FK</b> message_primary_key → messages.primary_key"),
            Column("<b>FK</b> chat_primary_key → chats.primary_key"),
            Column("scheduled_at — TIMESTAMPTZ, NOT NULL, INDEX"),
            Column("delivered_at — TIMESTAMPTZ, NULL"),
            Column("status — VARCHAR(32), NOT NULL, INDEX"),
            Column("attempts — INTEGER, NOT NULL, DEFAULT 0"),
            Column("last_error — VARCHAR(1000), NULL"),
            Column("<b>UQ</b> (message_primary_key, chat_primary_key)"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_bl",
        name="broadcast_logs",
        subtitle="рассылки",
        fill="#FEE2E2",
        stroke="#DC2626",
        font_color="#7F1D1D",
        x=1060,
        y=340,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("initiated_by — BIGINT, NOT NULL"),
            Column("<b>FK</b> message_primary_key → messages.primary_key, NULL"),
            Column("chat_id — BIGINT, NOT NULL (MAX id, без FK)"),
            Column("sent, failed — INTEGER, NOT NULL"),
            Column("source — VARCHAR(32), NOT NULL, DEFAULT 'bot'"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_roster",
        name="student_roster",
        subtitle="студент · эталон контингента",
        fill="#FEF3C7",
        stroke="#D97706",
        font_color="#78350F",
        x=1420,
        y=80,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("external_student_id — VARCHAR(64), NOT NULL"),
            Column("<b>UQ</b> external_student_id_normalized — VARCHAR(64)"),
            Column("full_name — VARCHAR(255), NOT NULL"),
            Column("full_name_normalized — VARCHAR(255), NOT NULL"),
            Column("study_group — VARCHAR(32), NOT NULL"),
            Column("gender — VARCHAR(16), NOT NULL"),
            Column("study_form — VARCHAR(32), NOT NULL"),
            Column("<b>FK</b> user_primary_key → users.primary_key, NULL"),
            Column("is_active — BOOLEAN, NOT NULL, DEFAULT true"),
            Column("source — VARCHAR(32), NOT NULL"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_ct",
        name="certificate_types",
        subtitle="студент · справочник видов",
        fill="#FCE7F3",
        stroke="#DB2777",
        font_color="#831843",
        x=1420,
        y=460,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>UQ</b> code — VARCHAR(64), NOT NULL"),
            Column("short_title, full_title — VARCHAR(255)"),
            Column("description — TEXT, NULL"),
            Column("requires_variant — BOOLEAN, NOT NULL"),
            Column("sort_order — INTEGER, NOT NULL, DEFAULT 0"),
            Column("is_active — BOOLEAN, NOT NULL, DEFAULT true"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_cv",
        name="certificate_variants",
        subtitle="ORM: certificate_type_variants",
        fill="#FDF2F8",
        stroke="#BE185D",
        font_color="#831843",
        x=1760,
        y=460,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>FK</b> certificate_type_id → certificate_types.primary_key"),
            Column("<b>UQ</b> (certificate_type_id, variant_code)"),
            Column("variant_code — VARCHAR(64), NOT NULL"),
            Column("title — VARCHAR(255), NOT NULL"),
            Column("description — TEXT, NULL"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_cr",
        name="certificate_requests",
        subtitle="студент · обращения",
        fill="#EDE9FE",
        stroke="#6D28D9",
        font_color="#4C1D95",
        x=1420,
        y=720,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>FK</b> student_roster_id → student_roster.primary_key"),
            Column("<b>FK</b> certificate_type_id → certificate_types.primary_key"),
            Column("variant_code — VARCHAR(64), NULL"),
            Column("language — VARCHAR(16), NOT NULL"),
            Column("copies_count — INTEGER, NOT NULL, DEFAULT 1"),
            Column("status — VARCHAR(32), NOT NULL, INDEX"),
            Column("<b>FK</b> assigned_operator_user_pk → users.primary_key, NULL"),
            Column("dean_notified_at — TIMESTAMPTZ, NULL"),
            Column("student_last_notified_at — TIMESTAMPTZ, NULL"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_ce",
        name="certificate_events",
        subtitle="ORM: certificate_request_events",
        fill="#F3E8FF",
        stroke="#9333EA",
        font_color="#581C87",
        x=1760,
        y=720,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>FK</b> certificate_request_id → certificate_requests.primary_key"),
            Column("from_status — VARCHAR(32), NULL"),
            Column("to_status — VARCHAR(32), NOT NULL"),
            Column("<b>FK</b> actor_user_pk → users.primary_key, NULL"),
            Column("created_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
    Table(
        id="t_sib",
        name="student_info_blocks",
        subtitle="студент · справочная страница",
        fill="#ECFCCB",
        stroke="#65A30D",
        font_color="#365314",
        x=1420,
        y=1080,
        columns=[
            Column("<b>PK</b> primary_key — INTEGER, SERIAL"),
            Column("<b>UQ</b> block_key — VARCHAR(64), NOT NULL"),
            Column("title — VARCHAR(255), NOT NULL"),
            Column("content_html — TEXT, NOT NULL"),
            Column("sort_order — INTEGER, NOT NULL, DEFAULT 0"),
            Column("is_active — BOOLEAN, NOT NULL, DEFAULT true"),
            Column("created_at, updated_at — TIMESTAMPTZ, NOT NULL"),
        ],
    ),
]

RELATIONS: list[Relation] = [
    Relation("fk_u_msg", "t_users", "t_messages", "author", "#2563EB", source_exit=(0.5, 1), target_entry=(0.25, 0)),
    Relation("fk_u_roster", "t_users", "t_roster", "MAX после входа", "#D97706", source_exit=(1, 0.5), target_entry=(0, 0.5)),
    Relation("fk_msg_media", "t_messages", "t_media", "первое вложение", "#059669", dashed=True, source_exit=(1, 0.2), target_entry=(0, 0.8)),
    Relation("fk_msg_mml", "t_messages", "t_mml", "N:M", "#0D9488", source_exit=(1, 0.5), target_entry=(0, 0.35)),
    Relation("fk_media_mml", "t_media", "t_mml", "", "#0284C7", source_exit=(0.5, 1), target_entry=(0.5, 0)),
    Relation("fk_msg_dq", "t_messages", "t_dq", "очередь", "#059669", source_exit=(1, 0.65), target_entry=(0, 0.3)),
    Relation("fk_chat_dq", "t_chats", "t_dq", "целевой чат", "#7C3AED", source_exit=(0.5, 1), target_entry=(0.5, 0)),
    Relation("fk_msg_bl", "t_messages", "t_bl", "журнал", "#DC2626", dashed=True, source_exit=(1, 0.85), target_entry=(0, 0.4)),
    Relation("fk_roster_cr", "t_roster", "t_cr", "студент", "#D97706", source_exit=(0.5, 1), target_entry=(0.25, 0)),
    Relation("fk_ct_cr", "t_ct", "t_cr", "вид документа", "#DB2777", source_exit=(0.5, 1), target_entry=(0.75, 0)),
    Relation("fk_ct_cv", "t_ct", "t_cv", "варианты", "#BE185D", source_exit=(1, 0.5), target_entry=(0, 0.5)),
    Relation("fk_cr_ce", "t_cr", "t_ce", "аудит", "#6D28D9", source_exit=(1, 0.4), target_entry=(0, 0.5)),
    Relation("fk_u_ce", "t_users", "t_ce", "actor", "#9333EA", dashed=True, source_exit=(1, 0.85), target_entry=(0.5, 0)),
    Relation("fk_u_cr_op", "t_users", "t_cr", "оператор", "#2563EB", dashed=True, source_exit=(1, 0.65), target_entry=(0, 0.55)),
]


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _table_swimlane(table: Table) -> str:
    style = (
        f"{SWIMLANE_STYLE}fillColor={table.fill};strokeColor={table.stroke};"
        f"fontColor={table.font_color};"
    )
    lines = [
        f'        <mxCell id="{table.id}" parent="1" style="{style}" '
        f'value="{_esc(table.label)}" vertex="1">',
        f'          <mxGeometry height="{table.height}" width="{table.width}" '
        f'x="{table.x}" y="{table.y}" as="geometry" />',
        "        </mxCell>",
    ]
    for i, col in enumerate(table.columns):
        y = HEADER_H + i * ROW_H if i == 0 else None
        geom_y = f'y="{y}" ' if y is not None else ""
        lines.append(
            f'        <mxCell id="{table.id}_r{i}" parent="{table.id}" style="{ROW_STYLE}" '
            f'value="{_esc(col.text)}" vertex="1">'
        )
        if i == 0:
            lines.append(
                f'          <mxGeometry height="{ROW_H}" width="{table.width}" {geom_y}as="geometry" />'
            )
        else:
            lines.append(f'          <mxGeometry height="{ROW_H}" width="{table.width}" as="geometry" />')
        lines.append("        </mxCell>")
    return "\n".join(lines)


def _relation_edge(rel: Relation) -> str:
    dashed = "dashed=1;" if rel.dashed else ""
    style = f"{EDGE_STYLE}{dashed}strokeColor={rel.stroke};"
    ex, ey = rel.source_exit
    tx, ty = rel.target_entry
    label_attr = f'value="{_esc(rel.label)}" ' if rel.label else ""
    return "\n".join(
        [
            f'        <mxCell id="{rel.id}" edge="1" parent="1" source="{rel.source}" target="{rel.target}" '
            f'style="{style}" {label_attr}'
            f'exitX="{ex}" exitY="{ey}" entryX="{tx}" entryY="{ty}">',
            '          <mxGeometry relative="1" as="geometry" />',
            "        </mxCell>",
        ]
    )


def build_graph_model() -> str:
    zone_broadcast = (
        "        <mxCell id=\"zone_broadcast\" parent=\"1\" "
        "style=\"rounded=0;whiteSpace=wrap;html=1;fillColor=#F8FAFC;strokeColor=#94A3B8;"
        "dashed=1;dashPattern=8 8;fontSize=11;fontColor=#475569;align=left;verticalAlign=top;\" "
        "value=\"&lt;b&gt;Подсистема рассылок&lt;/b&gt; (табл. 7, строки 1–7)\" vertex=\"1\">"
        "\n          <mxGeometry height=\"620\" width=\"1360\" x=\"20\" y=\"40\" as=\"geometry\" />"
        "\n        </mxCell>"
    )
    zone_student = (
        "        <mxCell id=\"zone_student\" parent=\"1\" "
        "style=\"rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#D97706;"
        "dashed=1;dashPattern=8 8;fontSize=11;fontColor=#78350F;align=left;verticalAlign=top;\" "
        "value=\"&lt;b&gt;Подсистема студенческих сервисов&lt;/b&gt; (табл. 7, строки 8–13)\" vertex=\"1\">"
        "\n          <mxGeometry height=\"1180\" width=\"700\" x=\"1400\" y=\"40\" as=\"geometry\" />"
        "\n        </mxCell>"
    )
    title = (
        "        <mxCell id=\"title\" parent=\"1\" "
        "style=\"rounded=0;whiteSpace=wrap;html=1;fillColor=#F1F5F9;strokeColor=#94A3B8;"
        "align=left;verticalAlign=middle;fontSize=13;fontStyle=1\" "
        "value=\"Логическая схема PostgreSQL — 13 таблиц (рис. 3 ВКР). "
        "PK: primary_key на всех сущностях (Base). Имена ORM в подписях, где отличаются от табл. 7.\" "
        "vertex=\"1\">"
        "\n          <mxGeometry height=\"44\" width=\"2080\" x=\"20\" y=\"0\" as=\"geometry\" />"
        "\n        </mxCell>"
    )
    parts: list[str] = [
        '    <mxGraphModel dx="2000" dy="1200" grid="1" gridSize="10" guides="1" tooltips="1" '
        'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="2200" pageHeight="1300" '
        'math="0" shadow="0">',
        "      <root>",
        '        <mxCell id="0" />',
        '        <mxCell id="1" parent="0" />',
        title,
        zone_broadcast,
        zone_student,
    ]
    parts.extend(_table_swimlane(t) for t in TABLES)
    parts.extend(_relation_edge(r) for r in RELATIONS)
    parts.extend(["      </root>", "    </mxGraphModel>"])
    return "\n".join(parts)


def build_mxfile() -> str:
    graph = build_graph_model()
    return "\n".join(
        [
            '<mxfile host="app.diagrams.net" agent="generate_drawio_schema.py" version="22.1.0" type="device">',
            '  <diagram id="logical-pg-13" name="Логическая схема PostgreSQL (13 таблиц)">',
            graph,
            "  </diagram>",
            "</mxfile>",
        ]
    )


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(__file__).with_name("max-bot-database.drawio"),
        help="Путь к выходному .drawio (по умолчанию: max-bot-database.drawio рядом со скриптом)",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Вывести только mxGraphModel (для вставки через «Редактировать диаграмму»)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    content = build_graph_model() if args.stdout else build_mxfile()
    if args.stdout:
        print(content)
    else:
        args.output.write_text(content, encoding="utf-8")
        print(f"Записано: {args.output.resolve()}")
        print("Экспорт PNG: draw.io → Файл → Экспорт → PNG (масштаб 200 %, рамка по содержимому)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
