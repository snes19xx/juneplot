"""Palettes, typography, legends and map elements for matplotlib and geopandas, with a layout
check that finds overlaps by measurement. See the repository README for usage."""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager as fm
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap, to_rgb
from matplotlib.legend import Legend
from matplotlib.patches import Polygon, Rectangle
from matplotlib.text import Text
from matplotlib.transforms import Bbox

PALETTES = json.loads((Path(__file__).resolve().parent / "data" / "palettes.json").read_text())

PAPER = {"white": "#ffffff", "cream": "#fdfbf7", "dark": "#1b1916"}
INK, MUTED, RULE = "#151516", "#5a6477", "#ddd6ca"
SERIF, ITALIC, MONO = "CMU Serif", "Lora", "CMU Typewriter Text"
ITAL = dict(family=ITALIC, style="italic")
TT = dict(family=MONO)


def use(paper: str = "white", base: float = 9.0, fonts_dir: str | Path | None = None) -> None:
    """Set rcParams; base is the body size in pt. Fonts are not bundled, so install them
    (see NOTICE.md) or pass fonts_dir, a folder of .ttf or .otf files."""
    if fonts_dir is not None:
        for f in [*Path(fonts_dir).glob("*.ttf"), *Path(fonts_dir).glob("*.otf")]:
            fm.fontManager.addfont(str(f))
    bg = PAPER.get(paper, paper)
    ink = "#ece6da" if paper == "dark" else INK
    muted = "#a39c8f" if paper == "dark" else MUTED
    rule = "#3a362f" if paper == "dark" else RULE
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": [SERIF, "DejaVu Serif"], "font.size": base,
        "mathtext.fontset": "custom", "mathtext.rm": SERIF, "mathtext.it": f"{ITALIC}:italic",
        "mathtext.bf": f"{SERIF}:bold",
        "axes.titlesize": base + 2, "axes.titleweight": "normal", "axes.titlelocation": "center",
        "axes.titlepad": 8, "axes.labelsize": base, "axes.labelcolor": ink,
        "axes.edgecolor": muted, "axes.linewidth": 0.6, "axes.facecolor": bg,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.axisbelow": True, "grid.color": rule, "grid.linewidth": 0.5,
        "xtick.color": muted, "ytick.color": muted, "xtick.labelcolor": muted, "ytick.labelcolor": muted,
        "xtick.labelsize": base - 1, "ytick.labelsize": base - 1,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
        "legend.frameon": False, "legend.fontsize": base - 1, "legend.title_fontsize": base,
        "legend.handlelength": 1.4, "legend.borderaxespad": 0.8,
        "lines.linewidth": 1.6, "lines.markersize": 4, "patch.linewidth": 0,
        "text.color": ink, "figure.facecolor": bg, "savefig.facecolor": bg,
        "figure.dpi": 100, "savefig.dpi": 600, "savefig.format": "png",
        "image.interpolation": "nearest",
    })


# palettes: the same OKLab sampling as src/palettes/colorlib.mjs, so hexes match the HTML exactly

def _s2lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _lin2s(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def _lab(h):
    r, g, b = _s2lin(np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]))
    l = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return np.array([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
                     1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
                     0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s])


def _hex(lab):
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    rgb = _lin2s(np.array([4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s]))
    # JS Math.round rounds halves up; Python round() would not
    return "#" + "".join(f"{int(math.floor(v * 255 + 0.5)):02x}" for v in rgb)


def ramp(anchors: list[str], n: int) -> list[str]:
    """n colours spaced evenly by OKLab path length through the anchors."""
    pts = [_lab(h) for h in anchors]
    seg = [float(np.linalg.norm(pts[i + 1] - pts[i])) for i in range(len(pts) - 1)]
    total, out = sum(seg), []
    for j in range(n):
        d, i = total * j / (n - 1), 0
        while i < len(seg) - 1 and d > seg[i]:
            d -= seg[i]
            i += 1
        t = min(1.0, d / seg[i]) if seg[i] else 0.0
        out.append(_hex(pts[i] + (pts[i + 1] - pts[i]) * t))
    return out


def _at_l(arm, target):
    pts = [_lab(h) for h in arm]
    for a, b in zip(pts, pts[1:]):
        if (target - a[0]) * (target - b[0]) <= 0:
            t = 0.0 if a[0] == b[0] else (a[0] - target) / (a[0] - b[0])
            return _hex(a + (b - a) * t)
    near = abs(target - pts[0][0]) < abs(target - pts[-1][0])
    return _hex(pts[0] if near else pts[-1])


def div_ramp(anchors: list[str], n: int) -> list[str]:
    """Diverging ramp whose two arms match in lightness at every step."""
    m = (len(anchors) - 1) // 2
    left, right = anchors[:m + 1][::-1], anchors[m:]
    lmid = _lab(anchors[m])[0]
    ends = [_lab(left[-1])[0], _lab(right[-1])[0]]
    lend = max(ends) if ends[0] < lmid else min(ends)
    half = n // 2
    targets = [lmid - (lmid - lend) * ((i + 1) if n % 2 else (i + 0.5)) / (half if n % 2 else half - 0.5)
               for i in range(half)]
    lo = [_at_l(left, t) for t in targets][::-1]
    hi = [_at_l(right, t) for t in targets]
    return lo + [anchors[m]] + hi if n % 2 else lo + hi


def biv_grid(corners: list[str], n: int = 3) -> list[list[str]]:
    """n x n grid, rows = y low->high, cols = x low->high, from [low-low, high-x, high-y, high-high]."""
    a, b, c, d = (_lab(h) for h in corners)
    return [[_hex(a * (1 - u) * (1 - v) + b * u * (1 - v) + c * (1 - u) * v + d * u * v)
             for u in np.linspace(0, 1, n)] for v in np.linspace(0, 1, n)]


def snap5(h: str) -> str:
    """Game Boy Color: five bits per channel."""
    out = ""
    for i in (1, 3, 5):
        c = math.floor(int(h[i:i + 2], 16) * 31 / 255 + 0.5)
        out += f"{(c << 3) | (c >> 2):02x}"
    return "#" + out


def _find(name: str):
    pools = [("categorical", PALETTES["categorical"]), ("sequential", PALETTES["sequential"]),
             ("diverging", PALETTES["diverging"]), ("bivariate", PALETTES["bivariate"])]
    for th in PALETTES["themes"]:
        pools += [("categorical", th["categorical"]), ("sequential", th["sequential"]),
                  ("diverging", th["diverging"])]
    hits = [(kind, p) for kind, pool in pools for p in pool if p["id"] == name]
    if not hits:
        raise KeyError(f"no palette '{name}'; see june.list('colours')")
    return hits[0]


def names() -> dict[str, list[str]]:
    out = {k: [p["id"] for p in PALETTES[k]] for k in ("categorical", "sequential", "diverging", "bivariate")}
    for th in PALETTES["themes"]:
        out[th["id"]] = [p["id"] for k in ("categorical", "sequential", "diverging") for p in th[k]]
    return out


def colors(name: str, n: int | None = None) -> list[str]:
    """Hex list for any palette id: categorical in palette order, ramps sampled to n classes."""
    kind, p = _find(name)
    if kind == "categorical":
        return p["colors"][:n] if n else list(p["colors"])
    if kind == "bivariate":
        return [h for row in biv_grid(p["corners"], n or 3) for h in row]
    n = p.get("fixed") or n or 7
    return div_ramp(p["anchors"], n) if kind == "diverging" else ramp(p["anchors"], n)


def cmap(name: str, n: int | None = None, reverse: bool = False):
    """Matplotlib colormap: ListedColormap with n classes, or a 256-step continuous one."""
    kind, p = _find(name)
    if kind == "categorical":
        cols = colors(name, n)
        return ListedColormap(cols[::-1] if reverse else cols, name=name)
    cols = colors(name, n) if n else (div_ramp(p["anchors"], 255) if kind == "diverging" else ramp(p["anchors"], 256))
    cols = cols[::-1] if reverse else cols
    return ListedColormap(cols, name=name) if n else LinearSegmentedColormap.from_list(name, cols, N=256)


def classed(name: str, edges, reverse: bool = False):
    """One colour per class between edges, and the matching norm. Out-of-range values clip to the
    end classes; there are no arrow-ended colour bars in this style."""
    n = len(edges) - 1
    return cmap(name, n, reverse), BoundaryNorm(edges, n, clip=True)


# legends

def class_bar(fig, rect, cm, norm, title, fmt="{:,.0f}", fontsize=None, title_style=None):
    """Flat bar of equal-width classes labelled at the inner edges, in a new axes at rect
    ([left, bottom, width, height], figure fractions)."""
    fs = fontsize or mpl.rcParams["legend.fontsize"]
    edges = norm.boundaries
    cax = fig.add_axes(rect)
    cax.set_label("juneplot-legend")
    n = len(edges) - 1
    for i in range(n):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=cm(i / max(1, n - 1)) if not isinstance(cm, ListedColormap) else cm.colors[i], lw=0))
    cax.set_xlim(0, n)
    cax.set_ylim(0, 1)
    cax.set_xticks(range(1, n))
    cax.set_xticklabels([fmt.format(e).replace("-", "−") for e in edges[1:-1]], fontsize=fs)
    cax.set_yticks([])
    cax.tick_params(axis="x", length=2, width=0.5, pad=2)
    cax.grid(False)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.set_title(title, fontsize=fs + 0.5, pad=4, loc="left", **(title_style or {}))
    return cax


def key_legend(ax, labels, cols, title=None, loc="auto", ncol=1, frame=False, marker="s", **kw):
    """Square (or line, marker='-') keys. loc='auto' finds empty space with place_legend()."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    if marker == "-":
        handles = [Line2D([], [], color=c, lw=2) for c in cols]
    else:
        handles = [Patch(facecolor=c, edgecolor="none") for c in cols]
    leg = ax.legend(handles, labels, title=title, ncol=ncol, loc="upper left" if loc == "auto" else loc,
                    frameon=frame, alignment="left", **kw)
    if frame:
        leg.get_frame().set_edgecolor(RULE)
        leg.get_frame().set_linewidth(0.6)
        leg.get_frame().set_facecolor(mpl.rcParams["axes.facecolor"])
        leg.get_frame().set_boxstyle("square")
    if loc == "auto":
        place_legend(ax, leg)
    return leg


# map furniture. Each piece shares one gid, so the data mask leaves it out and the check
# measures the piece as a single element.

_group = ["juneplot-furniture"]
_count = iter(range(10**9))


def _furn(a):
    a.set_gid(_group[0])
    a.set_clip_on(False)  # may sit outside the map
    return a


def scalebar(ax, length, label, xy="auto", style="alternating", segments=4, color=None):
    """Scale bar in data units at axes fraction xy ('auto' finds an empty corner, lower left first).
    style: 'alternating' or 'hairline'."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    if xy == "auto":
        w, h = length / (x1 - x0) + 0.05, 0.07
        spot = free_spot(ax, w, h, prefer=("lower left", "lower right", "upper left", "upper right"))
        xy = (spot[0] + 0.025, spot[1] + 0.01) if spot else (0.05, 0.06)
    _group[0] = f"juneplot-furniture:scale bar '{label}':{next(_count)}"
    ink = color or mpl.rcParams["text.color"]
    sx, sy = x0 + (x1 - x0) * xy[0], y0 + (y1 - y0) * xy[1]
    h = (y1 - y0) * 0.008
    fs = mpl.rcParams["legend.fontsize"]
    if style == "alternating":
        w = length / segments
        for i in range(segments):
            _furn(ax.add_patch(Rectangle((sx + i * w, sy), w, h, facecolor=ink if i % 2 == 0 else mpl.rcParams["axes.facecolor"],
                                         edgecolor=ink, lw=0.5, zorder=20)))
    else:
        _furn(ax.plot([sx, sx + length], [sy, sy], color=ink, lw=0.8, solid_capstyle="butt", zorder=20)[0])
        for f in (0, 0.5, 1):
            _furn(ax.plot([sx + f * length] * 2, [sy, sy + h * (2 if f in (0, 1) else 1.3)], color=ink, lw=0.6, zorder=20)[0])
    _furn(ax.text(sx, sy + h * 2.6, "0", ha="center", va="bottom", fontsize=fs, color=ink, zorder=20))
    _furn(ax.text(sx + length, sy + h * 2.6, label, ha="center", va="bottom", fontsize=fs, color=ink, zorder=20))


def north_arrow(ax, xy="auto", size=0.07, style="arrow", rotation=0.0, color=None):
    """North arrow at axes fraction xy ('auto' finds an empty corner, upper right first), sized as a
    fraction of axes height; style is 'arrow', 'half_dart', 'tilted_dart', 'paper_plane', 'star' or 'meridian'."""
    aspect = ax.bbox.height / ax.bbox.width
    if xy == "auto":
        w, h = 0.8 * size * aspect + 0.02, 1.65 * size
        spot = free_spot(ax, w, h, prefer=("upper right", "upper left", "lower right", "lower left"))
        xy = (spot[0] + w / 2, spot[1] + 0.55 * size) if spot else (0.94, 0.88)
    _group[0] = f"juneplot-furniture:north arrow:{next(_count)}"
    ink = color or mpl.rcParams["text.color"]
    bg = mpl.rcParams["axes.facecolor"]
    tr = ax.transAxes
    th = math.radians(rotation)

    def P(pts):
        out = []
        for x, y in pts:
            xr, yr = x * math.cos(th) + y * math.sin(th), -x * math.sin(th) + y * math.cos(th)
            out.append((xy[0] + xr * size * aspect, xy[1] + yr * size))
        return out

    def poly(pts, fc, ec=None, lw=0.6):
        return _furn(ax.add_patch(Polygon(P(pts), closed=True, transform=tr, facecolor=fc,
                                          edgecolor=ec or ink, lw=lw, zorder=21)))

    if style == "arrow":
        _furn(ax.plot(*zip(*P([(0, -0.5), (0, 0.42)])), transform=tr, color=ink, lw=0.8, zorder=21)[0])
        poly([(0, 0.5), (-0.1, 0.28), (0, 0.34), (0.1, 0.28)], ink)
    elif style == "half_dart":
        poly([(0, 0.5), (-0.17, -0.45), (0, -0.3)], bg)
        poly([(0, 0.5), (0.17, -0.45), (0, -0.3)], ink)
    elif style == "tilted_dart":
        poly([(0, 0.5), (0.28, -0.45), (0, -0.22), (-0.28, -0.45)], ink, lw=0)
    elif style == "paper_plane":
        shade = tuple(0.35 * np.array(to_rgb(ink)) + 0.65 * np.array(to_rgb(bg)))
        poly([(0, 0.5), (-0.3, -0.38), (-0.035, -0.25)], bg)
        poly([(0, 0.5), (0.3, -0.38), (0.035, -0.25)], shade)
        poly([(0, 0.5), (-0.035, -0.25), (0, -0.5), (0.035, -0.25)], ink, lw=0.4)
    elif style == "star":
        def star(r1, r2, rot):
            return [((r1 if i % 2 == 0 else r2) * math.sin(rot + i * math.pi / 4),
                     (r1 if i % 2 == 0 else r2) * math.cos(rot + i * math.pi / 4)) for i in range(8)]
        poly(star(0.34, 0.07, math.pi / 4), "none", lw=0.4)
        poly(star(0.5, 0.09, 0), ink, lw=0.4)
    elif style == "meridian":
        _furn(ax.plot(*zip(*P([(0, -0.5), (0, 0.5)])), transform=tr, color=ink, lw=0.5, zorder=21)[0])
        t = np.linspace(0, 2 * np.pi, 40)
        poly(np.column_stack([0.08 * np.cos(t), 0.08 * np.sin(t)]), bg, lw=0.6)
    else:
        raise ValueError(style)
    # the N sits straight above the tip, whatever the rotation
    nx, ny = P([(0, 0.5)])[0]
    font = ITAL if style in ("tilted_dart", "meridian") else {}
    _furn(ax.text(nx, ny + 0.12 * size, "n" if style == "meridian" else "N", transform=tr, ha="center", va="bottom",
                  fontsize=mpl.rcParams["font.size"] + 1, color=ink, zorder=21, **font))


# map layout

def map_axes(fig, bounds, width_in, left_in=0.3, bottom_in=0.3):
    """Axes in inches at the aspect of bounds (minx, miny, maxx, maxy), so an equal-aspect map
    leaves no dead bands. Returns (ax, height_in)."""
    minx, miny, maxx, maxy = bounds
    h_in = width_in * (maxy - miny) / (maxx - minx)
    fw, fh = fig.get_figwidth(), fig.get_figheight()
    ax = fig.add_axes([left_in / fw, bottom_in / fh, width_in / fw, h_in / fh])
    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_aspect("equal")
    ax.set_axis_off()
    return ax, h_in


def map_figure(bounds, width_in=7.2, top_in=0.45, bottom_in=0.65, side_in=0.2):
    """Figure whose height follows the map: top_in for the title, bottom_in for a legend band.
    Returns (fig, ax)."""
    minx, miny, maxx, maxy = bounds
    w = width_in - 2 * side_in
    h = w * (maxy - miny) / (maxx - minx)
    fig = plt.figure(figsize=(width_in, bottom_in + h + top_in))
    ax, _ = map_axes(fig, bounds, w, left_in=side_in, bottom_in=bottom_in)
    return fig, ax


def rotate(gdf, deg, origin):
    """Rotate a GeoDataFrame about a shared origin (a shapely Point); keep one origin per figure."""
    from shapely.affinity import rotate as _rot
    out = gdf.copy()
    out["geometry"] = out.geometry.apply(lambda g: _rot(g, deg, origin=origin))
    return out


# layout check

class LayoutError(RuntimeError):
    pass


def _is_furniture(a):
    gid = a.get_gid() or ""
    return gid.startswith("juneplot")


def _data_axes(fig):
    """Axes that carry data: not legends or colour bars, and at least 8% of the figure."""
    fa = fig.bbox.width * fig.bbox.height
    out = []
    for ax in fig.axes:
        if ax.get_label() in ("juneplot-legend", "<colorbar>") or hasattr(ax, "_colorbar"):
            continue
        if ax.bbox.width * ax.bbox.height >= 0.08 * fa:
            out.append(ax)
    return out


def _legends(ax):
    """Every legend on ax, also those kept with add_artist."""
    return [a for a in ax.get_children() if isinstance(a, Legend)]


def data_mask(fig, ax):
    """Boolean image (figure pixels) of where ax draws data. Hides text, legends, grid, ticks,
    spines, furniture and the axes background, renders once, then restores everything."""
    # a layout engine would move the axes once the labels are hidden
    engine = fig.get_layout_engine()
    if engine is not None:
        fig.canvas.draw()
        fig.set_layout_engine("none")
    hidden = []

    def hide(a):
        if a.get_visible():
            a.set_visible(False)
            hidden.append(a)

    for other in fig.axes:
        if other is not ax:
            hide(other)
    for t in fig.texts:
        hide(t)
    for lg in fig.legends:
        hide(lg)
    hide(ax.patch)
    for s in ax.spines.values():
        hide(s)
    hide(ax.xaxis)
    hide(ax.yaxis)
    for a in ax.get_children():
        if isinstance(a, (Text, Legend)) or _is_furniture(a):
            hide(a)
    fig.canvas.draw()
    rgba = np.asarray(fig.canvas.buffer_rgba()).astype(int)
    for a in hidden:
        a.set_visible(True)
    if engine is not None:
        fig.set_layout_engine(engine)
    bg = np.array(to_rgb(fig.get_facecolor())) * 255
    diff = np.abs(rgba[..., :3] - bg).sum(axis=2)
    mask = (diff > 24) & (rgba[..., 3] > 0)
    return mask[::-1]  # flip to display coordinates


def _elements(fig, renderer):
    """(label, bbox) for every legend, small axes and visible text that is not inside one of them."""
    els, inside = [], set()
    legends = list(fig.legends) + [lg for ax in fig.axes for lg in _legends(ax)]
    for lg in legends:
        els.append((f"legend '{lg.get_title().get_text() or 'untitled'}'", lg.get_window_extent(renderer), "box"))
        inside.update(id(t) for t in lg.findobj(Text))
    data = _data_axes(fig)
    for ax in fig.axes:
        if ax in data or not ax.get_visible():
            continue
        name = ax.get_title(loc="left") or ax.get_title() or ax.get_label() or "axes"
        els.append((f"small axes '{name}'", ax.get_tightbbox(renderer), "box"))

    groups = {}
    for ax in data:
        for a in ax.get_children():
            gid = a.get_gid() or ""
            if gid.startswith("juneplot-furniture:") and a.get_visible():
                groups.setdefault(gid, []).append(a)
                inside.add(id(a))
    for gid, arts in groups.items():
        bb = Bbox.union([a.get_window_extent(renderer) for a in arts])
        els.append((gid.split(":")[1], bb, "box"))

    # only text that is drawn: findobj also returns the tick labels of switched-off axes
    texts = [(t, "figure text") for t in fig.texts]
    for ax in data:
        texts += [(t, "text") for t in (ax.title, ax._left_title, ax._right_title, *ax.texts)]
        if ax.axison:
            texts += [(ax.xaxis.label, "text"), (ax.yaxis.label, "text")]
            for axis, (lo, hi) in ((ax.xaxis, sorted(ax.get_xlim())), (ax.yaxis, sorted(ax.get_ylim()))):
                for tick in axis.get_major_ticks():
                    if lo - 1e-9 <= tick.get_loc() <= hi + 1e-9:
                        texts += [(lab, "tick") for lab in (tick.label1, tick.label2) if lab.get_visible()]
    for t, owner in texts:
        if id(t) in inside or not t.get_visible() or not t.get_text().strip():
            continue
        bb = t.get_window_extent(renderer)
        if bb.width >= 1 and bb.height >= 1:
            els.append((f"{owner} '{t.get_text()[:30]}'", bb, owner))
    return els


def check(fig, gap_pt: float = 3.0, data_tol: float = 0.004, allow_on_data=()):
    """Return a list of layout problems: elements closer than gap_pt to each other, elements
    outside the figure, and legends, small axes or texts sitting on drawn data.
    Texts whose string is in allow_on_data (or whose gid is 'on-data') may sit on data."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    gap = gap_pt * fig.dpi / 72
    els = _elements(fig, r)
    fb = fig.bbox
    # names set at 45 degrees: their upright boxes cross, their ink does not
    turned = {f"tick '{n}'" for n in getattr(fig, "june_turned", ())}
    issues = []
    for name, bb, _ in els:
        if bb.x0 < fb.x0 - 0.5 or bb.y0 < fb.y0 - 0.5 or bb.x1 > fb.x1 + 0.5 or bb.y1 > fb.y1 + 0.5:
            issues.append(f"{name} runs off the figure edge")
    for i in range(len(els)):
        for j in range(i + 1, len(els)):
            (n1, b1, k1), (n2, b2, k2) = els[i], els[j]
            if k1 == k2 == "tick" and (n1 in turned or n2 in turned):
                continue
            g = 0 if k1 == k2 == "tick" else gap
            if b1.x0 - g < b2.x1 and b2.x0 - g < b1.x1 and b1.y0 - g < b2.y1 and b2.y0 - g < b1.y1:
                issues.append(f"{n1} touches {n2}")
    for ax in _data_axes(fig):
        mask = data_mask(fig, ax)
        H, W = mask.shape
        for name, bb, kind in els:
            if kind == "tick":
                continue
            if kind == "text" and any(s in name for s in allow_on_data):
                continue
            x0, x1 = max(0, int(bb.x0 - gap)), min(W, int(bb.x1 + gap) + 1)
            y0, y1 = max(0, int(bb.y0 - gap)), min(H, int(bb.y1 + gap) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            share = mask[y0:y1, x0:x1].mean()
            if share > data_tol:
                issues.append(f"{name} sits on data ({share:.1%} of its box)")
    fig.canvas.draw()
    return issues


def free_spot(ax, w, h, pad=0.02, prefer=("lower right", "upper right", "lower left", "upper left")):
    """Axes-fraction (x, y) of the lower-left corner of a w x h box (axes fractions) with no data
    under it, trying the corners in `prefer` first, then a scan. None if nothing fits."""
    fig = ax.figure
    mask = data_mask(fig, ax).copy()
    bb = ax.bbox
    # furniture and legends already placed count as occupied
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    taken = [b for name, b, kind in _elements(fig, r) if kind == "box" and b.overlaps(bb)]
    for b in taken:
        mask[max(0, int(b.y0)):int(b.y1) + 1, max(0, int(b.x0)):int(b.x1) + 1] = True

    def clear(x, y):
        X0, X1 = int(bb.x0 + (x - pad / 2) * bb.width), int(bb.x0 + (x + w + pad / 2) * bb.width) + 1
        Y0, Y1 = int(bb.y0 + (y - pad / 2) * bb.height), int(bb.y0 + (y + h + pad / 2) * bb.height) + 1
        sub = mask[max(0, Y0):Y1, max(0, X0):X1]
        return sub.size and sub.mean() <= 0.002

    corners = {"lower right": (1 - w - pad, pad), "upper right": (1 - w - pad, 1 - h - pad),
               "lower left": (pad, pad), "upper left": (pad, 1 - h - pad)}
    for k in prefer:
        if clear(*corners[k]):
            return corners[k]
    for y in np.linspace(pad, 1 - h - pad, 24):
        for x in np.linspace(pad, 1 - w - pad, 24):
            if clear(x, y):
                return (x, y)
    return None


def place_legend(ax, leg, prefer=("lower right", "upper right", "lower left", "upper left")):
    """Move a legend into empty space inside the axes; if none is big enough, put it below the axes."""
    fig = ax.figure
    fig.canvas.draw()
    bb = leg.get_window_extent(fig.canvas.get_renderer())
    w, h = bb.width / ax.bbox.width, bb.height / ax.bbox.height
    spot = free_spot(ax, w, h, prefer=prefer)
    if spot:
        leg.set_bbox_to_anchor((spot[0], spot[1], w, h), transform=ax.transAxes)
        leg._loc = 3  # lower left
    else:
        leg.set_bbox_to_anchor((0.5, -0.04), transform=ax.transAxes)
        leg._loc = 8  # upper center, below axes
    return spot


def save(fig, path, dpi=600, strict=True, gap_pt=3.0, allow_on_data=(), preview_dir="/tmp/juneplot-previews"):
    """Check the layout, write a 90 dpi preview to preview_dir, and write the PNG at dpi only when
    the check is clean (or strict=False). Returns the list of issues."""
    path = Path(path).with_suffix(".png")
    issues = check(fig, gap_pt=gap_pt, allow_on_data=allow_on_data)
    pv = Path(preview_dir) / path.name
    pv.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(pv, dpi=90)
    if issues:
        print(f"layout: {len(issues)} problem(s) in {path.name}; preview {pv}")
        for s in issues:
            print("  -", s)
        if strict:
            raise LayoutError(f"{len(issues)} layout problem(s); fix them or pass strict=False")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi)
    print(f"-> {path} ({dpi} dpi){'' if issues else ', layout clean'}")
    return issues
