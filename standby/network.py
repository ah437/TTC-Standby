"""The subway as a graph: which stations can a crew reach within a few stops?"""
from collections import deque

import numpy as np
import pandas as pd


def build_edges(line_stations: pd.DataFrame) -> list[tuple[str, str]]:
    edges = []
    for _, stops in line_stations.sort_values(["line", "sequence"]).groupby("line"):
        names = stops["station"].tolist()
        edges += list(zip(names, names[1:], strict=False))
    return edges


def stops_between(stations: list[str], edges: list[tuple[str, str]]) -> np.ndarray:
    """Matrix of the fewest stops between every pair of stations.

    Interchanges are single nodes, so changing lines costs no extra stop.
    """
    neighbours = {s: set() for s in stations}
    for a, b in edges:
        neighbours[a].add(b)
        neighbours[b].add(a)
    index = {s: i for i, s in enumerate(stations)}
    out = np.full((len(stations), len(stations)), np.inf)
    for start in stations:
        out[index[start], index[start]] = 0
        queue = deque([start])
        while queue:
            here = queue.popleft()
            for there in neighbours[here]:
                if np.isinf(out[index[start], index[there]]):
                    out[index[start], index[there]] = out[index[start], index[here]] + 1
                    queue.append(there)
    return out
