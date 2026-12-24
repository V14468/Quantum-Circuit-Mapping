"""Run the Phase 2 experiments and save one CSV row per optimizer run."""

import csv
import json
from math import perm
from pathlib import Path

import networkx as nx

from core.analyzer import to_basis
from core.circuits import make_ghz, make_qft, make_random
from core.cost import Distances, distance_matrix, same_cost
from core.hardware import grid, heavy_hex, linear, ring
from core.interaction_graph import build_interaction_graph
from optimizers.baselines import (
    BRUTE_FORCE_LIMIT, Result, brute_force, random_mapping, random_search, trivial,
)
from optimizers.greedy import greedy
from optimizers.simulated_annealing import simulated_annealing

INPUT_SEED = 42
SEARCH_SEEDS = range(30)
BUDGETS = (100, 500, 2000)
OUTPUT = Path("results/phase2_comparison.csv")


def run_methods(
    graph: nx.Graph, hardware: nx.Graph, distances: Distances
) -> list[tuple[str, int | None, Result]]:
    """Use the same circuit, distances and paired search seeds for a case."""
    runs = [
        ("trivial", None, trivial(graph, distances)),
        ("random", INPUT_SEED, random_mapping(graph, distances, INPUT_SEED)),
        ("greedy", None, greedy(graph, hardware, distances)),
    ]
    if perm(len(hardware), len(graph)) <= BRUTE_FORCE_LIMIT:
        runs.append(("brute-force", None, brute_force(graph, distances)))
    for budget in BUDGETS:
        for seed in SEARCH_SEEDS:
            runs.append(("random-search", seed, random_search(graph, distances, seed, budget)))
            runs.append(("sa", seed, simulated_annealing(graph, distances, seed, budget)))
    return runs


def case_rows(
    circuit: str, topology: str, mode: str, graph: nx.Graph,
    hardware: nx.Graph, distances: Distances,
) -> list[dict]:
    """Pick a reference within one case and mode, then label each run."""
    runs = run_methods(graph, hardware, distances)
    optimum = next((r.cost for name, _, r in runs if name == "brute-force"), None)
    best_found = min(r.cost for _, _, r in runs)
    reference = best_found if optimum is None else optimum
    rows = []
    for method, seed, result in runs:
        rows.append({
            "circuit": circuit, "logical_qubits": len(graph),
            "topology": topology, "physical_qubits": len(hardware),
            "mode": mode, "error_source": "synthetic", "hardware_seed": INPUT_SEED,
            "circuit_seed": INPUT_SEED if circuit == "random" else None,
            "method": method, "search_seed": seed,
            "budget": result.evaluations if method in ("sa", "random-search") else None,
            "evaluations": result.evaluations, "runtime_seconds": result.runtime,
            "mapping": json.dumps(result.mapping, sort_keys=True), "cost": result.cost,
            "status": "optimum unknown" if optimum is None else "exact optimum known",
            "optimum": optimum, "best_found": best_found,
            "matches_reference": same_cost(result.cost, reference),
        })
    return rows


def run_suite(n: int, devices: dict[str, nx.Graph]) -> list[dict]:
    """Reuse each graph and each distance matrix across all eligible runs."""
    circuits = {"ghz": make_ghz(n), "qft": make_qft(n)}
    if n == 6:
        circuits["random"] = make_random(n, depth=5, seed=INPUT_SEED)
    graphs = {name: build_interaction_graph(to_basis(c)) for name, c in circuits.items()}
    rows = []
    for topology, hardware in devices.items():
        for mode in ("hop", "noise"):
            distances = distance_matrix(hardware, mode)
            for name, graph in graphs.items():
                print(f"Running {name}({n}) on {topology} in {mode} mode", flush=True)
                rows.extend(case_rows(name, topology, mode, graph, hardware, distances))
    return rows


def main() -> None:
    """Compare small correctness checks and six-qubit challenges."""
    rows = run_suite(4, {
        "linear": linear(4, INPUT_SEED), "ring": ring(4, INPUT_SEED),
        "grid": grid(2, 2, INPUT_SEED),
    })
    rows.extend(run_suite(6, {
        "linear": linear(8, INPUT_SEED), "ring": ring(8, INPUT_SEED),
        "grid": grid(3, 3, INPUT_SEED), "heavy-hex": heavy_hex(INPUT_SEED),
    }))
    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {len(rows)} runs to {OUTPUT}")


if __name__ == "__main__":
    main()
