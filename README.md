# Hybrid Classical–Quantum Optimization for Efficient Quantum Circuit Mapping

Which qubits interact, and how often? This command-line tool reads or generates
a quantum circuit, counts its gates, and builds a weighted graph. Phase 2
uses this graph to choose a physical site for every logical qubit. Both
phases run locally on a CPU. The program stops at placement, before routing.

## Windows setup

Open PowerShell in the project folder. The project was tested with Python 3.12.5.
If the project already has a working `.venv`, skip the first command.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

In a new PowerShell window, activate the environment again before running
commands. If PowerShell blocks activation, use `.\.venv\Scripts\python.exe`
in place of `python` in the install, run and test commands below.

## Phase 1 — Logical interactions

```powershell
python main.py --circuit ghz --qubits 4
python main.py --circuit qft --qubits 4 --plot
python main.py --circuit random --qubits 4 --depth 5 --seed 42
```

- **GHZ** starts with a Hadamard gate on qubit 0. A chain of controlled-X
  (CX) gates then entangles neighboring qubits.
- **QFT** applies the quantum Fourier transform, including the final swaps
  that reverse the order of the qubits.
- **Random** chooses gates acting on one or two qubits. With the same package
  versions, qubit count, input depth and seed, it repeats the circuit.

Generated circuits default to 4 qubits. Random circuits default to 5 input
layers and seed 42. The reported depth can be larger because one input gate
can expand into several simpler gates.

Add `--plot` to save a PNG, for example `results\qft_4.png`. Running again
with the same circuit name and qubit count replaces that PNG.

## Load OpenQASM 2

For a small example, save this as `pair.qasm` in the project folder.

```qasm
OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
creg c[2];
h q[0];
cx q[0],q[1];
barrier q;
measure q -> c;
```

```powershell
python main.py --qasm .\pair.qasm --plot
```

The file determines the qubit count. This example gives two gates, depth 2
and one edge of weight 1. Phase 1 analyzes fixed gate sequences. It leaves
out barriers, measurements, resets and delays, and does not analyze branches
that depend on measurement results.

## Follow the code

1. `core/circuits.py` creates or loads a Qiskit circuit.
2. `core/analyzer.py` uses `to_basis` to rewrite the circuit using only
   `u` (one qubit) and `cx` (two qubits). Optimization level 0 avoids
   optimizing away interactions. No coupling map is supplied, so qubit
   numbers keep their logical meaning. `circuit_stats` counts gates and
   measures depth, the number of sequential layers. Gates on separate
   qubits can share a layer.
3. `core/interaction_graph.py` adds a node for each logical qubit, even
   an idle one. A CX in either direction adds 1 to the pair's edge weight.
4. `main.py` passes the same converted circuit to the statistics and graph
   functions, prints the results and optionally saves a plot.

For QFT on four qubits, each of the six pairs has a controlled-phase gate
that expands to two CX gates. The swaps on (0, 3) and (1, 2) each add three
more CX gates. Those two edges have weight 5 and the other four have weight 2.
The weights sum to 18, matching the two-qubit gate count.

## Phase 2 — Physical placement

Add `--topology` to run a placement method after circuit analysis. The default
method is greedy and the default mode is hop. The original `--plot` option
still draws the logical interaction graph.

```powershell
python main.py --circuit ghz --qubits 4 --topology linear --method brute-force
python main.py --circuit qft --qubits 6 --topology ring --physical-qubits 8 --method greedy
python main.py --circuit ghz --qubits 6 --topology grid --rows 3 --cols 3 --method random-search --budget 500 --seed 7
python main.py --circuit random --qubits 6 --depth 5 --circuit-seed 42 --topology heavy-hex --mode noise --method sa --seed 7 --budget 2000
```

### Hardware and cost

`core/hardware.py` builds an undirected graph of allowed physical connections.
Lines and rings default to the circuit size. A ring needs at least three sites.
The default grid is the smallest square that fits. Grid sites are numbered
row by row. Qiskit's distance-3 heavy-hex graph has 19 sites and 20 links.
All link errors are **synthetic**. Each is sampled uniformly from 0.005 to
0.03 using `--hardware-seed` (default 42). No device measurements are used.

In a mapping such as `{0: 2, 1: 0}`, logical qubit 0 goes to site 2 and
logical qubit 1 goes to site 0. Every logical qubit, even an idle one,
must get its own existing physical site. Spare sites can remain unused.

`core/cost.py` computes the shortest distances once. For each logical pair,
multiply its CX count by the distance between the assigned sites. Adding
these products gives the cost. For example, three interactions across two
hops contribute 6. Lower is better within the same problem and mode.

- **Hop** counts the fewest physical links between two sites.
- **Noise** gives a link with error probability `p` the length
  `-log(1 - p) / -log(1 - mean_error)`. The mean is over hardware edges.
  The negative log turns products of success probabilities into sums.
  A link with the mean error costs 1. Two reliable links may cost less than
  a noisy direct connection, so Dijkstra's algorithm finds the cheapest path.

These are placement estimates. Compare the two modes separately. Neither
estimates the exact number of gates after routing or a measured success rate.

### Methods and evaluation counts

| Method | What it does |
|---|---|
| `trivial` | Assign qubits to sites in numerical order. |
| `random` | Sample one mapping without assigning any site twice. |
| `random-search` | Draw independent mappings and keep the cheapest. A mapping may recur. |
| `brute-force` | Try every assignment. Refuse more than 500,000 possibilities. |
| `greedy` | Put the busiest qubit on a high-degree site. Repeatedly pick the qubit most connected to those placed, then choose its cheapest free site. Lowest ID wins ties. |
| `sa` | Use simulated annealing to swap two assignments or move a qubit to a spare site. |

The first four methods live in `optimizers/baselines.py`. Greedy and SA
have their own files. Each returns a mapping, cost, number of complete
mapping scores and runtime in seconds. Timing includes greedy's partial
costs but excludes circuit conversion and distance preparation. Greedy
scores the complete mapping once. Search histories store the lowest
cost seen after each evaluation.

SA always accepts cheaper placements and ties. For a cost increase of
`delta`, it accepts with probability `exp(-delta / temperature)`. This lets
it leave a locally good placement. After each proposal it multiplies the
temperature by `--cooling` (default 0.995). The initial `--temperature` is 10.
Both searches count the first mapping toward `--budget` (default 2,000).
When there is only one possible mapping, SA stops after scoring it.

### Reproduce the comparison

```powershell
python compare.py
python summarize.py
```

The first command replaces [the per-run CSV](results/phase2_comparison.csv).
The second reads that CSV and regenerates [the comparison tables](results/phase2_summary.md).
Run just the second command to refresh the tables without repeating the search.

- Four-qubit GHZ and QFT use a line of 4, ring of 4 and 2 by 2 grid.
- Six-qubit GHZ, QFT and a random circuit (depth 5, seed 42) use a line
  of 8, ring of 8, 3 by 3 grid and 19-site heavy-hex.
- Each case uses synthetic errors with seed 42. Each search uses seeds
  0 through 29 at budgets 100, 500 and 2,000. Within a seed, the searches
  start from the same mapping. Different budgets reuse the same initial
  sequence of steps, so the three budgets are related experiments.
- For CLI experiments, `--seed` controls search and the random input.
  Set `--circuit-seed 42` to hold the input fixed when varying search seeds.
- With P sites and L logical qubits there are `P! / (P - L)!` assignments.
  Six qubits on heavy-hex give 19,535,040 possibilities. The CSV marks
  these cases **optimum unknown** and leaves the optimum empty. Their
  reference is the lowest observed cost across all methods, budgets and
  seeds for the same circuit, hardware and mode. Other cases use brute force.
- Cost ties use relative and absolute tolerances of 1e-9 before rounding.
  Runtime varies between runs. Results describe these fixed example circuits
  and synthetic error samples.

## Test

Run either command from the project folder with the environment active.

```powershell
python -m pytest -q
pytest -q
```

The tests in `tests/test_phase1.py` check the GHZ chain, QFT swaps, idle
qubits, reversed CX directions, seeded randomness, gate counts, depth and
OpenQASM 2 loading.

`tests/test_phase2.py` checks hardware, synthetic errors, mapping validation,
weighted paths, the brute-force limit, search reproducibility, evaluation
budgets and agreement with exhaustive search on small examples.
