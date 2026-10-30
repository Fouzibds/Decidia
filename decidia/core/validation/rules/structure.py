"""Règles sur la structure du problème : E06, E07 et E08."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Final

from decidia.core.validation.issue import Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import DecisionProject

MIN_ALTERNATIVES: Final = 2
MIN_CRITERIA: Final = 2


class NameRule(ValidationRule):
    """E06 : nom d'alternative ou de critère vide ou en double."""

    code = "E06"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        yield from self._check_group(
            ((item.id, item.name) for item in project.alternatives),
            "alternative_id",
            "L'alternative",
        )
        yield from self._check_group(
            ((item.id, item.name) for item in project.criteria),
            "criterion_id",
            "Le critère",
        )

    def _check_group(
        self,
        items: Iterable[tuple[str, str]],
        location: str,
        subject: str,
    ) -> Iterator[ValidationIssue]:
        seen: set[str] = set()
        for item_id, name in items:
            key = name.strip().casefold()
            if not key:
                yield self.issue(f"{subject} {item_id} n'a pas de nom.", **{location: item_id})
            elif key in seen:
                yield self.issue(f'{subject} "{name}" existe déjà.', **{location: item_id})
            seen.add(key)


class MinimumSizeRule(ValidationRule):
    """E07 : moins de 2 alternatives actives ou moins de 2 critères."""

    code = "E07"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        if len(project.active_alternatives) < MIN_ALTERNATIVES:
            yield self.issue(f"Ajoutez au moins {MIN_ALTERNATIVES} alternatives pour comparer.")
        if len(project.criteria) < MIN_CRITERIA:
            yield self.issue(f"Ajoutez au moins {MIN_CRITERIA} critères pour comparer.")


class DirectionRule(ValidationRule):
    """E08 : sens max/min non défini."""

    code = "E08"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for criterion in project.criteria:
            if criterion.direction is None:
                yield self.issue(
                    f"Indiquez si le critère {criterion.id} est à maximiser ou à minimiser.",
                    criterion_id=criterion.id,
                )
