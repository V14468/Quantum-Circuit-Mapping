"""Validate qubit placements and score them using precomputed distances."""

from math import fsum, isclose, log1p

import networkx as nx

Mapping = dict[int, int]
Distances = dict[int, dict[int, float]]


def same_cost(a: float, b: float) -> bool:
    """Treat tiny floating-point differences as ties."""
    return isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def better(a: float, b: float) -> bool:
    """Return True when a is meaningfully cheaper than b."""
    return a < b and not same_cost(a, b)


def distance_matrix(hardware: nx.Graph, mode: str = "hop") -> Distances:
    """Compute every physical pair's distance once, before the search."""
    if not hardware or not nx.is_connected(hardware):
        raise ValueError("Hardware must be nonempty and connected.")
    if mode == "hop":
        return dict(nx.all_pairs_shortest_path_length(hardware))
    if mode != "noise":
        raise ValueError("Mode must be hop or noise.")
    if hardware.number_of_edges() == 0:
        return {node: {node: 0.0} for node in hardware}

    errors = [data.get("error") for _, _, data in hardware.edges(data=True)]
    if any(e is None or not 0 <= e < 1 for e in errors):
        raise ValueError("Each hardware edge needs an error rate in [0, 1).")
    mean_error = fsum(errors) / len(errors)
    if mean_error == 0:
        raise ValueError("Noise normalization requires a positive mean error.")

    # log1p(-p) computes log(1 - p) accurately even for small probabilities.
    scale = -log1p(-mean_error)
    weighted = hardware.copy()
    for _, _, data in weighted.edges(data=True):
        data["length"] = -log1p(-data["error"]) / scale
    return dict(nx.all_pairs_dijkstra_path_length(weighted, weight="length"))


def validate_mapping(logical: nx.Graph, mapping: Mapping, distances: Distances) -> None:
    """Require exactly one distinct, existing physical site per logical qubit."""
    if set(mapping) != set(logical):
        raise ValueError("Assign every logical qubit and no extra qubits.")
    if not all(site in distances for site in mapping.values()):
        raise ValueError("A physical qubit does not exist.")
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Two logical qubits cannot share a physical qubit.")


def mapping_cost(logical: nx.Graph, mapping: Mapping, distances: Distances) -> float:
    """Sum the interaction count times the distance for every logical pair."""
    validate_mapping(logical, mapping, distances)
    return fsum(
        weight * distances[mapping[a]][mapping[b]]
        for a, b, weight in logical.edges(data="weight")
    )
