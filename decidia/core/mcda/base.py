"""Classe de base des méthodes multicritères."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

import numpy as np

from decidia.core.problem import DecisionProblem, FloatArray
from decidia.core.ranking import competition_ranks
from decidia.models import MethodConfig, NormalizationTechnique
from decidia.models.results import MethodResult, ResultTable, TableCell

Scorer = Callable[[FloatArray], FloatArray]


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    """Description d'un paramètre : l'écran des méthodes se construit à partir d'elle."""

    key: str
    label: str
    default: Any
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[tuple[str, str], ...] = ()
    help: str = ""


class MCDAMethod(ABC):
    """Stratégie de calcul : ajouter une méthode revient à écrire une sous-classe."""

    key: ClassVar[str]
    label: ClassVar[str]
    summary: ClassVar[str]
    default_normalization: ClassVar[NormalizationTechnique | None] = None
    parameters: ClassVar[tuple[ParameterSpec, ...]] = ()
    uses_criterion_settings: ClassVar[bool] = False
    uses_alternative_comparisons: ClassVar[bool] = False

    def default_config(self) -> MethodConfig:
        """Renvoie la configuration par défaut de la méthode."""
        params = {spec.key: spec.default for spec in self.parameters}
        return MethodConfig(self.key, self.default_normalization, params)

    def technique(self, config: MethodConfig | None) -> NormalizationTechnique:
        """Renvoie la technique à appliquer pour une configuration."""
        if config is not None and config.normalization is not None:
            return config.normalization
        if self.default_normalization is None:
            raise ValueError(f"La méthode {self.key} n'utilise pas de normalisation.")
        return self.default_normalization

    def parameter(self, config: MethodConfig | None, key: str) -> Any:
        """Lit un paramètre, avec sa valeur par défaut."""
        if config is not None and key in config.params:
            return config.params[key]
        return next(spec.default for spec in self.parameters if spec.key == key)

    @abstractmethod
    def prepare(self, problem: DecisionProblem, config: MethodConfig | None = None) -> Scorer:
        """Effectue les calculs indépendants des poids et renvoie weights → scores.

        L'analyse de robustesse appelle cette fonction des milliers de fois.
        """

    @abstractmethod
    def tables(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> list[ResultTable]:
        """Renvoie les tableaux intermédiaires du calcul."""

    def run(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> MethodResult:
        """Exécute la méthode et renvoie scores, rangs et tableaux."""
        vector = np.asarray(weights, dtype=np.float64)
        scores = self.prepare(problem, config)(vector)
        return MethodResult(
            method=self.key,
            label=self.label,
            alternative_ids=problem.alternative_ids,
            alternative_names=problem.alternative_names,
            scores=tuple(float(item) for item in scores),
            ranks=tuple(int(item) for item in competition_ranks(scores)),
            tables=tuple(self.tables(problem, vector, config)),
            parameters=config.to_dict() if config else self.default_config().to_dict(),
        )


def matrix_table(
    title: str,
    rows: Sequence[str],
    columns: Sequence[str],
    values: FloatArray,
) -> ResultTable:
    """Construit un tableau à partir d'une matrice numérique."""
    return ResultTable(
        title,
        tuple(rows),
        tuple(columns),
        tuple(tuple(float(item) for item in row) for row in np.atleast_2d(values)),
    )


def row_table(
    title: str,
    rows: Sequence[str],
    columns: Sequence[str],
    values: Sequence[Sequence[TableCell]],
) -> ResultTable:
    """Construit un tableau à partir de lignes déjà prêtes."""
    return ResultTable(
        title,
        tuple(rows),
        tuple(columns),
        tuple(tuple(row) for row in values),
    )
