"""Chaque règle E01 à E17 : un cas qui la déclenche, un cas qui ne la déclenche pas."""

from __future__ import annotations

import pytest

from decidia.core.validation import (
    FIX_NORMALIZE_WEIGHTS,
    IssueScope,
    Severity,
    ValidationIssue,
    Validator,
    default_rules,
)
from decidia.models import (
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
)

MINUS = "−"


def _issues(project: DecisionProject, code: str) -> tuple[ValidationIssue, ...]:
    return Validator().validate(project).by_code(code)


def _only(project: DecisionProject, code: str) -> ValidationIssue:
    issues = _issues(project, code)
    assert len(issues) == 1, issues
    return issues[0]


def test_valid_project_has_no_issue(project: DecisionProject) -> None:
    report = Validator().validate(project)
    assert len(report) == 0
    assert not report.has_blocking


def test_every_code_from_e01_to_e17_has_a_rule() -> None:
    assert {rule.code for rule in default_rules()} == {f"E{n:02d}" for n in range(1, 18)}


def test_validation_does_not_modify_the_project(project: DecisionProject) -> None:
    project.set_weight("C1", 2)
    before = project.to_dict()
    Validator().validate(project)
    assert project.to_dict() == before


# E01


def test_e01_negative_weight(project: DecisionProject) -> None:
    project.update_criterion("C1", name="Délai")
    project.set_weight("C1", -0.20)
    issue = _only(project, "E01")
    assert issue.severity is Severity.BLOCKING
    assert issue.criterion_id == "C1"
    assert issue.message == f"Le poids du critère C1 (Délai) est négatif : {MINUS}0,20."


def test_e01_ignores_inactive_scenarios(project: DecisionProject) -> None:
    project.add_weight_set("Scénario").set_weight("C1", -1)
    assert _issues(project, "E01") == ()


# E02


def test_e02_total_with_fix(project: DecisionProject) -> None:
    project.set_weight("C1", 0.75)
    issue = _only(project, "E02")
    assert issue.severity is Severity.BLOCKING
    assert issue.fix == FIX_NORMALIZE_WEIGHTS
    assert issue.message == "La somme des poids vaut 1,15 au lieu de 1. Normaliser automatiquement ?"


def test_e02_tolerance(project: DecisionProject) -> None:
    project.set_weight("C1", 0.6 + 1e-7)
    assert _issues(project, "E02") == ()
    project.set_weight("C1", 0.6 + 1e-5)
    assert "1,0000100" in _only(project, "E02").message


@pytest.mark.parametrize(("first", "second"), [(0, 0), (1.5, -0.2)])
def test_e02_without_possible_fix(project: DecisionProject, first: float, second: float) -> None:
    project.set_weight("C1", first)
    project.set_weight("C2", second)
    issue = _only(project, "E02")
    assert issue.fix is None
    assert "Normaliser" not in issue.message


def test_e02_needs_criteria() -> None:
    assert _issues(DecisionProject(), "E02") == ()


def test_e02_fix_clears_the_issue(project: DecisionProject) -> None:
    project.set_weight("C1", 2)
    project.normalize_active_weights()
    assert _issues(project, "E02") == ()


# E03


def test_e03_missing_value(project: DecisionProject) -> None:
    project.set_cell("A2", "C2", None)
    issue = _only(project, "E03")
    assert issue.severity is Severity.BLOCKING
    assert (issue.alternative_id, issue.criterion_id) == ("A2", "C2")
    assert issue.message == "Valeur manquante : Fournisseur F2 × Qualité."


def test_e03_ignores_inactive_alternative(project: DecisionProject) -> None:
    project.set_cell("A2", "C2", None)
    project.update_alternative("A2", active=False)
    assert _issues(project, "E03") == ()


def test_messages_use_the_label_of_the_project(project: DecisionProject) -> None:
    project.update_metadata(alternative_label="Ordinateur")
    project.set_cell("A2", "C2", None)
    assert _only(project, "E03").message == "Valeur manquante : Ordinateur F2 × Qualité."


def test_e03_missing_payoff(project: DecisionProject) -> None:
    project.set_payoff_matrix(PayoffMatrix(["A2"], ["Forte", "Crise"], [[1.0, None]]))
    issue = _only(project, "E03")
    assert issue.message == "Valeur manquante : Fournisseur F2 × Crise."
    assert issue.scope is IssueScope.UNCERTAINTY


# E04


def test_e04_not_a_number(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", "abc")
    issue = _only(project, "E04")
    assert issue.severity is Severity.BLOCKING
    assert issue.message == '"abc" n\'est pas un nombre (F1 × Prix).'


def test_e04_accepts_french_numbers(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", "1 200,5")
    assert _issues(project, "E04") == ()


def test_e04_out_of_scale(project: DecisionProject) -> None:
    scale = QualitativeScale.from_pairs([("Bon", 3), ("Excellent", 4)])
    project.update_criterion("C2", kind=CriterionKind.QUALITATIVE, scale=scale)
    project.set_cell("A1", "C2", "Bon")
    project.set_cell("A2", "C2", "Génial")
    assert _only(project, "E04").message == (
        '"Génial" n\'est pas dans l\'échelle de Qualité (F2 × Qualité).'
    )
    project.set_cell("A2", "C2", 9)
    assert _only(project, "E04").message.startswith('"9" ')
    project.set_cell("A2", "C2", 4)
    assert _issues(project, "E04") == ()


def test_e04_qualitative_criterion_without_scale(project: DecisionProject) -> None:
    project.update_criterion("C2", kind=CriterionKind.QUALITATIVE)
    assert len(_issues(project, "E04")) == 2


# E05


def test_e05_out_of_bounds(project: DecisionProject) -> None:
    project.update_criterion(
        "C2", name="Taux de défauts", unit="%", lower_bound=0, upper_bound=100
    )
    project.set_cell("A1", "C2", 120)
    issue = _only(project, "E05")
    assert issue.severity is Severity.BLOCKING
    assert issue.message == "Taux de défauts = 120 % pour F1 ; plage autorisée 0–100."


@pytest.mark.parametrize(
    ("bounds", "value", "expected"),
    [
        ({"lower_bound": 5}, 3, "≥ 5"),
        ({"upper_bound": 2}, 3, "≤ 2"),
    ],
)
def test_e05_one_sided_bounds(
    project: DecisionProject, bounds: dict, value: float, expected: str
) -> None:
    project.update_criterion("C2", **bounds)
    project.set_cell("A1", "C2", 4)
    project.set_cell("A2", "C2", value)
    issues = _issues(project, "E05")
    assert issues and all(expected in issue.message for issue in issues)


def test_e05_bounds_are_inclusive(project: DecisionProject) -> None:
    project.update_criterion("C2", lower_bound=3, upper_bound=4)
    assert _issues(project, "E05") == ()


def test_e05_skips_invalid_cells(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", "abc")
    assert _issues(project, "E05") == ()


# E06


def test_e06_duplicate_criterion(project: DecisionProject) -> None:
    project.add_criterion(" prix ", direction=Direction.MAXIMIZE)
    issue = _only(project, "E06")
    assert issue.severity is Severity.BLOCKING
    assert issue.criterion_id == "C3"
    assert issue.message == 'Le critère " prix " existe déjà.'


def test_e06_duplicate_alternative_even_if_inactive(project: DecisionProject) -> None:
    project.add_alternative("F1", active=False)
    assert _only(project, "E06").message == 'L\'alternative "F1" existe déjà.'


def test_e06_empty_names(project: DecisionProject) -> None:
    project.update_alternative("A1", name="  ")
    project.update_criterion("C2", name="")
    messages = {issue.message for issue in _issues(project, "E06")}
    assert messages == {"L'alternative A1 n'a pas de nom.", "Le critère C2 n'a pas de nom."}


# E07


def test_e07_too_small() -> None:
    project = DecisionProject()
    project.add_alternative("A")
    messages = [issue.message for issue in _issues(project, "E07")]
    assert messages == [
        "Ajoutez au moins 2 alternatives pour comparer.",
        "Ajoutez au moins 2 critères pour comparer.",
    ]


def test_e07_counts_active_alternatives_only(project: DecisionProject) -> None:
    project.update_alternative("A1", active=False)
    assert len(_issues(project, "E07")) == 1


def test_e07_two_by_two_is_enough(project: DecisionProject) -> None:
    assert _issues(project, "E07") == ()


# E08


def test_e08_direction_missing(project: DecisionProject) -> None:
    project.update_criterion("C2", direction=None)
    issue = _only(project, "E08")
    assert issue.severity is Severity.BLOCKING
    assert issue.message == "Indiquez si le critère C2 est à maximiser ou à minimiser."


# E09


@pytest.mark.parametrize(
    ("technique", "formula"),
    [(NormalizationTechnique.MAX, "min/x"), (NormalizationTechnique.SUM, "1/x")],
)
def test_e09_division_by_zero(
    project: DecisionProject, technique: NormalizationTechnique, formula: str
) -> None:
    project.set_cell("A1", "C1", 0)
    project.set_method_config(MethodConfig("saw", technique))
    issue = _only(project, "E09")
    assert issue.severity is Severity.BLOCKING
    assert issue.method == "saw"
    assert issue.message == f"Normalisation {formula} impossible : F1 × Prix = 0. Choisissez min-max."


def test_e09_negative_value(project: DecisionProject) -> None:
    project.update_criterion("C1", lower_bound=None)
    project.set_cell("A1", "C1", -3)
    project.set_method_config(MethodConfig("saw", NormalizationTechnique.MAX))
    assert f"= {MINUS}3." in _only(project, "E09").message


@pytest.mark.parametrize(
    "technique",
    [NormalizationTechnique.MIN_MAX, NormalizationTechnique.VECTOR, None],
)
def test_e09_only_for_reciprocal_techniques(
    project: DecisionProject, technique: NormalizationTechnique | None
) -> None:
    project.set_cell("A1", "C1", 0)
    project.set_method_config(MethodConfig("saw", technique))
    assert _issues(project, "E09") == ()


def test_e09_only_on_criteria_to_minimize(project: DecisionProject) -> None:
    project.set_cell("A1", "C2", 0)
    project.set_method_config(MethodConfig("saw", NormalizationTechnique.MAX))
    assert _issues(project, "E09") == ()


# E10


def test_e10_constant_criterion(project: DecisionProject) -> None:
    project.set_cell("A2", "C2", 3)
    issue = _only(project, "E10")
    assert issue.severity is Severity.WARNING
    assert issue.message == "Le critère C2 ne distingue aucune alternative."


def test_e10_compares_active_alternatives_only(project: DecisionProject) -> None:
    project.add_alternative("F3", active=False)
    project.set_cell("A3", "C2", 9)
    project.set_cell("A2", "C2", 3)
    assert len(_issues(project, "E10")) == 1


def test_e10_waits_for_a_complete_column(project: DecisionProject) -> None:
    project.add_alternative("F3")
    project.set_cell("A2", "C2", 3)
    assert _issues(project, "E10") == ()


def test_e10_needs_two_alternatives(project: DecisionProject) -> None:
    project.remove_alternative("A2")
    assert _issues(project, "E10") == ()


# E11


def test_e11_new_criterion_has_zero_weight(project: DecisionProject) -> None:
    project.add_criterion("Service", direction=Direction.MAXIMIZE)
    issue = _only(project, "E11")
    assert issue.severity is Severity.WARNING
    assert issue.message == "Le critère C3 a un poids nul et n'influence pas le résultat."


def test_e11_alone_does_not_block(project: DecisionProject) -> None:
    project.set_weight("C1", 1)
    project.set_weight("C2", 0)
    report = Validator().validate(project)
    assert [issue.code for issue in report] == ["E11"]
    assert not report.has_blocking


# E12


def _with_ahp(project: DecisionProject, ratio: float | None, value: float = 3) -> None:
    project.update_criterion("C2", name="Qualité")
    matrix = PairwiseMatrix(["C1", "C2"])
    matrix.set("C1", "C2", value)
    project.active_weight_set.set_ahp(matrix, ratio)


def test_e12_names_the_least_consistent_pair(project: DecisionProject) -> None:
    _with_ahp(project, 0.14)
    issue = _only(project, "E12")
    assert issue.severity is Severity.WARNING
    assert issue.message == "CR = 0,14 : jugements incohérents. Revoyez la paire Prix/Qualité."


def test_e12_picks_the_worst_of_several_pairs(project: DecisionProject) -> None:
    third = project.add_criterion("Service", direction=Direction.MAXIMIZE)
    project.set_weight("C1", 0.5)
    project.set_weight("C2", 0.25)
    project.set_weight(third.id, 0.25)
    matrix = PairwiseMatrix(["C1", "C2", "C3"])
    matrix.set("C1", "C2", 2)
    matrix.set("C1", "C3", 2)
    matrix.set("C2", "C3", 9)
    project.active_weight_set.set_ahp(matrix, 0.3)
    assert _only(project, "E12").message.endswith("Revoyez la paire Qualité/Service.")


def test_e12_without_computable_pair(project: DecisionProject) -> None:
    project.set_weight("C1", 0)
    project.set_weight("C2", 1)
    _with_ahp(project, 0.14)
    assert _only(project, "E12").message == "CR = 0,14 : jugements incohérents."


def test_e12_without_matrix_or_at_the_limit(project: DecisionProject) -> None:
    _with_ahp(project, 0.10)
    assert _issues(project, "E12") == ()
    _with_ahp(project, 0.1000001)
    assert len(_issues(project, "E12")) == 1
    _with_ahp(project, None)
    assert _issues(project, "E12") == ()


# E13


@pytest.mark.parametrize("value", [12, 0, -2, 0.1])
def test_e13_out_of_scale(project: DecisionProject, value: float) -> None:
    _with_ahp(project, None, value)
    issue = _only(project, "E13")
    assert issue.severity is Severity.BLOCKING
    assert "La comparaison doit être comprise entre 1/9 et 9" in issue.message
    assert "Prix/Qualité" in issue.message


@pytest.mark.parametrize("value", [1 / 9, 1, 9])
def test_e13_scale_limits_are_valid(project: DecisionProject, value: float) -> None:
    _with_ahp(project, None, value)
    assert _issues(project, "E13") == ()


# E14


def test_e14_total(project: DecisionProject) -> None:
    project.set_payoff_matrix(
        PayoffMatrix(["A1"], ["Forte", "Faible"], [[1.0, 2.0]], probabilities=[0.5, 0.4])
    )
    issue = _only(project, "E14")
    assert issue.severity is Severity.BLOCKING
    assert issue.message == "La somme des probabilités vaut 0,90."


def test_e14_negative(project: DecisionProject) -> None:
    project.set_payoff_matrix(
        PayoffMatrix(["A1"], ["Forte", "Crise"], [[1.0, 2.0]], probabilities=[1.1, -0.1])
    )
    assert _only(project, "E14").message == (
        f'La probabilité de l\'état "Crise" est négative : {MINUS}0,10.'
    )


@pytest.mark.parametrize("probabilities", [None, [1.0, 0.0], [0.3, 0.7]])
def test_e14_valid(project: DecisionProject, probabilities: list[float] | None) -> None:
    project.set_payoff_matrix(
        PayoffMatrix(["A1"], ["Forte", "Faible"], [[1.0, 2.0]], probabilities=probabilities)
    )
    assert _issues(project, "E14") == ()


# E15


@pytest.mark.parametrize("alpha", [-0.1, 1.5, "abc", True, float("nan"), None])
def test_e15_invalid_alpha(project: DecisionProject, alpha: object) -> None:
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": alpha}))
    issue = _only(project, "E15")
    assert issue.severity is Severity.BLOCKING
    assert issue.method == "hurwicz"
    assert "α doit être compris entre 0 et 1" in issue.message


@pytest.mark.parametrize("alpha", [0, 0.5, 1])
def test_e15_valid_alpha(project: DecisionProject, alpha: float) -> None:
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": alpha}))
    assert _issues(project, "E15") == ()


# E16


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"c": 1.2}, "seuil de concordance c"),
        ({"c": -0.1}, "seuil de concordance c"),
        ({"d": 2}, "seuil de discordance d"),
        ({"c": "x"}, "seuil de concordance c"),
    ],
)
def test_e16_invalid_electre_thresholds(
    project: DecisionProject, params: dict, expected: str
) -> None:
    project.set_method_config(MethodConfig("electre", params=params))
    issue = _only(project, "E16")
    assert issue.severity is Severity.BLOCKING
    assert expected in issue.message


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ({"function": "linear", "q": 3, "p": 2}, "q doit être ≤ p"),
        ({"function": "level", "q": 5, "p": 1}, "q doit être ≤ p"),
        ({"function": "v_shape", "p": -1}, "de préférence p doit être positif ou nul"),
        ({"function": "u_shape", "q": "x"}, "d'indifférence q doit être positif ou nul"),
        ({"function": "gaussian", "s": 0}, "gaussien s doit être strictement positif"),
        ({"function": "u_shape"}, "d'indifférence q est requis"),
        ({"function": "v_shape"}, "de préférence p est requis"),
        ({"function": "gaussian", "s": None}, "gaussien s est requis"),
        ({"function": "magie"}, 'Fonction de préférence inconnue pour Prix : "magie"'),
    ],
)
def test_e16_invalid_criterion_settings(
    project: DecisionProject, entry: dict, expected: str
) -> None:
    project.set_method_config(MethodConfig("promethee", params={"criteria": {"C1": entry}}))
    issue = _only(project, "E16")
    assert issue.severity is Severity.BLOCKING
    assert issue.criterion_id == "C1"
    assert issue.method == "promethee"
    assert expected in issue.message


def test_e16_linear_requires_both_thresholds(project: DecisionProject) -> None:
    settings = {"criteria": {"C1": {"function": "linear"}}}
    project.set_method_config(MethodConfig("promethee", params=settings))
    assert len(_issues(project, "E16")) == 2


def test_e16_checks_each_criterion(project: DecisionProject) -> None:
    settings = {
        "criteria": {
            "C1": {"function": "linear", "q": 2, "p": 1},
            "C2": {"function": "gaussian", "s": -1},
        }
    }
    project.set_method_config(MethodConfig("promethee", params=settings))
    assert {issue.criterion_id for issue in _issues(project, "E16")} == {"C1", "C2"}


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ([1, 2], "associer chaque critère"),
        ({"C9": {}}, "critère inconnu : C9"),
        ({"C1": 3}, "réglages du critère C1"),
    ],
)
def test_e16_malformed_settings(
    project: DecisionProject, settings: object, expected: str
) -> None:
    project.set_method_config(MethodConfig("promethee", params={"criteria": settings}))
    assert expected in _only(project, "E16").message


@pytest.mark.parametrize(
    "params",
    [
        {"c": 0, "d": 1},
        {"c": 0.7, "d": 0.3},
        {"preference": "linear", "seuil": -5},
        {},
        {"criteria": {}},
        {"criteria": {"C1": {}}},
        {"criteria": {"C1": {"function": "usual"}}},
        {"criteria": {"C1": {"function": "u_shape", "q": 0}}},
        {"criteria": {"C1": {"function": "linear", "q": 2, "p": 2}}},
        {"criteria": {"C1": {"function": "level", "q": 1, "p": 3}}},
        {"criteria": {"C1": {"function": "gaussian", "s": 0.5}}},
    ],
)
def test_e16_valid_settings_and_unknown_keys(project: DecisionProject, params: dict) -> None:
    project.set_method_config(MethodConfig("promethee", params=params))
    assert _issues(project, "E16") == ()


def test_e16_reports_each_problem(project: DecisionProject) -> None:
    project.set_method_config(MethodConfig("electre", params={"c": 2, "d": -1}))
    assert len(_issues(project, "E16")) == 2


def test_removing_a_criterion_removes_its_settings(project: DecisionProject) -> None:
    settings = {"criteria": {"C1": {"function": "usual"}, "C2": {"function": "usual"}}}
    project.set_method_config(MethodConfig("promethee", params=settings))
    project.set_method_config(MethodConfig("saw"))
    project.remove_criterion("C1")
    assert project.method_configs[0].params["criteria"] == {"C2": {"function": "usual"}}
    assert _issues(project, "E16") == ()


# E17


def _chance(*branches: Node) -> DecisionTree:
    return DecisionTree(Node("N1", NodeKind.CHANCE, "Marché", children=list(branches)))


def _leaf(node_id: str, probability: float | None, payoff: float | None = 1) -> Node:
    return Node(node_id, NodeKind.TERMINAL, node_id, payoff=payoff, probability=probability)


def test_e17_probabilities_do_not_sum_to_one(project: DecisionProject) -> None:
    project.set_decision_tree(_chance(_leaf("N2", 0.5), _leaf("N3", 0.3)))
    issue = _only(project, "E17")
    assert issue.severity is Severity.BLOCKING
    assert issue.node_id == "N1"
    assert issue.message == 'Le nœud "Marché" a des probabilités de somme 0,80.'


def test_e17_branch_without_payoff(project: DecisionProject) -> None:
    project.set_decision_tree(_chance(_leaf("N2", 1.0, payoff=None)))
    assert _only(project, "E17").message == 'La branche "N2" n\'a pas de gain.'


@pytest.mark.parametrize(
    ("tree", "expected"),
    [
        (DecisionTree(), "L'arbre de décision est vide."),
        (DecisionTree(Node("N1", NodeKind.DECISION, "Choix")), 'Le nœud "Choix" n\'a aucune branche.'),
        (DecisionTree(Node("N1", NodeKind.DECISION)), 'Le nœud "N1" n\'a aucune branche.'),
        (_chance(_leaf("N2", None)), 'Le nœud "Marché" a une branche sans probabilité.'),
        (_chance(_leaf("N2", 1.5), _leaf("N3", -0.5)), 'Le nœud "Marché" a une probabilité négative.'),
    ],
)
def test_e17_incomplete_trees(
    project: DecisionProject, tree: DecisionTree, expected: str
) -> None:
    project.set_decision_tree(tree)
    assert _only(project, "E17").message == expected


def test_e17_complete_tree(project: DecisionProject) -> None:
    chance = Node(
        "N2",
        NodeKind.CHANCE,
        "Marché",
        children=[_leaf("N3", 0.5), _leaf("N4", 0.5)],
    )
    decision = Node("N1", NodeKind.DECISION, "Choix", children=[chance, _leaf("N5", None)])
    project.set_decision_tree(DecisionTree(decision))
    assert _issues(project, "E17") == ()


# Portée des problèmes


def test_uncertainty_issues_do_not_block_multicriteria_methods(project: DecisionProject) -> None:
    project.set_decision_tree(DecisionTree())
    report = Validator().validate(project)
    assert report.has_blocking
    assert report.blocking_for() == ()
    assert [issue.code for issue in report.blocking_for(scope=IssueScope.UNCERTAINTY)] == ["E17"]


def test_multicriteria_issues_do_not_block_uncertainty(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", None)
    report = Validator().validate(project)
    assert report.blocking_for(scope=IssueScope.UNCERTAINTY) == ()


def test_a_method_issue_only_blocks_this_method(project: DecisionProject) -> None:
    project.set_method_config(MethodConfig("electre", params={"c": 2}))
    report = Validator().validate(project)
    assert report.blocking_for(["saw"]) == ()
    assert len(report.blocking_for(["electre"])) == 1
    assert len(report.blocking_for()) == 1


# Rapport et moteur


def test_report_groups_issues(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", None)
    project.add_criterion("Service", direction=Direction.MAXIMIZE)
    report = Validator().validate(project)
    assert report.has_blocking
    assert {issue.code for issue in report.blocking} == {"E03"}
    assert {issue.code for issue in report.warnings} == {"E11"}
    assert [issue.code for issue in report.for_cell("A1", "C1")] == ["E03"]
    assert len(list(report)) == len(report)


def test_validator_accepts_a_custom_rule_list(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", None)
    assert len(Validator(rules=[]).validate(project)) == 0
