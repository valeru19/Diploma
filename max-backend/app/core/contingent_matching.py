"""Нормализация реквизитов зачётной книжки и ФИО для сверки со справочником контингента."""

import re

_YO_TO_E = str.maketrans({"ё": "е", "Ё": "Е"})


def normalize_student_id(value: str) -> str:
    """Приводит номер зачётной книжки к каноническому виду для поиска в БД."""
    stripped = value.strip().lower()
    return re.sub(r"[\s\-_]", "", stripped)


def normalize_full_name(value: str) -> str:
    """Приводит ФИО к каноническому виду: регистр, пробелы, буква ё."""
    collapsed = re.sub(r"\s+", " ", value.strip().translate(_YO_TO_E).lower())
    return collapsed
