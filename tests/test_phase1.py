"""Check Phase 1 from input circuits through weighted interactions."""

from pathlib import Path

import networkx as nx
from qiskit import QuantumCircuit

from core.analyzer import circuit_stats, to_basis
from core.circuits import load_qasm, make_ghz, make_qft, make_random
from core.interaction_graph import build_interaction_graph


def test_ghz_chain() -> None:
    basis = to_basis(make_ghz(4))
    graph = build_interaction_graph(basis)
    assert nx.get_edge_attributes(graph, "weight") == {
        (0, 1): 1, (1, 2): 1, (2, 3): 1,
    }
    assert circuit_stats(basis) == {
        "qubits": 4,
        "depth": 4,
        "total_gates": 4,
        "two_qubit_gates": 3,
        "gate_counts": {"u": 1, "cx": 3},
    }


def test_qft_includes_final_swaps() -> None:
    basis = to_basis(make_qft(4))
    graph = build_interaction_graph(basis)
    # Each controlled phase uses two CXs. Each final swap adds three.
    assert nx.get_edge_attributes(graph, "weight") == {
        (0, 1): 2,
        (0, 2): 2,
        (0, 3): 5,
        (1, 2): 5,
        (1, 3): 2,
        (2, 3): 2,
    }
    assert circuit_stats(basis)["two_qubit_gates"] == 18


def test_idle_qubit_keeps_its_index() -> None:
    circuit = QuantumCircuit(3)
    circuit.cx(0, 2)
    graph = build_interaction_graph(to_basis(circuit))
    assert set(graph.nodes) == {0, 1, 2}
    assert graph.degree(1) == 0
    assert graph[0][2]["weight"] == 1


def test_opposite_directions_share_one_edge() -> None:
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.cx(1, 0)
    graph = build_interaction_graph(to_basis(circuit))
    assert not graph.is_directed()
    assert nx.get_edge_attributes(graph, "weight") == {(0, 1): 2}


def test_same_seed_repeats_random_circuit() -> None:
    first = make_random(4, depth=5, seed=42)
    second = make_random(4, depth=5, seed=42)
    assert first == second


def test_ignore_barriers_and_measurements_in_depth_and_counts() -> None:
    circuit = QuantumCircuit(2, 1)
    circuit.h(0)
    circuit.barrier()
    circuit.x(1)
    circuit.measure(1, 0)

    stats = circuit_stats(to_basis(circuit))
    assert stats["depth"] == 1  # H and X can run in parallel.
    assert stats["total_gates"] == 2
    assert stats["gate_counts"] == {"u": 2}
    assert stats["two_qubit_gates"] == 0
    assert len(circuit.data) == 4  # The original circuit is unchanged.


def test_reset_and_delay_are_not_gates() -> None:
    circuit = QuantumCircuit(1)
    circuit.reset(0)
    circuit.delay(10, 0)
    circuit.x(0)
    stats = circuit_stats(to_basis(circuit))
    assert stats["depth"] == 1
    assert stats["gate_counts"] == {"u": 1}


def test_load_openqasm2(tmp_path: Path) -> None:
    path = tmp_path / "pair.qasm"
    path.write_text(
        """OPENQASM 2.0;
        include "qelib1.inc";
        qreg a[1];
        qreg b[2];
        h a[0];
        cx a[0],b[1];
        """,
        encoding="utf-8",
    )
    basis = to_basis(load_qasm(path))
    assert basis.num_qubits == 3
    graph = build_interaction_graph(basis)
    assert nx.get_edge_attributes(graph, "weight") == {(0, 2): 1}
