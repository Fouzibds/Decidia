"""Passage des scores aux rangs."""

from __future__ import annotations

from typing import Final

import numpy as np
from numpy.typing import NDArray

TIE_TOLERANCE: Final = 1e-9


def competition_ranks(scores: NDArray[np.float64]) -> NDArray[np.int64]:
    """Classe par score décroissant ; les ex aequo partagent le rang (1, 1, 3).

    Deux scores sont égaux à ``TIE_TOLERANCE`` près, relativement à leur échelle.
    """
    values = np.asarray(scores, dtype=np.float64)
    order = np.argsort(-values, kind="stable")
    ordered = values[order]
    tolerance = TIE_TOLERANCE * max(1.0, float(np.abs(ordered).max(initial=0.0)))
    starts_group = np.ones(ordered.size, dtype=bool)
    starts_group[1:] = ordered[:-1] - ordered[1:] > tolerance
    positions = np.arange(1, ordered.size + 1)
    ranks = np.empty(ordered.size, dtype=np.int64)
    ranks[order] = np.maximum.accumulate(np.where(starts_group, positions, 0))
    return ranks


def average_ranks(ranks: NDArray[np.int64]) -> NDArray[np.float64]:
    """Remplace le rang partagé d'ex aequo par la moyenne des places occupées."""
    values = np.asarray(ranks, dtype=np.float64)
    result = np.empty(values.size, dtype=np.float64)
    for rank in np.unique(values):
        members = values == rank
        count = int(members.sum())
        result[members] = rank + (count - 1) / 2
    return result
