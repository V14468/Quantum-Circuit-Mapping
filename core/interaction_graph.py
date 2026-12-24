"""Count how often each pair of logical qubits interacts."""

import networkx as nx
from qiskit import QuantumCircuit


def build_interaction_graph(basis: QuantumCircuit) -> nx.Graph:
    """Build an undirected CX graph from the output of to_basis."""
    graph = nx.Graph()
    # Add every qubit first, including those with no interactions.
    graph.add_nodes_from(range(basis.num_qubits))

    for instruction in basis.data:
        if instruction.operation.name != "cx":
            continue

        control, target = instruction.qubits
        a = basis.find_bit(control).index
        b = basis.find_bit(target).index
        if graph.has_edge(a, b):
            graph[a][b]["weight"] += 1
        else:
            graph.add_edge(a, b, weight=1)

    return graph
