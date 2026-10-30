from __future__ import annotations

import numpy as np

from decidia.core.ranking import average_ranks, competition_ranks


def test_ranks_by_decreasing_score() -> None:
    assert competition_ranks(np.array([0.2, 0.9, 0.5])).tolist() == [3, 1, 2]


def test_ties_share_a_rank_and_the_next_rank_is_skipped() -> None:
    assert competition_ranks(np.array([0.5, 0.9, 0.5, 0.1])).tolist() == [2, 1, 2, 4]


def test_near_equal_scores_are_ties() -> None:
    assert competition_ranks(np.array([1.0, 1.0 + 1e-12])).tolist() == [1, 1]


def test_tolerance_follows_the_scale_of_scores() -> None:
    assert competition_ranks(np.array([1e12, 1e12 + 1])).tolist() == [1, 1]
    assert competition_ranks(np.array([1e-3, 2e-3])).tolist() == [2, 1]


def test_average_ranks() -> None:
    assert average_ranks(np.array([1, 2, 2, 4])).tolist() == [1, 2.5, 2.5, 4]
