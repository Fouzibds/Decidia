"""Façade de l'application : l'interface ne parle qu'à cette classe."""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Any, Final

from decidia.core.analysis import (
    Aggregation,
    ComparisonEngine,
    ComparisonResult,
    CriticalThreshold,
    MethodAdvisor,
    MethodSuggestion,
    MonteCarloResult,
    MonteCarloSimulator,
    ParameterSweep,
    Ranker,
    RecommendationEngine,
    SensitivityAnalyzer,
    WeightSweep,
    adjusted_weights,
    sweep_hurwicz,
    sweep_method_parameter,
    sweep_normalization,
)
from decidia.core.errors import ComputationError
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.core.registry import MethodRegistry, default_registry
from decidia.core.uncertainty import (
    TreeSolution,
    TreeSolver,
    all_criteria,
    expected_value,
    expected_value_of_perfect_information,
)
from decidia.core.validation import IssueScope, ValidationReport, Validator
from decidia.core.weighting import (
    AHPWeighting,
    EntropyWeighting,
    ROCWeighting,
    WeightingResult,
)
from decidia.models import (
    Alternative,
    Criterion,
    DecisionProject,
    DecisionTree,
    MethodConfig,
    PairwiseMatrix,
    PayoffMatrix,
    WeightSet,
)
from decidia.models.results import MethodResult, Recommendation
from decidia.services.analysis_bundle import AnalysisBundle, UncertaintyReport
from decidia.services.errors import NoProjectResults, ValidationBlocked
from decidia.services.import_service import ImportReport, ImportService
from decidia.services.project_repository import ProjectRepository
from decidia.services.template_service import TemplateService

logger = logging.getLogger(__name__)

_UNDO_LIMIT: Final = 100
_HURWICZ: Final = "hurwicz"
_DEFAULT_ALPHA: Final = 0.5


class ServiceEvent(Enum):
    """Événements publiés aux écrans ; l'interface les traduit en signaux Qt."""

    PROJECT_CHANGED = auto()
    DATA_CHANGED = auto()
    VALIDATION_CHANGED = auto()
    RESULTS_CHANGED = auto()


Listener = Callable[[ServiceEvent], None]


@dataclass(frozen=True, slots=True)
class ScenarioOutcome:
    """Classement obtenu avec un jeu de poids nommé."""

    weight_set_id: str
    name: str
    ranks: tuple[int, ...]
    winner: str


class ProjectService:
    """Détient le projet ouvert et cache la logique métier.

    Chaque modification passe par ``_edit`` : elle est annulable, invalide les
    résultats et prévient les écrans.
    """

    def __init__(
        self,
        repository: ProjectRepository | None = None,
        registry: MethodRegistry | None = None,
        validator: Validator | None = None,
        importer: ImportService | None = None,
        templates: TemplateService | None = None,
    ) -> None:
        self._repository = repository or ProjectRepository()
        self._registry = registry or default_registry()
        self._validator = validator or Validator()
        self._importer = importer or ImportService()
        self._templates = templates or TemplateService(self._repository)
        self._listeners: list[Listener] = []
        self._project = DecisionProject()
        self._is_open = False
        self._path: Path | None = None
        self._dirty = False
        self._undo: list[dict[str, Any]] = []
        self._redo: list[dict[str, Any]] = []
        self._report: ValidationReport | None = None
        self.aggregation = Aggregation.BORDA
        self._clear_results()

    # Abonnements

    def subscribe(self, listener: Listener) -> None:
        """Abonne une fonction aux événements du service."""
        self._listeners.append(listener)

    def _notify(self, *events: ServiceEvent) -> None:
        for event in events:
            for listener in self._listeners:
                listener(event)

    # État

    @property
    def project(self) -> DecisionProject:
        """Projet ouvert ; le lire est libre, le modifier passe par le service."""
        return self._project

    @property
    def is_open(self) -> bool:
        """Indique si un projet a été créé ou ouvert."""
        return self._is_open

    @property
    def path(self) -> Path | None:
        """Fichier du projet, ``None`` s'il n'a jamais été enregistré."""
        return self._path

    @property
    def is_dirty(self) -> bool:
        """Indique si des modifications ne sont pas enregistrées."""
        return self._dirty

    @property
    def can_undo(self) -> bool:
        """Indique si une modification peut être annulée."""
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        """Indique si une modification annulée peut être rétablie."""
        return bool(self._redo)

    @property
    def registry(self) -> MethodRegistry:
        """Catalogue des méthodes."""
        return self._registry

    @property
    def templates(self) -> TemplateService:
        """Modèles de projet disponibles."""
        return self._templates

    # Cycle de vie

    def new_project(
        self,
        name: str = "",
        description: str = "",
        decision_maker: str = "",
        alternative_label: str = "Alternative",
    ) -> DecisionProject:
        """Remplace le projet ouvert par un projet vide."""
        self._adopt(DecisionProject(name, description, decision_maker, alternative_label), None)
        return self._project

    def new_from_template(self, key: str) -> DecisionProject:
        """Remplace le projet ouvert par une copie d'un modèle, jamais enregistrée."""
        self._adopt(self._templates.instantiate(key), None)
        return self._project

    def open_project(self, path: str | Path) -> DecisionProject:
        """Ouvre un fichier ; le projet en cours n'est pas touché s'il est invalide."""
        project = self._repository.load(path)
        self._adopt(project, Path(path))
        return self._project

    def save_project(self, path: str | Path | None = None) -> Path:
        """Enregistre le projet, sous ``path`` s'il est fourni."""
        target = path if path is not None else self._path
        if target is None:
            raise ValueError("Le projet n'a pas encore de fichier.")
        self._path = self._repository.save(self._project, target)
        self._dirty = False
        self._notify(ServiceEvent.DATA_CHANGED)
        return self._path

    def autosave(self, path: str | Path) -> Path | None:
        """Copie de sécurité, sans changer le fichier du projet ; ``None`` si rien n'a changé."""
        if not self._dirty:
            return None
        return self._repository.save(self._project, path)

    def close_project(self) -> None:
        """Revient à l'accueil, sans projet ouvert."""
        self._adopt(DecisionProject(), None)
        self._is_open = False
        self._notify(ServiceEvent.PROJECT_CHANGED)

    def _adopt(self, project: DecisionProject, path: Path | None) -> None:
        self._project = project
        self._is_open = True
        self._path = path
        self._dirty = False
        self._undo.clear()
        self._redo.clear()
        self._report = None
        self._clear_results()
        self._notify(
            ServiceEvent.PROJECT_CHANGED,
            ServiceEvent.VALIDATION_CHANGED,
            ServiceEvent.RESULTS_CHANGED,
        )

    def _clear_results(self) -> None:
        self._results: dict[str, MethodResult] = {}
        self._comparison: ComparisonResult | None = None
        self._monte_carlo: MonteCarloResult | None = None
        self._thresholds: tuple[CriticalThreshold, ...] = ()
        self._recommendation: Recommendation | None = None
        self._uncertainty: UncertaintyReport | None = None
        self._tree_solution: TreeSolution | None = None

    def _edit(self, change: Callable[[DecisionProject], Any]) -> Any:
        snapshot = copy.deepcopy(self._project.to_dict())
        result = change(self._project)
        self._undo.append(snapshot)
        del self._undo[:-_UNDO_LIMIT]
        self._redo.clear()
        self._after_change()
        return result

    def _after_change(self) -> None:
        had_results = bool(self._results) or self._uncertainty is not None
        self._dirty = True
        self._report = None
        self._clear_results()
        events = [ServiceEvent.DATA_CHANGED, ServiceEvent.VALIDATION_CHANGED]
        if had_results:
            events.append(ServiceEvent.RESULTS_CHANGED)
        self._notify(*events)

    def undo(self) -> None:
        """Annule la dernière modification."""
        if self._undo:
            self._redo.append(self._project.to_dict())
            self._project = DecisionProject.from_dict(self._undo.pop())
            self._after_change()

    def redo(self) -> None:
        """Rétablit la dernière modification annulée."""
        if self._redo:
            self._undo.append(self._project.to_dict())
            self._project = DecisionProject.from_dict(self._redo.pop())
            self._after_change()

    # Édition

    def update_metadata(self, **changes: str) -> None:
        """Modifie le nom, la description, le décideur ou le libellé des alternatives."""
        self._edit(lambda project: project.update_metadata(**changes))

    def add_alternative(self, name: str, description: str = "", active: bool = True) -> Alternative:
        """Ajoute une alternative."""
        return self._edit(lambda project: project.add_alternative(name, description, active))

    def update_alternative(self, alternative_id: str, **changes: Any) -> Alternative:
        """Modifie une alternative."""
        return self._edit(lambda project: project.update_alternative(alternative_id, **changes))

    def remove_alternative(self, alternative_id: str) -> None:
        """Supprime une alternative."""
        self._edit(lambda project: project.remove_alternative(alternative_id))

    def add_criterion(self, name: str, **fields: Any) -> Criterion:
        """Ajoute un critère."""
        return self._edit(lambda project: project.add_criterion(name, **fields))

    def update_criterion(self, criterion_id: str, **changes: Any) -> Criterion:
        """Modifie un critère."""
        return self._edit(lambda project: project.update_criterion(criterion_id, **changes))

    def remove_criterion(self, criterion_id: str) -> None:
        """Supprime un critère."""
        self._edit(lambda project: project.remove_criterion(criterion_id))

    def set_cell(self, alternative_id: str, criterion_id: str, value: object) -> None:
        """Enregistre une saisie dans la matrice."""
        self._edit(lambda project: project.set_cell(alternative_id, criterion_id, value))

    def set_cells(self, cells: Iterable[tuple[str, str, object]]) -> None:
        """Enregistre plusieurs saisies en une seule étape d'annulation (collage)."""

        def change(project: DecisionProject) -> None:
            for alternative_id, criterion_id, value in cells:
                project.set_cell(alternative_id, criterion_id, value)

        self._edit(change)

    def set_weight(self, criterion_id: str, weight: float) -> None:
        """Modifie un poids du jeu actif."""
        self._edit(lambda project: project.set_weight(criterion_id, weight))

    def set_weights(self, weights: Mapping[str, float]) -> None:
        """Modifie plusieurs poids du jeu actif en une seule étape d'annulation."""

        def change(project: DecisionProject) -> None:
            for criterion_id, weight in weights.items():
                project.set_weight(criterion_id, weight)

        self._edit(change)

    def normalize_weights(self) -> None:
        """Applique la correction proposée par E02."""
        self._edit(lambda project: project.normalize_active_weights())

    def apply_ahp_weights(
        self,
        matrix: PairwiseMatrix,
        geometric_mean: bool = False,
    ) -> WeightingResult:
        """Calcule les poids AHP et les met dans le jeu actif."""
        result = AHPWeighting(geometric_mean).compute(matrix)

        def change(project: DecisionProject) -> None:
            for criterion_id, weight in result.weights.items():
                project.set_weight(criterion_id, weight)
            project.active_weight_set.set_ahp(matrix, result.consistency_ratio)

        self._edit(change)
        return result

    def apply_entropy_weights(self) -> WeightingResult:
        """Calcule des poids objectifs ; la matrice doit être complète."""
        problem = DecisionProblem.from_project(self._project)
        result = EntropyWeighting().compute(problem)
        self._apply_computed(result)
        return result

    def apply_roc_weights(self, ranks: Mapping[str, int]) -> WeightingResult:
        """Déduit les poids d'un classement des critères."""
        result = ROCWeighting().compute(ranks)
        self._apply_computed(result)
        return result

    def _apply_computed(self, result: WeightingResult) -> None:
        def change(project: DecisionProject) -> None:
            weight_set = project.active_weight_set
            replacement = WeightSet(weight_set.id, weight_set.name, result.weights, result.method)
            project.replace_active_weight_set(replacement)

        self._edit(change)

    def add_scenario(self, name: str) -> WeightSet:
        """Enregistre un scénario à partir des poids actifs."""
        return self._edit(lambda project: project.add_weight_set(name))

    def activate_scenario(self, weight_set_id: str) -> None:
        """Change le jeu de poids actif."""
        self._edit(lambda project: project.set_active_weight_set(weight_set_id))

    def remove_scenario(self, weight_set_id: str) -> None:
        """Supprime un scénario."""
        self._edit(lambda project: project.remove_weight_set(weight_set_id))

    def set_method_config(self, config: MethodConfig) -> None:
        """Enregistre les paramètres d'une méthode."""
        self._edit(lambda project: project.set_method_config(config))

    def set_payoff_matrix(self, matrix: PayoffMatrix | None) -> None:
        """Enregistre la matrice des gains."""
        self._edit(lambda project: project.set_payoff_matrix(matrix))

    def set_decision_tree(self, tree: DecisionTree | None) -> None:
        """Enregistre l'arbre de décision."""
        self._edit(lambda project: project.set_decision_tree(tree))

    def import_matrix(self, path: str | Path) -> ImportReport:
        """Importe une matrice ; le projet reste intact si le fichier est invalide."""
        names, criteria, values = self._importer.read_matrix(path)
        return self._edit(
            lambda project: self._importer.apply_matrix(project, names, criteria, values)
        )

    def import_alternatives(self, path: str | Path) -> int:
        """Importe une liste d'alternatives et renvoie le nombre de lignes lues."""
        rows = self._importer.read_alternatives(path)

        def change(project: DecisionProject) -> None:
            known = {item.name.strip().casefold() for item in project.alternatives}
            for name, description in rows:
                if name.casefold() not in known:
                    project.add_alternative(name, description)

        self._edit(change)
        return len(rows)

    # Validation

    @property
    def validation(self) -> ValidationReport:
        """Rapport de validation du projet ; recalculé après chaque modification."""
        if self._report is None:
            self._report = self._validator.validate(self._project)
        return self._report

    # Calcul

    def config_for(self, key: str) -> MethodConfig:
        """Renvoie la configuration d'une méthode, celle par défaut si aucune n'est enregistrée."""
        for config in self._project.method_configs:
            if config.method == key:
                return config
        return self._registry.get(key).default_config()

    def suggestions(self) -> list[MethodSuggestion]:
        """Renvoie les méthodes adaptées aux données."""
        return MethodAdvisor().suggest(self._project)

    def blocking_issues(self, keys: Iterable[str] | None = None) -> tuple:
        """Renvoie ce qui empêche de lancer ces méthodes, normalisations par défaut comprises."""
        selected = tuple(keys) if keys is not None else self._registry.keys
        self._register_default_configs(selected)
        return self.validation.blocking_for(selected)

    def _register_default_configs(self, keys: Iterable[str]) -> None:
        known = {item.method for item in self._project.method_configs}
        missing = [key for key in keys if key not in known]
        for key in missing:
            self._project.set_method_config(self._registry.get(key).default_config())
        if missing:
            self._report = None

    def run_methods(self, keys: Sequence[str] | None = None) -> dict[str, MethodResult]:
        """Lance des méthodes ; refuse toute donnée invalide."""
        selected = tuple(keys) if keys is not None else self._registry.keys
        blocking = self.blocking_issues(selected)
        if blocking:
            raise ValidationBlocked(blocking)
        problem = DecisionProblem.from_project(self._project)
        weights = problem.weight_vector(self._project.active_weight_set)
        self._clear_results()
        self._results = {
            key: self._registry.get(key).run(problem, weights, self.config_for(key))
            for key in selected
        }
        self._comparison = ComparisonEngine().compare(list(self._results.values()))
        logger.info("Méthodes exécutées : %s", ", ".join(selected))
        self._notify(ServiceEvent.RESULTS_CHANGED)
        return self._results

    @property
    def results(self) -> Mapping[str, MethodResult]:
        """Résultats de la dernière exécution."""
        return self._results

    @property
    def comparison(self) -> ComparisonResult | None:
        """Comparaison de la dernière exécution."""
        return self._comparison

    @property
    def monte_carlo(self) -> MonteCarloResult | None:
        """Dernière simulation."""
        return self._monte_carlo

    @property
    def thresholds(self) -> tuple[CriticalThreshold, ...]:
        """Seuils critiques calculés."""
        return self._thresholds

    @property
    def recommendation(self) -> Recommendation | None:
        """Dernière recommandation."""
        return self._recommendation

    @property
    def uncertainty(self) -> UncertaintyReport | None:
        """Derniers résultats de la branche incertitude."""
        return self._uncertainty

    @property
    def tree_solution(self) -> TreeSolution | None:
        """Dernière résolution de l'arbre."""
        return self._tree_solution

    def _ranker(self) -> tuple[Ranker, FloatArray]:
        if not self._results:
            raise NoProjectResults("Lancez d'abord au moins une méthode.")
        problem = DecisionProblem.from_project(self._project)
        methods = [self._registry.get(key) for key in self._results]
        configs = {key: self.config_for(key) for key in self._results}
        ranker = Ranker(problem, methods, configs)
        return ranker, problem.weight_vector(self._project.active_weight_set)

    def sweep_parameter(self, key: str, parameter: str, values: Sequence[Any]) -> ParameterSweep:
        """Balaye un paramètre d'une méthode (c, d) sur les poids actifs."""
        problem = DecisionProblem.from_project(self._project)
        weights = problem.weight_vector(self._project.active_weight_set)
        method = self._registry.get(key)
        return sweep_method_parameter(
            method, problem, weights, self.config_for(key), parameter, values
        )

    def sweep_normalizations(self, key: str) -> ParameterSweep:
        """Compare les techniques de normalisation pour une méthode."""
        problem = DecisionProblem.from_project(self._project)
        weights = problem.weight_vector(self._project.active_weight_set)
        return sweep_normalization(
            self._registry.get(key), problem, weights, self.config_for(key)
        )

    def sweep_alpha(self, alphas: Sequence[float]) -> ParameterSweep:
        """Balaye le coefficient α de Hurwicz."""
        matrix = self._project.payoff_matrix
        if matrix is None:
            raise ComputationError("Le projet n'a pas de matrice des gains.")
        return sweep_hurwicz(matrix, alphas)

    def sensitivity(self, criterion_id: str) -> WeightSweep:
        """Fait varier un poids et renvoie les rangs."""
        ranker, weights = self._ranker()
        index = ranker.problem.criterion_ids.index(criterion_id)
        return SensitivityAnalyzer(ranker, weights).sweep(index)

    def ranks_with_weight(self, criterion_id: str, weight: float) -> tuple[int, ...]:
        """Renvoie le classement si ce poids changeait, sans modifier le projet."""
        ranker, weights = self._ranker()
        index = ranker.problem.criterion_ids.index(criterion_id)
        ranks = ranker.ranks(adjusted_weights(weights, index, weight))
        return tuple(int(item) for item in ranks)

    def critical_thresholds(self) -> tuple[CriticalThreshold, ...]:
        """Calcule le seuil de chaque critère, du plus fragile au plus solide."""
        ranker, weights = self._ranker()
        found = SensitivityAnalyzer(ranker, weights).all_thresholds()
        self._thresholds = tuple(sorted(found, key=lambda item: abs(item.delta)))
        self._notify(ServiceEvent.RESULTS_CHANGED)
        return self._thresholds

    def run_monte_carlo(
        self,
        simulations: int = 1000,
        perturbation: float = 0.20,
        seed: int = 42,
        progress: Callable[[int, int], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> MonteCarloResult:
        """Lance la simulation de robustesse."""
        ranker, weights = self._ranker()
        simulator = MonteCarloSimulator(simulations, perturbation, seed)
        self._monte_carlo = simulator.run(ranker, weights, progress, cancelled)
        self._notify(ServiceEvent.RESULTS_CHANGED)
        return self._monte_carlo

    def recommend(self) -> Recommendation:
        """Rédige la recommandation, en lançant les analyses manquantes."""
        if self._comparison is None:
            raise NoProjectResults("Lancez d'abord au moins une méthode.")
        if self._monte_carlo is None:
            self.run_monte_carlo()
        if not self._thresholds:
            self.critical_thresholds()
        self._recommendation = RecommendationEngine().recommend(
            self._comparison,
            self._monte_carlo.stability,
            self._thresholds[0] if self._thresholds else None,
            self._project.alternative_label,
            self.aggregation,
        )
        self._notify(ServiceEvent.RESULTS_CHANGED)
        return self._recommendation

    def compare_scenarios(self, keys: Sequence[str] | None = None) -> list[ScenarioOutcome]:
        """Classe les alternatives avec chaque jeu de poids exploitable."""
        selected = tuple(keys) if keys is not None else tuple(self._results) or self._registry.keys
        problem = DecisionProblem.from_project(self._project)
        ranker = Ranker(
            problem,
            [self._registry.get(key) for key in selected],
            {key: self.config_for(key) for key in selected},
        )
        outcomes: list[ScenarioOutcome] = []
        for weight_set in self._project.weight_sets:
            if weight_set.total <= 0 or min(weight_set.weights.values(), default=0) < 0:
                continue
            ranks = ranker.ranks(problem.weight_vector(weight_set.normalized()))
            outcomes.append(
                ScenarioOutcome(
                    weight_set.id,
                    weight_set.name,
                    tuple(int(item) for item in ranks),
                    problem.alternative_names[int(ranks.argmin())],
                )
            )
        return outcomes

    # Incertitude et risque

    def hurwicz_alpha(self) -> float:
        """Renvoie le α enregistré, 0,5 par défaut."""
        for config in self._project.method_configs:
            if config.method == _HURWICZ and "alpha" in config.params:
                return float(config.params["alpha"])
        return _DEFAULT_ALPHA

    def evaluate_uncertainty(self) -> UncertaintyReport:
        """Applique les critères d'incertitude et, s'il y a des probabilités, l'espérance."""
        matrix = self._project.payoff_matrix
        if matrix is None:
            raise ComputationError("Le projet n'a pas de matrice des gains.")
        blocking = [
            issue
            for issue in self.validation.blocking_for(scope=IssueScope.UNCERTAINTY)
            if issue.code != "E17"
        ]
        if blocking:
            raise ValidationBlocked(blocking)
        report = UncertaintyReport(
            tuple(item.evaluate(matrix) for item in all_criteria(self.hurwicz_alpha())),
            expected_value(matrix) if matrix.probabilities is not None else None,
            (
                expected_value_of_perfect_information(matrix)
                if matrix.probabilities is not None
                else None
            ),
        )
        self._uncertainty = report
        self._notify(ServiceEvent.RESULTS_CHANGED)
        return report

    def solve_tree(self) -> TreeSolution:
        """Résout l'arbre de décision."""
        tree = self._project.decision_tree
        if tree is None:
            raise ComputationError("Le projet n'a pas d'arbre de décision.")
        blocking = self.validation.by_code("E17")
        if blocking:
            raise ValidationBlocked(blocking)
        self._tree_solution = TreeSolver().solve(tree)
        self._notify(ServiceEvent.RESULTS_CHANGED)
        return self._tree_solution

    def bundle(self) -> AnalysisBundle:
        """Regroupe les résultats disponibles pour un rapport ou un export."""
        return AnalysisBundle(
            self._project,
            dict(self._results),
            self._comparison,
            self.aggregation,
            self._monte_carlo,
            self._thresholds,
            self._recommendation,
            self._uncertainty,
            self._tree_solution,
        )
