"""Reference mappings, exhaustive enumeration and independent random samples."""

from dataclasses import dataclass, field
from itertools import permutations
from math import inf, perm
from random import Random
from time import perf_counter

import networkx as nx

from core.cost import Distances, Mapping, better, mapping_cost

BRUTE_FORCE_LIMIT = 500_000


@dataclass
class Result:
    """Common optimizer output. Runtime is in seconds, history is best so far."""

    mapping: Mapping
    cost: float
    evaluations: int
    runtime: float
    history: list[float] = field(default_factory=list)


def qubit_ids(logical: nx.Graph, distances: Distances) -> tuple[list[int], list[int]]:
    """Order both sets of IDs and check that the circuit fits."""
    if len(logical) > len(distances):
        raise ValueError("The circuit needs more physical qubits than available.")
    return sorted(logical), sorted(distances)


def trivial(logical: nx.Graph, distances: Distances) -> Result:
    """Pair logical and physical IDs in ascending order."""
    start = perf_counter()
    qubits, sites = qubit_ids(logical, distances)
    mapping = dict(zip(qubits, sites))
    cost = mapping_cost(logical, mapping, distances)
    return Result(mapping, cost, 1, perf_counter() - start)


def random_search(
    logical: nx.Graph, distances: Distances, seed: int = 42, budget: int = 2000
) -> Result:
    """Keep the best of independent random placements, allowing repeat draws."""
    if budget < 1:
        raise ValueError("The evaluation budget must be positive.")
    start = perf_counter()
    rng = Random(seed)
    qubits, sites = qubit_ids(logical, distances)
    best, best_cost = {}, inf
    history = []
    for _ in range(budget):
        mapping = dict(zip(qubits, rng.sample(sites, len(qubits))))
        cost = mapping_cost(logical, mapping, distances)
        if better(cost, best_cost):
            best, best_cost = mapping, cost
        history.append(best_cost)
    return Result(best, best_cost, budget, perf_counter() - start, history)


def random_mapping(logical: nx.Graph, distances: Distances, seed: int = 42) -> Result:
    """Draw exactly one valid placement."""
    return random_search(logical, distances, seed, budget=1)


def brute_force(logical: nx.Graph, distances: Distances) -> Result:
    """Find the exact optimum by checking every ordered choice of free sites."""
    start = perf_counter()
    qubits, sites = qubit_ids(logical, distances)
    count = perm(len(sites), len(qubits))
    if count > BRUTE_FORCE_LIMIT:
        raise ValueError(f"{count:,} mappings exceed the limit of {BRUTE_FORCE_LIMIT:,}.")

    best, best_cost = {}, inf
    for positions in permutations(sites, len(qubits)):
        mapping = dict(zip(qubits, positions))
        cost = mapping_cost(logical, mapping, distances)
        if better(cost, best_cost):
            best, best_cost = mapping, cost
    return Result(best, best_cost, count, perf_counter() - start)
