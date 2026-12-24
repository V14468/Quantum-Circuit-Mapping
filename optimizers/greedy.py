"""Build a placement one logical qubit at a time."""

from time import perf_counter

import networkx as nx

from core.cost import Distances, Mapping, better, mapping_cost
from optimizers.baselines import Result, qubit_ids


def added_cost(
    logical: nx.Graph, mapping: Mapping, qubit: int, site: int, distances: Distances
) -> float:
    """Count only the new interactions with already placed qubits."""
    return sum(
        data["weight"] * distances[site][mapping[neighbor]]
        for neighbor, data in logical[qubit].items()
        if neighbor in mapping
    )


def greedy(logical: nx.Graph, hardware: nx.Graph, distances: Distances) -> Result:
    """Start at a high-degree site and break ties by lowest ID."""
    start = perf_counter()
    qubits, sites = qubit_ids(logical, distances)
    if not qubits:
        return Result({}, 0.0, 1, perf_counter() - start)

    first = max(qubits, key=lambda q: logical.degree(q, weight="weight"))
    center = max(sites, key=lambda p: hardware.degree(p))
    mapping = {first: center}
    qubits.remove(first)
    sites.remove(center)

    while qubits:
        # Sorted lists make the first tied maximum or minimum deterministic.
        strength = {
            q: sum(logical[q][v]["weight"] for v in logical[q] if v in mapping)
            for q in qubits
        }
        qubit = max(qubits, key=strength.get)
        cheapest = float("inf")
        for site in sites:
            extra = added_cost(logical, mapping, qubit, site, distances)
            if better(extra, cheapest):
                chosen, cheapest = site, extra
        mapping[qubit] = chosen
        qubits.remove(qubit)
        sites.remove(chosen)

    # Only this final call evaluates a complete mapping.
    cost = mapping_cost(logical, mapping, distances)
    return Result(mapping, cost, 1, perf_counter() - start)
