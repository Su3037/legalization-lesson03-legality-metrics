"""How much does legalization cost as the chip fills up? A reproducible at-scale experiment.

  python3 research/at-scale/legalize_at_scale.py      # writes research/at-scale/atscale.json and research/at-scale/results.md

The lesson's six-cell example shows the rules and the metrics. Here the same checker and the same repair code
(python/legality_metrics) are run on synthetic "global placements" of a few hundred standard cells, at row
utilizations from 50 % to 95 %, and every result is judged by the lesson's own checker. Nothing is trusted
without that verdict.

Synthetic global placement: 16 rows × 120 sites (row height 1, site width 1), cell widths 1 to 8 sites drawn
from a skewed distribution (mostly narrow cells, as in real libraries). Cells are added until the target
utilization is reached. Positions are continuous and overlap freely: 85 % spread uniformly, 15 % around four
mildly dense spots, the kind of local overlap a global placer leaves. Nets: 2 to 5 nearby cells each (about one net
per cell), to measure the HPWL change caused by legalization.

Legalizers (all measured from the same global placement, the immutable reference):
  greedy_snap      the teacher's snap to the nearest row and site; overlaps are left in (a baseline that is illegal)
  overlap_remove   the teacher's helper: snap, then pack each row left to right in its original order
  tetris           Hill's Tetris (2002): cells by increasing x, each to the row where its leftmost free position
                   at or after its own x costs the least L1 movement
  abacus_lite      the teacher's greedy helper (not the published Abacus)
  abacus           the faithful small Abacus of the lesson (Spindler, Schlichtmann & Johannes, ISPD 2008)
SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from legality_metrics.legality import check_placement, displacement, total_hpwl  # noqa: E402
from legality_metrics import repair  # noqa: E402

ROWS, SITES = 16, 120
WIDTHS, WPROB = [1, 2, 3, 4, 5, 6, 8], [0.18, 0.30, 0.20, 0.13, 0.08, 0.07, 0.04]


def make_design(rng, util):
    cap = ROWS * SITES
    cells, used = [], 0
    while True:
        w = int(rng.choice(WIDTHS, p=WPROB))
        if used + w > util * cap:
            break
        cells.append({"id": f"c{len(cells)}", "width": w})
        used += w
    n = len(cells)
    spots = rng.uniform([10, 2], [SITES - 10, ROWS - 2], size=(4, 2))
    pl = {}
    for c in cells:
        w = c["width"]
        if rng.random() < 0.15:
            sx, sy = spots[rng.integers(4)]
            x, y = rng.normal(sx, 10), rng.normal(sy, 2.5)
        else:
            x, y = rng.uniform(0, SITES - w), rng.uniform(0, ROWS - 1)
        pl[c["id"]] = {"x": float(np.clip(x, 0, SITES - w)), "y": float(np.clip(y, 0, ROWS - 1))}
    # nets of 2..5 cells near each other
    xs = np.array([[pl[c["id"]]["x"], pl[c["id"]]["y"] * 4] for c in cells])
    nets = []
    for _ in range(n):
        s = rng.integers(n)
        d = np.abs(xs - xs[s]).sum(1)
        near = np.argpartition(d, min(12, n - 1))[:12]
        k = int(rng.integers(2, 6))
        nets.append([cells[i]["id"] for i in rng.choice(near, size=min(k, len(near)), replace=False)])
    design = {"chip": {"W": SITES, "H": ROWS, "siteW": 1, "rowH": 1, "rows": list(range(ROWS)), "siteX0": 0, "dbu": 1000},
              "cells": cells, "nets": nets, "fixed": {}}
    return design, pl, used / cap


def tetris(design, placement, **_):
    W = design["chip"]["W"]
    wid = {c["id"]: c["width"] for c in design["cells"]}
    frontier = {r: 0 for r in design["chip"]["rows"]}
    out = {}
    for cid in sorted(wid, key=lambda c: (placement[c]["x"], c)):
        p, w = placement[cid], wid[cid]
        best = None
        for r, f in frontier.items():
            x = min(max(f, math.floor(p["x"] + 0.5)), W - w)
            if x < f:  # this row is already full past W - w
                continue
            cost = abs(x - p["x"]) + abs(r - p["y"])
            if best is None or cost < best[0] - 1e-12:
                best = (cost, r, x)
        if best is None:  # no row has room to the right of its frontier: Tetris never goes back to fill gaps
            raise ValueError(f"tetris: no row has room for {cid}")
        _, r, x = best
        out[cid] = {"x": float(x), "y": float(r)}
        frontier[r] = x + w
    return out


ALGOS = {"greedy_snap": repair.greedy_snap, "overlap_remove": repair.overlap_remove, "tetris": tetris,
         "abacus_lite": repair.abacus_lite, "abacus": repair.abacus}


def run_one(design, gp):
    ref = {"name": "global placement", "placement": gp}
    h0 = total_hpwl(design, gp)["total"]
    res = {}
    for name, fn in ALGOS.items():
        t = time.perf_counter()
        try:
            out = fn(design, gp)
            err = None
        except Exception as e:  # a legalizer may give up; that is a result too
            out, err = None, str(e)
        dt = time.perf_counter() - t
        if out is None:
            res[name] = {"legal": False, "error": err, "seconds": round(dt, 3)}
            continue
        rep = check_placement(design, out)
        dsp = displacement(design, out, ref)
        per = sorted(x["d"] for x in dsp["perCell"])
        res[name] = {"legal": bool(rep["legal"]), "violations": len(rep.get("violations", [])),
                     "rules": {k: v for k, v in rep.get("counts", {}).items() if v},
                     "total": dsp["total"], "average": dsp["average"], "max": dsp["max"],
                     "p95": per[int(0.95 * (len(per) - 1))],
                     "hpwlChange": round(100 * (total_hpwl(design, out)["total"] - h0) / h0, 2), "seconds": round(dt, 3)}
    return res


def main(utils=(0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95), seeds=(1, 2, 3, 4, 5)):
    runs = []
    example = None
    for u in utils:
        for sd in seeds:
            rng = np.random.default_rng(1000 * sd + int(100 * u))
            design, gp, real_u = make_design(rng, u)
            r = run_one(design, gp)
            runs.append({"util": u, "realUtil": round(real_u, 4), "seed": sd, "cells": len(design["cells"]), "results": r})
            print(u, sd, len(design["cells"]), {k: (v["legal"], v.get("average"), v.get("max")) for k, v in r.items()}, flush=True)
            if example is None and u == 0.85:
                ab = repair.abacus(design, gp)
                example = {"rows": ROWS, "sites": SITES, "cells": design["cells"], "gp": gp, "abacus": ab,
                           "tetris": tetris(design, gp)}
    summ = {}
    for name in ALGOS:
        summ[name] = []
        for u in utils:
            rs = [x["results"][name] for x in runs if x["util"] == u]
            legal = [r for r in rs if r["legal"]]
            def m(k):
                return round(float(np.mean([r[k] for r in legal])), 3) if legal else None
            summ[name].append({"util": u, "legalRuns": len(legal), "runs": len(rs), "average": m("average"), "max": m("max"),
                               "p95": m("p95"), "hpwlChange": m("hpwlChange"), "seconds": m("seconds")})
    out = {"about": "Legalizers on synthetic global placements, judged by the lesson's checker; research/at-scale/legalize_at_scale.py",
           "rows": ROWS, "sites": SITES, "utils": list(utils), "seeds": list(seeds), "summary": summ, "runs": runs, "example": example}
    dest = ROOT / "research/at-scale"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "atscale.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8")
    md = ["# Legalization at scale: results", "",
          f"{ROWS} rows × {SITES} sites, {len(seeds)} placements per utilization. Displacement in site widths (L1, from the global placement). "
          "Means over the runs the checker judged legal; `legal` is legal runs / runs.", ""]
    for name in ALGOS:
        md += [f"## {name}", "", "| utilization | legal | avg | p95 | max | HPWL change | seconds |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for s in summ[name]:
            f = lambda v, d=2: "–" if v is None else f"{v:.{d}f}"
            md.append(f"| {s['util']:.2f} | {s['legalRuns']}/{s['runs']} | {f(s['average'])} | {f(s['p95'])} | {f(s['max'])} | {f(s['hpwlChange'], 1)} % | {f(s['seconds'], 2)} |")
        md.append("")
    (ROOT / "research/at-scale/results.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
