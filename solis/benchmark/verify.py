"""Verify PyChandra's single-node transient against Ivezić (2021), Eq. 17."""

import argparse
import csv
from math import atan, isfinite, log
from pathlib import Path

MASS = 2.0  # kg
CP = 921.0  # J/(kg K)
AREA = 0.1  # m²
EMISSIVITY = 0.86
SIGMA = 5.6703744191844314e-8  # W/(m² K⁴), SciPy 1.17.1
SINK = 0.001  # K, positive by construction in PyChandra
PHASES = ((1800, 11.1), (3600, 40.1))  # seconds, total absorbed watts
SAMPLE = 60  # s
OUTPUT = Path(__file__).with_name("cycle.csv")


def primitive(x):
    return atan(x) / 2 + log(abs((x + 1) / (x - 1))) / 4


def analytic_phase(start, duration, watts, sigma=SIGMA, sink=SINK):
    """Invert the implicit solution on the branch that contains the start."""
    k = sigma * AREA * EMISSIVITY
    equilibrium = (watts / k + sink**4) ** 0.25
    scale = k * equilibrium**3 / (MASS * CP)
    initial = primitive(start / equilibrium)
    values = [start]
    for t in range(SAMPLE, duration + 1, SAMPLE):
        target = initial + t * scale
        left, right = start, equilibrium
        # F increases with elapsed time on both sides of equilibrium.
        for _ in range(60):
            mid = (left + right) / 2
            if primitive(mid / equilibrium) < target:
                left = mid
            else:
                right = mid
        values.append((left + right) / 2)
    return values


def pychandra_phase(start, duration, watts):
    from pychandra.model import Case, Part, Project
    from pychandra.network import Network
    from pychandra.solver import solve

    part = Part("body", shape="Node", mass=MASS, initial=start, power=watts)
    project = Project(parts=[part])
    project.materials[part.material].cp = CP
    case = Case(
        mode="transient",
        environment=False,
        duration=duration,
        dt=SAMPLE,
        space=SINK,
        transient_solver="BDF",
        tolerance=1e-10,
    )
    result = solve(Network(project, case, escape=[AREA * EMISSIVITY]))
    return result.T[:, 0].tolist()


def periodic(phase, **kwargs):
    """Converge each calculation independently, without a shared boundary state."""
    start = 285.0
    for _ in range(60):
        trace = [start]
        for duration, watts in PHASES:
            trace.extend(phase(trace[-1], duration, watts, **kwargs)[1:])
        if abs(trace[-1] - start) < 1e-9:
            return trace
        start = trace[-1]
    raise RuntimeError("Orbit did not converge")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-csv",
        action="store_true",
        help="Check saved PyChandra data using only the Python standard library",
    )
    args = parser.parse_args()
    reference = periodic(analytic_phase)
    if args.check_csv:
        with OUTPUT.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if [int(r["time_s"]) for r in rows] != list(
            range(0, SAMPLE * len(reference), SAMPLE)
        ):
            raise ValueError("Unexpected time grid")
        simulated = [float(r["pychandra_K"]) for r in rows]
    else:
        simulated = periodic(pychandra_phase)
    pairs = list(zip(reference, simulated, strict=True))
    if not all(isfinite(num) for num in simulated):
        raise ValueError("Non-finite simulation result")
    if args.check_csv:
        for row, (ref, num) in zip(rows, pairs, strict=True):
            if not abs(float(row["eq17_K"]) - ref) < 1e-9:
                raise ValueError("Unexpected analytical reference in cycle.csv")
            if not abs(float(row["pychandra_minus_eq17_K"]) - (num - ref)) < 1e-9:
                raise ValueError("Unexpected temperature difference in cycle.csv")
    error = max(abs(num - ref) for ref, num in pairs)
    rounded = periodic(analytic_phase, sigma=5.67e-8, sink=0)
    for name, run in [
        ("Eq. 17, printed sigma", rounded),
        ("Eq. 17, solver sigma", reference),
        ("PyChandra BDF", simulated),
    ]:
        print(f"{name:24s}  {min(run):.9f} to {max(run):.9f} K")
    print(f"Maximum sampled error against matched Eq. 17: {error:.4g} K")
    if not error < 1e-6:
        raise RuntimeError("Temperature mismatch exceeds tolerance")
    if not args.check_csv:
        with OUTPUT.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(
                ["time_s", "eq17_K", "pychandra_K", "pychandra_minus_eq17_K"]
            )
            for index, (ref, num) in enumerate(pairs):
                writer.writerow(
                    [index * SAMPLE, f"{ref:.12f}", f"{num:.12f}", f"{num - ref:.8e}"]
                )


if __name__ == "__main__":
    main()
