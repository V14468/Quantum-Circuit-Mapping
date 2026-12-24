# Hybrid Classical–Quantum Optimization for Efficient Quantum Circuit Mapping

## Phase 1 — Logical interactions

Which qubits interact, and how often? This command-line tool reads or generates
a quantum circuit, counts its gates, and builds a weighted graph. It runs
locally on a CPU. It does not simulate a quantum state or map qubits to hardware.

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

## Run an example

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

## Test

Run either command from the project folder with the environment active.

```powershell
python -m pytest -q
pytest -q
```

The tests in `tests/test_phase1.py` check the GHZ chain, QFT swaps, idle
qubits, reversed CX directions, seeded randomness, gate counts, depth and
OpenQASM 2 loading.
