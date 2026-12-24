"""Search neighboring placements while gradually reducing randomness."""

from math import exp, isfinite
from random import Random
from time import perf_counter

import networkx as nx

from core.cost import Distances, Mapping, better, mapping_cost, same_cost
from optimizers.baselines import Result, qubit_ids


def neighbor(mapping: Mapping, sites: list[int], rng: Random) -> Mapping:
    """Swap two assignments or move one qubit to an unused site."""
    candidate = mapping.copy()
    free = [site for site in sites if site not in mapping.values()]
    qubits = list(mapping)
    if free and (len(qubits) == 1 or rng.random() < 0.5):
        qubit = rng.choice(qubits)
        candidate[qubit] = rng.choice(free)
    else:
        a, b = rng.sample(qubits, 2)
        candidate[a], candidate[b] = mapping[b], mapping[a]
    return candidate


def simulated_annealing(
    logical: nx.Graph,
    distances: Distances,
    seed: int = 42,
    budget: int = 2000,
    temperature: float = 10.0,
    cooling: float = 0.995,
) -> Result:
    """Return the best placement visited and its running best costs."""
    if budget < 1:
        raise ValueError("The evaluation budget must be positive.")
    if not isfinite(temperature) or temperature <= 0 or not 0 < cooling <= 1:
        raise ValueError("Use a positive finite temperature and 0 < cooling <= 1.")

    start = perf_counter()
    rng = Random(seed)
    qubits, sites = qubit_ids(logical, distances)
    # Use the same first sample as random search for a given seed.
    current = dict(zip(qubits, rng.sample(sites, len(qubits))))
    current_cost = mapping_cost(logical, current, distances)
    best, best_cost = current, current_cost
    history = [best_cost]

    if not qubits or len(sites) == 1:
        return Result(best, best_cost, 1, perf_counter() - start, history)

    for _ in range(budget - 1):
        candidate = neighbor(current, sites, rng)
        cost = mapping_cost(logical, candidate, distances)
        delta = cost - current_cost

        # Early on, accepting some uphill steps helps escape local minima.
        if delta < 0 or same_cost(cost, current_cost) or rng.random() < exp(-delta / temperature):
            current, current_cost = candidate, cost
        if better(cost, best_cost):
            best, best_cost = candidate, cost
        history.append(best_cost)
        temperature = max(temperature * cooling, 1e-300)

    return Result(best, best_cost, len(history), perf_counter() - start, history)
