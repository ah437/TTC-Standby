"""Choose where crews wait.

This is the maximum coverage location problem: pick K stations so that the
stations within reach of at least one crew carry as much expected delay as
possible. It is solved exactly with integer programming, so any difference
between two policies comes from their inputs and not from the solver.
"""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix, hstack, identity


def choose_posts(weights: np.ndarray, reach: np.ndarray, crews: int) -> np.ndarray:
    """Return the indexes of the chosen stations.

    weights  expected delay minutes at each station
    reach    reach[i, j] is True when a crew at j can cover station i
    """
    weights = np.asarray(weights, dtype=float)
    n = len(weights)
    if not 1 <= crews <= n:
        raise ValueError("crews must be between 1 and the number of stations")
    # Variables: x[j] = a crew waits at j, y[i] = station i is covered.
    # A tiny cost on x makes ties resolve the same way on every run.
    cost = np.concatenate([np.arange(n) * 1e-9 * max(weights.max(), 1), -weights])
    covered_only_if_near = hstack([csr_matrix(-reach.astype(float)), identity(n)])
    crew_limit = csr_matrix(np.concatenate([np.ones(n), np.zeros(n)]))
    result = milp(
        cost,
        integrality=np.concatenate([np.ones(n), np.zeros(n)]),
        bounds=Bounds(0, 1),
        constraints=[
            LinearConstraint(covered_only_if_near, -np.inf, 0),
            LinearConstraint(crew_limit, crews, crews),
        ],
    )
    if not result.success:
        raise RuntimeError(result.message)
    return np.flatnonzero(result.x[:n] > 0.5)


def coverage(actual: np.ndarray, reach: np.ndarray, posts: np.ndarray) -> float:
    """Minutes that fell within reach of at least one crew."""
    return float(actual[reach[:, posts].any(axis=1)].sum())
