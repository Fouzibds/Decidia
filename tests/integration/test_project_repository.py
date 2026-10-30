"""Cycle enregistrer/rouvrir et refus des fichiers invalides (E18)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from decidia.core.validation import Severity, Validator
from decidia.models import (
    SCHEMA_VERSION,
    CriterionKind,
    DecisionProject,
    DecisionTree,
    Direction,
    MethodConfig,
    Node,
    NodeKind,
    NormalizationTechnique,
    PairwiseMatrix,
    PayoffMatrix,
    QualitativeScale,
    WeightingMethod,
)
from decidia.services import ProjectFormatError, ProjectRepository


@pytest.fixture
def repository() -> ProjectRepository:
    return ProjectRepository()


def _full_project() -> DecisionProject:
    project = DecisionProject(
        name="Choix du fournisseur stratégique",
        description="Sélection annuelle — été 2026",
        decision_maker="Direction des achats",
        alternative_label="Fournisseur",
    )
    project.add_alternative("Tassili Précision", "Sous-traitant local")
    project.add_alternative("Atlas Métal", active=False)
    project.add_criterion(
        "Prix unitaire", "DA", Direction.MINIMIZE, lower_bound=0, description="Hors taxes"
    )
    project.add_criterion(
        "Service",
        direction=Direction.MAXIMIZE,
        kind=CriterionKind.QUALITATIVE,
        scale=QualitativeScale.from_pairs([("Mauvais", 1), ("Bon", 3)]),
    )
    project.set_cell("A1", "C1", 1234.5)
    project.set_cell("A1", "C2", "Bon")
    project.set_cell("A2", "C2", "abc")
    project.set_weight("C1", 0.7)
    project.set_weight("C2", 0.3)

    matrix = PairwiseMatrix(["C1", "C2"])
    matrix.set("C1", "C2", 3)
    project.active_weight_set.set_ahp(matrix, 0.02)
    scenario = project.add_weight_set("Prix prioritaire")
    scenario.set_weight("C1", 0.9)
    project.set_active_weight_set(scenario.id)

    project.set_method_config(
        MethodConfig("saw", NormalizationTechnique.MIN_MAX, {"note": "été"})
    )
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": 0.5}))
    project.set_payoff_matrix(
        PayoffMatrix(["A1"], ["Forte", "Faible"], [[10.0, None]], probabilities=[0.6, 0.4])
    )
    project.set_decision_tree(
        DecisionTree(
            Node(
                "N1",
                NodeKind.DECISION,
                "Choix",
                children=[Node("N2", NodeKind.TERMINAL, "Fin", payoff=5.0)],
            )
        )
    )
    return project


def test_round_trip_loses_nothing(repository: ProjectRepository, tmp_path: Path) -> None:
    project = _full_project()
    path = repository.save(project, tmp_path / "projet.moad.json")
    loaded = repository.load(path)
    assert loaded == project
    assert loaded.created_at == project.created_at
    assert loaded.modified_at == project.modified_at
    assert loaded.active_weight_set.id == "W2"
    assert loaded.weight_sets[0].method is WeightingMethod.AHP
    assert loaded.weight_sets[0].ahp_matrix.get("C2", "C1") == pytest.approx(1 / 3)
    assert loaded.cell("A2", "C2") == "abc"


def test_second_round_trip_gives_the_same_file(
    repository: ProjectRepository, tmp_path: Path
) -> None:
    first = repository.save(_full_project(), tmp_path / "a.moad.json")
    second = repository.save(repository.load(first), tmp_path / "b.moad.json")
    assert first.read_bytes() == second.read_bytes()


def test_loaded_project_validates_like_the_original(
    repository: ProjectRepository, tmp_path: Path
) -> None:
    project = _full_project()
    loaded = repository.load(repository.save(project, tmp_path / "p.moad.json"))
    assert Validator().validate(loaded) == Validator().validate(project)


def test_file_is_versioned_readable_json(repository: ProjectRepository, tmp_path: Path) -> None:
    path = repository.save(_full_project(), tmp_path / "p.moad.json")
    text = path.read_text(encoding="utf-8")
    document = json.loads(text)
    assert document["schema_version"] == SCHEMA_VERSION
    assert document["format"] == "decidia-project"
    assert "Tassili Précision" in text
    assert text.count("\n") > 50


def test_extension_is_added(repository: ProjectRepository, tmp_path: Path) -> None:
    path = repository.save(DecisionProject(), tmp_path / "projet")
    assert path.name == "projet.moad.json"


def test_save_replaces_an_existing_file_and_leaves_no_temp_file(
    repository: ProjectRepository, tmp_path: Path
) -> None:
    path = tmp_path / "p.moad.json"
    repository.save(DecisionProject(name="Avant"), path)
    repository.save(DecisionProject(name="Après"), path)
    assert repository.load(path).name == "Après"
    assert [item.name for item in tmp_path.iterdir()] == ["p.moad.json"]


def test_failed_save_keeps_the_previous_file(
    repository: ProjectRepository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = repository.save(DecisionProject(name="Avant"), tmp_path / "p.moad.json")

    def fail(*_: object) -> None:
        raise OSError("disque plein")

    monkeypatch.setattr("os.replace", fail)
    with pytest.raises(OSError, match="disque plein"):
        repository.save(DecisionProject(name="Après"), path)
    monkeypatch.undo()
    assert repository.load(path).name == "Avant"
    assert [item.name for item in tmp_path.iterdir()] == ["p.moad.json"]


def test_file_with_bom_is_accepted(repository: ProjectRepository, tmp_path: Path) -> None:
    path = repository.save(DecisionProject(name="Bloc-notes"), tmp_path / "p.moad.json")
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert repository.load(path).name == "Bloc-notes"


def _load_failure(repository: ProjectRepository, path: Path) -> ProjectFormatError:
    with pytest.raises(ProjectFormatError) as caught:
        repository.load(path)
    issue = caught.value.issue
    assert issue.code == "E18"
    assert issue.severity is Severity.BLOCKING
    assert str(caught.value) == issue.message
    return caught.value


def _document(project: DecisionProject) -> dict:
    return {"format": "decidia-project", "schema_version": 1, "project": project.to_dict()}


@pytest.mark.parametrize("version", [2, 99, 0, "1", None, 1.0, True, [1]])
def test_e18_unknown_schema_version(
    repository: ProjectRepository, tmp_path: Path, version: object
) -> None:
    path = tmp_path / "p.moad.json"
    path.write_text(
        json.dumps({**_document(DecisionProject()), "schema_version": version}), encoding="utf-8"
    )
    error = _load_failure(repository, path)
    assert "Version de schéma inconnue" in error.issue.message
    assert "version prise en charge : 1" in error.issue.message


def test_e18_missing_schema_version(repository: ProjectRepository, tmp_path: Path) -> None:
    document = _document(DecisionProject())
    del document["schema_version"]
    path = tmp_path / "p.moad.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    assert "schema_version" in _load_failure(repository, path).issue.message


def test_e18_missing_file(repository: ProjectRepository, tmp_path: Path) -> None:
    error = _load_failure(repository, tmp_path / "absent.moad.json")
    assert "Impossible de lire absent.moad.json" in error.issue.message


def test_e18_invalid_json_gives_the_line(repository: ProjectRepository, tmp_path: Path) -> None:
    path = tmp_path / "p.moad.json"
    path.write_text('{\n  "format": "decidia-project",\n  oups\n}', encoding="utf-8")
    error = _load_failure(repository, path)
    assert error.issue.line == 3
    assert error.issue.message.startswith("Ligne 3 de p.moad.json : JSON invalide")


def test_e18_not_utf8(repository: ProjectRepository, tmp_path: Path) -> None:
    path = tmp_path / "p.moad.json"
    path.write_bytes(b"\xff\xfe\x00\x01")
    assert "UTF-8" in _load_failure(repository, path).issue.message


def test_e18_nan_is_refused(repository: ProjectRepository, tmp_path: Path) -> None:
    path = tmp_path / "p.moad.json"
    path.write_text('{"format": NaN}', encoding="utf-8")
    assert "JSON invalide" in _load_failure(repository, path).issue.message


def test_e18_too_deep_structure(repository: ProjectRepository, tmp_path: Path) -> None:
    path = tmp_path / "p.moad.json"
    path.write_text("[" * 200000 + "]" * 200000, encoding="utf-8")
    _load_failure(repository, path)


@pytest.mark.parametrize(
    "content",
    ["[]", "42", '{"format": "autre"}', '{"format": "decidia-project", "schema_version": 1}'],
)
def test_e18_wrong_format(repository: ProjectRepository, tmp_path: Path, content: str) -> None:
    path = tmp_path / "p.moad.json"
    path.write_text(content, encoding="utf-8")
    _load_failure(repository, path)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.pop("criteria"),
        lambda p: p.update(alternatives="x"),
        lambda p: p.update(created_at="hier"),
        lambda p: p["criteria"].append({"id": "C9", "name": "x", "direction": "haut"}),
        lambda p: p["criteria"].append({"id": "C9", "name": "x", "lower_bound": 2, "upper_bound": 1}),
        lambda p: p["weight_sets"][0].update(method="magie"),
        lambda p: p["weight_sets"][0]["weights"].update(C1=None),
        lambda p: p.update(payoff_matrix={"alternatives": []}),
    ],
)
def test_e18_corrupted_project(
    repository: ProjectRepository, tmp_path: Path, project: DecisionProject, mutate
) -> None:
    document = _document(project)
    mutate(document["project"])
    path = tmp_path / "p.moad.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    _load_failure(repository, path)
