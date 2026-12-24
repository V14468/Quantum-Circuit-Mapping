"""Create example circuits or read an OpenQASM 2 file."""

from pathlib import Path

from qiskit import QuantumCircuit, qasm2
from qiskit.circuit.library import QFTGate
from qiskit.circuit.random import random_circuit


def make_ghz(n: int) -> QuantumCircuit:
    """Prepare a GHZ state with a chain of adjacent CX gates."""
    if n < 1:
        raise ValueError("A circuit needs at least one qubit.")

    circuit = QuantumCircuit(n)
    circuit.h(0)
    for i in range(n - 1):
        circuit.cx(i, i + 1)
    return circuit


def make_qft(n: int) -> QuantumCircuit:
    """Build the quantum Fourier transform, including its final swaps."""
    if n < 1:
        raise ValueError("A circuit needs at least one qubit.")

    circuit = QuantumCircuit(n)
    circuit.append(QFTGate(n), range(n))
    return circuit


def make_random(n: int, depth: int, seed: int) -> QuantumCircuit:
    """Generate repeatable layers of one- and two-qubit gates."""
    if n < 1 or depth < 1:
        raise ValueError("Qubit count and depth must be positive.")
    if seed < 0:
        raise ValueError("The seed must be non-negative.")

    return random_circuit(n, depth, max_operands=min(n, 2), seed=seed)


def load_qasm(path: str | Path) -> QuantumCircuit:
    """Read a circuit written in OpenQASM 2."""
    return qasm2.load(path)
