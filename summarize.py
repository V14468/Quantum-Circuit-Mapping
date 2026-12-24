"""Turn the Phase 2 CSV into separate, readable hop and noise tables."""

import csv
from collections import defaultdict
from statistics import mean

from compare import BUDGETS, OUTPUT
from core.cost import better, same_cost

REPORT = OUTPUT.with_name("phase2_summary.md")


def method_summary(runs: list[dict]) -> str:
    """Show mean final cost and the fraction of runs matching the reference."""
    average = mean(float(row["cost"]) for row in runs)
    hits = sum(row["matches_reference"] == "True" for row in runs)
    return f"{average:.3f} ({hits}/{len(runs)})"


def case_table(rows: list[dict], budget: int) -> list[str]:
    """Compare the methods on each circuit and topology at one budget."""
    cases = defaultdict(list)
    for row in rows:
        if row["budget"] in ("", str(budget)):
            cases[row["circuit"], row["topology"]].append(row)

    lines = [
        f"### {budget:,} evaluations per search", "",
        "| Circuit | Hardware | Reference | Trivial | One random | Greedy | Random search | SA |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for (circuit, hardware), runs in cases.items():
        first = runs[0]
        reference = float(first["optimum"] or first["best_found"])
        label = "exact" if first["optimum"] else "best found, optimum unknown"
        cells = [circuit.upper(), hardware, f"{reference:.3f} {label}"]
        for method in ("trivial", "random", "greedy", "random-search", "sa"):
            cells.append(method_summary([r for r in runs if r["method"] == method]))
        lines.append("| " + " | ".join(cells) + " |")
    return lines + [""]


def paired_table(rows: list[dict]) -> list[str]:
    """Match searches by circuit, hardware and seed within one size and mode."""
    lines = [
        "| Budget | SA wins | Ties | Random search wins | Mean SA ms | Mean random search ms |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for budget in BUDGETS:
        pairs = defaultdict(dict)
        for row in rows:
            if row["budget"] == str(budget):
                key = row["circuit"], row["topology"], row["search_seed"]
                pairs[key][row["method"]] = row
        wins = ties = 0
        for pair in pairs.values():
            sa = float(pair["sa"]["cost"])
            random_cost = float(pair["random-search"]["cost"])
            wins += better(sa, random_cost)
            ties += same_cost(sa, random_cost)
        losses = len(pairs) - wins - ties
        sa_ms = mean(float(p["sa"]["runtime_seconds"]) for p in pairs.values()) * 1000
        random_ms = mean(float(p["random-search"]["runtime_seconds"]) for p in pairs.values()) * 1000
        lines.append(f"| {budget} | {wins} | {ties} | {losses} | {sa_ms:.3f} | {random_ms:.3f} |")
    return lines + [""]


def main() -> None:
    """Write a Markdown report from the recorded runs without rerunning them."""
    with OUTPUT.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    lines = [
        "# Phase 2 placement results", "",
        "Lower cost wins within the same circuit, hardware and mode. "
        "Each method cell shows mean final cost and (reference matches / runs). "
        "Matches use unrounded costs with relative and absolute tolerance 1e-9.", "",
        "Brute force supplies the exact reference except on heavy-hex. "
        "There the reference is the lowest cost observed across all methods, seeds and budgets. "
        "Matching it does not prove optimality.", "",
        "The searches share 30 seeds and initial placements. "
        "The single random baseline uses seed 42. Timing excludes distance preparation. "
        "All hardware error rates are synthetic.", "",
    ]
    for n in ("4", "6"):
        sizes = "line and ring of 4, 2 x 2 grid" if n == "4" else "line and ring of 8, 3 x 3 grid, 19-site heavy-hex"
        for mode in ("hop", "noise"):
            group = [r for r in rows if r["logical_qubits"] == n and r["mode"] == mode]
            lines.extend([f"## {n} logical qubits, {mode} mode", "", f"Hardware includes {sizes}.", ""])
            lines.extend(paired_table(group))
            for budget in BUDGETS:
                lines.extend(case_table(group, budget))
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved {REPORT}")


if __name__ == "__main__":
    main()
