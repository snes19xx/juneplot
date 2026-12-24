"""Write the guide's example data to docs/source/guide: python scripts/make_guide_data.py NC_FOLDER GUIDE_FOLDER

NC_FOLDER holds nc.shp from the R package sf (inst/shape), GUIDE_FOLDER the guide's nc.json with its regions.
The chart data are made up.
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely

OUT = Path(__file__).resolve().parents[1] / "docs/source/guide"
OUT.mkdir(exist_ok=True)


def write(name, rows):
    (OUT / name).write_text(json.dumps(rows, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(name, (OUT / name).stat().st_size // 1000, "kB")


nc = gpd.read_file(Path(sys.argv[1]) / "nc.shp").to_crs(4326)
known = {c["name"]: c for c in json.loads((Path(sys.argv[2]) / "nc.json").read_text())["counties"]}
nc["geometry"] = shapely.transform(shapely.coverage_simplify(nc.geometry.values, 0.02), lambda q: q.round(3))
nc["share"] = [known[n]["seq"] for n in nc.NAME]
nc["z"] = [known[n]["div"] for n in nc.NAME]
nc["group"] = np.where(nc.share >= nc.share.quantile(0.9), "Highest tenth", "Other counties")
regions = [f"k{k}" for k in range(3, 9)]
for k in regions:
    nc[k] = ["ABCDEFGH"[known[n][k] - 1] for n in nc.NAME]
shapes = json.loads(nc.rename(columns={"NAME": "name", "BIR79": "births"})[["name", "births", "share", "z", "group", *regions, "geometry"]]
                    .sort_values("k8").to_json(drop_id=True))
shapes.pop("crs", None)
write("nc.geojson", shapes)

rng = np.random.default_rng(5)
write("nights.json", [{"month": m, "temp": round(float(v), 1)} for m, t in zip(["Jan", "Mar", "May", "Jul", "Sep", "Nov"], [-6, 2, 13, 22, 16, 5])
                      for v in rng.normal(t, 4.5, 150)])

rng = np.random.default_rng(12)
write("places.json", [{"place": p, "temp": round(float(v), 1)} for p, m in (("Bikeway", 38), ("Pedestrian corridor", 41), ("Transit stop", 41.5))
                      for v in np.where(rng.random(160) < 0.82, rng.normal(m, 2.8, 160), rng.normal(m - 6, 4, 160))])


def table(name, x, cats, series, group, y, spread=None):
    write(name, [{x: c, group: s, y: v[i], **({"spread": spread[s][i]} if spread else {})} for i, c in enumerate(cats) for s, v in series.items()])


table("visitors.json", "season", ["Spring", "Summer", "Fall", "Winter"],
      {"Morning": [12, 25, 10, 4], "Afternoon": [28, 48, 22, 9], "Evening": [20, 38, 15, 6]}, "time", "visitors",
      {"Morning": [3, 5, 2.5, 1.5], "Afternoon": [6, 8, 4, 2.5], "Evening": [4, 7, 3.5, 2]})
table("rainfall.json", "month", ["Mar", "Jun", "Sep", "Dec"], {"2023": [45, 95, 60, 30], "2024": [70, 40, 85, 55]}, "year", "rain",
      {"2023": [8, 14, 10, 6], "2024": [11, 9, 13, 8]})
table("trips.json", "area", ["Downtown", "Midtown", "Suburbs", "Rural"], {"Walk": [38, 24, 9, 5], "Car": [22, 41, 68, 80]}, "mode", "share")

years = range(2010, 2026)
write("sites.json", [{"year": y, "site": s, "trees": round(float(v))} for s, start, step in
                     (("Harbour", 120, 9), ("Ravine", 190, 5), ("Campus", 80, 6), ("Market", 60, 2))
                     for y, v in zip(years, start + np.cumsum(rng.normal(step, 7, len(years))))])
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
write("temperature.json", [{"month": m, "hour": h, "temp": round(float(9 - 14 * np.cos((i - 0.5) * np.pi / 6) - 4 * np.cos((h - 3) * np.pi / 12)), 1)}
                           for i, m in enumerate(months) for h in range(0, 24, 3)])
