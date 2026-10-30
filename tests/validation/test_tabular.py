"""E18 : contrôle réutilisable des lignes d'un tableau importé."""

from __future__ import annotations

from decidia.core.validation import Severity, check_tabular_rows


def test_valid_table() -> None:
    assert check_tabular_rows([["a", "b"], [1, 2], [3, 4]]) == []


def test_lines_are_numbered_from_one_with_the_header() -> None:
    rows = [
        ["a", "b", "c", "d", "e"],
        [1, 2, 3, 4, 5],
        [1, 2, 3, 4, 5],
        [1, 2, 3, 4],
    ]
    issues = check_tabular_rows(rows, source="CSV")
    assert len(issues) == 1
    assert issues[0].code == "E18"
    assert issues[0].severity is Severity.BLOCKING
    assert issues[0].line == 4
    assert issues[0].message == "Ligne 4 du CSV : 5 colonnes attendues, 4 trouvées."


def test_expected_columns_can_be_imposed_on_the_header() -> None:
    issues = check_tabular_rows([["a", "b"], [1, 2, 3]], expected_columns=3)
    assert [issue.line for issue in issues] == [1]


def test_each_bad_line_is_reported() -> None:
    issues = check_tabular_rows([["a", "b"], [1], [1, 2, 3], [1, 2]])
    assert [issue.line for issue in issues] == [2, 3]


def test_blank_lines_are_skipped_but_keep_their_number() -> None:
    issues = check_tabular_rows([["a", "b"], [], ["", None], [1]])
    assert [issue.line for issue in issues] == [4]


def test_rows_can_be_a_generator() -> None:
    assert check_tabular_rows(row for row in [["a"], [1]]) == []


def test_empty_table() -> None:
    issues = check_tabular_rows([])
    assert issues[0].code == "E18"
    assert issues[0].message == "Le fichier ne contient aucune ligne."
    assert len(check_tabular_rows([[], [""]])) == 1
