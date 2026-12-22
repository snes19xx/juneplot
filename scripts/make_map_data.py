"""Write the layers of the documentation maps to docs/source/maps: python scripts/make_map_data.py FOLDER

FOLDER holds the downloads:
  ne_*.geojson      Natural Earth, github.com/nvkelso/natural-earth-vector
  wb_*.json         World Bank indicators, api.worldbank.org
  wd_*.csv          Wikidata: code, pop of ISO 3166-2 regions, query.wikidata.org
  it.nc tr.nc nz.nc NOAA ETOPO elevation, coastwatch.pfeg.noaa.gov/erddap (etopo180)
  quakes6.geojson   USGS earthquakes, earthquake.usgs.gov/fdsnws
  hurdat.txt        NOAA HURDAT2, nhc.noaa.gov/data/hurdat
  toronto.geojson   City of Toronto neighbourhoods; nb.xlsx, their 2021 census profiles
"""

import json
import re
import sys
import warnings
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from scipy.io import netcdf_file
from shapely.geometry import LineString, box

warnings.filterwarnings("ignore")
RAW = Path(sys.argv[1])
OUT = Path(__file__).resolve().parents[1] / "docs/source/maps"
OUT.mkdir(exist_ok=True)


def slim(g, tolerance, digits, least=0.0):
    """Simplify shapes that share borders, round them, and drop parts smaller than `least` square degrees."""
    parts = g.explode(index_parts=False).reset_index(names="shape")
    biggest = parts.geometry.area.groupby(parts["shape"]).transform("max")
    parts = parts[(parts.geometry.area >= least) | (parts.geometry.area == biggest)]
    if tolerance:
        parts["geometry"] = shapely.coverage_simplify(parts.geometry.values, tolerance)
    # d3 joins two points by a great circle, which bends a long border along a parallel
    parts["geometry"] = shapely.segmentize(parts.geometry.values, 2)
    parts["geometry"] = shapely.transform(parts.geometry.values, lambda q: q.round(digits))
    parts = parts[parts.geometry.area > 0]
    whole = parts.groupby("shape").geometry.agg(lambda s: s.iloc[0] if len(s) == 1 else shapely.MultiPolygon(list(s)))
    return g.loc[whole.index].set_geometry(gpd.GeoSeries(whole, crs=g.crs)).reset_index(drop=True)


def write(name, g):
    path = OUT / f"{name}.geojson"
    path.unlink(missing_ok=True)
    text = json.loads(g.to_json(drop_id=True))
    text.pop("crs", None)
    path.write_text(json.dumps(text, separators=(",", ":"), ensure_ascii=False))
    print(f"{name:14} {len(g):4} {path.stat().st_size / 1000:6.0f} kB  {[c for c in g.columns if c != 'geometry']}")


def countries(scale):
    """Natural Earth's countries, with Crimea, Somaliland and Northern Cyprus drawn as the United Nations does."""
    g = gpd.read_file(RAW / f"ne_{scale}_admin_0_countries.geojson")[["NAME", "ADM0_A3", "ISO_A3_EH", "CONTINENT", "SUBREGION", "geometry"]]
    g["code"] = g.ISO_A3_EH.where(g.ISO_A3_EH != "-99", g.ADM0_A3).replace("KOS", "XKX")
    g = g.set_index("ADM0_A3")
    parts = list(g.geometry["RUS"].geoms)
    crimea = [p for p in parts if p.representative_point().within(box(32, 44, 36.8, 46.3))]
    g.loc["RUS", "geometry"] = shapely.MultiPolygon([p for p in parts if p not in crimea])
    for home, more in (("UKR", crimea), ("SOM", [g.geometry["SOL"]]), ("CYP", [g.geometry["CYN"]])):
        # a hair of overlap closes the border between the two
        g.loc[home, "geometry"] = shapely.union_all([g.geometry[home].buffer(0.02), *[m.buffer(0.02) for m in more]]).buffer(-0.02)
    return g.drop(["SOL", "CYN"]).rename(columns={"NAME": "name"})


def indicator(code, year):
    rows = json.loads((RAW / f"wb_{code}.json").read_text())[1]
    return {r["countryiso3code"]: r["value"] for r in rows if r["date"] == str(year) and r["value"] is not None}


def provinces(country):
    g = gpd.read_file(RAW / "ne_10m_admin_1_states_provinces.geojson", where=f"iso_a2 = '{country}'")
    g = g[g.name.notna()]
    g["code"] = g.iso_3166_2.replace("MX-DIF", "MX-CMX")
    path = RAW / f"wd_{country}.csv"
    if path.exists():
        people = pd.read_csv(path).dropna(subset="pop").drop_duplicates("code").set_index("code")["pop"]
        g["people"] = g.code.map(people)
        g["density"] = (g.people / (g.to_crs(8857).area / 1e6)).round(1)
    return g


def grid(name):
    with netcdf_file(RAW / f"{name}.nc", mmap=False) as f:
        return f.variables["longitude"][:].copy(), f.variables["latitude"][:].copy(), f.variables["altitude"][:].astype(float).copy()


def mean_height(g, name):
    x, y, z = grid(name)
    xx, yy = np.meshgrid(x, y)
    return [round(float(np.maximum(z[shapely.contains_xy(s, xx, yy)], 0).mean())) for s in g.geometry]


def census(row):
    """One row of Toronto's neighbourhood profiles: {neighbourhood: value}."""
    main = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(RAW / "nb.xlsx") as z:
        words = ["".join(t.text or "" for t in s.iter(f"{main}t")) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        found = []
        for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(f"{main}row"):
            cells = [(c.find(f"{main}v"), c.get("t")) for c in r]
            cells = ["" if v is None else words[int(v.text)] if t == "s" else v.text for v, t in cells]
            if not found or cells[0].startswith(row):
                found.append(cells)
            if len(found) == 2:
                return dict(zip(found[0][1:], map(float, found[1][1:])))


def storms(year, names):
    rows, name = [], None
    for line in (RAW / "hurdat.txt").read_text().splitlines():
        c = [v.strip() for v in line.split(",")]
        if line.startswith("AL"):
            name, last = c[1].title() if c[0].endswith(str(year)) else None, None
        elif name in names:
            lat, lon = (float(v[:-1]) * (1 if v[-1] in "NE" else -1) for v in c[4:6])
            here = (lon, lat)
            if last and last != here:
                rows.append((name, round(int(c[6]) * 1.852), LineString([last, here])))
            last = here
    return gpd.GeoDataFrame(rows, columns=["storm", "wind", "geometry"], crs=4326)


mid = countries("50m")

world = mid.copy()
world["life"] = world.code.map(indicator("SP.DYN.LE00.IN", 2023)).round(1)
write("countries", slim(world, 0.2, 2, 0.25)[["name", "life", "geometry"]])

africa = mid[mid.CONTINENT == "Africa"].copy()
africa["geometry"] = africa.geometry.intersection(box(-26, -36, 60, 38))
africa["region"] = africa.SUBREGION
africa["urban"] = africa.code.map(indicator("SP.URB.TOTL.IN.ZS", 2023)).round(1)
for year in (1990, 2023):
    africa[f"life_{year}"] = africa.code.map(indicator("SP.DYN.LE00.IN", year)).round(1)
write("africa", slim(africa, 0.12, 2, 0.02).sort_values(["region", "name"])[["name", "region", "urban", "life_1990", "life_2023", "geometry"]])

europe = mid[(mid.CONTINENT == "Europe") | mid.name.isin(["Turkey", "Türkiye", "Cyprus"])].copy()
europe["geometry"] = europe.geometry.intersection(box(-25, 34, 62, 72))
europe = europe[~europe.geometry.is_empty]
before, after = indicator("SP.POP.TOTL", 2000), indicator("SP.POP.TOTL", 2023)
europe = europe[europe.code.isin(before)]
europe["change"] = [round(100 * (after[c] / before[c] - 1), 1) for c in europe.code]
write("europe", slim(europe, 0.06, 2, 0.03)[["name", "change", "geometry"]])

south = mid[mid.CONTINENT == "South America"][["name", "geometry"]]
guiana = gpd.GeoDataFrame({"name": ["French Guiana"]}, geometry=[mid.geometry["FRA"].intersection(box(-56, 1, -50, 7))], crs=4326)
south = pd.concat([south, guiana], ignore_index=True)
south["geometry"] = south.geometry.intersection(box(-82, -56, -34, 13))
write("south_america", slim(south, 0.1, 2, 0.03))

places = gpd.read_file(RAW / "ne_10m_populated_places_simple.geojson")
inside = places[places.within(south.geometry.union_all().buffer(0.2)) & (places.pop_max >= 1e6)]
kind = np.where(inside.adm0cap == 1, "National capital", np.where(inside.featurecla.str.contains("Admin-1"), "Regional capital", "Other city"))
write("cities", gpd.GeoDataFrame({"name": inside.name, "kind": kind, "population": (inside.pop_max / 1e6).round(1)}, geometry=inside.geometry.set_precision(0.01)))
inside = places[places.within(africa.geometry.union_all().buffer(0.2)) & (places.pop_max >= 2e6)]
write("african_cities", gpd.GeoDataFrame({"name": inside.name, "population": (inside.pop_max / 1e6).round(1)}, geometry=inside.geometry.set_precision(0.01)))

italy = provinces("IT")
italy["elevation"] = mean_height(italy, "it")
write("italy", slim(italy, 0.02, 3, 0.003)[["name", "elevation", "geometry"]])

turkey = provinces("TR")
turkey["elevation"] = mean_height(turkey, "tr")
write("turkey", slim(turkey, 0.02, 3, 0.003)[["name", "elevation", "density", "geometry"]])

mexico = provinces("MX")
mexico["population"] = (mexico.people / 1e6).round(2)
write("mexico", slim(mexico, 0.04, 2, 0.02)[["name", "population", "geometry"]])

write("germany", slim(provinces("DE"), 0.015, 3, 0.003)[["name", "density", "geometry"]])

quakes = gpd.read_file(RAW / "quakes6.geojson")
write("quakes", gpd.GeoDataFrame({"magnitude": quakes.mag, "depth": quakes.geometry.z.round()},
                                 geometry=gpd.points_from_xy(quakes.geometry.x.round(2), quakes.geometry.y.round(2)), crs=4326))
window = box(108, 14, 172, 60)
coast = gpd.GeoDataFrame({"name": ["coast"]}, geometry=[mid.geometry.buffer(0.01).union_all().intersection(window)], crs=4326)
write("coast", slim(coast, 0.03, 2, 0.01))

tracks = storms(2017, {"Harvey", "Irma", "Maria"})
write("hurricanes", tracks)
around = mid[["name", "geometry"]].reset_index(drop=True)
around["geometry"] = around.geometry.intersection(box(-125, -8, 5, 62))
write("atlantic", slim(around[~around.geometry.is_empty], 0.08, 2, 0.03))

toronto = gpd.read_file(RAW / "toronto.geojson")[["name", "geometry"]]
people = census("Total - Age groups of the population")
plain = lambda s: re.sub(r"[^a-z]", "", s.lower())  # noqa: E731
people = {plain(k): v for k, v in people.items()}
missing = [n for n in toronto.name if plain(n) not in people]
print("Toronto names without a value:", missing)
toronto["density"] = [people.get(plain(n)) for n in toronto.name] / (toronto.to_crs(26917).area / 1e6)
toronto["density"] = toronto.density.round(-1)
write("toronto", toronto)

islands = mid.loc[["NZL"], ["name", "geometry"]].reset_index(drop=True)
islands["geometry"] = islands.geometry.intersection(box(166, -47.5, 179, -34.2))
write("new_zealand", slim(islands, 0.01, 3, 0.002))
x, y, z = grid("nz")
xx, yy = np.meshgrid(x, y)
z = np.where(shapely.contains_xy(islands.geometry[0], xx, yy), np.maximum(z, 0), -9999)[::-1]
step = x[1] - x[0]
with rasterio.open(OUT / "elevation.tif", "w", driver="GTiff", height=len(y), width=len(x), count=1, dtype="int16", crs=4326, nodata=-9999,
                   compress="deflate", predictor=2, transform=rasterio.transform.from_origin(x[0] - step / 2, y[-1] + step / 2, step, step)) as out:
    out.write(z.astype("int16"), 1)
print("elevation.tif", (OUT / "elevation.tif").stat().st_size // 1000, "kB")
