from itertools import combinations

import numpy as np
import pytest

from standby.network import stops_between
from standby.planner import choose_posts, coverage


def test_interchange_joins_two_lines():
    stops = stops_between(list("ABCDE"), [("A", "B"), ("B", "C"), ("D", "B"), ("B", "E")])
    assert stops[0, 3] == 2      # A to D by changing at B
    assert (stops == stops.T).all()


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("crews", [1, 2, 3])
def test_solver_matches_brute_force(seed, crews):
    rng = np.random.default_rng(seed)
    n = 12
    reach = rng.random((n, n)) < 0.2
    np.fill_diagonal(reach, True)
    weights = rng.gamma(1, 5, n)
    best = max(coverage(weights, reach, np.array(c)) for c in combinations(range(n), crews))
    found = choose_posts(weights, reach, crews)
    assert len(found) == crews
    assert coverage(weights, reach, found) == pytest.approx(best)


def test_overlapping_posts_are_not_counted_twice():
    reach = np.ones((3, 3), dtype=bool)
    assert coverage(np.array([1.0, 2, 3]), reach, np.array([0, 1])) == 6


def test_rejects_impossible_crew_count():
    with pytest.raises(ValueError):
        choose_posts(np.ones(3), np.eye(3, dtype=bool), 4)
