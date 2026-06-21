from app.core.contingent_matching import normalize_full_name, normalize_student_id


def test_normalize_student_id_strips_and_lowercases() -> None:
    assert normalize_student_id("  AB-12 345 ") == "ab12345"


def test_normalize_full_name_collapses_spaces_and_yo() -> None:
    assert normalize_full_name("  Иванов  Ёлкин  ") == "иванов елкин"
