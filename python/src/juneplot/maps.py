"""june.map draws polygons, points, lines and rasters; june.hexmap one hexagon per area; june.overlay puts several maps on
top of each other."""

import math
from pathlib import Path

import matplotlib as mpl
import matplotlib.patheffects as patheffects
import numpy as np
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.patches import Rectangle
from matplotlib.path import Path as MplPath

from . import charts as C
from . import core, hexgrid

RASTERS = (".tif", ".tiff", ".vrt", ".img", ".asc")
NORTH = ("arrow", "half_dart", "tilted_dart", "paper_plane", "star", "meridian")
SCALEBARS = ("alternating", "hairline", "double", "plain")
WHOLE_WORLD = ("natearth", "natearth2", "eqearth", "robin", "moll", "wintri", "eck3", "eck4", "kav7", "wag4", "hammer", "aitoff")
SMALL = 4.0  # inches; narrower maps get the plain scale bar
NO_DATA = "No data"
BORDERS = ("paper", "ink")
HEX = 1000  # width of a hexagon in the units of its axes


@C._no_stray_figure
def map(data, colour=None, color=None, group=None, size=None, base=None, outline=None, labels=None,  # noqa: A001
        region=None, borders="paper", extent=None, inset=None, rotate=0, north=None, scalebar=True, crs=None, breaks=None, classes=6, center=None,
        order=None, palette=None, title=None, unit=None, legend="auto", legend_title=None, width="full", height=None,
        format=None):
    """Draw a map of polygons, points, lines or a raster. data is a GeoDataFrame or a file path. colour= is a
    column of categories or numbers, or two number columns; size= is a number column for circles or line widths. region= is a
    column of groups of polygons, with thick borders between them."""
    grp = C._group_arg(*(tuple(c) if isinstance(c, list) else c for c in (colour, color, group)))
    layer = dict(data=data, colour=grp, size=size, labels=labels, breaks=breaks, classes=classes, center=center, order=order,
                 palette=palette, unit=unit, legend=legend, legend_title=legend_title, format=format, region=region, borders=_borders(borders))
    frame = dict(base=base, outline=outline, extent=extent, inset=inset, rotate=rotate, north=north, scalebar=scalebar, crs=crs)
    return _compose([layer], frame, title, width, height)


@C._no_stray_figure
def overlay(*maps, title=None, width="full", height=None):
    """Draw maps on top of each other, the first at the bottom. The first map sets the projection, rotation and
    extent; base layers, outlines and legends of all of them are drawn."""
    if len(maps) == 1 and isinstance(maps[0], (list, tuple)):
        maps = tuple(maps[0])
    for f in maps:
        if isinstance(f, C.Figure) and f.kind == "hexmap":
            raise C.JuneError("a hex map has no real positions to put other maps on; show it beside a map with june.multipanel(a, b)")
        if not isinstance(f, C.Figure) or not getattr(f, "layers", None):
            raise C.JuneError("june.overlay takes maps: a = june.map(...), b = june.map(...), then june.overlay(a, b)")
    if len(maps) < 2:
        raise C.JuneError("june.overlay needs two or more maps")
    frame = {**maps[0].frame}
    for f in maps[1:]:
        for key in ("base", "outline"):
            frame[key] = [*_listed(frame[key]), *_listed(f.frame[key])]
        for key in ("inset", "north", "extent"):
            frame[key] = f.frame[key] if frame[key] is None else frame[key]
    out = _compose([layer for f in maps for layer in f.layers], frame, title, width, height)
    for f in maps:
        if f in C._waiting:
            C._waiting.remove(f)
    return out


def _listed(x):
    return [] if x is None else [*x] if isinstance(x, (list, tuple)) else [x]


@C._no_stray_figure
def hexmap(data, colour=None, color=None, group=None, region=None, borders="paper", gaps=False, labels=None, label_format=None,
           layout=None, rotate=0, breaks=None, classes=6, center=None, order=None, palette=None, title=None, unit=None,
           legend="auto", legend_title=None, width="full", height=None, format=None):
    """Draw each area as one hexagon of the same size, near its place on the map. data holds polygons, one row per area.
    region= is a column of groups to keep together, with borders between them; labels= is a column to print in each hexagon,
    or once per region when it names the region= column; layout= is a pair of columns (col, row) with your own positions."""
    grp = C._group_arg(*(tuple(c) if isinstance(c, list) else c for c in (colour, color, group)))
    if isinstance(grp, tuple):
        raise C.JuneError("june.hexmap takes one colour column; for two, use june.map")
    borders = _borders(borders)
    df, cells = _cells(data, layout, region, rotate)
    if grp is not None:
        C._col(df, grp, "colour")
    named = labels is not None and labels == region
    if named and grp not in (None, region):
        raise C.JuneError(f"labels='{labels}' names the regions across their hexagons, which would cover the '{grp}' colours. Use "
                          f"colour='{region}', or show the names on a second hex map with june.multipanel")
    if labels is not None:
        C._col(df, labels, "labels")
    if named and grp is not None and str(legend).lower() == "auto":
        legend = None  # the names say it
    layer = dict(data=_hexagons(df, cells, gaps), colour=grp, size=None, labels=labels, breaks=breaks, classes=classes, center=center,
                 order=order, palette=palette, unit=unit, legend=legend, legend_title=legend_title, format=format, region=region,
                 borders=borders, cells=cells, gaps=bool(gaps), label_format=label_format)
    frame = dict(base=None, outline=None, extent=None, inset=None, rotate=0, north=False, scalebar=False, crs=None)
    return _compose([layer], frame, title, width, height, "hexmap")


def _borders(borders):
    if borders not in BORDERS:
        raise C.JuneError(f"borders='{borders}': use {' or '.join(repr(b) for b in BORDERS)}")
    return borders


# hexagons

_layouts = {}  # june.multipanel draws a chart several times


def _cells(data, layout, region, rotate):
    """The rows to draw and the (col, row) of each."""
    import pandas as pd
    if layout is not None:
        if not isinstance(layout, (tuple, list)) or len(layout) != 2:
            raise C.JuneError('layout= takes two columns, ("col", "row")')
        df = _vector(data) if isinstance(data, (str, Path)) else C._frame(data)
        for name in layout:
            C._col(df, name, "layout")
            C._numeric(df, name, "layout")
        if region is not None:
            C._col(df, region, "region")
        df = C._filled(df, *layout)
        at = df[[*layout]].to_numpy(dtype=float)
        if (at != np.round(at)).any():
            raise C.JuneError("layout= columns must hold whole numbers; rows count down from the top, and odd rows sit half a hexagon "
                              "to the right")
        cells = [(int(q), int(r)) for q, r in at]
        twice = next((c for i, c in enumerate(cells) if c in cells[:i]), None)
        if twice:
            raise C.JuneError(f"layout= puts two rows in one place, column {twice[0]} and row {twice[1]}")
        return df, cells
    if isinstance(data, (pd.DataFrame, dict)) and not hasattr(data, "crs"):
        raise C.JuneError('june.hexmap needs shapes to work out the layout, as a GeoDataFrame or a map file; or give the positions '
                          'in the data with layout=("col", "row")')
    g = _vector(data)
    if _kind(g) != "Polygon":
        raise C.JuneError("june.hexmap draws one hexagon per polygon; these data are not polygons")
    groups = None
    if region is not None:
        C._col(g, region, "region")
        groups = [None if v != v or v is None else v for v in g[region]]
    areas = [[[np.asarray(r.coords)[:, :2] for r in (p.exterior, *p.interiors)] for p in (q.geoms if hasattr(q, "geoms") else [q])]
             for q in g.to_crs(4326).geometry]
    key = hash((float(rotate or 0), str(groups), b"".join(r.tobytes() for a in areas for p in a for r in p)))
    if key not in _layouts:
        if len(_layouts) > 15:
            _layouts.pop(next(iter(_layouts)))
        _layouts[key] = hexgrid.place(areas, float(rotate or 0), groups)
    return g, _layouts[key]


def _middles(cells):
    return [((q + 0.5 * (r & 1)) * HEX, -r * HEX * math.sqrt(3) / 2) for q, r in cells]


def _corners(x, y, share=1.0):
    a, b = share * HEX / 2, share * HEX / math.sqrt(3)
    return [(x, y + b), (x + a, y + b / 2), (x + a, y - b / 2), (x, y - b), (x - a, y - b / 2), (x - a, y + b / 2)]


def _hexagons(df, cells, gaps):
    from shapely.geometry import Polygon as Shape
    shapes = [Shape(_corners(x, y, 0.92 if gaps else 1)) for x, y in _middles(cells)]
    columns = {k: df[k].to_numpy() for k in df.columns if k != getattr(getattr(df, "geometry", None), "name", None)}
    # any projection in metres does: the hexagons have no real place
    return _geopandas().GeoDataFrame(columns, geometry=shapes, crs="+proj=laea +lat_0=0 +lon_0=0 +datum=WGS84 +units=m")


def finish_hexagons(f, drawn, la):
    """Line widths that follow the size of the hexagons, borders between regions, and labels."""
    ax, cells, g = f.ax, la["cells"], drawn["shapes"]
    paper = mpl.rcParams["axes.facecolor"]
    x0, x1 = ax.get_xlim()
    wide = HEX * ax.bbox.width / f.fig.dpi * 72 / (x1 - x0)  # points across a hexagon
    ink = la["borders"] == "ink"
    ax.collections[0].set_linewidths(0 if la["gaps"] else min(1.2, 0.024 * wide + 0.3) * (0.65 if ink else 1))
    region = None
    if la["region"] is not None:
        region = ["" if v is None or v != v else v for v in g[la["region"]]]
        where, segs = dict(zip(cells, region)), []
        for c, (x, y) in zip(cells, _middles(cells)):
            k = _corners(x, y)
            left, right, upleft, upright, downleft, downright = hexgrid._around(c)
            for other, a, b in ((right, 1, 2), (downright, 2, 3), (downleft, 3, 4)):
                if other in where and where[other] != where[c]:
                    segs.append([k[a], k[b]])
        lw = min(1.1, 0.4 + 0.02 * wide) if ink else min(3.2, 0.55 + 0.082 * wide) + (0.08 * wide if la["gaps"] else 0)
        made = LineCollection(segs, colors=[C._ink() if ink else paper], linewidths=lw, zorder=5, capstyle="round")
        made.set_gid("juneplot-regions")
        ax.add_collection(made)
    if la["labels"] is None:
        return
    if la["labels"] == la["region"]:
        _name_regions(f, cells, region, drawn["fill"], wide)
    else:
        _label_hexagons(f, cells, g[la["labels"]], la, drawn["fill"], wide)


def _label_hexagons(f, cells, values, la, fill, wide):
    import pandas as pd
    known = [v for v in values if v is not None and v == v]
    if pd.api.types.is_numeric_dtype(values) and not pd.api.types.is_bool_dtype(values):
        d, fmt = C._label_decimals(known), la["label_format"]
        say = lambda v: (fmt.format(v) if fmt else f"{v:,.{d}f}").replace("-", "−")  # noqa: E731
    else:
        say = lambda v: la["label_format"].format(v) if la["label_format"] else str(v)  # noqa: E731
    texts = ["" if v is None or v != v else say(v) for v in values]
    usual, room = mpl.rcParams["legend.fontsize"], 0.88 * wide
    longest = max(texts, key=lambda t: C._text_in(t, usual)) if texts else ""
    fs = min(usual, usual * room / max(1e-9, C._text_in(longest, usual) * 72))
    if fs < 6:
        raise C.JuneError(f"labels='{la['labels']}' don't fit in the hexagons: '{longest}' would be smaller than 6 pt. Use a larger width=, "
                          "a column of short names, or a shorter label_format=")
    for t, (x, y), c in zip(texts, _middles(cells), fill):
        if t:
            f.ax.annotate(t, (x, y), (0, -0.33 * fs), textcoords="offset points", ha="center", va="baseline", fontsize=fs,
                          color=_readable(c), zorder=8, annotation_clip=False)
    f.allow_on_data = tuple(f.allow_on_data) + tuple(sorted({t[:30] for t in texts if t}, key=len, reverse=True))


def _name_regions(f, cells, region, fill, wide):
    """Each region's name on the row of hexagons nearest its middle that is long enough."""
    fs = mpl.rcParams["font.size"] + 0.5
    names = []
    for name in dict.fromkeys(r for r in region if r != ""):
        own = [i for i, r in enumerate(region) if r == name]
        text = str(name)
        need = C._text_in(text, fs) * 72 + 10
        at = _middles([cells[i] for i in own])
        mx, my = (sum(v) / len(at) for v in zip(*at))
        runs = []
        for q, r in sorted((cells[i] for i in own), key=lambda c: (c[1], c[0])):
            if runs and runs[-1][-1] == (q - 1, r):
                runs[-1].append((q, r))
            else:
                runs.append([(q, r)])
        spots = []
        for run in runs:
            (a, y), (b, _) = _middles([run[0], run[-1]])
            slack = (b - a) / 2 + HEX / 2 - need / 2 * HEX / wide
            if slack >= 0:
                mid = (a + b) / 2
                x = min(max(mx, mid - slack), mid + slack)
                spots.append((math.hypot(x - mx, y - my), y, x))
        if not spots:
            raise C.JuneError(f"the name '{text}' is wider than its region. Use a larger width= or shorter names, or leave "
                              "labels= out to get a legend")
        _, y, x = min(spots)
        c = mpl.colors.to_hex(fill[own[0]])
        f.ax.annotate(text, (x, y), (0, -0.33 * fs), textcoords="offset points", ha="center", va="baseline", fontsize=fs, color=_readable(c),
                      zorder=9, annotation_clip=False, path_effects=[patheffects.withStroke(linewidth=6, foreground=c)])
        names.append(text[:30])
    f.allow_on_data = tuple(f.allow_on_data) + tuple(sorted(names, key=len, reverse=True))


def _region_borders(g, region):
    """The lines between polygons of different regions, without the outer edge of the layer."""
    C._col(g, region, "region")
    where = g[region].map(lambda v: "" if v is None or v != v else str(v))
    shapes = g.geometry.make_valid().groupby(where.to_numpy()).agg(lambda s: s.union_all())
    x0, y0, x1, y1 = g.total_bounds
    near = 5e-4 * max(x1 - x0, y1 - y0)
    out = []
    for i, a in enumerate(shapes):
        for b in shapes.iloc[i + 1:]:
            # a tolerance, as borders of two polygons are often not drawn alike
            line = a.boundary.intersection(b.buffer(near)) if a.distance(b) < near else None
            for part in getattr(line, "geoms", [line] if line is not None else []):
                if part.geom_type == "LineString" and part.length > 3 * near:
                    out.append(part)
    from shapely import line_merge
    from shapely.geometry import MultiLineString
    whole = line_merge(MultiLineString(out)) if out else None
    return [] if whole is None else list(getattr(whole, "geoms", [whole]))


# reading

def _geopandas():
    try:
        import geopandas
    except ImportError:
        raise C.JuneError('june.map needs geopandas: pip install "juneplot[maps]"') from None
    return geopandas


def _is_raster(data):
    return isinstance(data, (str, Path)) and Path(data).suffix.lower() in RASTERS


def _vector(data, name="data"):
    gpd = _geopandas()
    if isinstance(data, (str, Path)):
        if not Path(data).exists():
            raise C.JuneError(f"{name}: no file {data}")
        data = gpd.read_file(data)
    if isinstance(data, gpd.GeoSeries):
        data = gpd.GeoDataFrame(geometry=data)
    if not isinstance(data, gpd.GeoDataFrame):
        raise C.JuneError(f"{name} must be a GeoDataFrame or the path of a map file, not {type(data).__name__}")
    data = data[data.geometry.notna() & ~data.geometry.is_empty]
    if data.empty:
        raise C.JuneError(f"{name} has no shapes to draw")
    if data.crs is None:
        raise C.JuneError(f"{name} has no projection. Set the one it was made in, for example "
                          f"{name}.set_crs(4326) for longitude and latitude")
    return data


def _kind(g):
    kinds = {t.replace("Multi", "").replace("LinearRing", "LineString") for t in g.geom_type.unique()}
    if len(kinds) > 1:
        raise C.JuneError(f"the data mix {' and '.join(sorted(kinds))} shapes; draw each kind with its own june.map and "
                          "combine them with june.overlay")
    kind = kinds.pop()
    if kind not in ("Polygon", "Point", "LineString"):
        raise C.JuneError(f"june.map draws polygons, points and lines, not {kind}")
    return kind


class _Frame:
    """The projection and rotation every layer of a map shares."""

    def __init__(self, first, crs, rotate):
        from pyproj import CRS
        w, _, e, _ = first.to_crs(4326).total_bounds
        self.world = e - w > 150
        if crs is not None:
            self.crs = CRS.from_user_input(crs)
            if self.crs.is_geographic:
                raise C.JuneError(f"crs={crs!r} is longitude and latitude, which a map can't be measured in; use a projected one, "
                                  "or leave crs= out")
        else:
            source = CRS.from_user_input(first.crs)
            # Web Mercator distances are wrong away from the equator
            self.crs = self._suited(first) if source.is_geographic or source.to_epsg() == 3857 else source
        self.metre = self.crs.axis_info[0].unit_conversion_factor or 1.0
        self.rotate = float(rotate or 0)
        x0, y0, x1, y1 = first.to_crs(self.crs).total_bounds
        self.origin = ((x0 + x1) / 2, (y0 + y1) / 2)

    def _suited(self, first):
        """The local UTM zone; an equal-area projection where that would distort."""
        from pyproj import CRS
        w, s, e, n = first.to_crs(4326).total_bounds
        if self.world:
            return CRS.from_proj4("+proj=natearth +lon_0=0 +datum=WGS84 +units=m")
        if e - w > 9 or n - s > 15:
            return CRS.from_proj4(f"+proj=laea +lat_0={(s + n) / 2:.4f} +lon_0={(w + e) / 2:.4f} +datum=WGS84 +units=m")
        return CRS.from_user_input(first.to_crs(4326).estimate_utm_crs())

    def globe(self):
        """The edge of the world in the map's projection, or None when it isn't one that shows the whole world."""
        way = self.crs.to_dict()
        if not self.world or way.get("proj") not in WHOLE_WORLD:
            return None
        from shapely.geometry import LineString
        up, mid = np.linspace(-90, 90, 181), way.get("lon_0", 0)
        across = np.linspace(-180, 180, 91)[1:-1]
        x = np.concatenate([np.full(181, -180.0), across, np.full(181, 180.0), across[::-1]])
        y = np.concatenate([up, np.full(89, 90.0), up[::-1], np.full(89, -90.0)])
        from pyproj import Proj
        px, py = Proj(self.crs)(mid + x * (1 - 1e-9), y)
        g = _geopandas().GeoDataFrame(geometry=[LineString(np.column_stack([px, py])[[*range(len(px)), 0]])], crs=self.crs)
        return self.place(g)

    def place(self, g):
        g = g.to_crs(self.crs)
        if self.rotate:
            g = g.set_geometry(g.geometry.rotate(self.rotate, origin=self.origin))
        return g


class _Raster:
    """A band read at a size a figure can show, in the map's projection."""

    def __init__(self, path):
        try:
            import rasterio
        except ImportError:
            raise C.JuneError('rasters need rasterio: pip install "juneplot[maps]"') from None
        from shapely.geometry import box
        if not Path(path).exists():
            raise C.JuneError(f"data: no file {path}")
        with rasterio.open(path) as src:
            if src.crs is None:
                raise C.JuneError(f"{Path(path).name} has no projection")
            shrink = max(1, max(src.width, src.height) / 2400)
            shape = (round(src.height / shrink), round(src.width / shrink))
            self.values = src.read(1, out_shape=shape, masked=True).astype(float).filled(np.nan)
            self.transform = src.transform * src.transform.scale(src.width / shape[1], src.height / shape[0])
            self.crs, bounds = src.crs, src.bounds
        self.corners = _geopandas().GeoDataFrame(geometry=[box(*bounds)], crs=self.crs)

    def place(self, frame):
        from rasterio.warp import Resampling, calculate_default_transform, reproject
        from rasterio.crs import CRS
        to = CRS.from_wkt(frame.crs.to_wkt())
        if to != self.crs:
            h, w = self.values.shape
            left, top = self.transform * (0, 0)
            right, bottom = self.transform * (w, h)
            transform, w2, h2 = calculate_default_transform(self.crs, to, w, h, left, bottom, right, top)
            out = np.full((h2, w2), np.nan)
            reproject(self.values, out, src_transform=self.transform, src_crs=self.crs, dst_transform=transform, dst_crs=to,
                      src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.nearest)
            self.values, self.transform, self.crs = out, transform, to
        h, w = self.values.shape
        left, top = self.transform * (0, 0)
        right, bottom = self.transform * (w, h)
        return left, right, bottom, top


# composing

def _mix(share):
    """Paper with a share of ink in it."""
    paper, ink = (np.array(mpl.colors.to_rgb(c)) for c in (mpl.rcParams["axes.facecolor"], C._ink()))
    return tuple(paper * (1 - share) + ink * share)


def _compose(layers, frame, title, width, height, kind="map"):
    rasters = {i: _Raster(la["data"]) for i, la in enumerate(layers) if _is_raster(la["data"])}
    shapes = {i: _vector(la["data"]) for i, la in enumerate(layers) if i not in rasters}
    fr = _Frame(rasters[0].corners if 0 in rasters else shapes[0], frame["crs"], frame["rotate"])
    north, bar = _furniture(frame, fr)

    fig, ax = C._figure(width, height, 0.7)
    ax.set_label("june-map")
    ax.set_axis_off()
    ax.grid(False)
    f = C.Figure(fig, ax, kind, title)
    f.layers, f.frame = layers, frame
    f.map = dict(fixed=height is not None, metre=fr.metre, tallest=1.15)

    under = []
    globe = fr.globe()
    if globe is not None:
        _lines(ax, globe.geometry, 0.4, "juneplot-base", color=_mix(0.35), lw=0.6)
    for k, g in enumerate(_listed(frame["base"])):
        g = fr.place(_vector(g, "base"))
        _draw_base(ax, g, k)
        under.append(g.total_bounds)
    drawn, specs, bounds = [], [], []
    seen = dict(used=0, keys={})
    for i, la in enumerate(layers):
        if i in rasters:
            box = fr.place(rasters[i].corners)
            drawn.append(_draw_raster(f, ax, rasters[i], fr, la, specs))
            seen["used"] += 1
        else:
            box = fr.place(shapes[i])
            drawn.append(_draw_shapes(f, ax, box, la, specs, i, seen))
        bounds.append(box.total_bounds)
    edges = [fr.place(_vector(g, "outline")) for g in _listed(frame["outline"])]
    for g in edges:
        _lines(ax, _edges(g), color=C._ink(), lw=0.8, zorder=6)
        bounds.append(g.total_bounds)

    b = np.array(bounds)
    x0, y0, x1, y1 = b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()
    one_point = x0 == x1 and y0 == y1
    for a in under:
        # a base the data spread across is shown whole; a larger one is cropped to the data
        if one_point or x1 - x0 > (a[2] - a[0]) / 2 and y1 - y0 > (a[3] - a[1]) / 2:
            x0, y0, x1, y1 = min(x0, a[0]), min(y0, a[1]), max(x1, a[2]), max(y1, a[3])
    if globe is not None:
        x0, y0, x1, y1 = globe.total_bounds
    if frame["extent"] is not None:
        x0, y0, x1, y1 = _extent(frame["extent"], shapes.get(0, None) if 0 in shapes else rasters[0].corners, fr)
    if x0 == x1 and y0 == y1:
        around = 500 / fr.metre
        x0, y0, x1, y1 = x0 - around, y0 - around, x1 + around, y1 + around
    pad = 0.015 * max(x1 - x0, y1 - y0)
    f.map |= dict(wide=max(x1 - x0, 2 * pad), north=(north, fr.rotate) if north else None, bar=bar,
                  place=(fr.crs.to_wkt(), fr.rotate, *(round(v / pad) for v in (x0, y0, x1, y1)), round(pad, 6)))
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    if title:
        ax.set_title(title)

    if frame["inset"] is not None:
        specs.append(dict(style="inset", layer=_vector(frame["inset"], "inset"), frame=fr))
    if bar:
        specs.append(dict(style="scalebar", bar=bar))
    if north:
        specs.append(dict(style="north", north=north, rotate=fr.rotate))
    if kind == "hexmap":
        specs.append(dict(style="hexagons", drawn=drawn[0], layer=layers[0]))
    elif any(la["labels"] for la in layers):
        specs.append(dict(style="placenames", layers=[(d, la["labels"]) for d, la in zip(drawn, layers) if la["labels"]]))
    return C._finish(f, *specs)


def _furniture(frame, fr):
    north, bar = frame["north"], frame["scalebar"]
    if north is None:
        north = "tilted_dart" if fr.rotate else False
    north = "arrow" if north is True else north
    if north and str(north).lower().replace(" ", "_") not in NORTH:
        raise C.JuneError(f"north='{north}': use {', '.join(repr(n) for n in NORTH)}, True or False")
    bar = "auto" if bar is True else bar
    if bar and str(bar).lower() not in (*SCALEBARS, "auto"):
        raise C.JuneError(f"scalebar='{bar}': use {', '.join(repr(n) for n in SCALEBARS)}, True or False")
    # one scale does not hold across a world map
    return (str(north).lower().replace(" ", "_") if north else None), (str(bar).lower() if bar and not fr.world else None)


def _extent(extent, first, fr):
    from shapely.geometry import box
    if isinstance(extent, (tuple, list, np.ndarray)) and len(extent) == 4 and all(isinstance(v, (int, float, np.number)) for v in extent):
        g = _geopandas().GeoSeries([box(*extent).segmentize(max(1e-9, (extent[2] - extent[0]) / 20))], crs=first.crs)
        return fr.place(_geopandas().GeoDataFrame(geometry=g)).total_bounds
    return fr.place(_vector(extent, "extent")).total_bounds


# drawing

def _polygons(ax, geoms, colours, edge, lw, zorder, gid=None):
    def path(g):
        parts = [g] if g.geom_type == "Polygon" else list(g.geoms)
        rings = [np.asarray(r.coords)[:, :2] for q in parts for r in (q.exterior, *q.interiors)]
        return MplPath.make_compound_path(*[MplPath(r, closed=True) for r in rings])

    made = PathCollection([path(g) for g in geoms], facecolors=colours, edgecolors=[edge], linewidths=lw, zorder=zorder)
    made.set_gid(gid)
    ax.add_collection(made)


def _edges(g):
    """The outer edge of a layer. Holes under a thousandth of its area are gaps between shapes, and are left out."""
    if _kind(g) != "Polygon":
        return list(g.geometry)
    whole = g.geometry.union_all()
    from shapely.geometry import Polygon as Shape
    parts = [whole] if whole.geom_type == "Polygon" else list(whole.geoms)
    return [ring for q in parts for ring in (q.exterior, *(h for h in q.interiors if Shape(h).area > whole.area / 1000))]


def _lines(ax, geoms, zorder, gid=None, **kw):
    segs, owner = [], []
    for i, g in enumerate(geoms):
        for part in (g.geoms if hasattr(g, "geoms") else [g]):
            segs.append(np.asarray(part.coords)[:, :2])
            owner.append(i)
    for key in ("colors", "linewidths"):
        if key in kw:
            kw[key] = [kw[key][i] for i in owner]
    made = LineCollection(segs, zorder=zorder, capstyle="round", joinstyle="round", **kw)
    made.set_gid(gid)
    ax.add_collection(made)


def _draw_base(ax, g, k):
    kind = _kind(g)
    shade = _mix((0.1, 0.15, 0.2)[k % 3])
    if kind == "Polygon":
        _polygons(ax, g.geometry, [shade] * len(g), mpl.rcParams["axes.facecolor"], 0.5, 0.5 + 0.01 * k, "juneplot-base")
    elif kind == "LineString":
        _lines(ax, g.geometry, 0.6 + 0.01 * k, "juneplot-base", color=_mix(0.22), lw=0.5)
    else:
        ax.scatter(g.geometry.x, g.geometry.y, s=4, color=_mix(0.3), lw=0, zorder=0.7).set_gid("juneplot-base")


def _numbers(g, col, role):
    C._col(g, col, role)
    C._numeric(g, col, role, finite=role == "size")
    return g[col].to_numpy(dtype=float)


def _scale_of(f, la, values, title, specs, missing, cells=False):
    """Classes and colours for a number column, and the spec of its legend."""
    center, breaks = la["center"], la["breaks"]
    v = values[np.isfinite(values)]
    if not len(v):
        raise C.JuneError("every value to colour by is missing")
    allowed = C.CLASSED if center is None else C.CLASSED + C.DIVERGING
    if cells:
        allowed = tuple(a for a in allowed if a != "dotstrip")
    style = C._legend_choice(la["legend"], "classbar", (*allowed, "circles", "lines") if la["size"] else allowed)
    pid = C._ramp_id(la["palette"], "sequential" if center is None else "diverging")
    pale = center is None  # the lightest class would vanish on the paper
    cm, norm, edges = C._make_scale(v, style, pid, breaks, la["classes"], center, pale)
    first = f.scale is None
    if first and C._panel and C._panel["scale"]:
        cm, norm, edges = C._panel["scale"]
    name = C._bar_title(la["legend_title"]) if la["legend_title"] is not None else title
    if first:
        f.scale = dict(column=la["colour"] or "raster", values=v, center=center, classes=la["classes"], title=name, palette=pid, pale=pale,
                       missing=missing)
    if style in C.CLASSED + C.DIVERGING:
        specs.append(dict(style=style, classes=(cm, norm, name, la["format"] or C._edge_fmt(edges)), values=v, center=center,
                          missing=missing, own=not first))
    return cm, norm, style


def _painted(cm, norm, values):
    """An RGBA colour for each value, grey where it is missing."""
    out = np.tile((*_mix(0.13), 1.0), (len(values), 1))
    ok = np.isfinite(values)
    out[ok] = cm(norm(values[ok]))
    return out


def _draw_shapes(f, ax, g, la, specs, i, seen):
    kind = _kind(g)
    col, size = la["colour"], la["size"]
    if la.get("region") and kind != "Polygon":
        raise C.JuneError("region= draws borders between groups of polygons; these data are " + ("points" if kind == "Point" else "lines"))
    circles = size is not None and kind == "Polygon"
    if size is not None:
        sz = _numbers(g, size, "size")
        if (sz[np.isfinite(sz)] < 0).any():
            raise C.JuneError(f"size='{size}' has negative values, which a size can't show")
    style, taken = None, 1
    if col is None:
        pal = la["palette"]
        alone = C._cat_colours([str(k) for k in range(i + 1)], pal)[str(i)] if pal else C._cat_colours(["_"], None, seen["used"])["_"]
        style = C._legend_choice(la["legend"], "sizes" if size else None, ("circles", "lines") if size else ())
        fill = [alone] * len(g)
    elif isinstance(col, tuple):
        fill = _two_colours(g, la, specs)
        style = "sizes"
    elif _by_number(g, col):
        values = _numbers(g, col, "colour")
        cm, norm, style = _scale_of(f, la, values, C._label(col, la["unit"]), specs, bool((~np.isfinite(values)).any()))
        fill = [tuple(c) for c in _painted(cm, norm, values)]
    else:
        C._col(g, col, "colour")
        present = g[col].notna()
        cmap, key, taken = _category_colours(f, g, la, seen)
        fill = [cmap[v] if ok else _mix(0.13) for v, ok in zip(g[col], present)]
        style = C._legend_choice(la["legend"], "keybox", ("inline", "keybox", "plate", "circles", "lines") if size else
                                 ("inline", "keybox", "plate"))
        symbol = "square" if kind == "Polygon" and not circles else "line" if kind == "LineString" else "dot"
        own = f.key is not None
        if not own:
            f.key = dict(column=col, cmap=key["cmap"], symbol=symbol, palette=la["palette"])
        if style in ("inline", "keybox", "plate"):
            key["gaps"] = key.get("gaps") or not present.all()
            grey = {NO_DATA: _mix(0.13)} if key["gaps"] else {}
            spec = key.get("spec")
            if spec and spec["style"] == style and la["legend_title"] is None:
                spec["cmap"] = {**key["cmap"], **grey}
            else:
                key["spec"] = C._keyed(style, "keybox", {**cmap, **grey}, symbol, la["legend_title"], col)
                specs.append({**key["spec"], "own": own})
                key["spec"] = specs[-1]
    seen["used"] += taken

    paper = mpl.rcParams["axes.facecolor"]
    z = 2 + 0.5 * i
    where = g.geometry
    radii = None
    if kind == "Polygon" and not circles:
        _polygons(ax, where, fill, paper, 0.3 if len(g) < 800 else 0.12, z)
        if la.get("region") and "cells" not in la:
            ink = la["borders"] == "ink"
            _lines(ax, _region_borders(g, la["region"]), z + 0.3, "juneplot-regions", color=C._ink() if ink else paper,
                   lw=0.8 if ink else min(1.6, 0.4 + 0.18 * ax.figure.get_figwidth()))
    elif kind == "LineString":
        widths = np.full(len(g), 1.0)
        if size is not None:
            lo, hi = np.nanmin(sz), np.nanmax(sz)
            wide = lambda q: 0.4 + 3.6 * (q - lo) / (hi - lo or 1)  # noqa: E731
            widths = np.where(np.isfinite(sz), wide(sz), 0.2)
            if style is not None:
                keys = C._size_keys(lo, hi)
                specs.append(dict(style="lines", sizes=([_plain(q) for q in keys], [wide(q) for q in keys]), title=_size_title(la)))
        _lines(ax, where, z, colors=fill, linewidths=list(widths))
    else:
        if circles:
            _polygons(ax, where, [_mix(0.07)] * len(g), paper, 0.4, z)
            where = g.geometry.representative_point()
        areas = np.full(len(g), 14.0)
        if size is not None:
            hi = np.nanmax(sz)
            area = lambda q: 420 * q / (hi or 1)  # noqa: E731
            areas = np.where(np.isfinite(sz), np.maximum(area(sz), 1.5), 0)
            if style is not None:
                keys = [q for q in C._size_keys(np.nanmin(sz), hi) if q > 0]
                specs.append(dict(style="circles", sizes=([_plain(q) for q in keys], [math.sqrt(area(q)) / 2 for q in keys]),
                                  title=_size_title(la)))
        big_first = np.argsort(-areas, kind="stable")
        ax.scatter(where.x.to_numpy()[big_first], where.y.to_numpy()[big_first], s=areas[big_first], color=[fill[j] for j in big_first],
                   edgecolor=paper, lw=0.35, zorder=z + 0.2, alpha=0.88 if size is not None else 1)
        radii = np.sqrt(areas) / 2
    return dict(shapes=g, kind="Point" if circles else kind, where=where, fill=fill, radii=radii)


def _category_colours(f, g, la, seen):
    """Colours for a category column: those of an earlier map for the same column, then the palette's next ones.
    Returns this map's {category: colour}, the column's shared key, and how many palette colours were taken."""
    col, pal = la["colour"], la["palette"]
    levels = C._levels(g[col], la["order"])
    if f.key is None and C._panel and C._panel["palette"]:
        pal = C._panel["palette"]
    old = seen["keys"].get(col) if pal is None else None
    fresh = [v for v in levels if not old or v not in old["cmap"]]
    new = C._cat_colours(fresh, pal, seen["used"])
    key = old or dict(cmap={})
    key["cmap"].update(new)
    seen["keys"].setdefault(col, key)
    return {v: key["cmap"][v] for v in levels}, key, len(new) if la["palette"] is None else 1


def _by_number(g, col):
    C._col(g, col, "colour")
    import pandas as pd
    return pd.api.types.is_numeric_dtype(g[col]) and not pd.api.types.is_bool_dtype(g[col])


def _plain(q):
    return f"{int(q):,}" if float(q).is_integer() else C._Numbers()(q)


def _size_title(la):
    given = la["legend_title"] if la["colour"] is None else None
    return C._bar_title(given) if given is not None else la["size"]


def _two_colours(g, la, specs):
    """Colours for two number columns, each cut at its thirds."""
    col = la["colour"]
    if len(col) != 2:
        raise C.JuneError("colour= takes one column, or a pair of number columns: colour=[\"income\", \"heat\"]")
    if la["center"] is not None or la["breaks"] is not None:
        raise C.JuneError("center= and breaks= are for one colour column; two columns are each cut into thirds")
    x, y = (_numbers(g, c, "colour") for c in col)
    grid = core.biv_grid(core._find(C._ramp_id(la["palette"], "bivariate"))[1]["corners"], 3)
    cut = lambda v: np.digitize(v, np.nanquantile(v, [1 / 3, 2 / 3]))  # noqa: E731
    i, j, ok = cut(x), cut(y), np.isfinite(x) & np.isfinite(y)
    style = C._legend_choice(la["legend"], "bisquare", ("bisquare", "bidiamond"))
    if style:
        names = la["legend_title"] if la["legend_title"] is not None else col
        if not isinstance(names, (list, tuple)) or len(names) != 2:
            raise C.JuneError('legend_title= names both variables here: legend_title=["Income", "Heat"]')
        specs.append(dict(style=style, grid=grid, names=list(names), missing=not ok.all()))
    return [grid[b][a] if good else _mix(0.13) for a, b, good in zip(i, j, ok)]


def _draw_raster(f, ax, raster, fr, la, specs):
    for name in ("colour", "size", "labels", "order"):
        if la[name] is not None:
            raise C.JuneError(f"{name}= needs a column, which a raster doesn't have")
    left, right, bottom, top = raster.place(fr)
    v, seen = raster.values, np.isfinite(raster.values)
    cm, norm, _ = _scale_of(f, la, v[seen], C._label("", la["unit"]), specs, False, cells=True)
    rgba = np.zeros((*v.shape, 4))
    rgba[seen] = cm(norm(v[seen]))
    turn = mpl.transforms.Affine2D().rotate_deg_around(*fr.origin, fr.rotate) + ax.transData
    ax.imshow(rgba, extent=(left, right, bottom, top), origin="upper", interpolation="nearest", transform=turn, zorder=1.5, aspect="auto")
    return dict(kind="Raster")


# the parts drawn once the layout is known

def draw(f, sp):
    """Draw one part of a map: a legend only maps have, the scale bar, the inset, the north arrow or the names."""
    st = sp["style"]
    if st == "lines":
        lines_legend(f, *sp["sizes"], sp["title"])
    elif st in ("bisquare", "bidiamond"):
        two_way(f, sp["grid"], sp["names"], st == "bidiamond", sp["missing"])
    elif st == "inset":
        inset(f, sp["layer"], sp["frame"])
    elif st == "scalebar":
        scale_bar(f, sp["bar"])
    elif st == "north":
        north_arrow(f, sp["north"], sp["rotate"])
    elif st == "hexagons":
        finish_hexagons(f, sp["drawn"], sp["layer"])
    else:
        place_names(f, sp["layers"])


def fit(f):
    """Give the map's axes the shape of its extent: a figure with a free height changes height, otherwise the
    extent widens to fill the axes."""
    fig, ax = f.fig, f.ax
    p, (fw, fh) = ax.get_position(), fig.get_size_inches()
    w, h = p.width * fw, p.height * fh
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    shape = (y1 - y0) / (x1 - x0)
    if not f.map["fixed"]:
        want = w * min(shape, f.map["tallest"])
        f.map["tallest"] = math.inf  # legends may add height after the first time
        if abs(want - h) > 0.005:
            _reshape(f, want - h)
        h = want
    if shape > h / w:
        more = ((y1 - y0) * w / h - (x1 - x0)) / 2
        ax.set_xlim(x0 - more, x1 + more)
    else:
        more = ((x1 - x0) * h / w - (y1 - y0)) / 2
        ax.set_ylim(y0 - more, y1 + more)


def _reshape(f, taller, raised=0.0):
    """Make the figure `taller` inches taller, and leave `raised` inches more under the map. What is under the map
    stays where it is, what is beside it stays centred, and what is above moves up."""
    fig, ax = f.fig, f.ax
    fw, fh = fig.get_size_inches()
    p = ax.get_position()
    low, high, new = p.y0 * fh, p.y1 * fh, fh + taller
    boxes = [(a, a.get_position()) for a in fig.axes if a is not ax]
    fig.set_figheight(new)
    if C._panel and not f.map["fixed"]:
        C._panel["asked"] += taller
    fig.subplots_adjust(left=p.x0, right=p.x1, bottom=(low + raised) / new, top=(high + taller) / new)
    for a, q in boxes:
        y0, h = q.y0 * fh, q.height * fh
        middle = y0 + h / 2
        y0 += taller if middle > high else (taller + raised) / 2 if middle > low else 0
        a.set_position([q.x0, y0 / new, q.width, h / new])


def _cax(fig, x, y, w, h):
    """Legend axes at x, y in points from the figure's lower left."""
    return C._pt_axes(fig, x / 72, y / 72, w, h)


def lines_legend(f, values, widths, title):
    """Line widths with a value beside each, in an empty corner."""
    fs, tfs = mpl.rcParams["legend.fontsize"], mpl.rcParams["legend.title_fontsize"]
    step = fs * 1.6
    head = tfs * 1.5 if title else 0
    w = max(32 + max(C._text_in(v, fs) for v in values) * 72, C._text_in(title or "", tfs) * 72)
    cax = _corner_axes(f, w, step * len(values) + head)
    for i, (v, lw) in enumerate(zip(values, widths)):
        y = step * (i + 0.5)
        cax.plot([0, 24], [y, y], color=C._ink(), lw=lw, solid_capstyle="butt")
        C._key_text(cax, 32, y, v, va="center_baseline", color=C._ink())
    if title:
        C._key_text(cax, 0, step * len(values) + 0.3 * tfs, title, color=C._ink(), fontsize=tfs)


def _corner_axes(f, w, h):
    fig, ax = f.fig, f.ax
    spot = C._room_for(ax, w * fig.dpi / 72, h * fig.dpi / 72)
    if spot is None:
        spot = (0.02, 0.02)
    x, y = fig.transFigure.inverted().transform(ax.transAxes.transform(spot))
    return _cax(fig, x * fig.get_figwidth() * 72, y * fig.get_figheight() * 72, w, h)


def two_way(f, grid, names, diamond, missing):
    """The 3 x 3 key of two variables, upright or on its corner."""
    fs = mpl.rcParams["legend.fontsize"]
    ink, cell = C._ink(), 15
    side = 3 * cell
    texts = [C._text_in(n, fs) * 72 for n in names]
    if diamond:
        half = side / math.sqrt(2)
        w, foot = max(2 * half, texts[0] + texts[1] + 26), fs * 1.7
        h = 2 * half + foot
    else:
        w, foot = max(side + fs * 1.6, texts[0] + 12 + fs * 1.6), fs * 1.6
        h = max(side, texts[1] + 12) + foot
    extra = fs * 1.7 if missing else 0
    cax = _corner_axes(f, w, h + extra)
    cax.set_ylim(-extra, h)
    if diamond:
        turn = mpl.transforms.Affine2D().rotate_deg(45).translate(w / 2, foot) + cax.transData
    else:
        turn = mpl.transforms.Affine2D().translate(fs * 1.6, foot) + cax.transData
    for r in range(3):
        for c in range(3):
            cax.add_patch(Rectangle((c * cell, r * cell), cell, cell, facecolor=grid[r][c], lw=0, transform=turn))
    arrow = dict(arrowstyle="->,head_width=0.14,head_length=0.24", color=ink, lw=0.6, shrinkA=0, shrinkB=0)
    if diamond:
        # the first variable grows to the right, the second to the left
        C._key_text(cax, w, 0.25 * fs, names[0], ha="right", color=ink)
        C._key_text(cax, 0, 0.25 * fs, names[1], color=ink)
        for sign in (1, -1):
            cax.annotate("", (w / 2 + sign * (half - 4), foot + half - 9), (w / 2 + sign * 8, foot + 0.5), arrowprops=arrow)
    else:
        x0 = fs * 1.6
        C._key_text(cax, x0, 0.25 * fs, names[0], color=ink)
        C._key_text(cax, 0.8 * fs, foot, names[1], color=ink, rotation=90, va="bottom", ha="center")
        cax.annotate("", (x0 + texts[0] + 12, 0.55 * fs), (x0 + texts[0] + 3, 0.55 * fs), arrowprops=arrow)
        cax.annotate("", (0.55 * fs, foot + texts[1] + 12), (0.55 * fs, foot + texts[1] + 3), arrowprops=arrow)
    if missing:
        cax.add_patch(Rectangle((0, -extra), 0.9 * fs, 0.9 * fs, color=_mix(0.13), lw=0))
        C._key_text(cax, 1.5 * fs, -extra + 0.1 * fs, NO_DATA, color=ink)


def inset(f, layer, fr):
    """A small map of a larger area, with the main map's extent marked."""
    from shapely.geometry import Polygon as Shape
    gpd = _geopandas()
    fig, ax = f.fig, f.ax
    own = _Frame(layer, None, 0)
    g = own.place(layer)
    x0, y0, x1, y1 = g.total_bounds
    w = 0.2 * ax.bbox.width * 72 / fig.dpi
    h = min(w * (y1 - y0) / (x1 - x0), 1.2 * w)
    w = h * (x1 - x0) / (y1 - y0)
    if C._corner(ax, w * fig.dpi / 72, h * fig.dpi / 72):
        cax = _corner_axes(f, w, h)
    else:
        cax = _under_the_bar(f, w, h)
    cax.set_xlim(x0, x1)
    cax.set_ylim(y0, y1)
    if _kind(g) == "Polygon":
        _polygons(cax, g.geometry, [_mix(0.16)] * len(g), mpl.rcParams["axes.facecolor"], 0.25, 1)
    else:
        _lines(cax, g.geometry, 1, color=_mix(0.4), lw=0.5)
    (a, b), (c, d) = ax.get_xlim(), ax.get_ylim()
    shown = gpd.GeoSeries([Shape([(a, c), (b, c), (b, d), (a, d)]).segmentize((b - a) / 10)], crs=fr.crs)
    if fr.rotate:
        shown = shown.rotate(-fr.rotate, origin=fr.origin)
    p, q, r, s = shown.to_crs(own.crs).total_bounds
    least = 4 * (x1 - x0) / w
    if r - p < least:
        cax.plot((p + r) / 2, (q + s) / 2, "s", ms=4.5, color=core.colors("convocation")[1], mew=0, zorder=3)
    else:
        cax.add_patch(Rectangle((p, q), r - p, s - q, fill=False, edgecolor=core.colors("convocation")[1], lw=1, zorder=3))


def _under_the_bar(f, w, h):
    """Axes of w x h points under the map at the left, below the scale bar."""
    fig, ax = f.fig, f.ax

    def spot():
        fw, fh = fig.get_size_inches() * 72
        p, bar = ax.get_position(), f.map.get("drawn")
        x = bar["ax"].get_position().x0 * fw + bar["left"] if bar else p.x0 * fw
        fig.canvas.draw()
        boxes = [(b.x0 * 72 / fig.dpi, b.x1 * 72 / fig.dpi, b.y0 * 72 / fig.dpi)
                 for b in (a.get_tightbbox() for a in fig.axes if a is not ax)]
        above = [y0 for x0, x1, y0 in boxes if x0 < x + w + 10 and x1 > x and y0 < p.y0 * fh]
        return x, min([p.y0 * fh, *above]) - 8 - h

    x, y = spot()
    more = max(0, 5 - y) / 72
    if more:
        low = ax.get_position().y0
        under = [a for a in fig.axes if a is not ax and (a.get_position().y0 + a.get_position().y1) / 2 < low]
        _reshape(f, 0 if f.map["fixed"] else more, more)
        for a in under:
            q = a.get_position()
            a.set_position([q.x0, q.y0 + more / fig.get_figheight(), q.width, q.height])
        fit(f)
        true_bar(f)
        x, y = spot()
    return _cax(fig, x, y, w, h)


def true_bar(f):
    """Draw the scale bar again if the map changed size after it was drawn."""
    bar = f.map.get("drawn")
    if bar and abs(_per_metre(f) / bar["per"] - 1) > 0.002:
        bar["ax"].remove()
        scale_bar(f, bar["style"])


def _per_metre(f):
    x0, x1 = f.ax.get_xlim()
    return f.ax.bbox.width / f.fig.dpi / (x1 - x0)


def scale_bar(f, style):
    """The scale bar, its left end at the map's leftmost point, in the space under the map there. A legend under the
    map moves to the right when the bar needs part of its band."""
    fig, ax = f.fig, f.ax
    fs = mpl.rcParams["legend.fontsize"]
    fw, fh = fig.get_size_inches() * 72
    if style == "auto":
        style = "plain" if fw < SMALL * 72 else "alternating"
    p = ax.get_position()
    wide = p.width * fw
    metres = (ax.get_xlim()[1] - ax.get_xlim()[0]) * f.map["metre"]
    length, label = _round_length(0.28 * f.map["wide"] * f.map["metre"])
    plain = style == "plain"
    while wide * length / metres < (16 if plain else C._text_in(f"0{label}", fs) * 36 + 8):
        length, label = _round_length(2.5 * length)  # room for both numbers
    left = 0 if plain else 0.6 * fs
    need = left + wide * length / metres + C._text_in(label, fs) * (72 if plain else 36) + (6 if plain else 4)
    tall = 1.1 * fs if plain else (3.1 if style == "double" else 1.9) * fs + 4
    x, y = _under_the_left(f, left, need, tall)
    below = p.y0 * fh - y
    under, x0, x1, high = _under_map(f)
    free = p.y0 * fh - (high * fh + 8 if under else 4)
    beside = below > 0 and under and x + need + 24 + (x1 - x0) * fw <= p.x1 * fw
    if beside:
        _shift(under, p.x1 - x1)
    if below > 0:
        if beside:
            more = max(0, below + 5 - p.y0 * fh) / 72
        else:
            more = max(0, below - free) / 72
        if more:
            _reshape(f, 0 if f.map["fixed"] else more, more)
            fit(f)
            x, y = _under_the_left(f, left, need, tall)
    metres = (ax.get_xlim()[1] - ax.get_xlim()[0]) * f.map["metre"]
    cax = _cax(fig, x, y, need, tall)
    _scale(cax, style, left, ax.get_position().width * fw * length / metres, length, label, fs)
    ax.june_bar = cax
    f.map["drawn"] = dict(ax=cax, left=left, style=style, per=_per_metre(f))


def _under_map(f):
    """The legends under the map, and their left, right and top edges as shares of the figure."""
    fig, ax = f.fig, f.ax
    under = [a for a in fig.axes if a is not ax and a.get_label() == "juneplot-legend" and a.get_position().y1 <= ax.get_position().y0]
    if not under:
        return under, 0, 0, 0
    fig.canvas.draw()
    drawn = [a.get_tightbbox() for a in under]
    return (under, min(b.x0 for b in drawn) / fig.bbox.width, max(b.x1 for b in drawn) / fig.bbox.width,
            max(b.y1 for b in drawn) / fig.bbox.height)


def _shift(axes, by, up=0.0):
    for a in axes:
        q = a.get_position()
        a.set_position([q.x0 + by, q.y0 + up, q.width, q.height])


def centre_legend(f, row):
    """Centre a legend under the map. row is its axes, then a No data key, which hangs to its right and pushes it
    left only when it has to."""
    f.fig.canvas.draw()
    x1 = max(a.get_tightbbox().x1 for a in row) / f.fig.bbox.width
    p, q = f.ax.get_position(), row[0].get_position()
    _shift(row, min((p.x0 + p.x1 - q.x0 - q.x1) / 2, p.x1 - x1))


def _under_the_left(f, left, w, h):
    """Lower-left corner, in points, of a w x h box whose bar starts `left` points in: as high as the map leaves
    room, within the lower third of the map."""
    fig, ax = f.fig, f.ax
    base = [a for a in ax.get_children() if a.get_gid() == "juneplot-base"]
    for a in base:
        a.set_gid(None)
    b, px = ax.bbox, fig.dpi / 72
    seen = core.data_mask(fig, ax)[max(0, int(b.y0)):int(b.y1), max(0, int(b.x0)):int(b.x1)]
    for a in base:
        a.set_gid("juneplot-base")
    across, up = np.flatnonzero(seen.any(axis=0)), np.flatnonzero(seen.any(axis=1))
    x = across[0] - left * px
    rows = seen[:, max(0, int(x - 4 * px)):int(x + (w + 4) * px)].any(axis=1)
    gap, tall = 6 * px, h * px
    top = up[0] + (up[-1] - up[0]) / 3
    while rows[max(0, int(top - tall - 2 * px)):max(0, int(top + gap))].any():
        top -= 1
    return (b.x0 + x) / px, (b.y0 + top - tall) / px


def north_arrow(f, style, rotate):
    """The north arrow, turned with the map: in an empty corner, otherwise at the top right beside the title."""
    w, h = 18, 26 + mpl.rcParams["legend.fontsize"]
    fig, ax = f.fig, f.ax
    if C._corner(ax, w * fig.dpi / 72, h * fig.dpi / 72) is None and _beside_title(f, w):
        fh, p = fig.get_figheight() * 72, ax.get_position()
        more = p.y1 * fh + 1 + h - (fh - 4)
        if more > 0:
            _raise_top(f, more / 72)
            fh, p = fig.get_figheight() * 72, ax.get_position()
        cax = _cax(fig, p.x1 * fig.get_figwidth() * 72 - w, p.y1 * fh + 1, w, h)
    else:
        cax = _corner_axes(f, w, h)
    core.north_arrow(cax, xy=(0.5, 11.5 / h), size=20 / h, style=style, rotation=-rotate)


def _beside_title(f, w):
    """Whether w points are free above the map, to the right of its title and any legend there."""
    fig, ax = f.fig, f.ax
    fig.canvas.draw()
    drawn = [ax.title.get_window_extent()] if ax.get_title() else []
    drawn += [leg.get_window_extent() for leg in fig.legends]
    return all(b.x1 < ax.bbox.x1 - (w + 8) * fig.dpi / 72 for b in drawn)


def _raise_top(f, more):
    """Leave `more` inches above the map. The figure grows, or the map shrinks when its height is fixed."""
    fig, ax = f.fig, f.ax
    fh, p = fig.get_figheight(), ax.get_position()
    new = fh if f.map["fixed"] else fh + more
    boxes = [(a, a.get_position()) for a in fig.axes if a is not ax]
    top = p.y1 * fh - (more if f.map["fixed"] else 0)
    fig.set_figheight(new)
    if C._panel and not f.map["fixed"]:
        C._panel["asked"] += more
    fig.subplots_adjust(left=p.x0, right=p.x1, bottom=p.y0 * fh / new, top=top / new)
    for a, q in boxes:
        a.set_position([q.x0, q.y0 * fh / new, q.width, q.height * fh / new])
    fit(f)


def _round_length(metres):
    """The largest 1, 2 or 5 times a power of ten that fits, and its label."""
    power = 10.0 ** math.floor(math.log10(metres))
    length = next(k * power for k in (5, 2, 1) if k * power <= metres * (1 + 1e-9))
    return length, f"{length / 1000:,g} km" if length >= 1000 else f"{length:g} m"


def _scale(cax, style, x, long, length, label, fs):
    ink, y = C._ink(), 2 if style != "double" else 1.45 * fs
    if style == "plain":
        cax.plot([x, x + long], [0.5 * fs] * 2, color=ink, lw=1, solid_capstyle="butt")
        C._key_text(cax, x + long + 5, 0.18 * fs, label, color=ink)
        return
    if style == "alternating":
        for i in range(4):
            cax.add_patch(Rectangle((x + i * long / 4, y), long / 4, 3.4, facecolor=ink if i % 2 == 0 else mpl.rcParams["axes.facecolor"],
                                    edgecolor=ink, lw=0.5))
    else:
        cax.plot([x, x + long], [y, y], color=ink, lw=0.8, solid_capstyle="butt")
        for k in (0, 0.5, 1):
            cax.plot([x + k * long] * 2, [y, y + (4 if k != 0.5 else 2.6)], color=ink, lw=0.6)
    C._key_text(cax, x, y + 6, "0", ha="center", color=ink)
    C._key_text(cax, x + long, y + 6, label, ha="center", color=ink)
    if style == "double":
        mile = 1609.344
        miles, _ = _round_length(length / mile * 1000)
        far = miles / 1000 * mile * long / length
        for k in (0, 0.5, 1):
            cax.plot([x + k * far] * 2, [y, y - (4 if k != 0.5 else 2.6)], color=ink, lw=0.6)
        C._key_text(cax, x, y - 5 - 0.75 * fs, "0", ha="center", color=ink)
        C._key_text(cax, x + far, y - 5 - 0.75 * fs, f"{miles / 1000:,g} mi", ha="center", color=ink)


def no_data_key(cax, style):
    """A grey key beside a legend of number colours, for shapes with no value."""
    fs = mpl.rcParams["legend.fontsize"]
    fig = cax.figure
    fw, fh = fig.get_size_inches() * 72
    p = cax.get_position()
    w = 1.5 * fs + C._text_in(NO_DATA, fs) * 72 + 1
    if style in ("ladder", "ledger", "sigma"):
        fig.canvas.draw()
        x, y = p.x0 * fw, cax.get_tightbbox().y0 * 72 / fig.dpi - 1.1 * fs - 6
    else:
        x, y = p.x1 * fw + 1.6 * fs, p.y0 * fh + (0 if style == "classbar" else 1.3 * fs)
    key = _cax(fig, x, y, w, 1.1 * fs)
    key.add_patch(Rectangle((0, 0), 0.95 * fs, 0.95 * fs, color=_mix(0.13), lw=0))
    C._key_text(key, 1.5 * fs, 0.12 * fs, NO_DATA, color=C._ink())
    return key


def place_names(f, layers):
    """Names inside their polygons, or beside their points, largest first. A name with no room is left out."""
    fig, ax = f.fig, f.ax
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    fs = mpl.rcParams["legend.fontsize"]
    px = fig.dpi / 72
    stop = getattr(ax, "june_stopped", False)
    box, gap = mpl.transforms.Bbox(ax.transData.transform([stop[:2], stop[2:]])) if stop else ax.bbox, 4 * px
    taken = [b.get_points().ravel() for name, b, kind in core._elements(fig, r) if b.overlaps(box) and kind == "box"]
    clear = lambda q: not any(q[0] - gap < t[2] and t[0] - gap < q[2] and q[1] - gap < t[3] and t[1] - gap < q[3]  # noqa: E731
                              for t in taken)
    texts = []
    for d, col in layers:
        g = d["shapes"]
        C._col(g, col, "labels")
        names = [str(v) if v == v and v is not None else "" for v in g[col]]
        points = d["kind"] == "Point"
        at = d["where"] if points else g.geometry.apply(_middle) if d["kind"] == "Polygon" else g.geometry.representative_point()
        spots = ax.transData.transform(np.column_stack([at.x, at.y]))
        per = ax.bbox.width / (ax.get_xlim()[1] - ax.get_xlim()[0])
        rank = np.argsort(-(d["radii"] if points else g.geometry.length.to_numpy()), kind="stable")
        if points:
            taken += [(x - q * px, y - q * px, x + q * px, y + q * px) for (x, y), q in zip(spots, d["radii"])]
        for i in rank:
            if not names[i]:
                continue
            (x, y), w, h = spots[i], C._text_in(names[i], fs) * fig.dpi, fs * px
            if points:
                off = (d["radii"][i] + 4.5) * px
                tries = [(x + off, y - h / 2), (x - off - w, y - h / 2), (x - w / 2, y + off), (x - w / 2, y - off - h)]
                colour = C._ink()
            elif d["kind"] == "Polygon" and _holds(g.geometry.iloc[i], at.iloc[i], w / per, h / per):
                tries, colour = [(x - w / 2, y - h / 2)], _readable(d["fill"][i])
            elif d["kind"] == "LineString":
                tries, colour = [(x - w / 2, y + 3 * px)], C._ink()
            else:
                continue
            for x0, y0 in tries:
                q = (x0, y0, x0 + w, y0 + h)
                if q[0] > box.x0 + gap and q[2] < box.x1 - gap and q[1] > box.y0 + gap and q[3] < box.y1 - gap and clear(q):
                    ax.text(*ax.transData.inverted().transform((x0, y0 + 0.18 * h)), names[i], ha="left", va="baseline", fontsize=fs, color=colour, zorder=9)
                    taken.append(q)
                    texts.append(names[i][:30])
                    break
    f.allow_on_data = tuple(f.allow_on_data) + tuple(sorted(set(texts), key=len, reverse=True))


def _middle(shape):
    """The point of a polygon furthest from its edges, where a name has the most room."""
    from shapely.ops import polylabel
    big = shape if shape.geom_type == "Polygon" else max(shape.geoms, key=lambda q: q.area)
    x0, y0, x1, y1 = big.bounds
    try:
        return polylabel(big, max(x1 - x0, y1 - y0) / 60)
    except Exception:  # shapely refuses some invalid rings
        return big.representative_point()


def _holds(shape, at, w, h):
    """Whether a w x h text at a point stays inside the polygon."""
    from shapely.geometry import box
    text = box(at.x - w / 2, at.y - h / 2, at.x + w / 2, at.y + h / 2)
    return shape.buffer(0).intersection(text).area > 0.985 * text.area


def _readable(colour):
    r, g, b = mpl.colors.to_rgb(colour)
    return core.INK if 0.299 * r + 0.587 * g + 0.114 * b > 0.55 else "#ffffff"
