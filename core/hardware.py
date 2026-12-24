"""Undirected hardware graphs with synthetic two-qubit errors."""

from random import Random

import networkx as nx
from qiskit.transpiler import CouplingMap


def add_synthetic_errors(
    graph: nx.Graph, seed: int = 42, low: float = 0.005, high: float = 0.03
) -> nx.Graph:
    """Assign simulated rates in place. These are not device measurements."""
    if not 0 < low <= high < 1:
        raise ValueError("Error rates must satisfy 0 < low <= high < 1.")
    rng = Random(seed)
    graph.graph["error_source"] = "synthetic"
    for a, b in sorted(graph.edges()):
        graph[a][b]["error"] = rng.uniform(low, high)
    return graph


def linear(n: int, seed: int = 42) -> nx.Graph:
    """Connect physical qubits in a line."""
    if n < 1:
        raise ValueError("A line needs at least one qubit.")
    return add_synthetic_errors(nx.path_graph(n), seed)


def ring(n: int, seed: int = 42) -> nx.Graph:
    """Connect the ends of a line to form a cycle."""
    if n < 3:
        raise ValueError("A ring needs at least three qubits.")
    return add_synthetic_errors(nx.cycle_graph(n), seed)


def grid(rows: int, cols: int, seed: int = 42) -> nx.Graph:
    """Number a rectangular grid row by row, starting at zero."""
    if rows < 1 or cols < 1:
        raise ValueError("Grid dimensions must be positive.")
    cells = nx.grid_2d_graph(rows, cols)
    graph = nx.convert_node_labels_to_integers(cells, ordering="sorted")
    return add_synthetic_errors(graph, seed)


def heavy_hex(seed: int = 42) -> nx.Graph:
    """Use Qiskit's distance-3 heavy-hex layout with 19 physical qubits."""
    coupling = CouplingMap.from_heavy_hex(3)
    graph = nx.Graph()
    graph.add_nodes_from(coupling.physical_qubits)
    graph.add_edges_from(coupling.get_edges())
    return add_synthetic_errors(graph, seed)
