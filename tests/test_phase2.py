"""Check physical graphs, cost calculations and placement searches."""

from math import log1p

import networkx as nx
import pytest

from core.analyzer import to_basis
from core.circuits import make_ghz, make_qft
from core.cost import better, distance_matrix, mapping_cost, same_cost
from core.hardware import grid, heavy_hex, linear, ring
from core.interaction_graph import build_interaction_graph
from optimizers.baselines import brute_force, random_mapping, random_search, trivial
from optimizers.greedy import greedy
from optimizers.simulated_annealing import simulated_annealing


def test_topologies_and_synthetic_errors() -> None:
    for graph, nodes, edges in [
        (linear(8), 8, 7), (ring(8), 8, 8), (grid(3, 3), 9, 12), (heavy_hex(), 19, 20)
    ]:
        assert set(graph) == set(range(nodes))
        assert graph.number_of_edges() == edges
        assert nx.is_connected(graph)
        assert graph.graph["error_source"] == "synthetic"
        assert all(0.005 <= data["error"] <= 0.03 for _, _, data in graph.edges(data=True))
    assert nx.utils.graphs_equal(grid(2, 3, seed=7), grid(2, 3, seed=7))
    assert not nx.utils.graphs_equal(linear(4, seed=7), linear(4, seed=8))


@pytest.mark.parametrize("invalid", [
    {0: 0}, {0: 0, 1: 0}, {0: 0, 1: 3}, {0: 0, 1: 1, 2: 2}, {0: 0, 2: 1},
])
def test_reject_invalid_mapping(invalid: dict[int, int]) -> None:
    logical = nx.empty_graph(2)  # Even idle qubits must have distinct sites.
    with pytest.raises(ValueError):
        mapping_cost(logical, invalid, distance_matrix(linear(3)))


def test_noise_can_prefer_two_reliable_edges() -> None:
    hardware = ring(3)
    hardware[0][1]["error"] = 0.03
    hardware[0][2]["error"] = 0.005
    hardware[2][1]["error"] = 0.005
    expected = 2 * (-log1p(-0.005)) / (-log1p(-0.04 / 3))
    assert distance_matrix(hardware, "noise")[0][1] == pytest.approx(expected)
    assert distance_matrix(hardware, "hop")[0][1] == 1
    logical = nx.Graph()
    logical.add_edge(0, 1, weight=3)
    cost = mapping_cost(logical, {0: 0, 1: 1}, distance_matrix(hardware, "noise"))
    assert cost == pytest.approx(3 * expected)


def test_ghz_optimum_and_brute_force_limit() -> None:
    logical = build_interaction_graph(to_basis(make_ghz(4)))
    optimum = brute_force(logical, distance_matrix(linear(4)))
    assert same_cost(optimum.cost, 3)
    assert optimum.evaluations == 24
    with pytest.raises(ValueError, match="500,000"):
        brute_force(nx.empty_graph(6), distance_matrix(heavy_hex()))
    with pytest.raises(ValueError, match="more physical"):
        greedy(logical, linear(3), distance_matrix(linear(3)))


@pytest.mark.parametrize("mode", ["hop", "noise"])
@pytest.mark.parametrize("hardware", [linear(4), ring(4), grid(2, 2), linear(5)])
def test_no_optimizer_beats_exhaustive_search(mode: str, hardware: nx.Graph) -> None:
    distances = distance_matrix(hardware, mode)
    for circuit in (make_ghz(4), make_qft(4)):
        graph = build_interaction_graph(to_basis(circuit))
        exact = brute_force(graph, distances)
        for result in [
            trivial(graph, distances), random_mapping(graph, distances),
            greedy(graph, hardware, distances), simulated_annealing(graph, distances, budget=100),
            random_search(graph, distances, budget=100),
        ]:
            assert not better(result.cost, exact.cost)
            assert same_cost(mapping_cost(graph, result.mapping, distances), result.cost)
            assert result.runtime >= 0


def test_seed_and_evaluation_budget() -> None:
    graph = build_interaction_graph(to_basis(make_qft(4)))
    distances = distance_matrix(grid(2, 3), "noise")
    initial = random_mapping(graph, distances, seed=17)
    for search in (random_search, simulated_annealing):
        first = search(graph, distances, seed=17, budget=100)
        second = search(graph, distances, seed=17, budget=100)
        assert first.mapping == second.mapping
        assert first.history == pytest.approx(second.history)
        assert len(first.history) == first.evaluations == 100
        assert same_cost(first.history[0], initial.cost)
        assert same_cost(first.history[-1], first.cost)
        assert all(not better(a, b) for a, b in zip(first.history, first.history[1:]))
        with pytest.raises(ValueError):
            search(graph, distances, budget=0)


def test_greedy_ties_and_single_qubit() -> None:
    graph = build_interaction_graph(to_basis(make_ghz(4)))
    hardware = linear(4)
    result = greedy(graph, hardware, distance_matrix(hardware))
    assert result.mapping == {1: 1, 0: 0, 2: 2, 3: 3}
    single = simulated_annealing(nx.empty_graph(1), distance_matrix(linear(1), "noise"))
    assert single.mapping == {0: 0}
    assert single.evaluations == 1
    assert same_cost(single.cost, 0)
