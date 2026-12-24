"""Analyze a circuit and optionally search for a physical qubit placement."""

import argparse
from math import ceil, sqrt
from pathlib import Path

import networkx as nx
from qiskit import QuantumCircuit
from qiskit.exceptions import QiskitError

from core.analyzer import circuit_stats, to_basis
from core.circuits import load_qasm, make_ghz, make_qft, make_random
from core.cost import distance_matrix
from core.hardware import grid, heavy_hex, linear, ring
from core.interaction_graph import build_interaction_graph
from optimizers.baselines import Result, brute_force, random_mapping, random_search, trivial
from optimizers.greedy import greedy
from optimizers.simulated_annealing import simulated_annealing


def get_circuit(args: argparse.Namespace) -> QuantumCircuit:
    """Choose the circuit requested on the command line."""
    if args.qasm is not None:
        return load_qasm(args.qasm)
    if args.circuit == "ghz":
        return make_ghz(args.qubits)
    if args.circuit == "qft":
        return make_qft(args.qubits)
    seed = args.seed if args.circuit_seed is None else args.circuit_seed
    return make_random(args.qubits, args.depth, seed)


def get_hardware(args: argparse.Namespace, n: int) -> nx.Graph:
    """Default to enough physical sites to fit the logical circuit."""
    seed = args.hardware_seed
    if args.topology == "grid":
        if (args.rows is None) != (args.cols is None):
            raise ValueError("Supply both --rows and --cols for a grid.")
        if args.rows is None:
            side = ceil(sqrt(n))
            return grid(side, side, seed)
        return grid(args.rows, args.cols, seed)
    if args.topology == "heavy-hex":
        return heavy_hex(seed)
    size = n if args.physical_qubits is None else args.physical_qubits
    if args.topology == "ring":
        return ring(size, seed)
    return linear(size, seed)


def optimize(args: argparse.Namespace, graph: nx.Graph, hardware: nx.Graph) -> Result:
    """Score all candidate placements with one shared distance matrix."""
    distances = distance_matrix(hardware, args.mode)
    if args.method == "trivial":
        return trivial(graph, distances)
    if args.method == "random":
        return random_mapping(graph, distances, args.seed)
    if args.method == "brute-force":
        return brute_force(graph, distances)
    if args.method == "greedy":
        return greedy(graph, hardware, distances)
    if args.method == "random-search":
        return random_search(graph, distances, args.seed, args.budget)
    return simulated_annealing(
        graph, distances, args.seed, args.budget, args.temperature, args.cooling
    )


def add_mapping_options(parser: argparse.ArgumentParser) -> None:
    """Group hardware, cost and search options in the CLI help."""
    group = parser.add_argument_group("Optional physical placement")
    group.add_argument("--topology", choices=["linear", "ring", "grid", "heavy-hex"])
    group.add_argument("--physical-qubits", type=int, help="Size of a line or ring")
    group.add_argument("--rows", type=int, help="Grid height")
    group.add_argument("--cols", type=int, help="Grid width")
    group.add_argument("--hardware-seed", type=int, default=42, help="Synthetic errors")
    group.add_argument("--mode", choices=["hop", "noise"], default="hop")
    group.add_argument("--method", choices=[
        "trivial", "random", "random-search", "brute-force", "greedy", "sa",
    ])
    group.add_argument("--budget", type=int, default=2000, help="SA or random search evaluations")
    group.add_argument("--temperature", type=float, default=10.0, help="Initial SA temperature")
    group.add_argument("--cooling", type=float, default=0.995, help="SA cooling multiplier")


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
    parser.add_argument("--seed", type=int, default=42, help="Search and random circuit seed")
    parser.add_argument("--circuit-seed", type=int, help="Override the random circuit seed")
    parser.add_argument("--plot", action="store_true", help="Save a PNG in results/")
    add_mapping_options(parser)
    args = parser.parse_args()
    if args.method and not args.topology:
        parser.error("Select a --topology when using --method.")
    if args.physical_qubits is not None and args.topology not in ("linear", "ring"):
        parser.error("--physical-qubits applies to linear and ring only.")
    if (args.rows is not None or args.cols is not None) and args.topology != "grid":
        parser.error("--rows and --cols require --topology grid.")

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

    if args.topology:
        args.method = args.method or "greedy"
        try:
            hardware = get_hardware(args, basis.num_qubits)
            result = optimize(args, graph, hardware)
        except ValueError as error:
            parser.error(str(error))
        print(f"Hardware: {args.topology}, {len(hardware)} sites, synthetic error rates")
        print("Method:", args.method)
        print("Logical to physical:", dict(sorted(result.mapping.items())))
        print(f"Cost ({args.mode}): {result.cost:.9g}")
        print("Evaluations:", result.evaluations)
        print(f"Optimizer runtime: {result.runtime:.6f} s")

    if args.plot:
        name = args.circuit or args.qasm.stem
        path = Path("results") / f"{name}_{basis.num_qubits}.png"
        save_plot(graph, path)
        print("Saved:", path)


if __name__ == "__main__":
    main()
