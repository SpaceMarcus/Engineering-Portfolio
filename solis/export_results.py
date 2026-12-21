"""Convert SOLIS-1 run archives to CSV and a ParaView time series. Only NumPy is needed."""

import argparse
import csv
from io import StringIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

CASES = ["cold_passive", "cold_heated", "hot_passive"]
CHANNELS = {
    "battery": ["Battery A", "Battery B"],
    "detector": ["Detector"],
    "obc": ["OBC"],
    "av_board": ["PCB AV"],
    "power_board": ["PCB EPS"],
    "payload_board": ["PCB PL"],
    "radio": ["Radio"],
    "solar": ["Solar " + face for face in ("+X", "-X", "+Y", "-Y")],
}


def encode(rows):
    buf = StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()


def read(path):
    with np.load(path, allow_pickle=False) as archive:
        data = dict(archive)
    assert np.isfinite(data["temp"]).all()
    assert data["temp"].shape == (len(data["t"]), len(data["names"]))
    assert data["quad"].shape == (len(data["names"]), 4, 3)
    return data


def arr(name, values, n=1, typ="Float64"):
    v = np.ravel(values)
    body = " ".join(f"{x:.10g}" for x in v)
    return (
        f'<DataArray type="{typ}" Name="{name}" NumberOfComponents="{n}" '
        f'format="ascii">{body}</DataArray>\n'
    )


def paraview(folder, data, parts):
    ref = data[0]
    count = len(ref["names"])
    ids = {x: j for j, x in enumerate(dict.fromkeys(parts))}
    points = arr("Points", ref["quad"] * 1000, 3)
    faces = arr("connectivity", np.arange(count * 4), typ="Int32")
    offsets = arr("offsets", np.arange(4, 4 * count + 1, 4), typ="Int32")
    cells = arr("cell_id", np.arange(count), typ="Int32")
    cells += arr("part_id", [ids[p] for p in parts], typ="Int32")
    head = (
        '<?xml version="1.0"?>\n<VTKFile type="PolyData" version="0.1" byte_order="LittleEndian">\n'
        f'<PolyData><Piece NumberOfPoints="{count * 4}" NumberOfVerts="0" NumberOfLines="0" '
        f'NumberOfStrips="0" NumberOfPolys="{count}">\n'
        '<CellData Scalars="cold_heated_degC">\n' + cells
    )
    tail = (
        f"</CellData><Points>{points}</Points>\n<Polys>{faces}{offsets}</Polys>\n"
        "</Piece></PolyData></VTKFile>\n"
    )
    pvd = [
        '<?xml version="1.0"?>',
        '<VTKFile type="Collection" version="0.1" byte_order="LittleEndian">',
        "<Collection>",
    ]
    with ZipFile(folder / "midplanes.zip", "w", ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("cells.csv", (folder / "cells.csv").read_bytes())
        for j, t in enumerate(ref["t"]):
            frame = f"frames/solis_{j:03}.vtp"
            pvd.append(
                f'<DataSet timestep="{t:.10f}" group="" part="0" file="{frame}"/>'
            )
            fields = "".join(
                arr(k + "_degC", a["temp"][j]) for k, a in zip(CASES, data)
            )
            z.writestr(frame, head + fields + tail)
        z.writestr("SOLIS-1.pvd", "\n".join(pvd + ["</Collection>", "</VTKFile>"]))


def export(src, folder):
    folder.mkdir(exist_ok=True, parents=True)
    data = [read(src / (key + ".npz")) for key in CASES]
    ref = data[0]
    parts = np.array([s.rsplit(".", 1)[0] for s in ref["names"]])
    ids = {x: j for j, x in enumerate(dict.fromkeys(parts))}
    centroids = np.round(ref["quad"].mean(1) * 1000, 6)
    cells = [
        [
            "cell_id",
            "part_id",
            "part",
            "cell",
            "x_mm",
            "y_mm",
            "z_mm",
            "capacity_J_per_K",
        ]
    ]
    for j, p in enumerate(parts):
        cells.append(
            [j, ids[p], p, ref["names"][j], *centroids[j], round(ref["cap"][j], 8)]
        )
    (folder / "cells.csv").write_text(encode(cells), encoding="utf-8", newline="")
    keys = ["solar", "albedo", "earth_ir", "blocked", "internal", "rejected"]
    records = [
        [
            "case",
            "time_s",
            "time_min",
            "eclipse",
            "heater_W",
            *[k + "_W" for k in keys],
            *[f"{ch}_{ext}_degC" for ch in CHANNELS for ext in ("min", "max")],
        ]
    ]
    summary = [
        [
            "case",
            "part",
            "min_degC",
            "max_degC",
            "t_min_s",
            "t_max_s",
            "coldest_cell",
            "hottest_cell",
        ]
    ]
    checks = [
        [
            "case",
            "cells",
            "warmup_orbits",
            "drift_K",
            "max_integrator_difference_K",
            "power_balance_error_J",
            "rejected_energy_J",
            "raw_view_factor_closure",
            "max_raw_reciprocity_error_m2",
        ]
    ]
    for name, run in zip(CASES + ["refined"], data + [read(src / "refined.npz")]):
        t = run["t"]
        T = run["temp"]
        own = np.array([s.rsplit(".", 1)[0] for s in run["names"]])
        for p in ids:
            which = np.flatnonzero(own == p)
            Y = T[:, which]
            j, a = np.unravel_index(Y.argmin(), Y.shape)
            k, b = np.unravel_index(Y.argmax(), Y.shape)
            summary.append(
                [
                    name,
                    p,
                    round(Y.min(), 5),
                    round(Y.max(), 5),
                    round(t[j], 5),
                    round(t[k], 5),
                    run["names"][which[a]],
                    run["names"][which[b]],
                ]
            )
        reject = np.trapezoid(run["rejected"], t)
        energy = (
            np.trapezoid(
                run["solar"]
                + run["albedo"]
                + run["earth_ir"]
                - run["blocked"]
                + run["internal"],
                t,
            )
            - reject
            - run["cap"] @ (T[-1] - T[0])
        )
        checks.append(
            [
                name,
                T.shape[1],
                run["cycles"],
                run["drift"],
                run["integration_diff"],
                round(energy, 8),
                round(reject, 6),
                run["closure"],
                run["reciprocity_m2"],
            ]
        )
        if name == "refined":
            continue
        assert all(np.array_equal(ref[k], run[k]) for k in ("t", "names", "quad"))
        power = run["internal"] - ref["internal"]
        ranges = [T[:, np.isin(parts, group)] for group in CHANNELS.values()]
        for j in range(len(t)):
            records.append(
                [
                    name,
                    round(t[j], 6),
                    round(t[j] / 60, 6),
                    int(run["shadow"][j]),
                    round(power[j], 6),
                    *[round(run[k][j], 8) for k in keys],
                    *[round(x, 5) for r in ranges for x in (r[j].min(), r[j].max())],
                ]
            )
    for stem, rows in [("orbit", records), ("extrema", summary), ("checks", checks)]:
        (folder / (stem + ".csv")).write_text(
            encode(rows), encoding="utf-8", newline=""
        )
    with ZipFile(folder / "nodes.zip", "w", ZIP_DEFLATED) as z:
        for name, run in zip(CASES, data):
            buf = StringIO()
            np.savetxt(
                buf,
                np.column_stack((run["t"], run["temp"])),
                fmt="%.6f",
                delimiter=",",
                header="time_s," + ",".join(run["names"]),
                comments="",
            )
            z.writestr(name + ".csv", buf.getvalue())
    paraview(folder, data, parts)
    (folder / "strap_trade.csv").write_bytes((src / "strap_trade.csv").read_bytes())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=Path("runs"))
    cli.add_argument("--out", type=Path, default=Path("data"))
    args = cli.parse_args()
    export(args.source, args.out)
