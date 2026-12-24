"""Convert circuits to a common gate set and measure their size."""

from qiskit import QuantumCircuit, transpile


def to_basis(circuit: QuantumCircuit) -> QuantumCircuit:
    """Express the circuit as U and CX gates, keeping logical qubit indices."""
    # Keep only gate work when measuring depth, even for mid-circuit resets.
    gates = circuit.copy_empty_like()
    for instruction in circuit.data:
        if instruction.operation.name not in ("barrier", "measure", "reset", "delay"):
            gates.append(instruction)

    basis = transpile(gates, basis_gates=["u", "cx"], optimization_level=0)
    if set(basis.count_ops()) - {"u", "cx"}:
        raise ValueError("Phase 1 requires a fixed sequence of gates without control flow.")
    return basis


def circuit_stats(basis: QuantumCircuit) -> dict[str, int | dict[str, int]]:
    """Summarize a circuit returned by to_basis."""
    counts = dict(basis.count_ops())
    return {
        "qubits": basis.num_qubits,
        "depth": basis.depth(),
        "total_gates": sum(counts.values()),
        "two_qubit_gates": counts.get("cx", 0),
        "gate_counts": counts,
    }
