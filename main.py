"""Analyze a generated circuit or an OpenQASM 2 file from the command line."""

import argparse
from pathlib import Path

import networkx as nx
from qiskit import QuantumCircuit
from qiskit.exceptions import QiskitError

from core.analyzer import circuit_stats, to_basis
from core.circuits import load_qasm, make_ghz, make_qft, make_random
from core.interaction_graph import build_interaction_graph


def get_circuit(args: argparse.Namespace) -> QuantumCircuit:
    """Choose the circuit requested on the command line."""
    if args.qasm is not None:
        return load_qasm(args.qasm)
    if args.circuit == "ghz":
        return make_ghz(args.qubits)
    if args.circuit == "qft":
        return make_qft(args.qubits)
    return make_random(args.qubits, args.depth, args.seed)


def save_plot(graph: nx.Graph, path: Path) -> None:
    """Save a labeled graph without opening a GUI window."""
    from matplotlib.figure import Figure

    figure = Figure(figsize=(6, 6))
    ax = figure.subplots()
    positions = nx.circular_layout(graph)
    weights = nx.get_edge_attributes(graph, "weight")
    nx.draw_networkx(
        graph, positions, ax=ax, node_size=950, node_color="#145368",
        font_color="white", font_weight="bold", edge_color="#718699", width=2,
    )
    # Move labels away from the center where diagonal edges can cross.
    nx.draw_networkx_edge_labels(
        graph, positions, edge_labels=weights, ax=ax, label_pos=0.35,
        rotate=False, font_color="#98410b", font_weight="bold", font_size=12,
    )
    ax.set_title("Logical qubit interactions", fontsize=16)
    ax.set_xlabel("Each edge label counts CX gates in both directions.")
    ax.margins(0.15)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, bbox_inches="tight")


def main() -> None:
    """Read arguments, print statistics and optionally save the graph."""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--circuit", choices=["ghz", "qft", "random"])
    source.add_argument("--qasm", type=Path, help="OpenQASM 2 input file")
    parser.add_argument("--qubits", type=int, default=4, help="Generated qubits (default 4)")
    parser.add_argument("--depth", type=int, default=5, help="Random layers (default 5)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default 42)")
    parser.add_argument("--plot", action="store_true", help="Save a PNG in results/")
    args = parser.parse_args()

    try:
        basis = to_basis(get_circuit(args))
    except (OSError, ValueError, QiskitError) as error:
        parser.error(str(error))

    stats = circuit_stats(basis)
    graph = build_interaction_graph(basis)
    print("Qubits:", stats["qubits"])
    print("Depth:", stats["depth"])
    print("Total gates:", stats["total_gates"])
    print("Two-qubit gates:", stats["two_qubit_gates"])
    print("Gate counts:", stats["gate_counts"])
    print("Weighted edges:")
    if not graph.number_of_edges():
        print("  (none)")
    for a, b, weight in sorted(graph.edges(data="weight")):
        print(f"  ({a}, {b}) -> {weight}")

    if args.plot:
        name = args.circuit or args.qasm.stem
        path = Path("results") / f"{name}_{basis.num_qubits}.png"
        save_plot(graph, path)
        print("Saved:", path)


if __name__ == "__main__":
    main()
