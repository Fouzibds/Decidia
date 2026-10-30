"""AHP, classement des alternatives : section 7.4, exemples calculés à la main."""

from __future__ import annotations

import numpy as np
import pytest

from decidia.core.mcda import AHPMethod
from decidia.core.problem import DecisionProblem
from decidia.core.validation import Validator
from decidia.models import DecisionProject, MethodConfig, PairwiseMatrix


def test_scoring_mode_by_hand() -> None:
    # Normalisation par la somme : C1 (max) = x / 4 ; C2 (min) = (1/x) / (1 + 1/3) = 3/4 ; 1/4.
    problem = DecisionProblem.from_arrays([[1, 1], [3, 3]], [True, False])
    result = AHPMethod().run(problem, np.array([0.5, 0.5]))
    assert result.scores == pytest.approx((0.25 / 2 + 0.75 / 2, 0.75 / 2 + 0.25 / 2))
    assert result.ranks == (1, 1)
    assert [table.title for table in result.tables] == [
        "Priorités des alternatives par critère",
        "Priorités pondérées",
        "Poids des critères",
    ]


def _matrix(value: float) -> dict:
    matrix = PairwiseMatrix(["A1", "A2", "A3"])
    matrix.set("A1", "A2", value)
    matrix.set("A1", "A3", value * value)
    matrix.set("A2", "A3", value)
    return matrix.to_dict()


def test_complete_mode_by_hand() -> None:
    # C1 : comparaisons cohérentes 2, 4, 2 → p = (4/7, 2/7, 1/7).
    # C2 : aucune comparaison saisie → p = (1/3, 1/3, 1/3).
    # Avec w = (0,7 ; 0,3) : S = 0,7 p1 + 0,1.
    problem = DecisionProblem.from_arrays([[1, 1], [1, 1], [1, 1]], [True, True])
    config = MethodConfig(
        "ahp",
        params={"mode": "complete", "alternative_matrices": {"C1": _matrix(2)}},
    )
    result = AHPMethod().run(problem, np.array([0.7, 0.3]), config)
    expected = tuple(0.7 * item + 0.1 for item in (4 / 7, 2 / 7, 1 / 7))
    assert result.scores == pytest.approx(expected, abs=1e-6)
    assert result.ranks == (1, 2, 3)
    assert result.tables[-1].title == "Cohérence des comparaisons d'alternatives"
    assert result.tables[-1].rows[0] == pytest.approx((0, 0), abs=1e-9)


def test_complete_mode_uses_active_alternatives_only() -> None:
    problem = DecisionProblem.from_arrays([[1], [1]], [True])
    problem = DecisionProblem(
        ("A1", "A3"),
        ("A1", "A3"),
        problem.criterion_ids,
        problem.criterion_names,
        problem.values,
        problem.maximize,
    )
    config = MethodConfig(
        "ahp",
        params={"mode": "complete", "alternative_matrices": {"C1": _matrix(2)}},
    )
    result = AHPMethod().run(problem, np.array([1.0]), config)
    assert result.scores == pytest.approx((0.8, 0.2))


def test_default_config_is_scoring() -> None:
    config = AHPMethod().default_config()
    assert config.params == {"mode": "scoring"}
    assert config.normalization.value == "sum"


def test_e13_covers_comparisons_of_alternatives() -> None:
    project = DecisionProject()
    project.add_alternative("Un")
    project.add_alternative("Deux")
    criterion = project.add_criterion("Note")
    matrix = PairwiseMatrix(["A1", "A2"])
    matrix.set("A1", "A2", 12)
    project.set_method_config(
        MethodConfig(
            "ahp",
            params={"mode": "complete", "alternative_matrices": {criterion.id: matrix.to_dict()}},
        )
    )
    issues = Validator().validate(project).by_code("E13")
    assert len(issues) == 1
    assert "Un/Deux = 12" in issues[0].message
    assert issues[0].method == "ahp"


def test_e13_reports_unreadable_comparisons() -> None:
    project = DecisionProject()
    criterion = project.add_criterion("Note")
    project.set_method_config(
        MethodConfig("ahp", params={"alternative_matrices": {criterion.id: {"criteria": 3}}})
    )
    assert "illisibles" in Validator().validate(project).by_code("E13")[0].message


def test_complete_mode_after_adding_an_alternative() -> None:
    problem = DecisionProblem.from_arrays([[1], [1], [1], [1]], [True])
    config = MethodConfig(
        "ahp",
        params={"mode": "complete", "alternative_matrices": {"C1": _matrix(2)}},
    )
    result = AHPMethod().run(problem, np.array([1.0]), config)
    assert result.ranks[0] == 1
    assert sum(result.scores) == pytest.approx(1)


def test_complete_mode_keeps_reciprocals_when_the_order_changes() -> None:
    base = DecisionProblem.from_arrays([[1], [1]], [True])
    problem = DecisionProblem(
        ("A2", "A1"),
        ("A2", "A1"),
        base.criterion_ids,
        base.criterion_names,
        base.values,
        base.maximize,
    )
    stored = PairwiseMatrix(["A1", "A2"])
    stored.set("A1", "A2", 4)
    config = MethodConfig(
        "ahp",
        params={"mode": "complete", "alternative_matrices": {"C1": stored.to_dict()}},
    )
    result = AHPMethod().run(problem, np.array([1.0]), config)
    assert result.scores == pytest.approx((0.2, 0.8))
