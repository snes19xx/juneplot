"""Write what the d3 tests compare against: numbers from the Python package, and every documentation example
turned into d3. Run after changing a rule in charts.py or an example."""

import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/source"
sys.path[:0] = [str(ROOT / "python/src"), str(DOCS)]
warnings.filterwarnings("ignore")

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import examples  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from to_d3 import to_d3  # noqa: E402

from juneplot import charts, core, hexgrid  # noqa: E402

rng = np.random.default_rng(4)
out = {k: [] for k in ("nice", "bar", "grid", "spread", "bins", "kde", "breaks", "sigma", "methods", "ramps", "fits", "spearman")}
axis = plt.figure().add_subplot().xaxis
for _ in range(300):
    scale = 10.0 ** rng.integers(-3, 6)
    lo, hi = sorted((rng.normal(rng.choice([0, 3]), 1, 2) * scale).round(int(rng.integers(0, 5))))
    if hi <= lo:
        continue
    out["nice"].append([lo, hi, *charts._nice_limits(lo, hi)])
    low, high = min(0, lo), max(0, hi)
    out["bar"].append([low, high, *map(float, charts._bar_limits(low, high))])
    out["grid"].append([lo, hi, *map(float, charts._grid_ends(axis, lo, hi)), False])
    v = np.array([lo, hi])
    out["breaks"].append([lo, hi, None, [float(e) for e in charts._auto_breaks(v, 7)]])
    out["breaks"].append([lo, hi, 0, [float(e) for e in charts._auto_breaks(v, 7, 0)]])
for lo, hi in ((1976, 2024), (1990, 2000), (2001, 2020), (1900, 2020), (2015, 2018)):
    out["grid"].append([lo, hi, *map(float, charts._grid_ends(axis, lo, hi, integer=True)), True])
for n in (2, 3, 5, 12, 40, 200):
    v = rng.normal(5, 2, n).round(4)
    out["spread"].append([v.tolist(), *[float(charts._spread(v, how)) for how in ("sd", "se", "ci")]])
    if n < 5:
        continue
    edges = np.histogram_bin_edges(v, bins="auto")
    out["bins"].append([v.tolist(), edges.tolist(), np.histogram(v, edges)[0].tolist()])
    grid = np.linspace(0, 10, 20)
    out["kde"].append([v.tolist(), grid.tolist(), charts._gaussian_kde(v, grid).tolist()])
    out["sigma"].append([v.tolist(), 5, [float(e) for e in charts._sigma_breaks(v, 5)]])
    y = np.exp(0.3 * v + rng.normal(0, 0.5, n)).round(4)
    two = (rng.uniform(size=n) < 1 / (1 + np.exp(5 - v))).astype(float)
    for kind, ys in (("linear", y), ("exponential", y), ("logistic", two)):
        if kind == "logistic" and n < 40:
            continue
        fit = charts._fit(kind, v, ys)
        keys = ("intercept", "slope", "pseudo_r2" if kind == "logistic" else "r2", "p")
        out["fits"].append([kind, v.tolist(), ys.tolist(), {k: float(fit[k]) for k in keys},
                            [float(fit[k][i]) for k in ("fy", "lo", "hi") for i in (0, 50, 99)]])
    if n > 20:
        for how in ("quantiles", "jenks"):
            out["methods"] += [[v.tolist(), how, k, charts._class_edges(v, how, k)] for k in (4, 5, 7)]
    tied = v.round(0)
    out["spearman"].append([tied.tolist(), y.tolist(), *charts._spearman(tied, y)])
for kind in ("sequential", "diverging"):
    out["ramps"] += [[p["id"], n, core.colors(p["id"], n)] for p in core.PALETTES[kind] for n in (5, 6, 9)]

out["dates"] = [[t, None if (d := charts._date_of(t)) is None else d.isoformat() + ".000Z"] for t in (
    "2024-03-01", "2024/3/1", "2024-03", "2024-02-30", "2024-13", "1 March 2024", "Mar 2024", "Sept. 3, 2024", "Marc 2024", "2024",
    "2024-03-01 14:30", "2024-03-01T14:30:15Z", "2024-03-01T14:30:15.250-05:00", "2024-03-01T25:00", "3 Mar 4, 2024", "north")]
out["hexmaps"] = []
for name, rotate, region in (("toronto", -18, None), ("africa", 0, "region"), ("europe", 0, None), ("italy", 38, None), ("countries", 0, None)):
    made = json.loads((DOCS / "maps" / f"{name}.geojson").read_text())["features"]
    areas = [[[np.array(r, float)[:, :2] for r in p] for p in (q["coordinates"] if q["type"] == "MultiPolygon" else [q["coordinates"]])]
             for q in (f["geometry"] for f in made)]
    groups = [f["properties"][region] for f in made] if region else None
    out["hexmaps"].append([name, rotate, region, hexgrid.place(areas, rotate, groups)])

snippets = {}
for group in (examples.CHARTS, examples.LEGENDS, examples.MULTI, examples.MAPS, examples.PAPERS):
    for name, source in group.items():
        snippets[name] = to_d3(source.replace("import juneplot as june\n", "").replace('june.save("chicks.png")', ""))
data = {k: json.loads(df.to_json(orient="records")) for k, df in examples.make_data().items()}
data |= {f.stem: json.loads(f.read_text()) for f in sorted((DOCS / "maps").glob("*.geojson"))}
test = ROOT / "js/test"
(test / "python-reference.json").write_text(json.dumps(out))
(test / "snippets.json").write_text(json.dumps(snippets, ensure_ascii=False, indent=1) + "\n")
(test / "demo.js").write_text("// The documentation's example data.\nObject.assign(globalThis, "
                              + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ");\n")
print({k: len(v) for k, v in out.items()}, len(snippets), "snippets")
