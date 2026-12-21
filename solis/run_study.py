"""Reproduce the SOLIS-1 runs with PyChandra Native on PYTHONPATH."""

from argparse import ArgumentParser
from pathlib import Path

import numpy as np
from pychandra.fdm import discretize
from pychandra.model import Project
from pychandra.network import SIGMA, Network, grid
from pychandra.pipeline import run
from pychandra.solver import solve
from scipy.linalg import lu_factor, lu_solve
from scipy.sparse import csr_matrix

HERE = Path(__file__).parent
LABELS = ["cold_passive", "cold_heated", "hot_passive"]


def trace_case(project, index, filename):
    a = run(project, index, stage="trace", progress=print)
    h = a.loads
    assert np.array_equal(a.mesh.thermal, np.repeat(np.arange(len(a.grid.parents)), 2))
    gather = np.eye(len(a.grid.parents))[a.mesh.thermal]
    q = np.array([v @ gather for v in (h.direct, h.albedo, h.ir, h.blocked_background)])
    np.savez(
        filename,
        t=a.times,
        q=q,
        shadow=h.eclipse,
        ex=a.exchange,
        escape=a.escape,
        quad=a.mesh.quads[::2],
        closure=a.max_closure,
        recip=a.max_reciprocity,
    )


def prepare(project, index, path):
    case = project.cases[index]
    mesh = discretize(project.effective(case))
    with np.load(path) as cache:
        d = dict(cache)
    assert np.array_equal(grid(mesh.network, case), d["t"])
    net = Network(mesh.network, case, d["ex"], d["escape"])
    if net.warnings:
        raise RuntimeError(net.warnings)
    assert not net.variable and not net.slope.any() and net.free.all()
    # Constant properties allow direct sparse matrix products in the same balance.
    g = np.zeros_like(d["ex"])
    g[net.i, net.j] = net.g
    g += g.T.copy()
    h = d["ex"].copy()
    np.fill_diagonal(g, -g.sum(1))
    np.fill_diagonal(h, -h.sum(1) - d["escape"])
    g = csr_matrix(g)
    h = csr_matrix(h * SIGMA)
    bg = net.escape * SIGMA * case.space**4

    def balance(T, q, *args):
        return q + g @ T + h @ (T**4) + bg

    test = net.initial + np.linspace(-30, 30, len(net.ids))
    assert (
        np.max(abs(net.balance(test, net.initial) - balance(test, net.initial))) < 1e-10
    )
    net.balance = balance
    env = d["q"][:3].sum(0) - d["q"][3]
    powers = np.stack([net.power(t) for t in d["t"]])
    return net, mesh, d, g, h, bg, powers, env


def warmup(net, mesh, d, g, h, bg, powers, env, max_step=5.0):
    """Cycle from 20 °C using trapezoidal conduction and a radiation corrector."""
    q = env + powers
    state = net.initial.copy()
    fac = {}
    for orbit in range(1, 41):
        result = [state.copy()]
        for dt, u, v in zip(np.diff(d["t"]), q[:-1], q[1:]):
            n = max(1, int(np.ceil(dt / max_step)))
            step = dt / n
            if step not in fac:
                fac[step] = lu_factor(np.diag(net.cap / step) - 0.5 * g.toarray())
            dec = fac[step]
            for j in range(n):
                power = u + (v - u) * ((j + 0.5) / n)
                rad = h @ state**4
                rhs = power + bg + g @ state + rad
                delta = lu_solve(dec, rhs, check_finite=False)
                change = h @ (state + delta) ** 4 - rad
                state += lu_solve(dec, rhs + 0.5 * change, check_finite=False)
            result.append(state.copy())
        drift = np.max(abs(state - result[0]))
        print(f"Orbit {orbit}, end-to-start drift {drift:.6g} K")
        if drift < 0.005:
            return np.array(result), orbit
    raise RuntimeError("Periodic convergence criterion not reached")


def simulate(p, i, path, output):
    args = prepare(p, i, path)
    net, _mesh, d, _g, _h, _bg, powers, env = args
    approx, cycles = warmup(*args)
    net.initial = approx[-1].copy()
    print("Final orbit with PyChandra BDF")
    # Suppress the unused per-edge history to limit memory use on large meshes.
    net.flows = lambda T, k: ((), (), SIGMA * net.escape * (T**4 - net.case.space**4))
    sol = solve(net, env)
    diff = np.max(abs(sol.T - approx))
    drift = np.max(abs(sol.T[0] - sol.T[-1]))
    assert drift < 0.03 and diff < 0.1, (drift, diff)
    print(sol.engine, "drift", drift, "K, difference", diff, "K")
    np.savez_compressed(
        output,
        t=d["t"],
        temp=sol.T - 273.15,
        solar=d["q"][0].sum(1),
        albedo=d["q"][1].sum(1),
        earth_ir=d["q"][2].sum(1),
        blocked=d["q"][3].sum(1),
        shadow=d["shadow"],
        rejected=sol.rejected.sum(1),
        internal=powers.sum(1),
        cap=net.cap,
        names=net.ids,
        quad=d["quad"],
        cycles=cycles,
        drift=drift,
        integration_diff=diff,
        closure=d["closure"],
        reciprocity_m2=d["recip"],
        storage_residual_J=sol.residual,
    )


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--case", choices=LABELS + ["all", "refined"], default="all")
    cli.add_argument("--output", type=Path, default=Path("runs"))
    args = cli.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    p = Project.load(HERE / "SOLIS-1.json")
    if args.case == "refined":
        p.fdm["pitch_mm"], p.rays, p.cases[1].dt = 12.0, 4096, 15.0
        plan = [(1, "refined", "refined")]
    else:
        plan = [
            (i, s, s.split("_")[0])
            for i, s in enumerate(LABELS)
            if args.case in ("all", s)
        ]
    done = set()
    for i, label, rad in plan:
        trace = args.output / f"{rad}_loads.npz"
        # Cold cases differ only in internal dissipation on the same time grid.
        if rad not in done:
            trace_case(p, i, trace)
            done.add(rad)
        simulate(p, i, trace, args.output / f"{label}.npz")
