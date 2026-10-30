"""Import CSV/Excel (E18) et exports."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from decidia.models import DecisionProject, DecisionTree, Node, NodeKind, PayoffMatrix
from decidia.services import ExportService, ProjectFormatError, ProjectService


@pytest.fixture
def service(project: DecisionProject) -> ProjectService:
    result = ProjectService()
    result._adopt(project, None)
    return result


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_import_csv_updates_and_creates(service: ProjectService, tmp_path: Path) -> None:
    path = _write(tmp_path / "m.csv", "Fournisseur;Prix;Délai\nF1;90,5;3\nF3;80;4\n")
    report = service.import_matrix(path)
    assert report.rows == 2
    assert report.created_alternatives == ("F3",)
    assert report.created_criteria == ("Délai",)
    assert service.project.cell("A1", "C1") == "90,5"
    assert service.project.criterion("C3").name == "Délai"
    assert not service.validation.by_code("E04")
    assert service.validation.by_code("E08")


def test_import_detects_the_delimiter(service: ProjectService, tmp_path: Path) -> None:
    path = _write(tmp_path / "m.csv", "Nom,Prix\nF1,70\n")
    service.import_matrix(path)
    assert service.project.cell("A1", "C1") == "70"


def test_import_matches_names_ignoring_case(service: ProjectService, tmp_path: Path) -> None:
    report = service.import_matrix(_write(tmp_path / "m.csv", "x;PRIX\nf1;5\n"))
    assert report.created_alternatives == ()
    assert report.created_criteria == ()


def test_import_can_be_undone_in_one_step(service: ProjectService, tmp_path: Path) -> None:
    service.import_matrix(_write(tmp_path / "m.csv", "x;Neuf\nNouveau;5\n"))
    service.undo()
    assert len(service.project.criteria) == 2
    assert len(service.project.alternatives) == 2


def test_import_windows_encoding(service: ProjectService, tmp_path: Path) -> None:
    path = tmp_path / "m.csv"
    path.write_bytes("x;Qualité\nF1;5\n".encode("cp1252"))
    assert service.import_matrix(path).created_criteria == ()


def test_import_with_bom(service: ProjectService, tmp_path: Path) -> None:
    path = tmp_path / "m.csv"
    path.write_bytes("x;Prix\nF1;5\n".encode("utf-8-sig"))
    assert service.import_matrix(path).created_criteria == ()


def test_e18_line_of_the_specification(service: ProjectService, tmp_path: Path) -> None:
    path = _write(tmp_path / "m.csv", "a;b;c;d;e\n1;2;3;4;5\n1;2;3;4;5\n1;2;3;4\n")
    before = service.project.to_dict()
    with pytest.raises(ProjectFormatError) as caught:
        service.import_matrix(path)
    assert caught.value.issue.code == "E18"
    assert caught.value.issue.message == "Ligne 4 du CSV : 5 colonnes attendues, 4 trouvées."
    assert service.project.to_dict() == before
    assert not service.can_undo


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("", "aucune ligne"),
        ("seul\n1\n", "au moins 2 colonnes"),
        ("a;;c\n1;2;3\n", "n'a pas de nom"),
        ("a;b\n;2\n", "n'a pas de nom d'alternative"),
        ("a;b;B\n1;2;3\n", "colonne en double"),
        ("a;b\nx;1\nX;2\n", "ligne en double"),
    ],
)
def test_e18_bad_tables(
    service: ProjectService, tmp_path: Path, content: str, expected: str
) -> None:
    with pytest.raises(ProjectFormatError, match=expected):
        service.import_matrix(_write(tmp_path / "m.csv", content))


def test_e18_missing_file(service: ProjectService, tmp_path: Path) -> None:
    with pytest.raises(ProjectFormatError, match="Impossible de lire"):
        service.import_matrix(tmp_path / "absent.csv")


def test_import_excel(service: ProjectService, tmp_path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Nom", "Prix", "Service"])
    sheet.append(["F1", 75.5, 3])
    path = tmp_path / "m.xlsx"
    workbook.save(path)
    report = service.import_matrix(path)
    assert service.project.cell("A1", "C1") == 75.5
    assert report.created_criteria == ("Service",)


def test_e18_broken_excel_file(service: ProjectService, tmp_path: Path) -> None:
    path = tmp_path / "m.xlsx"
    path.write_bytes(b"pas un classeur")
    with pytest.raises(ProjectFormatError, match="classeur Excel"):
        service.import_matrix(path)


def test_e18_excel_message_names_the_workbook(service: ProjectService, tmp_path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["a", "b"])
    sheet.append(["x", 1, 2])
    path = tmp_path / "m.xlsx"
    workbook.save(path)
    with pytest.raises(ProjectFormatError, match="Ligne 1 du classeur"):
        service.import_matrix(path)


def test_short_excel_row_becomes_missing_values(service: ProjectService, tmp_path: Path) -> None:
    # Une feuille Excel est rectangulaire : une cellule vide se traite ensuite par E03.
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Nom", "Prix", "Qualité"])
    sheet.append(["F1", 75])
    path = tmp_path / "m.xlsx"
    workbook.save(path)
    service.import_matrix(path)
    assert service.project.cell("A1", "C2") is None
    assert service.validation.by_code("E03")


def test_import_alternatives(service: ProjectService, tmp_path: Path) -> None:
    path = _write(tmp_path / "a.csv", "Nom;Description\nF1;déjà là\nF3;Nouveau\n")
    assert service.import_alternatives(path) == 2
    assert [item.name for item in service.project.alternatives] == ["F1", "F2", "F3"]
    assert service.project.alternatives[2].description == "Nouveau"


def test_import_alternatives_refuses_missing_names(service: ProjectService, tmp_path: Path) -> None:
    with pytest.raises(ProjectFormatError):
        service.import_alternatives(_write(tmp_path / "a.csv", "Nom;Description\n;x\n"))
    with pytest.raises(ProjectFormatError):
        service.import_alternatives(_write(tmp_path / "b.csv", "Nom;Description\nx\n"))


def test_matrix_export_can_be_imported_back(service: ProjectService, tmp_path: Path) -> None:
    for name in ("m.csv", "m.xlsx"):
        path = ExportService().export_matrix(service.project, tmp_path / name)
        other = ProjectService()
        other.import_matrix(path)
        assert [item.name for item in other.project.criteria] == ["Prix", "Qualité"]
        assert [item.name for item in other.project.alternatives] == ["F1", "F2"]
        assert float(other.project.cell("A2", "C1")) == 120


def _analysed(service: ProjectService) -> ProjectService:
    third = service.add_alternative("F3")
    service.set_cell(third.id, "C1", 110)
    service.set_cell(third.id, "C2", 5)
    service.set_payoff_matrix(
        PayoffMatrix(["A1", "A2"], ["Forte"], [[1.0], [2.0]], probabilities=[1.0])
    )
    leaf = Node("N2", NodeKind.TERMINAL, payoff=5.0)
    service.set_decision_tree(DecisionTree(Node("N1", NodeKind.DECISION, children=[leaf])))
    service.run_methods()
    service.recommend()
    service.evaluate_uncertainty()
    service.solve_tree()
    return service


def test_json_export_contains_everything(service: ProjectService, tmp_path: Path) -> None:
    path = ExportService().export_json(tmp_path / "r.json", _analysed(service).bundle())
    data = json.loads(path.read_text(encoding="utf-8"))
    assert set(data) >= {
        "project",
        "results",
        "comparison",
        "monte_carlo",
        "thresholds",
        "recommendation",
        "uncertainty",
        "decision_tree",
    }
    assert len(data["results"]) == 5
    assert data["comparison"]["global"]["borda"]["label"] == "Borda"


def test_json_export_of_a_partial_bundle(service: ProjectService, tmp_path: Path) -> None:
    path = ExportService().export_json(tmp_path / "r.json", service.bundle())
    assert json.loads(path.read_text(encoding="utf-8"))["results"] == {}


def test_excel_export_has_one_sheet_per_method(service: ProjectService, tmp_path: Path) -> None:
    path = ExportService().export_excel(tmp_path / "r.xlsx", _analysed(service).bundle())
    workbook = load_workbook(path)
    assert workbook.sheetnames == [
        "Synthèse",
        "Spearman",
        "SAW",
        "TOPSIS",
        "AHP",
        "ELECTRE I",
        "PROMETHEE II",
        "Incertitude",
    ]
    summary = [row for row in workbook["Synthèse"].iter_rows(values_only=True)]
    assert summary[0][0] == "Fournisseur"
    assert summary[0][1] == "Rang SAW"
    assert any(row[0] == "Recommandation" for row in summary)
    sheet = list(workbook["TOPSIS"].iter_rows(values_only=True))
    assert sheet[0] == ("Alternative", "Score", "Rang") + (None,) * (len(sheet[0]) - 3)
    assert any(row[0] == "Solutions idéales" for row in sheet)


def test_excel_export_without_results(service: ProjectService, tmp_path: Path) -> None:
    path = ExportService().export_excel(tmp_path / "r.xlsx", service.bundle())
    assert load_workbook(path).sheetnames == ["Synthèse"]


def test_csv_export(service: ProjectService, tmp_path: Path) -> None:
    written = ExportService().export_csv(tmp_path / "csv", _analysed(service).bundle())
    assert [path.name for path in written] == [
        "classement.csv",
        "saw.csv",
        "topsis.csv",
        "ahp.csv",
        "electre_i.csv",
        "promethee_ii.csv",
    ]
    with written[0].open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream, delimiter=";"))
    assert rows[0][:2] == ["Fournisseur", "Rang SAW"]
    with written[1].open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream, delimiter=";"))
    assert "," in rows[1][1] or rows[1][1] in {"0", "1"}


def test_write_bytes(tmp_path: Path) -> None:
    path = ExportService().write_bytes(tmp_path / "x.png", b"data")
    assert path.read_bytes() == b"data"
