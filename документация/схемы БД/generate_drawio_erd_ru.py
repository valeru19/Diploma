#!/usr/bin/env python3
"""
Компактная ER-диаграмма на русском для draw.io (без артефактов dbdiagram).

Запуск:
  python generate_drawio_erd_ru.py
  python generate_drawio_erd_ru.py -o max-bot-database-ru.drawio

Экспорт PNG: diagrams.net → Файл → Экспорт → PNG, масштаб 200 %, рамка по содержимому.
"""

from __future__ import annotations

import argparse
import html
from dataclasses import dataclass, field
from pathlib import Path

ROW_H = 22
HEADER_H = 26
W = 220


@dataclass
class Col:
    text: str


@dataclass
class Ent:
    id: str
    title: str
    x: int
    y: int
    fill: str
    stroke: str
    cols: list[Col] = field(default_factory=list)

    @property
    def h(self) -> int:
        return HEADER_H + len(self.cols) * ROW_H


@dataclass
class Link:
    id: str
    src: str
    dst: str
    sx: float = 0.5
    sy: float = 1.0
    dx: float = 0.5
    dy: float = 0.0


ENTITIES: list[Ent] = [
    Ent("e_users", "пользователи", 40, 380, "#DBEAFE", "#2563EB", [
        Col("ид int PK"),
        Col("ид_max bigint NN"),
        Col("пароль_подтвержден bool NN"),
    ]),
    Ent("e_chats", "беседы", 40, 40, "#EDE9FE", "#7C3AED", [
        Col("ид int PK"),
        Col("ид_чата_max bigint NN"),
        Col("название varchar"),
        Col("активна bool NN"),
    ]),
    Ent("e_messages", "сообщения", 300, 200, "#D1FAE5", "#059669", [
        Col("ид int PK"),
        Col("ид_автора int FK"),
        Col("текст varchar NN"),
    ]),
    Ent("e_media", "медиафайлы", 560, 40, "#E0F2FE", "#0284C7", [
        Col("ид int PK"),
        Col("путь varchar NN"),
        Col("тип_mime varchar NN"),
    ]),
    Ent("e_mm", "медиа_сообщения", 560, 200, "#CCFBF1", "#0D9488", [
        Col("ид int PK"),
        Col("ид_сообщения int FK NN"),
        Col("ид_медиа int FK NN"),
        Col("порядок int NN"),
    ]),
    Ent("e_dq", "очередь_доставки", 300, 400, "#FFEDD5", "#EA580C", [
        Col("ид int PK"),
        Col("ид_сообщения int FK NN"),
        Col("ид_беседы int FK NN"),
        Col("статус varchar NN"),
        Col("запланировано timestamptz NN"),
    ]),
    Ent("e_bl", "журнал_рассылок", 560, 400, "#FEE2E2", "#DC2626", [
        Col("ид int PK"),
        Col("ид_сообщения int FK"),
        Col("ид_чата bigint NN"),
        Col("доставлено int NN"),
        Col("ошибка int NN"),
    ]),
    Ent("e_roster", "справочник_контингента", 860, 40, "#FEF3C7", "#D97706", [
        Col("ид int PK"),
        Col("ид_норм varchar NN"),
        Col("фио varchar NN"),
        Col("группа varchar NN"),
        Col("ид_пользователя int FK"),
    ]),
    Ent("e_ct", "виды_документов", 860, 280, "#FCE7F3", "#DB2777", [
        Col("ид int PK"),
        Col("код varchar NN"),
        Col("нужен_вариант bool NN"),
    ]),
    Ent("e_cv", "варианты_документов", 1120, 280, "#FDF2F8", "#BE185D", [
        Col("ид int PK"),
        Col("ид_вида int FK NN"),
        Col("код_варианта varchar NN"),
    ]),
    Ent("e_cr", "обращения", 860, 480, "#EDE9FE", "#6D28D9", [
        Col("ид int PK"),
        Col("ид_контингента int FK NN"),
        Col("ид_вида int FK NN"),
        Col("статус varchar NN"),
        Col("экземпляров int NN"),
        Col("ид_оператора int FK"),
    ]),
    Ent("e_ce", "события_обращений", 1120, 480, "#F3E8FF", "#9333EA", [
        Col("ид int PK"),
        Col("ид_обращения int FK NN"),
        Col("статус_был varchar"),
        Col("статус_стал varchar NN"),
        Col("ид_исполнителя int FK"),
    ]),
    Ent("e_sib", "блоки_справки", 860, 680, "#ECFCCB", "#65A30D", [
        Col("ид int PK"),
        Col("ключ varchar NN"),
        Col("заголовок varchar NN"),
        Col("текст_html text NN"),
    ]),
]

LINKS: list[Link] = [
    Link("l1", "e_users", "e_messages", 1, 0.5, 0, 0.5),
    Link("l2", "e_users", "e_roster", 1, 0.35, 0, 0.5),
    Link("l3", "e_users", "e_cr", 0.5, 1, 0.2, 0),
    Link("l4", "e_users", "e_ce", 1, 0.7, 0.3, 0),
    Link("l5", "e_messages", "e_mm", 1, 0.3, 0, 0.5),
    Link("l6", "e_media", "e_mm", 0.5, 1, 0.5, 0),
    Link("l7", "e_messages", "e_dq", 0.5, 1, 0.3, 0),
    Link("l8", "e_chats", "e_dq", 1, 0.5, 0, 0.7),
    Link("l9", "e_messages", "e_bl", 1, 0.6, 0, 0.4),
    Link("l10", "e_roster", "e_cr", 0.5, 1, 0.2, 0),
    Link("l11", "e_ct", "e_cr", 0.5, 1, 0.8, 0),
    Link("l12", "e_ct", "e_cv", 1, 0.5, 0, 0.5),
    Link("l13", "e_cr", "e_ce", 1, 0.4, 0, 0.5),
]

ROW_STYLE = (
    "text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;"
    "fontFamily=Arial;fontSize=11;spacingLeft=8;overflow=hidden;"
    "rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;html=1;"
)
SWIM = (
    "swimlane;startSize=26;rounded=0;shadow=0;fontStyle=1;html=1;align=center;"
    "childLayout=stackLayout;horizontal=1;resizeParent=1;collapsible=0;"
    "swimlaneFillColor=#FFFFFF;fontSize=12;"
)
EDGE = (
    "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;"
    "html=1;strokeWidth=1;strokeColor=#64748B;endArrow=ERmany;startArrow=ERone;"
    "endFill=0;startFill=0;"
)


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _entity(e: Ent) -> str:
    style = f"{SWIM}fillColor={e.fill};strokeColor={e.stroke};fontColor=#1E293B;"
    lines = [
        f'<mxCell id="{e.id}" value="{_esc(e.title)}" style="{style}" vertex="1" parent="1">',
        f'  <mxGeometry x="{e.x}" y="{e.y}" width="{W}" height="{e.h}" as="geometry"/>',
        "</mxCell>",
    ]
    for i, c in enumerate(e.cols):
        lines += [
            f'<mxCell id="{e.id}_r{i}" value="{_esc(c.text)}" style="{ROW_STYLE}" vertex="1" parent="{e.id}">',
            f'  <mxGeometry y="{HEADER_H + i * ROW_H if i else HEADER_H}" width="{W}" height="{ROW_H}" as="geometry"/>',
            "</mxCell>",
        ]
    return "\n".join(lines)


def _link(l: Link) -> str:
    return "\n".join([
        f'<mxCell id="{l.id}" edge="1" parent="1" source="{l.src}" target="{l.dst}" style="{EDGE}"',
        f'  exitX="{l.sx}" exitY="{l.sy}" entryX="{l.dx}" entryY="{l.dy}">',
        '  <mxGeometry relative="1" as="geometry"/>',
        "</mxCell>",
    ])


def build() -> str:
    parts = [
        '<mxfile host="app.diagrams.net" agent="generate_drawio_erd_ru.py" version="22.1.0">',
        '  <diagram id="erd-ru" name="ER-диаграмма (рус.)">',
        '    <mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" guides="1" page="1"',
        '      pageWidth="1400" pageHeight="900">',
        "      <root>",
        '        <mxCell id="0"/>',
        '        <mxCell id="1" parent="0"/>',
        '        <mxCell id="title" value="Логическая ER-диаграмма PostgreSQL (13 сущностей)"',
        '          style="text;html=1;fontSize=14;fontStyle=1;align=left;" vertex="1" parent="1">',
        '          <mxGeometry x="40" y="8" width="500" height="24" as="geometry"/>',
        "        </mxCell>",
    ]
    parts.extend(_entity(e) for e in ENTITIES)
    parts.extend(_link(l) for l in LINKS)
    parts += ["      </root>", "    </mxGraphModel>", "  </diagram>", "</mxfile>"]
    return "\n".join(parts)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("-o", type=Path, default=Path(__file__).with_name("max-bot-database-ru.drawio"))
    args = p.parse_args()
    args.o.write_text(build(), encoding="utf-8")
    print(f"Записано: {args.o.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
