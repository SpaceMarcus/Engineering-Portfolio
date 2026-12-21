"""Evaluate the effect of reducing the thermal strap conductance. Run after run_study.py."""

import csv
from argparse import ArgumentParser
from pathlib import Path

from pychandra.model import Project
from run_study import HERE, prepare, warmup


def trade(folder):
    project = Project.load(HERE / "SOLIS-1.json")
    (strap,) = [e for e in project.links if e.kind == "Strap"]
    rows = []
    for i, rad in [(1, "cold"), (2, "hot")]:
        for value in [0.16, 0.04]:
            strap.g = value
            args = prepare(project, i, folder / f"{rad}_loads.npz")
            result, cycles = warmup(*args)
            for name in ("PCB AV", "Detector", "Battery A", "Battery B", "OBC"):
                T = result[:, args[1].ranges[name]] - 273.15
                rows.append(
                    [
                        project.cases[i].name,
                        value,
                        name,
                        round(T.min(), 4),
                        round(T.max(), 4),
                        cycles,
                    ]
                )
    with (folder / "strap_trade.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            ["case", "strap_W_per_K", "part", "min_degC", "max_degC", "cycles"]
        )
        writer.writerows(rows)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--output", type=Path, default=Path("runs"))
    trade(cli.parse_args().output)
