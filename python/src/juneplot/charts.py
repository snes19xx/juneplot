"""The simple layer: one call per chart, columns by name, style decisions made for you.

    import juneplot as june
    june.use()
    june.bar(df, x="dwelling", y="canopy", error="sd", title="Tree canopy by dwelling type")
    june.save("canopy.png")
"""

from __future__ import annotations

import builtins
import datetime
import difflib
import math
import re
from pathlib import Path

import matplotlib as mpl
import matplotlib.category
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure as _MplFigure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch, Rectangle
from matplotlib.ticker import AutoMinorLocator, Formatter, MaxNLocator

from . import core

KINDS = ("categorical", "sequential", "diverging", "bivariate")
_DEFAULT_PALETTES = {"categorical": "convocation", "sequential": "varsity", "diverging": "senate",
                     "bivariate": "sage_mulberry"}
_palettes = dict(_DEFAULT_PALETTES)
_current = None
_dpi = 600
_panel = None  # set while june.multipanel redraws
_waiting = []  # notebook charts not shown yet

WIDTHS = {"full": 7.2, "half": 3.5}
CHARTS = {
    "bar": "compare amounts across categories",
    "dot": "compare means across categories when they are close (a dot and its error bar)",
    "line": "show change over an ordered x, usually time",
    "scatter": "show how two numbers relate",
    "histogram": "show how one number is distributed",
    "box": "compare spread across categories",
    "dumbbell": "compare two values per category (before and after)",
    "heatmap": "show a number across two categories",
    "raincloud": "show the shape, spread and every value per category",
    "ridgeline": "show how a distribution changes over an ordered series, such as months",
    "map": "draw polygons, points, lines or a raster (needs geopandas)",
    "hexmap": "draw areas as hexagons of one size, near their places on the map (needs geopandas)",
    "overlay": "draw maps on top of each other: june.overlay(a, b)",
    "multipanel": "put several charts in one figure: june.multipanel(a, b) or june.multipanel([a, b], [c])",
}
ERRORS = {
    "column": ("JuneError", "a column name that isn't in the data; the message suggests the nearest and lists them"),
    "not a name": ("JuneError", "a column given as values, y=df[\"canopy\"], instead of its name as text"),
    "numbers": ("JuneError", "a column that must hold numbers holds text or infinite values"),
    "empty": ("JuneError", "data with no rows, or with only missing values in a column the chart needs"),
    "data": ("JuneError", "data that isn't a DataFrame or a dict of columns"),
    "choice": ("JuneError", "an argument outside its choices: orient, stat, error, band, fit, width, legend, classes"),
    "palette": ("JuneError", "an unknown palette, one of the wrong kind, or fewer colours than groups"),
    "axis": ("JuneError", "a limit on the category axis; the message names the argument for the values"),
    "zero": ("JuneError", "a bar chart value axis without zero; the message points to june.dot"),
    "grouping": ("JuneError", "colour= given twice, order= missing a category, stack= without colour= or with "
                              "error bars, or colour= other than x on a box or raincloud"),
    "rows": ("JuneError", "rows that don't fit the chart: a spread column with several rows per bar, a dumbbell "
                          "category twice, fewer than three points for fit"),
    "spread": ("JuneError", "error= or band= with stat='count' or 'sum', where a spread of the values means nothing"),
    "bar labels": ("JuneError", "barlabels= with error bars, on dots, or a place that doesn't suit the orientation "
                                "('left' on vertical bars, 'top' on horizontal ones)"),
    "setup": ("JuneError", "june.use with a size or dpi that isn't a number, or an unknown palette kind"),
    "nothing yet": ("JuneError", "june.plot() or june.save() before any chart"),
    "off the edge": ("LayoutError", "something runs off the figure edge; save writes nothing and says what to try"),
    "touches": ("LayoutError", "two elements closer than 3 pt"),
    "on data": ("LayoutError", "a legend, label or small axes over the marks"),
}
LEGENDS = {
    "inline": ("one row under the title; symbols match the marks", "default for groups in every chart"),
    "direct": ("each line named at its end, beside a dot of its colour", "line"),
    "keybox": ("square keys in a hairline frame, one row if it fits, in empty space", "any chart with groups"),
    "plate": ("double frame, italic title, outlined keys, in empty space", "any chart with groups"),
    "classbar": ("equal-width classes in a flat bar under the chart", "default for heatmap and number colours"),
    "ladder": ("touching vertical steps beside the chart, 'higher' and 'lower'", "heatmap, number colours"),
    "colourbar": ("thin continuous bar under the chart; the colours become continuous too", "heatmap, number colours"),
    "ruler": ("continuous graduated scale with a pointer at the mean", "heatmap, number colours"),
    "histogram": ("bars above the classes show how many values fall in each", "heatmap, number colours"),
    "dotstrip": ("one dot per value above classes drawn to scale", "heatmap, number colours"),
    "wedge": ("steps that grow taller with the value", "heatmap, number colours"),
    "ledger": ("a table beside the chart: key, range and count", "heatmap, number colours"),
    "polarity": ("diverging classes with a heavy centre tick, 'lower' and 'higher'", "heatmap with center="),
    "sigma": ("diverging steps beside the chart, in standard deviations from the centre", "heatmap with center="),
    "circles": ("nested circles with values on leaders", "default for scatter and map with size="),
    "lines": ("line widths with a value beside each", "default for a map of lines with size="),
    "bisquare": ("3 x 3 square of two variables", "default for a map with two colour columns"),
    "bidiamond": ("the same square on its corner", "map with two colour columns"),
    "None": ("no legend", "any chart"),
}


class JuneError(ValueError):
    """A mistake in how a chart was called, explained in plain words."""


def _no_stray_figure(chart):
    """Close any figure a chart opened before refusing the call, so a notebook doesn't show a half-built
    chart. Also keeps the call on the figure, for june.multipanel to repeat."""
    import functools
    import inspect
    signature = inspect.signature(chart)

    @functools.wraps(chart)
    def wrapper(*args, **kw):
        before = set(plt.get_fignums())
        _start_style()
        try:
            f = chart(*args, **kw)
            f.call = (wrapper, dict(signature.bind(*args, **kw).arguments))
            return f
        except JuneError:
            for num in set(plt.get_fignums()) - before:
                plt.close(num)
            raise
    return wrapper


# setup

def _start_style():
    """Set the default style when june.use() hasn't run: matplotlib's own text sizes are names such as "medium"."""
    sizes = ("font.size", "axes.titlesize", "legend.fontsize", "legend.title_fontsize", "xtick.labelsize", "ytick.labelsize")
    if not all(isinstance(mpl.rcParams[k], (int, float)) for k in sizes):
        use()


def use(paper: str = "white", size: float = 9.0, dpi: int = 600, fonts=None, colours: dict | None = None,
        colors: dict | None = None, base: float | None = None, fonts_dir=None) -> None:
    """Set the style for every figure that follows. colours= sets the default palette per kind,
    for example {"categorical": "convocation", "sequential": "sage"}."""
    body = base if base is not None else size
    try:
        body = float(body)
    except (TypeError, ValueError):
        raise JuneError(f"size={body!r}: give the text size in points, for example size=10") from None
    core.use(paper=paper, base=body, fonts_dir=fonts or fonts_dir)
    mpl.rcParams["axes.titlesize"] = body + 3
    global _dpi
    try:
        _dpi = int(dpi)
    except (TypeError, ValueError):
        raise JuneError(f"dpi={dpi!r}: give a number, for example dpi=600") from None
    mpl.rcParams["savefig.dpi"] = _dpi
    _palettes.clear()
    _palettes.update(_DEFAULT_PALETTES)
    chosen = colours if colours is not None else colors
    for kind, pid in (chosen or {}).items():
        k = str(kind).strip().lower()
        if k not in KINDS:
            raise JuneError(f"colours: unknown kind '{kind}'; use {', '.join(KINDS)}")
        if not pid:
            continue
        _check_palette(pid, k)
        _palettes[k] = pid


def _check_palette(pid, kind):
    try:
        found, _ = core._find(pid)
    except KeyError:
        near = difflib.get_close_matches(pid, [n for v in core.names().values() for n in v], n=3)
        hint = f" Did you mean {', '.join(near)}?" if near else ""
        raise JuneError(f"no palette '{pid}'.{hint} See june.list('colours').") from None
    if found != kind:
        raise JuneError(f"'{pid}' is a {found} palette, not {kind}. "
                        f"See june.list('colours', kind='{kind}').")


def list(what: str = "charts", kind: str | None = None):  # noqa: A001
    """Print a catalogue and return its names: "charts", "colours", "legends", "fits", "papers" or "errors"."""
    w = what.strip().lower()
    if w in ("chart", "charts"):
        rows = builtins.list(CHARTS.items())
    elif w in ("colour", "colours", "color", "colors", "palette", "palettes"):
        rows = []
        ids = core.names()
        kinds = [kind.lower()] if kind else builtins.list(ids)
        for k in kinds:
            if k not in ids:
                raise JuneError(f"unknown kind '{kind}'; use {', '.join(ids)}")
            for pid in ids[k]:
                _, p = core._find(pid)
                default = "  (default)" if _palettes.get(k) == pid else ""
                rows.append((pid, f"{k}: {p.get('name', pid)}{default}"))
    elif w in ("legend", "legends"):
        rows = [(k, f"{v[0]}; {v[1]}") for k, v in LEGENDS.items()]
    elif w in ("paper", "papers"):
        rows = builtins.list(core.PAPER.items())
    elif w in ("fit", "fits"):
        rows = builtins.list(FITS.items()) + builtins.list(CORRS.items()) + [
            ("by group", "fit_by_group=True: one line and statistic per colour= group, in its colour")]
    elif w in ("error", "errors"):
        rows = [(k, f"{kind:<11}  {text}") for k, (kind, text) in ERRORS.items()]
    else:
        raise JuneError(f"june.list('{what}'): use 'charts', 'colours', 'legends', 'fits', 'papers' or 'errors'")
    width = max(len(r[0]) for r in rows)
    print("\n".join(f"{name:<{width}}  {text}" for name, text in rows))
    return [r[0] for r in rows]


def colours(name: str, n: int | None = None) -> list[str]:
    """Hex colours for one palette; the same as colors()."""
    return core.colors(name, n)


# the figure

class Figure:
    """A finished chart. plot() shows it, save() checks and writes it; .fig and .ax are matplotlib's."""

    def __init__(self, fig, ax, kind, title=None):
        self.fig, self.ax, self.kind, self.title = fig, ax, kind, title
        self.allow_on_data = ()
        self.shown = False
        self.call = self.key = self.scale = None  # what june.multipanel needs to redraw and share legends
        self.map = None  # set by june.map
        self.extra = []
        # a later june.use in the same cell must not restyle this chart
        self.rc = {k: v for k, v in mpl.rcParams.items() if k.startswith(("savefig.", "font.", "mathtext."))}
        self.dpi = _dpi

    def check(self):
        """The layout problems, as text; an empty list when the chart is clean."""
        return core.check(self.fig, allow_on_data=self.allow_on_data)

    def explain(self, problems):
        return _explain(problems)

    def width_in(self):
        return self.fig.get_figwidth()

    def png(self, dpi):
        import io
        buf = io.BytesIO()
        self.fig.savefig(buf, format="png", dpi=dpi)
        return buf.getvalue()

    def write(self, path, dpi):
        core.save(self.fig, path, dpi=dpi, allow_on_data=self.allow_on_data)

    def plot(self):
        if _in_notebook():
            if not self.shown:
                self._show_inline()
            return self
        problems = self.check()
        if problems:
            print(self.explain(problems))
        plt.show()
        return self

    def save(self, path, dpi: int | None = None):
        problems = self.check()
        if problems:
            raise core.LayoutError(self.explain(problems))
        self.write(path, dpi or _dpi)
        return Path(path).with_suffix(".png")

    def _show_inline(self):
        """Draw at the june.use dpi and show at the figure's size in inches, so it is sharp but not huge."""
        from IPython.display import Image, display
        with mpl.rc_context(self.rc):
            problems = self.check()
            data = self.png(self.dpi)
        display(Image(data=data, width=int(round(self.width_in() * 96))))
        if problems:
            print(self.explain(problems))
        self.shown = True

    def _ipython_display_(self):
        # shown at the end of the cell that made it; naming it in a later cell shows it again
        if self not in _waiting:
            self._show_inline()

    def __repr__(self):
        return f"<june {self.kind}: {self.title or 'untitled'}>"


def _in_notebook():
    try:
        from IPython import get_ipython
    except ImportError:
        return False
    shell = get_ipython()
    return shell is not None and type(shell).__name__ == "ZMQInteractiveShell"


def _made(f):
    """Make f the current figure; in a notebook, show it when the cell ends."""
    global _current
    _current = f
    if not _in_notebook():
        return f
    from IPython import get_ipython
    shell = get_ipython()
    if shell is None:
        f._show_inline()
        return f
    if _show_waiting not in shell.events.callbacks["post_execute"]:
        shell.events.register("post_execute", _show_waiting)
    _waiting.append(f)
    return f


def _show_waiting():
    ready = _waiting[:]
    _waiting.clear()
    for f in ready:
        if not f.shown:
            f._show_inline()


def plot(fig=None):
    """Show the current figure (or the one given)."""
    f = fig or _current
    if f is None:
        raise JuneError("nothing to plot yet; make a chart first, for example june.bar(df, x=..., y=...)")
    return f.plot()


def save(*args, **kw):
    """june.save("name.png") saves the current figure. june.save(fig, "name.png") also works, for a
    june figure or a matplotlib figure."""
    if args and isinstance(args[0], _MplFigure):
        return core.save(*args, **kw)
    if args and isinstance(args[0], Figure):
        return args[0].save(*args[1:], **kw)
    if _current is None:
        raise JuneError("nothing to save yet; make a chart first, for example june.bar(df, x=..., y=...)")
    return _current.save(*args, **kw)


def _explain(problems):
    hints = []
    text = " ".join(problems)
    if "runs off the figure edge" in text:
        hints.append("something is too wide or tall for the figure: shorten a label or title, or pass a larger width=")
    if "legend" in text and ("sits on data" in text or "touches" in text):
        hints.append("the legend has no clear space: try legend='inline', a shorter legend_title, or legend=None")
    if "tick" in text and "touches" in text:
        hints.append("axis labels collide: try orient='h' for long category names, or a larger width=")
    if "sits on data" in text and "legend" not in text:
        hints.append("text or a map element is over the data: move it, or leave it out")
    if not hints:
        hints.append("elements are too close: try a larger width= or height=")
    lines = [f"the layout has {len(problems)} problem(s):"] + [f"  - {p}" for p in problems]
    lines += ["Try:"] + [f"  - {h}" for h in hints]
    return "\n".join(lines)


# data helpers

def _frame(data):
    import pandas as pd
    if not isinstance(data, (pd.DataFrame, dict)):
        raise JuneError("data must be a pandas DataFrame or a dict of columns, for example {'x': [...], 'y': [...]}")
    df = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    if not len(df):
        raise JuneError("the data has no rows")
    return df


def _col(df, name, role):
    if name is None:
        return None
    if not isinstance(name, str):
        raise JuneError(f"{role}= takes a column name as text, for example {role}=\"canopy\", not the column itself")
    if name not in df.columns:
        cols = [str(c) for c in df.columns]
        near = difflib.get_close_matches(name, cols, n=1)
        hint = f" Did you mean '{near[0]}'?" if near else ""
        raise JuneError(f"no column '{name}' in the data.{hint} The columns are: {', '.join(cols)}")
    return name


def _numeric(df, name, role, finite=True):
    import pandas as pd
    if not pd.api.types.is_numeric_dtype(df[name]):
        raise JuneError(f"{role}='{name}' must hold numbers, but it holds {df[name].dtype} values")
    if finite and np.isinf(df[name].to_numpy(dtype=float, na_value=np.nan)).any():
        raise JuneError(f"{role}='{name}' holds infinite values, often from a division by zero; replace them or leave those rows out")


_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")


def _date_of(text):
    """The date a text stands for, in UTC, or None. The same forms as dateOf in js/src/read.mjs."""
    t = text.strip()
    m = re.fullmatch(r"(\d{4})([-/])(\d{1,2})\2(\d{1,2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?", t)
    if m:
        y, _, mo, d, h, mi, s, zone = m.groups()
        away = 0 if zone in (None, "Z") else int(zone[0] + "1") * (int(zone[1:3]) * 60 + int(zone[-2:]))
        parts = (y, mo, d, h or 0, mi or 0, s or 0)
    else:
        away = 0
        if m := re.fullmatch(r"(\d{4})-(\d{2})", t):
            parts = (m[1], m[2], 1)
        elif m := re.fullmatch(r"(?:(\d{1,2}) )?([A-Za-z]{3,9})\.? (?:(\d{1,2}), ?)?(\d{4})", t):
            name = m[2].lower()
            full = [k for k in range(1, 13) if name in (_MONTHS[k - 1], _MONTHS[k - 1][:3], "sept" if k == 9 else None)]
            if not full or m[1] and m[3]:
                return None
            parts = (m[4], full[0], m[1] or m[3] or 1)
        else:
            return None
    try:
        return datetime.datetime(*map(int, parts)) - datetime.timedelta(minutes=away)
    except ValueError:
        return None


def _dated(df, name):
    """The data with a column of dates written as text turned into dates, and whether the column holds dates."""
    import pandas as pd
    col = df[name]
    if pd.api.types.is_datetime64_any_dtype(col):
        return df, True
    if pd.api.types.infer_dtype(col, skipna=True) in ("date", "datetime"):
        return df.assign(**{name: pd.to_datetime(col)}), True
    texts = [*col.dropna().unique()]
    if not texts or not all(isinstance(v, str) for v in texts):
        return df, False
    if all(re.fullmatch(r"\s*\d{1,2}([/.-])\d{1,2}\1(\d{2}|\d{4})\s*", v) for v in texts):
        raise JuneError(f"'{name}' holds dates such as '{texts[0]}', which don't say whether the day or the month comes first. Convert the "
                        f"column, for example with pd.to_datetime(df['{name}'], format='%d/%m/%Y')")
    # 2010-11, 2011-12 are seasons, not months
    if all(re.fullmatch(r"\d{4}-\d{2}", v) and int(v[5:]) == (int(v[:4]) + 1) % 100 for v in texts):
        return df, False
    dates = {v: _date_of(v) for v in texts}
    if None in dates.values():
        return df, False
    return df.assign(**{name: pd.to_datetime(col.map(dates))}), True


def _filled(df, *names):
    """The rows with a value in every named column."""
    d = df.dropna(subset=builtins.list(names))
    if len(d):
        return d
    for name in names:
        if df[name].isna().all():
            raise JuneError(f"every value of '{name}' is missing")
    raise JuneError(f"no row has a value in all of {', '.join(names)}")


def _orient(o):
    if o is None:
        return None
    k = str(o).strip().lower()
    if k in ("v", "ver", "vert", "vertical"):
        return "v"
    if k in ("h", "hor", "horiz", "horizontal"):
        return "h"
    raise JuneError(f"orient='{o}': use 'v' (vertical) or 'h' (horizontal)")


def _group_arg(colour, color, group):
    given = [g for g in (colour, color, group) if g is not None]
    if len(set(given)) > 1:
        raise JuneError("give the grouping column once, as colour= (or color=, or group=)")
    return given[0] if given else None


def _levels(series, order):
    present = builtins.list(dict.fromkeys(series.dropna().tolist()))
    if order is None and series.dtype.kind in "iuf":
        present = sorted(present)
    if order is None:
        return present
    missing = [v for v in present if v not in order]
    if missing:
        raise JuneError(f"order= leaves out {', '.join(map(str, missing))}; list every category")
    return [v for v in order if v in present]


def _cat_colours(levels, palette, used=0):
    """One colour per level: a palette id, a list of hexes, or a dict pinning entities to colours. The default
    palette starts after its first `used` colours, and goes round when it runs out."""
    if isinstance(palette, dict):
        rest = [c for c in core.colors(_palettes["categorical"]) if c not in palette.values()]
        out, i = {}, 0
        for lv in levels:
            if lv in palette:
                out[lv] = palette[lv]
            else:
                out[lv] = rest[i % len(rest)]
                i += 1
        return out
    if isinstance(palette, (builtins.list, tuple)):
        cols = builtins.list(palette)
    else:
        pid = palette or _palettes["categorical"]
        kind, _ = core._find(pid) if _known(pid) else (None, None)
        if kind is None:
            _check_palette(pid, "categorical")
        cols = core.colors(pid) if kind == "categorical" else core.colors(pid, max(3, len(levels)))
    if len(levels) > len(cols):
        raise JuneError(f"{len(levels)} groups but the palette has {len(cols)} colours; "
                        "group fewer categories, or pass palette= with more colours")
    k = used % len(cols) if palette is None else 0
    return dict(zip(levels, cols[k:] + cols[:k]))


def _known(pid):
    try:
        core._find(pid)
        return True
    except KeyError:
        return False


def _ramp_id(palette, kind):
    if palette is None:
        return _palettes[kind]
    if isinstance(palette, str):
        _check_palette(palette, kind)
        return palette
    raise JuneError(f"palette= must be a {kind} palette id here, for example '{_palettes[kind]}'")


def _spread(values, how):
    """Spread of a group of rows: 'sd', 'se' or 'ci' (95 %, t distribution)."""
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < 2:
        return np.nan
    sd = v.std(ddof=1)
    if how == "sd":
        return sd
    se = sd / math.sqrt(n)
    if how == "se":
        return se
    if how == "ci":
        return se * _t975(n - 1)
    raise JuneError(f"'{how}' is not a spread; use 'sd', 'se' or 'ci', or a column name")


def _t975(dof):
    try:
        from scipy.stats import t
        return float(t.ppf(0.975, dof))
    except ImportError:
        return 1.96


def _summarise(df, keys, y, stat, error, role="error"):
    """One row per key combination: the statistic of y, and its spread when error is 'sd', 'se' or 'ci'."""
    stats = {"mean": "mean", "median": "median", "sum": "sum", "count": "count"}
    if stat not in stats:
        raise JuneError(f"stat='{stat}': use 'mean', 'median', 'sum' or 'count'")
    if error in ("sd", "se", "ci") and stat in ("count", "sum"):
        raise JuneError(f"{role}='{error}' is the spread of the values around their mean, which says nothing "
                        f"about a {stat}; drop {role}=, or use stat='mean' or 'median'")
    g = df.groupby(keys, sort=False, dropna=True)[y]
    total = g.sum(min_count=1) if stat == "sum" else g.agg(stats[stat])  # pandas sums nothing to 0
    out = total.rename("value").to_frame()
    if error in ("sd", "se", "ci"):
        out["err"] = g.agg(lambda s: _spread(s, error))
        if g.count().max() < 2:
            hint = f" To use the column '{error}', give it another name, such as 'spread'." if error in df.columns else ""
            raise JuneError(f"{role}='{error}' is calculated from several rows for each {' and '.join(keys)}, but there is only "
                            f"one of each. Use a column of spreads instead, or drop {role}=.{hint}")
    return out.reset_index()


# axes and text

class _Numbers(Formatter):
    """Thousands separators, a true minus sign, and only the decimals the tick step needs."""

    def __init__(self, fmt=None, plain=False):
        self.fmt, self.plain = fmt, plain

    def __call__(self, x, pos=None):
        if self.fmt:
            return self.fmt.format(x).replace("-", "−")
        locs = [v for v in getattr(self, "locs", []) if np.isfinite(v)] or [x]
        d = next((k for k in range(7) if all(abs(v * 10 ** k - round(v * 10 ** k)) < 1e-6 for v in locs)), 6)
        if abs(x) < 10 ** -(d + 2):
            x = 0.0
        s = f"{x:.{d}f}" if self.plain else f"{x:,.{d}f}"
        return s.replace("-", "−")


def _ink():
    """Text and line ink for the current paper: near-black on white or cream, light on dark."""
    return mpl.rcParams["text.color"]


def _axis_title(given, column):
    """An axis title: "auto" uses the column name; None or "" leaves the axis untitled."""
    if isinstance(given, str) and given.strip().lower() == "auto":
        return column
    return given or ""


def _label(text, unit):
    if not unit:
        return text or ""
    u = str(unit)
    for ch in "\\{}$%#&_":
        u = u.replace(ch, "\\" + ch)
    u = u.replace("^", "").replace("~", "").replace(" ", r"\ ")
    head = f"{text}, " if text else ""
    return head + r"$\mathit{" + u + "}$"


def _grid(ax, x_value=True, y_value=True):
    """No tick marks; major and minor grid both ways; fainter lines where the axis carries no value."""
    ax.tick_params(which="both", length=0)
    for axis, valued in ((ax.xaxis, x_value), (ax.yaxis, y_value)):
        axis.set_minor_locator(AutoMinorLocator(2))
        a = 1.0 if valued else 0.45
        name = "x" if axis is ax.xaxis else "y"
        ax.grid(which="major", axis=name, lw=0.5, alpha=a)
        ax.grid(which="minor", axis=name, lw=0.3, alpha=0.7 * a)
    ax.set_axisbelow(True)


def _nice_limits(lo, hi, zero=False, nbins=6):
    if zero:
        lo, hi = min(0.0, lo), max(0.0, hi)
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    ticks = MaxNLocator(nbins=nbins, steps=[1, 2, 2.5, 5, 10]).tick_values(lo, hi)
    return float(ticks[ticks <= lo + 1e-12].max()), float(ticks[ticks >= hi - 1e-12].min())


def _bar_limits(lo, hi):
    """Round limits from zero; when the longest bar would end on the limit, add one minor cell."""
    a, b = _nice_limits(lo, hi, zero=True)
    step = float(np.diff(MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(a, b))[0])
    room = 0.03 * (b - a)
    if hi > 0 and b - hi < room:
        b += step / 2
    if lo < 0 and lo - a < room:
        a -= step / 2
    return a, b


def _roomy(lo, hi, zero=False):
    """Round limits with a little room, so points on the extreme values are not cut in half."""
    pad = 0.015 * (hi - lo)
    return _nice_limits(lo - pad, hi + pad, zero=zero)


def _grid_ends(axis, lo, hi, integer=False):
    """Set an x range that starts and ends on a grid line, one whole minor cell beyond the data, so the
    first and last cells are full squares and the corner tick labels stay apart. Returns the limits."""
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    ticks = MaxNLocator(nbins=7, steps=[1, 2, 2.5, 5, 10], integer=integer).tick_values(lo, hi)
    step = float(ticks[1] - ticks[0]) if len(ticks) > 1 else 1.0
    half = step / 2
    # the left end is a minor-only line (an odd number of half steps), so no labelled tick sits in the
    # corner beside the y labels; the right end may be any grid line
    k = math.floor((lo - 0.1 * half) / half + 1e-9)
    k -= 1 if k % 2 == 0 else 0
    m = math.ceil((hi + 0.1 * half) / half - 1e-9)
    axis.set_major_locator(mpl.ticker.MultipleLocator(step))
    return k * half, m * half


def _is_years(values):
    v = np.asarray(values)
    return v.dtype.kind in "iu" and len(v) and v.min() >= 1000 and v.max() <= 2999


def _figure(width, height, default_ratio=0.6):
    w = WIDTHS.get(width, width) if isinstance(width, str) else float(width)
    if isinstance(width, str) and width not in WIDTHS:
        raise JuneError(f"width='{width}': use 'full', 'half', or a number of inches")
    h = float(height) if height else max(2.4, w * default_ratio)
    fig, ax = plt.subplots(figsize=(w, h))
    if _panel:
        _panel["asked"] = h
    return fig, ax


def _text_box(s, fig, size):
    t = fig.text(0, 0, s, fontsize=size)
    fig.canvas.draw()
    box = t.get_window_extent()
    t.remove()
    return box


def _text_px(s, fig):
    return _text_box(s, fig, mpl.rcParams["xtick.labelsize"]).width


def _text_in(s, size, italic=False):
    """Width in inches of a string at a font size, as it will be drawn."""
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    if not s:
        return 0.0
    props = FontProperties(family=core.ITALIC, style="italic", size=size) if italic else \
        FontProperties(family=mpl.rcParams["font.serif"], size=size)
    return TextPath((0, 0), s, prop=props).get_extents().width / 72


def _mpl_at_least(major, minor):
    v = tuple(int(p) for p in mpl.__version__.split(".")[:2])
    return v >= (major, minor)


def _layout(fig):
    fig.tight_layout(pad=0.5)
    if _panel:
        (left, right, top, bottom), sp = _panel["margins"], fig.subplotpars
        fw, fh = fig.get_size_inches()
        fig.subplots_adjust(left=sp.left + left / fw, right=sp.right - right / fw, top=sp.top - top / fh,
                            bottom=sp.bottom + bottom / fh)


# legends: named styles, each with its own place

STYLES = {
    "inline": "inline key: one row under the title, symbols that match the marks",
    "direct": "direct labels: each line named at its end, in ink, beside a dot of its colour",
    "keybox": "key box: square keys in a hairline frame, in one row if it fits, in empty space",
    "plate": "plate: double hairline frame, italic title, outlined keys, in empty space",
    "classbar": "class bar: equal-width classes in a flat bar under the chart",
    "ladder": "ladder: touching vertical steps beside the chart, labels on the boundaries",
    "colourbar": "hairline colourbar: thin continuous bar with an italic title, under the chart",
    "ruler": "ruler: continuous graduated scale with a pointer at the mean, under the chart",
    "histogram": "histogram legend: counts above the classes, under the chart",
    "dotstrip": "dot strip: one dot per value above classes drawn to scale, under the chart",
    "wedge": "wedge: steps that grow taller with the value, under the chart",
    "ledger": "ledger: key, range and count in a ruled table beside the chart",
    "polarity": "polarity bar: diverging classes with a heavy centre tick, under the chart",
    "sigma": "sigma ladder: diverging steps in standard deviations, beside the chart",
    "circles": "nested circles: proportional symbols on one baseline, values on hairline leaders",
    "lines": "graduated lines: line widths with a value beside each",
    "bisquare": "bivariate square: 3 x 3 classes of two variables",
    "bidiamond": "bivariate diamond: the bivariate square on its corner",
}
_ALIASES = {"inlinekey": "inline", "directlabels": "direct", "box": "keybox", "classes": "classbar",
            "nestedcircles": "circles", "colorbar": "colourbar", "hairlinecolourbar": "colourbar",
            "hairlinecolorbar": "colourbar", "histogramlegend": "histogram", "polaritybar": "polarity",
            "sigmaladder": "sigma", "graduatedlines": "lines", "bivariatesquare": "bisquare", "square": "bisquare",
            "bivariatediamond": "bidiamond", "diamond": "bidiamond"}
SMOOTH = ("colourbar", "ruler")
CLASSED = ("classbar", "ladder", *SMOOTH, "histogram", "dotstrip", "wedge", "ledger")
DIVERGING = ("polarity", "sigma")
BESIDE = ("ladder", "ledger", "sigma")


def _legend_choice(legend, default, allowed):
    if legend is None or legend is False:
        return None
    if legend is True or str(legend).lower() == "auto":
        return default
    k = "".join(ch for ch in str(legend).lower() if ch.isalnum())
    k = _ALIASES.get(k, k)
    if k in DIVERGING and "classbar" in allowed and k not in allowed:
        raise JuneError(f"legend='{legend}' needs values around a centre, set with center= on june.heatmap or "
                        "june.map, for example center=0")
    if k not in allowed:
        raise JuneError(f"legend='{legend}' doesn't fit this chart; use one of: "
                        f"{', '.join(repr(a) for a in allowed)}, or None")
    return k


def _placed_title(title):
    """legend_title= as (text, place): "pod" is centred, ("pod", "left") goes left."""
    if not isinstance(title, (tuple, builtins.list)):
        return title, "center"
    if len(title) != 2 or title[1] not in ("left", "center", "right"):
        raise JuneError(f"legend_title={title!r}: give the text, or (text, place) with 'left', 'center' or 'right'")
    return title[0], title[1]


def _bar_title(title):
    if isinstance(title, (tuple, builtins.list)):
        raise JuneError("legend_title=(text, place) is for legends of groups (inline, keybox, plate); this legend's "
                        "title stays in its place, so give the text alone")
    return title


def _handles(cmap, symbol, style):
    """Legend symbols that match the marks: square, line, dot, or line with a dot."""
    paper = mpl.rcParams["axes.facecolor"]
    out = []
    for c in cmap.values():
        if symbol == "square":
            edge = dict(edgecolor=_ink(), linewidth=0.5) if style == "plate" else dict(edgecolor="none")
            out.append(Patch(facecolor=c, **edge))
        elif symbol == "line":
            out.append(Line2D([], [], color=c, lw=2))
        elif symbol == "dot":
            out.append(Line2D([], [], ls="", marker="o", ms=6, color=c, mew=0))
        else:
            out.append(Line2D([], [], color=c, lw=2, marker="o", ms=5.5, mfc=c, mec=paper, mew=1))
    return out, [str(k) for k in cmap]


def _legend_kw(style, symbol, n):
    kw = dict(alignment="center")
    if symbol == "square":
        kw.update(handlelength=2.0, handleheight=1.1) if style == "plate" else kw.update(handlelength=1.0,
                                                                                          handleheight=1.0)
    if style == "keybox":
        kw.update(frameon=True, ncol=2 if n > 3 else 1, borderpad=0.8, columnspacing=1.6)
    elif style == "plate":
        kw.update(frameon=True, ncol=2 if n > 3 else 1, borderpad=1.1, columnspacing=1.6,
                  title_fontproperties={"family": core.ITALIC, "style": "italic",
                                        "size": mpl.rcParams["legend.title_fontsize"] + 1})
    return kw


def _frame_legend(leg, style):
    if style not in ("keybox", "plate"):
        return
    fr = leg.get_frame()
    fr.set_boxstyle("square", pad=0)
    fr.set_facecolor(mpl.rcParams["axes.facecolor"])
    fr.set_alpha(1)
    if style == "keybox":
        fr.set_edgecolor(core.RULE)
        fr.set_linewidth(0.8)
    else:
        fr.set_edgecolor(_ink())
        fr.set_linewidth(1.0)


def _keep_legends(ax):
    """Hold on to the legend already on ax: ax.legend() drops the one before."""
    old = ax.get_legend()
    if old:
        ax.legend_ = None
        ax.add_artist(old)
        old.set_clip_on(False)


def _inline(fig, ax, handles, labels, title, symbol, align="center"):
    """The juneplot legend: one centred row between the title and the chart, above any row already there."""
    _keep_legends(ax)
    fig.canvas.draw()
    under = max([(leg.get_window_extent().y1 - ax.bbox.y1) * 72 / fig.dpi for leg in core._legends(ax)
                 if not hasattr(leg, "june_box")], default=0)
    kw = dict(loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, alignment=align,
              borderaxespad=0.6 + under / mpl.rcParams["legend.fontsize"], columnspacing=2.2, handlelength=1.8 if symbol in ("linedot", "line") else 1.0, handleheight=1.0)
    ncol = len(handles)
    while True:
        leg = ax.legend(handles, labels, title=title, ncol=ncol, **kw)
        fig.canvas.draw()
        if leg.get_window_extent().width <= ax.bbox.width or ncol == 1:
            break
        leg.remove()
        ncol = math.ceil(ncol / 2) if ncol > 2 else 1
    rise = under + leg.get_window_extent().height * 72 / fig.dpi
    pad = mpl.rcParams["axes.titlepad"] + rise + 4
    ax.set_title(ax.get_title(), pad=pad)
    _layout(fig)
    if ax.get_title():
        # title descenders dip below its pad, so measure the real gap
        fig.canvas.draw()
        gap = (ax.title.get_window_extent().y0 - leg.get_window_extent().y1) * 72 / fig.dpi
        if gap < 6:
            ax.set_title(ax.get_title(), pad=pad + 6 - gap)
            _layout(fig)
    return leg


def _inside(fig, ax, handles, labels, title, style, symbol, align="center"):
    """A framed legend in empty space inside the chart, or under it when there is none."""
    _keep_legends(ax)
    kw = {**_legend_kw(style, symbol, len(handles)), "alignment": align}
    shapes = []  # one row first (shallow, so a band for it is thin), then the folded columns
    for ncol in dict.fromkeys([len(handles), kw.get("ncol", 1)]):
        leg = ax.legend(handles, labels, title=title, loc="upper left", **{**kw, "ncol": ncol})
        _frame_legend(leg, style)
        fig.canvas.draw()
        shapes.append((ncol, leg.get_window_extent()))
        leg.remove()
    spot = None
    for ncol, bb in shapes:
        spot = _corner(ax, bb.width, bb.height)
        if spot:
            break
    if not spot:
        for ncol, bb in shapes:
            spot = _room_for(ax, bb.width, bb.height)
            if spot:
                break
    kw["ncol"] = ncol
    w, h = bb.width / ax.bbox.width, bb.height / ax.bbox.height
    if spot:
        leg = ax.legend(handles, labels, title=title, loc="lower left", bbox_to_anchor=(spot[0], spot[1], w, h),
                        bbox_transform=ax.transAxes, borderaxespad=0, **kw)
        leg.june_box = (spot[0], spot[1], w, h)
    else:
        left, right, bottom = fig.subplotpars.left, fig.subplotpars.right, fig.subplotpars.bottom
        pad = 4 / 72 / fig.get_figheight()
        kw["ncol"] = len(handles)
        leg = fig.legend(handles, labels, title=title, loc="lower center",
                         bbox_to_anchor=(0.5 * (left + right), pad), **kw)
        fig.canvas.draw()
        fig.subplots_adjust(bottom=bottom + leg.get_window_extent().height / fig.bbox.height + 3 * pad)
    _frame_legend(leg, style)
    return leg


def _clear_pt():
    """Empty space kept around a legend: one line of legend text, and never under 6 pt."""
    return max(6.0, float(mpl.rcParams["legend.fontsize"]))


CORNERS = ("upper right", "upper left", "lower right", "lower left")
# side: (axis, index of the limit drawn on that side, corners against it)
SIDES = {"top": ("y", 1, ("upper right", "upper left")),
         "right": ("x", 1, ("upper right", "lower right")),
         "bottom": ("y", 0, ("lower right", "lower left")),
         "left": ("x", 0, ("upper left", "lower left"))}


def _least_room(ax, w_px, h_px):
    """For a map: the corner where a w x h px box has to move out of the axes the least, and how far, in px."""
    fig = ax.figure
    base = [a for a in ax.get_children() if a.get_gid() == "juneplot-base"]
    for a in base:
        a.set_gid(None)
    mask = core.data_mask(fig, ax).copy()
    for a in base:
        a.set_gid("juneplot-base")
    fig.canvas.draw()
    p, bar = ax.get_position(), getattr(ax, "june_bar", None)
    under = any(a is not ax and a is not bar and a.get_label() == "juneplot-legend" and a.get_position().y1 <= p.y0 for a in fig.axes)
    for _, b, kind in core._elements(fig, fig.canvas.get_renderer()):
        if kind == "box" and b.overlaps(ax.bbox):
            mask[max(0, int(b.y0)):int(b.y1) + 1, max(0, int(b.x0)):int(b.x1) + 1] = True
    c, b = _clear_pt() * fig.dpi / 72, ax.bbox
    best = None
    for corner in CORNERS[:2] if under else CORNERS:
        x0 = b.x1 - 2 * c - w_px if "right" in corner else b.x0
        rows = np.flatnonzero(mask[int(b.y0):int(b.y1), max(0, int(x0)):int(x0 + w_px + 2 * c) + 1].any(axis=1))
        if not len(rows):
            continue
        need = h_px + 2 * c
        extra = need - (b.height - rows[-1] if "upper" in corner else rows[0]) + 5
        # the left is the scale bar's side, so a key goes there only when that saves most of its height
        cost = extra + (0.7 * h_px if "left" in corner else 0)
        if best is None or cost < best[2] - 1:
            best = corner, extra, cost
    return best


def _corner(ax, w_px, h_px, corners=CORNERS):
    """Axes-fraction lower-left corner of a w x h px box in the first empty corner, with _clear_pt() of
    space between it and the data, the axes edge and any legend already placed. None if all are taken."""
    fig = ax.figure
    base = [a for a in ax.get_children() if a.get_gid() == "juneplot-base"]
    if base and corners == CORNERS:
        # a corner clear of the grey base comes first
        for a in base:
            a.set_gid(None)
        spot = _corner(ax, w_px, h_px)
        for a in base:
            a.set_gid("juneplot-base")
        if spot:
            return spot
    mask = core.data_mask(fig, ax).copy()
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    for _, b, kind in core._elements(fig, r):
        if kind == "box" and b.overlaps(ax.bbox):
            mask[max(0, int(b.y0)):int(b.y1) + 1, max(0, int(b.x0)):int(b.x1) + 1] = True
    c = _clear_pt() * fig.dpi / 72
    bb = ax.bbox
    if w_px + 2 * c > bb.width or h_px + 2 * c > bb.height:
        return None
    spots = {"upper right": (bb.x1 - c - w_px, bb.y1 - c - h_px), "upper left": (bb.x0 + c, bb.y1 - c - h_px),
             "lower right": (bb.x1 - c - w_px, bb.y0 + c), "lower left": (bb.x0 + c, bb.y0 + c)}
    for k in corners:
        x0, y0 = spots[k]
        sub = mask[max(0, int(y0 - c)):int(y0 + h_px + c) + 1, max(0, int(x0 - c)):int(x0 + w_px + c) + 1]
        if sub.size and not sub.any():
            return ((x0 - bb.x0) / bb.width, (y0 - bb.y0) / bb.height)
    return None


def _room_for(ax, w_px, h_px):
    """Where a w x h px legend goes inside the axes. An empty corner first; otherwise open an empty band
    for it at the top, the right, the left or the bottom, in that order. A band at the top or bottom makes
    the figure taller, so the marks keep their size. The sides only open on a category axis, so a value
    axis never shows values the data doesn't reach, and a limit at zero stays put, so bars still start
    at zero. None when nothing works; the caller puts the legend below the chart."""
    spot = _corner(ax, w_px, h_px)
    if spot:
        return spot
    fig = ax.figure
    c = _clear_pt() * fig.dpi / 72
    least = None
    if ax.get_label() == "june-map":
        least = _least_room(ax, w_px, h_px)
        _stop_at_view(ax)
    for side in (("top" if "upper" in least[0] else "bottom",) if least else ("top", "right", "left", "bottom")):
        axis_name, i, corners = SIDES[side]
        corners = (least[0],) if least else corners
        axis = ax.xaxis if axis_name == "x" else ax.yaxis
        get, set_ = (ax.get_xlim, ax.set_xlim) if axis_name == "x" else (ax.get_ylim, ax.set_ylim)
        lim = builtins.list(get())
        if lim[i] == 0:
            continue
        saved = (tuple(lim), fig.get_figheight(), [a.get_position() for a in fig.axes],
                 axis.get_major_locator(), axis.get_minor_locator())
        spine = ax.spines["left" if axis_name == "y" else "bottom"]
        ends = sorted(spine.get_bounds() or saved[0])  # excludes earlier bands
        _freeze_ticks(axis, lim)
        if axis_name == "y":
            band = max(least[1], 1) / fig.dpi if least else (h_px + 3 * c) / fig.dpi
            step = (lim[1] - lim[0]) * band * fig.dpi / ax.bbox.height
            _taller(fig, ax, band)
        else:
            if not isinstance(axis.get_major_formatter(), mpl.ticker.FixedFormatter):
                _restore(fig, ax, set_, axis, saved)
                continue
            share = (w_px + 3 * c) / ax.bbox.width
            if share >= 0.5:
                _restore(fig, ax, set_, axis, saved)
                continue
            step = (lim[1] - lim[0]) * share / (1 - share)
        lim[i] += step if i == 1 else -step
        set_(*lim)
        spot = _corner(ax, w_px, h_px, corners)
        if spot:
            spine.set_bounds(*ends)
            _cut_grid(ax, axis_name, *ends)
            up = band * fig.dpi / ax.bbox.height if side == "bottom" else 0
            if up:
                # the map moved up in its axes, and what was placed on it goes with it
                for a in fig.axes:
                    q = a.get_position()
                    if a is not ax and q.y0 < ax.get_position().y1:
                        a.set_position([q.x0, q.y0 + band / fig.get_figheight(), q.width, q.height])
            for leg in core._legends(ax) if side in ("top", "bottom") else ():
                if hasattr(leg, "june_box"):
                    # keep a legend placed earlier where it was
                    x, y, w, h = leg.june_box
                    r = 1 - band * fig.dpi / ax.bbox.height
                    leg.june_box = (x, y * r + up, w, h * r)
                    leg.set_bbox_to_anchor(leg.june_box, ax.transAxes)
            return spot
        _restore(fig, ax, set_, axis, saved)
    return None


def _stop_at_view(ax):
    """Cut a map at its present limits, so a band opened beside it doesn't show more of the map."""
    if getattr(ax, "june_stopped", False):
        return
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    ax.june_stopped = (x0, y0, x1, y1)
    view = Rectangle((x0, y0), x1 - x0, y1 - y0, transform=ax.transData)
    for a in (*ax.collections, *ax.images):
        a.set_clip_path(view)


def _freeze_ticks(axis, lim):
    """Keep ticks and grid lines inside the current limits, so a band opened for a legend stays empty."""
    lo, hi = min(lim), max(lim)
    keep = lambda locs: [t for t in locs if lo - 1e-9 <= t <= hi + 1e-9]  # noqa: E731
    axis.set_major_locator(mpl.ticker.FixedLocator(keep(axis.get_majorticklocs())))
    axis.set_minor_locator(mpl.ticker.FixedLocator(keep(axis.get_minorticklocs())))


def _cut_grid(ax, axis_name, lo, hi):
    """End the grid lines that cross axis_name at lo and hi, in its data units."""
    if axis_name == "y":
        crossing, box = ax.xaxis, Rectangle((0, lo), 1, hi - lo, transform=ax.get_yaxis_transform())
    else:
        crossing, box = ax.yaxis, Rectangle((lo, 0), hi - lo, 1, transform=ax.get_xaxis_transform())
    for tick in crossing.get_major_ticks() + crossing.get_minor_ticks():
        tick.gridline.set_clip_path(box)


def _taller(fig, ax, band):
    """Make the figure `band` inches taller and give all of it to ax, keeping everything else where it
    was relative to the chart: what sits below the axes stays put, what sits above moves up."""
    w, h = fig.get_figwidth(), fig.get_figheight()
    top = ax.get_position().y1 * h
    boxes = [(a, a.get_position()) for a in fig.axes]
    fig.set_figheight(h + band)
    for a, p in boxes:
        y0, ht = p.y0 * h, p.height * h
        if a is ax:
            ht += band
        elif y0 >= top - 1e-6:
            y0 += band
        a.set_position([p.x0, y0 / (h + band), p.width, ht / (h + band)])


def _restore(fig, ax, set_, axis, saved):
    lim, height, positions, major, minor = saved
    fig.set_figheight(height)
    for a, p in zip(fig.axes, positions):
        a.set_position(p)
    axis.set_major_locator(major)
    axis.set_minor_locator(minor)
    set_(*lim)


def _plate_inner(fig, ax, leg):
    """The plate's second, finer frame, just inside the first. Its gid keeps the layout check from
    reading it as data."""
    fig.canvas.draw()
    bb = leg.get_window_extent()
    inset = 3 * fig.dpi / 72
    x0, y0 = fig.transFigure.inverted().transform((bb.x0 + inset, bb.y0 + inset))
    x1, y1 = fig.transFigure.inverted().transform((bb.x1 - inset, bb.y1 - inset))
    inner = Rectangle((x0, y0), x1 - x0, y1 - y0, transform=fig.transFigure, fill=False, clip_on=False,
                      edgecolor=_ink(), linewidth=0.4, zorder=leg.get_zorder() + 1)
    inner.set_gid("juneplot-legend-frame")
    ax.add_patch(inner)


def _class_bar(fig, ax, cm, norm, title, fmt):
    """Reserve a band under the chart and draw a flat class bar in it."""
    left, right, bottom = fig.subplotpars.left, fig.subplotpars.right, fig.subplotpars.bottom
    fh = fig.get_figheight()
    # sized from the type so labels and title fit at any size=
    labels = mpl.rcParams["legend.fontsize"] * 1.4 / 72
    head = mpl.rcParams["legend.title_fontsize"] * 1.5 / 72
    y0 = 0.06 + labels + 0.04
    fig.subplots_adjust(bottom=bottom + (y0 + 0.11 + head + 0.12) / fh)
    rect = [left, y0 / fh, min(0.45, right - left), 0.11 / fh]
    cax = core.class_bar(fig, rect, cm, norm, title or "", fmt=fmt)
    texts = [t.get_text() for t in cax.get_xticklabels()]
    if texts:
        # in a narrow bar, keep every second or third label
        each = 72 * rect[2] * fig.get_figwidth() / (len(texts) + 1)
        wide = 72 * max(_text_in(t, mpl.rcParams["legend.fontsize"]) for t in texts) + 3
        every = math.ceil(wide / each - 1e-9)
        cax.set_xticks(cax.get_xticks(), [t if i % every == 0 else "" for i, t in enumerate(texts)])
    return cax


def _ladder(fig, ax, cm, norm, title, fmt):
    """Touching vertical steps beside the chart, boundaries labelled, 'higher' and 'lower' in italic."""
    edges = norm.boundaries
    n = len(edges) - 1
    fw, fh = fig.get_figwidth(), fig.get_figheight()
    fs, tfs = mpl.rcParams["legend.fontsize"], mpl.rcParams["legend.title_fontsize"]
    longest = max([_text_in(fmt.format(e).replace("-", "−"), fs) for e in edges[1:-1]] + [0])
    # gap and steps, then the labels or the title, whichever is wider
    words = 0.18 * 0.35 + _text_in("higher", fs, italic=True)
    band = 0.2 + max(0.18 + max(longest + 6 / 72, words), _text_in(title or "", tfs)) + 0.08
    sp = fig.subplotpars
    fig.subplots_adjust(right=sp.right - band / fw)
    step = 0.17
    h = min(n * step, (sp.top - sp.bottom) * fh - 0.5)
    rect = [fig.subplotpars.right + 0.2 / fw, sp.bottom + ((sp.top - sp.bottom) * fh - h) / 2 / fh,
            0.18 / fw, h / fh]
    cax = fig.add_axes(rect)
    cax.set_label("juneplot-legend")
    cols = cm.colors if hasattr(cm, "colors") else [cm(i / max(1, n - 1)) for i in range(n)]
    for i in range(n):
        cax.add_patch(Rectangle((0, i), 1, 1, color=cols[i], lw=0))
    cax.set_xlim(0, 1)
    cax.set_ylim(0, n)
    cax.set_xticks([])
    cax.yaxis.tick_right()
    cax.set_yticks(range(1, n), [fmt.format(e).replace("-", "−") for e in edges[1:-1]],
                   fontsize=mpl.rcParams["legend.fontsize"])
    cax.tick_params(axis="y", length=3, width=0.5, pad=3, colors=core.MUTED)
    cax.grid(False)
    for spine in cax.spines.values():
        spine.set_visible(False)
    fs = mpl.rcParams["legend.fontsize"]
    cax.text(1.35, n, "higher", transform=cax.transData, va="bottom", ha="left", fontsize=fs, color=core.MUTED,
             **core.ITAL)
    cax.text(1.35, 0, "lower", transform=cax.transData, va="top", ha="left", fontsize=fs, color=core.MUTED,
             **core.ITAL)
    if title:
        cax.set_title(title, loc="left", fontsize=mpl.rcParams["legend.title_fontsize"], pad=14)
    return cax


def _muted():
    return mpl.rcParams["xtick.color"]


def _pt_axes(fig, x, y, w, h):
    """Legend axes whose data units are points; x and y in inches from the figure's corner."""
    fw, fh = fig.get_figwidth(), fig.get_figheight()
    cax = fig.add_axes([x / fw, y / fh, w / 72 / fw, h / 72 / fh])
    cax.set_label("juneplot-legend")
    cax.set_xlim(0, w)
    cax.set_ylim(0, h)
    cax.set_axis_off()
    return cax


def _below(fig, w, h):
    """Room for a w x h pt legend under the chart, at its left edge."""
    sp = fig.subplotpars
    x = sp.left * fig.get_figwidth()
    fig.subplots_adjust(bottom=sp.bottom + (h + 14) / 72 / fig.get_figheight())
    return _pt_axes(fig, x, 5 / 72, w, h)


def _beside(fig, w, h):
    """Room for a w x h pt legend right of the chart, centred; a short figure grows to fit it."""
    if fig.get_figheight() < h / 72 + 0.3:
        fig.set_figheight(h / 72 + 0.3)
        _layout(fig)
    sp, fw, fh = fig.subplotpars, fig.get_figwidth(), fig.get_figheight()
    fig.subplots_adjust(right=sp.right - (w + 18) / 72 / fw)
    mid = (sp.top + sp.bottom) / 2 * fh
    y = min(max(mid - h / 144, 0.1), fh - h / 72 - 0.1)
    return _pt_axes(fig, sp.right * fw + 14 / 72, y, w, h)


def _key_text(cax, x, y, text, ha="left", va="baseline", **kw):
    kw = {"fontsize": mpl.rcParams["legend.fontsize"], "color": _muted(), **kw}
    return cax.text(x, y, text, ha=ha, va=va, **kw)


def _tick_labels(cax, xs, texts, y):
    """Labels centred at xs, leaving out any that would touch the one before."""
    fs, last = mpl.rcParams["legend.fontsize"], -1e9
    for x, t in zip(xs, texts):
        half = _text_in(t, fs) * 36
        if x - half > last + 3:
            _key_text(cax, x, y, t, ha="center")
            last = x + half


def _smooth(pid, lo, hi, start=0.0):
    """Continuous colours from lo to hi, leaving out the palette's first `start` share."""
    cm = core.cmap(pid)
    if start:
        cm = mpl.colors.LinearSegmentedColormap.from_list(pid, cm(np.linspace(start, 1, 256)), N=256)
    return cm, mpl.colors.Normalize(lo, hi if hi > lo else lo + 1)


def _value_legend(fig, style, cm, norm, title, fmt, values, center=None):
    """Draw one of the number-colour legends beyond the class bar and ladder."""
    fs, tfs = mpl.rcParams["legend.fontsize"], mpl.rcParams["legend.title_fontsize"]
    title, ink, rule = title or "", _ink(), core.RULE
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    say = lambda q: fmt.format(q).replace("-", "−")  # noqa: E731
    sp, fw = fig.subplotpars, fig.get_figwidth()
    room = (sp.right - sp.left) * fw * 72
    row, head = fs * 1.3, tfs * 1.5

    if style in SMOOTH:
        lo, hi = norm.vmin, norm.vmax
        w = min(room, 0.45 * fw * 72)
        ramp = cm(np.linspace(0, 1, 256))[None]
        ticks = MaxNLocator(nbins=5, steps=[1, 2, 5, 10])
        major = [t for t in ticks.tick_values(lo, hi) if lo <= t <= hi]
        X = lambda q: (q - lo) / (hi - lo) * w  # noqa: E731
        num = _edge_fmt(major) if len(major) > 1 else fmt
        texts = [num.format(t).replace("-", "−") for t in major]
        if style == "colourbar":
            cax = _below(fig, w, row + 6 + 5 + 5 + tfs)
            y = row + 5
            cax.imshow(ramp, extent=(0, w, y, y + 5), aspect="auto", interpolation="bilinear")
            for t in major:
                cax.plot([X(t)] * 2, [y - 4, y], color=_muted(), lw=0.5)
            _key_text(cax, 0, y + 10, title, color=ink, fontsize=tfs, **core.ITAL)
        else:
            cax = _below(fig, w, row + 8 + 8 + 7 + row + head)
            y = row + 7
            cax.imshow(ramp, extent=(0, w, y, y + 8), aspect="auto", interpolation="bilinear")
            cax.plot([0, w], [y, y], color=_muted(), lw=0.6)
            step = major[1] - major[0] if len(major) > 1 else hi - lo
            k0 = major[0] if major else lo
            for i in range(math.ceil((lo - k0) / step * 10 - 1e-9), math.floor((hi - k0) / step * 10 + 1e-9) + 1):
                long = 6 if i % 10 == 0 else 4 if i % 5 == 0 else 2.5
                x = X(k0 + i * step / 10)
                cax.plot([x, x], [y - long, y], color=_muted(), lw=0.7 if i % 10 == 0 else 0.4)
            m = float(v.mean())
            cax.add_patch(mpl.patches.Polygon([(X(m), y + 9), (X(m) - 3, y + 14), (X(m) + 3, y + 14)], color=ink, lw=0))
            text = f"mean {_edge_fmt([0, step / 10]).format(m)}".replace("-", "−")
            right = X(m) + 6 + _text_in(text, fs, italic=True) * 72 <= w
            _key_text(cax, X(m) + (6 if right else -6), y + 10, text, ha="left" if right else "right", **core.ITAL)
            _key_text(cax, 0, y + 14 + row, title, color=ink, fontsize=tfs)
        cax.set_xlim(0, w)
        cax.set_ylim(0, cax.get_position().height * fig.get_figheight() * 72)
        _tick_labels(cax, [X(t) for t in major], texts, 0.25 * fs)
        return cax

    edges = np.asarray(norm.boundaries, dtype=float)
    n = len(edges) - 1
    cols = [cm(i) for i in range(n)]
    v = np.clip(v, edges[0], edges[-1])
    counts = np.bincount(np.clip(np.searchsorted(edges, v, side="right") - 1, 0, n - 1), minlength=n)
    labels = [say(e) for e in edges]
    longest = max(_text_in(t, fs) * 72 for t in labels)

    if style in ("ledger", "sigma"):
        if style == "ledger":
            spans = [f"{labels[i]} to {labels[i + 1]}" for i in range(n)]
            span_w = max(_text_in(t, fs) for t in spans) * 72
            num_w = max(_text_in(f"{c:,}", fs) for c in counts) * 72 * 1.25
            step = fs * 1.75
            w = max(18 + 8 + span_w + 14 + num_w, _text_in(title, tfs) * 72 + 14 + fs)
            cax = _beside(fig, w, n * step + head + 2)
            for k in range(n):
                y = k * step
                cax.plot([0, w], [y + step] * 2, color=rule, lw=0.5)
                cax.add_patch(Rectangle((0, y + step * 0.22), 18, step * 0.56, color=cols[k], lw=0))
                _key_text(cax, 26, y + step / 2, spans[k], va="center_baseline", color=ink)
                _key_text(cax, w, y + step / 2, f"{counts[k]:,}", ha="right", va="center_baseline")
            _key_text(cax, 0, n * step + 6, title, color=ink, fontsize=tfs)
            _key_text(cax, w, n * step + 6, "n", ha="right", **core.ITAL)
            return cax
        sd = float(v.std(ddof=1)) if len(v) > 1 else 0
        z = [(e - center) / (sd or 1) for e in edges]
        marks = ["0" if q == 0 else f"{'+' if q > 0 else '−'}{abs(q):.1f}σ" for q in np.round(z, 1)]
        step = max(12.5, fs * 1.35)
        w = max(22 + max(_text_in(t, fs) for t in marks) * 72 + 6, 22 + _text_in("higher", fs, italic=True) * 72,
                _text_in(title, tfs) * 72)
        base = row
        cax = _beside(fig, w, base + n * step + row + head)
        for k in range(n):
            cax.add_patch(Rectangle((0, base + k * step), 13, step, color=cols[k], lw=0))
        for k in range(1, n):
            y, mid = base + k * step, abs(z[k]) < 1e-9
            cax.plot([-2 if mid else 13, 18 if mid else 16], [y, y], color=ink if mid else _muted(),
                     lw=1 if mid else 0.5, clip_on=False)
            _key_text(cax, 21, y, marks[k], va="center_baseline")
        _key_text(cax, 21, base - 0.55 * fs, "lower", **core.ITAL)
        _key_text(cax, 21, base + n * step, "higher", **core.ITAL)
        _key_text(cax, 0, base + n * step + row + 2, title, color=ink, fontsize=tfs)
        return cax

    w = min(room, max(0.45 * fw * 72, n * (longest + 6)))
    even = [w * i / n for i in range(n + 1)]
    scaled = [(e - edges[0]) / (edges[-1] - edges[0]) * w for e in edges]
    if style == "wedge":
        cax = _below(fig, w, row + 4 + 24 + 6 + tfs)
        y = row + 3
        for i in range(n):
            cax.add_patch(Rectangle((even[i], y), w / n - (1 if i < n - 1 else 0), 5 + 19 * i / max(1, n - 1),
                                    color=cols[i], lw=0))
        cax.plot([0, w], [y, y], color=_muted(), lw=0.5)
        _tick_labels(cax, even[1:-1], labels[1:-1], 0.25 * fs)
        _key_text(cax, 0, y + 30, title, color=ink, fontsize=tfs)
    elif style == "polarity":
        cax = _below(fig, w, 2 * row + 20 + 1.3 * tfs)
        y = 2 * row + 4
        for i in range(n):
            cax.add_patch(Rectangle((even[i], y), w / n, 9, color=cols[i], lw=0))
        c = float(np.interp(center, edges, even))
        cax.plot([c, c], [y - 4, y + 13], color=ink, lw=1.1)
        _tick_labels(cax, even[1:-1], labels[1:-1], row + 0.2 * fs)
        for text, x, ha, a, b in (("lower", 0, "left", c - 6, _text_in("lower", fs, italic=True) * 72 + 5),
                                  ("higher", w, "right", c + 6, w - _text_in("higher", fs, italic=True) * 72 - 5)):
            _key_text(cax, x, 0.25 * fs, text, ha=ha, color=ink, **core.ITAL)
            cax.annotate("", (b, 0.5 * fs), (a, 0.5 * fs),
                         arrowprops=dict(arrowstyle="->,head_width=0.12,head_length=0.2", color=_muted(), lw=0.5,
                                         shrinkA=0, shrinkB=0))
        _key_text(cax, w / 2, y + 16 + 0.3 * tfs, title, ha="center", color=ink, fontsize=tfs)
    elif style == "histogram":
        tall = 34
        cax = _below(fig, w, row + 3 + 6 + 3 + tall + 6 + tfs)
        y = row + 2
        total, bars = edges[-1] - edges[0], []
        for i in range(n):
            k = max(1, round(30 * (edges[i + 1] - edges[i]) / total))
            cuts = np.linspace(edges[i], edges[i + 1], k + 1)
            inside = v[(v >= edges[i]) & ((v < edges[i + 1]) | (i == n - 1))]
            got, _ = np.histogram(inside, cuts)
            bars += [(a, b, g / (b - a), cols[i]) for a, b, g in zip(cuts, cuts[1:], got)]
            cax.add_patch(Rectangle((scaled[i], y), scaled[i + 1] - scaled[i], 6, color=cols[i], lw=0))
        top = max(b[2] for b in bars) or 1
        for a, b, h, col in bars:
            x0, x1 = ((q - edges[0]) / total * w for q in (a, b))
            cax.add_patch(Rectangle((x0 + 0.3, y + 9), x1 - x0 - 0.6, h / top * tall, color=col, lw=0))
        cax.plot([0, w], [y + 8.6] * 2, color=_muted(), lw=0.5)
        _tick_labels(cax, scaled[1:-1], labels[1:-1], 0.25 * fs)
        _key_text(cax, 0, y + 9 + tall + 6, title, color=ink, fontsize=tfs)
    else:  # dotstrip
        cax = _below(fig, w, row + 35 + 1.4 * tfs)
        y = row + 2
        for i in range(n):
            cax.add_patch(Rectangle((scaled[i], y), scaled[i + 1] - scaled[i], 7, color=cols[i], lw=0))
        ys = y + 12 + np.random.default_rng(2).uniform(0, 17, len(v))
        which = np.clip(np.searchsorted(edges, v, side="right") - 1, 0, n - 1)
        cax.scatter((v - edges[0]) / (edges[-1] - edges[0]) * w, ys, s=7, c=[cols[i] for i in which],
                    edgecolors=mpl.rcParams["axes.facecolor"], linewidths=0.35, clip_on=False)
        _tick_labels(cax, scaled[1:-1], labels[1:-1], 0.25 * fs)
        _key_text(cax, 0, y + 33 + 0.4 * tfs, title, color=ink, fontsize=tfs)
    return cax


def _circles(fig, ax, values, radii, title):
    """Nested circles on one baseline, values on hairline leaders; labels spread so none touch."""
    rmax = max(radii)
    fs = mpl.rcParams["legend.fontsize"]
    base, cx = 1, rmax + 1
    rows = sorted(zip(values, radii), key=lambda t: t[1])
    ys, last = [], -1e9
    for _, r in rows:
        y = max(base + 2 * r, last + fs * 1.3)
        ys.append(y)
        last = y
    label_w = max(len(v) for v in values) * fs * 0.55 + 4
    lead = rmax + 14
    w_pt = cx + lead + 3 + label_w
    top = max(ys) + fs * 0.7
    h_pt = top + (fs * 1.8 if title else 2)
    fw, fh = fig.get_figwidth() * 72, fig.get_figheight() * 72
    spot = _room_for(ax, w_pt * fig.dpi / 72, h_pt * fig.dpi / 72)
    if spot:
        x0, y0 = fig.transFigure.inverted().transform(ax.transAxes.transform(spot))
    else:
        sp = fig.subplotpars
        fig.subplots_adjust(bottom=sp.bottom + (h_pt + 10) / fh)
        x0, y0 = sp.left, 4 / fh
    cax = fig.add_axes([x0, y0, w_pt / fw, h_pt / fh])
    cax.set_label("juneplot-legend")
    cax.set_xlim(0, w_pt)
    cax.set_ylim(0, h_pt)
    cax.set_axis_off()
    for (v, r), y in zip(reversed(rows), reversed(ys)):
        cax.add_patch(Circle((cx, base + r), r, fill=False, edgecolor=_ink(), linewidth=0.7))
        t = base + 2 * r
        cax.plot([cx, cx + rmax + 6, cx + lead], [t, t, y], color=_ink(), lw=0.4)
        cax.text(cx + lead + 3, y, v, va="center", ha="left", fontsize=fs)
    if title:
        cax.text(0, h_pt, title, va="top", ha="left", fontsize=mpl.rcParams["legend.title_fontsize"])
    return cax


def _stats_box(fig, ax, lines):
    """Fit statistics, one line per fit, in an empty corner like a framed legend (under the chart if none)."""
    fs = mpl.rcParams["legend.fontsize"]
    step = fs * 1.4
    w_pt = max(_text_in(t, fs) * 72 for t, _ in lines) + 2
    h_pt = step * len(lines)
    fw, fh = fig.get_figwidth() * 72, fig.get_figheight() * 72
    spot = _room_for(ax, w_pt * fig.dpi / 72, h_pt * fig.dpi / 72)
    if spot:
        x0, y0 = fig.transFigure.inverted().transform(ax.transAxes.transform(spot))
    else:
        sp = fig.subplotpars
        fig.subplots_adjust(bottom=sp.bottom + (h_pt + 10) / fh)
        x0, y0 = sp.left, 4 / fh
    cax = fig.add_axes([x0, y0, w_pt / fw, h_pt / fh])
    cax.set_label("juneplot-legend")
    cax.set_xlim(0, w_pt)
    cax.set_ylim(0, h_pt)
    cax.set_axis_off()
    for i, (text, colour) in enumerate(lines):
        cax.text(0, h_pt - (i + 0.5) * step, text, va="center", ha="left", fontsize=fs, color=colour)
    return cax


def _direct_labels(fig, ax, ends, colours):
    """Each line named at its end in ink, beside a dot of its colour; labels nudged apart, with a
    hairline back to the line when they move."""
    fig.canvas.draw()
    fs = mpl.rcParams["legend.fontsize"]
    tallest = max((_text_box(str(n), fig, fs).height for n in ends), default=0)
    min_gap = max(fs * 1.35 * fig.dpi / 72, tallest + 3.5 * fig.dpi / 72)  # core.check needs 3 pt
    pts = sorted(((ax.transData.transform((x, y))[1], name, x, y) for name, (x, y) in ends.items()))
    ys = [p[0] for p in pts]
    for _ in range(50):
        moved = False
        for i in range(1, len(ys)):
            if ys[i] - ys[i - 1] < min_gap:
                push = (min_gap - (ys[i] - ys[i - 1])) / 2
                ys[i - 1] -= push
                ys[i] += push
                moved = True
        if not moved:
            break
    inv = ax.transData.inverted()
    pt = fig.dpi / 72
    for (py, name, x, y), ny in zip(pts, ys):
        px = ax.transData.transform((x, y))[0]
        ax.scatter([x], [y], s=22, color=colours[name], lw=0, zorder=5, clip_on=False)
        if abs(ny - py) > 0.5:
            a, b = inv.transform((px + 4 * pt, py)), inv.transform((px + 8 * pt, ny))
            ax.plot([a[0], b[0]], [a[1], b[1]], color=core.MUTED, lw=0.4, clip_on=False, zorder=4)
        lx, ly = inv.transform((px + 13 * pt, ny))
        ax.text(lx, ly, str(name), color=_ink(), va="center", ha="left", fontsize=fs, clip_on=False)


def _finish(f, *specs):
    """Lay the chart out, then draw its legends. Each spec is a dict with a 'style' and what it needs."""
    fig, ax = f.fig, f.ax
    specs = [sp for sp in specs if sp and sp.get("style")]
    if _panel:
        specs = _as_panel(f, specs)
    _layout(fig)
    if f.map:
        from . import maps
        maps.fit(f)
    elif _fit_x_labels(f) | _clear_corner(f):
        _layout(fig)
    order = ("barlabels", "direct", "inline", *CLASSED, *DIVERGING, "scalebar", "keybox", "plate", "circles", "lines", "bisquare",
             "bidiamond", "inset", "north", "placenames", "hexagons", "stats")
    plates, rows = [], []
    for sp in sorted(specs, key=lambda d: order.index(d["style"])):
        st = sp["style"]
        if st == "barlabels":
            _bar_labels(f, sp)
            _layout(fig)
        elif st == "direct":
            _direct_labels(fig, ax, sp["ends"], sp["colours"])
            _layout(fig)
        elif st == "inline":
            h, lab = _handles(sp["cmap"], sp["symbol"], st)
            h, lab = h + [e[0] for e in sp.get("extra", ())], lab + [e[1] for e in sp.get("extra", ())]
            _inline(fig, ax, h, lab, sp.get("title"), sp["symbol"], sp.get("align", "center"))
        elif st in CLASSED + DIVERGING:
            low, placed = fig.subplotpars.bottom, builtins.list(fig.axes)
            if st in ("classbar", "ladder"):
                cax = (_class_bar if st == "classbar" else _ladder)(fig, ax, *sp["classes"])
            else:
                cax = _value_legend(fig, st, *sp["classes"], sp["values"], sp.get("center"))
            if sp.get("missing"):
                maps.no_data_key(cax, st)
            if f.map:
                if st not in BESIDE:
                    # each new one takes the bottom row
                    maps._shift([a for row in rows for a in row], 0, fig.subplotpars.bottom - low)
                    rows.append([cax, *(a for a in fig.axes if a not in placed and a is not cax)])
                for row in rows:
                    maps.centre_legend(f, row)
        elif st in ("keybox", "plate"):
            h, lab = _handles(sp["cmap"], sp["symbol"], st)
            h, lab = h + [e[0] for e in sp.get("extra", ())], lab + [e[1] for e in sp.get("extra", ())]
            leg = _inside(fig, ax, h, lab, sp.get("title"), st, sp["symbol"], sp.get("align", "center"))
            if st == "plate":
                plates.append(leg)
        elif st == "circles":
            _circles(fig, ax, *sp["sizes"], sp.get("title"))
        elif st == "stats":
            _stats_box(fig, ax, sp["lines"])
        elif f.map:
            maps.draw(f, sp)
        if f.map:
            maps.fit(f)
            maps.true_bar(f)
    for leg in plates:
        _plate_inner(fig, ax, leg)
    if _panel or _in_notebook():
        # closing stops the inline backend adding a soft copy
        plt.close(fig)
        FigureCanvasAgg(fig)  # matplotlib 3.11 close() drops it
    return f if _panel else _made(f)


def _wrapped(text, width, size):
    """text broken at spaces into lines no wider than width inches."""
    lines = []
    for word in text.split(" "):
        if lines and _text_in(f"{lines[-1]} {word}", size) <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return "\n".join(lines)


def _fit_x_labels(f):
    """Make crowded x labels fit: names break into up to three lines, then turn 45 degrees; numbers
    keep every second or third label. True if anything changed."""
    ax, fig = f.ax, f.fig
    gap = 3 * fig.dpi / 72

    def crowded():
        fig.canvas.draw()
        lo, hi = sorted(ax.get_xlim())
        boxes = [t.label1.get_window_extent() for t in ax.xaxis.get_major_ticks()
                 if lo - 1e-9 <= t.get_loc() <= hi + 1e-9 and t.label1.get_text()]
        boxes.sort(key=lambda b: b.x0)
        return any(a.x1 + gap > b.x0 for a, b in zip(boxes, boxes[1:]))

    if not crowded():
        return False
    axis = ax.xaxis
    ticks = axis.get_majorticklocs()
    # set_xticks(ticks, names) leaves a FuncFormatter
    if isinstance(axis.get_major_formatter(), (mpl.ticker.FixedFormatter, mpl.ticker.FuncFormatter,
                                               mpl.category.StrCategoryFormatter)):
        names = [t.get_text() for t in ax.get_xticklabels()]
        lo, hi = ax.get_xlim()
        step = np.diff(np.sort(ticks)).min() * ax.bbox.width / abs(hi - lo)
        for share in (1, 0.95, 0.9):  # text can be drawn a little wider than it is measured
            lines = [_wrapped(n, share * (step - 1.2 * gap) / fig.dpi, mpl.rcParams["xtick.labelsize"]) for n in names]
            ax.set_xticks(ticks, lines)
            fits = not crowded() and max(n.count("\n") for n in lines) <= 2
            if fits:
                break
        if not fits:
            ax.set_xticks(ticks, names)
            plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")
            if step * math.sqrt(0.5) >= mpl.rcParams["xtick.labelsize"] * fig.dpi / 72:
                fig.june_turned = {n[:30] for n in names}
        return True
    lo, hi = sorted(ax.get_xlim())
    ticks = [t for t in ticks if lo - 1e-9 <= t <= hi + 1e-9]
    texts = axis.get_major_formatter().format_ticks(ticks)
    for every in (2, 3, 4):
        ax.set_xticks(ticks, [t if i % every == 0 else "" for i, t in enumerate(texts)])
        if not crowded():
            break
    return True


def _clear_corner(f):
    """Leave out a first date that would run into the lowest y label. True if it did."""
    ax, fig = f.ax, f.fig
    if not isinstance(ax.xaxis.get_converter() if _mpl_at_least(3, 10) else ax.xaxis.converter, (mdates.DateConverter, mdates._SwitchableDateConverter)):
        return False
    fig.canvas.draw()
    lo, hi = sorted(ax.get_xlim())
    ticks = [t for t in ax.xaxis.get_major_ticks() if lo <= t.get_loc() <= hi]
    if len(ticks) < 3 or ticks[0].label1.get_window_extent().x0 >= ax.bbox.x0 - 2 * fig.dpi / 72:
        return False
    ax.set_xticks([t.get_loc() for t in ticks], ["", *(t.label1.get_text() for t in ticks[1:])])
    return True


def _as_panel(f, specs):
    """Drop what june.multipanel draws once for the whole figure, and add the panel's letter."""
    ax, f.asked = f.ax, _panel["asked"]
    if _panel["no_x"]:
        ax.set_xlabel("")
    if _panel["no_y"]:
        ax.set_ylabel("")
    title = f"{_panel['letter'] or ''} {ax.get_title()}".strip()
    ax.set_title(_wrapped(title, f.fig.get_figwidth() - 0.2, mpl.rcParams["axes.titlesize"]))
    kind = lambda sp: ("scale" if "classes" in sp else "circles" if "sizes" in sp  # noqa: E731
                       else "key" if "cmap" in sp or sp["style"] == "direct" else sp["style"])
    hide = _panel["hide"]
    return [sp for sp in specs if kind(sp) not in hide or (sp.get("own") and "all" not in hide)]


def _keyed(legend, default, cmap, symbol, title, column, allowed=("inline", "keybox", "plate")):
    """Spec for a legend of categories. Inline keys carry no title unless one is given."""
    style = _legend_choice(legend, default, allowed)
    if style is None or not cmap:
        return None
    title, align = _placed_title(title)
    t = title if title is not None else (None if style == "inline" else column)
    return dict(style=style, cmap=cmap, symbol=symbol, title=t, align=align)


def _oriented(o, cat, val, xlabel, ylabel, unit, xunit, yunit):
    """Axis titles for a chart that can lie on its side. xlabel, xunit always mean the horizontal axis,
    ylabel, yunit the vertical one; unit= goes to whichever axis carries the values."""
    if o == "v":
        return (_label(_axis_title(xlabel, cat), xunit),
                _label(_axis_title(ylabel, val), yunit or unit))
    return (_label(_axis_title(xlabel, val), xunit or unit),
            _label(_axis_title(ylabel, cat), yunit))


def _value_limits(o, xlim, ylim, chart):
    """The limits the user gave for the value axis; the category axis has none."""
    if o == "v":
        if xlim:
            raise JuneError(f"xlim= sets the horizontal axis, which holds the categories in a vertical {chart} "
                            "chart; set the values with ylim=")
        return ylim
    if ylim:
        raise JuneError(f"ylim= sets the vertical axis, which holds the categories in a horizontal {chart} "
                        "chart; set the values with xlim=")
    return xlim


def _titles(ax, title, xlabel, ylabel):
    if title:
        ax.set_title(title)
    ax.set_xlabel(xlabel or "")
    ax.set_ylabel(ylabel or "")


# charts

@_no_stray_figure
def bar(data, x, y, orient="v", colour=None, color=None, group=None, stack=False, error=None, stat="mean",
        order=None, palette=None, title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None, yunit=None,
        legend="auto", legend_title=None, width="full", height=None, xlim=None, ylim=None,
        format=None, barlabels=False, label_format=None):
    """Compare amounts across categories. error= is a column or 'sd', 'se', 'ci'. colour= names a second
    column to split the bars into groups (stack=True stacks them), or the x column to colour each bar."""
    return _categorical("bar", **{k: v for k, v in locals().items()})


@_no_stray_figure
def dot(data, x, y, orient="v", colour=None, color=None, group=None, error=None, stat="mean",
        order=None, palette=None, title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None, yunit=None,
        legend="auto", legend_title=None, width="full", height=None, xlim=None, ylim=None,
        format=None, barlabels=False, label_format=None):
    """Like bar, but each value is a dot with its error bar, so the axis can zoom in on close values.
    Takes the same arguments as bar, except stack."""
    return _categorical("dot", stack=False, **{k: v for k, v in locals().items()})


def _categorical(mark, data, x, y, orient, colour, color, group, stack, error, stat, order, palette, title,
                 xlabel, ylabel, unit, xunit, yunit, legend, legend_title, width, height, xlim,
                 ylim, format, barlabels, label_format):
    df = _frame(data)
    if mark == "dot" and barlabels not in (None, False):
        raise JuneError("barlabels= is for june.bar")
    _col(df, x, "x")
    _col(df, y, "y")
    if stat != "count":
        _numeric(df, y, "y")
    grp = _col(df, _group_arg(colour, color, group), "colour")
    _filled(df, *dict.fromkeys([x, y, *([grp] if grp else [])]))
    per_bar = grp == x
    if per_bar:
        if stack:
            raise JuneError(f"stack=True needs colour= to name a second column; colour='{x}' colours each bar")
        grp = None
    err_col = None
    if error is not None and error not in ("sd", "se", "ci"):
        err_col = _col(df, error, "error")
    if stack and error is not None:
        raise JuneError("error lines can't be drawn on stacked bars; use stack=False for grouped bars")
    if grp is None and stack:
        raise JuneError("stack=True needs a colour= column to stack")

    keys = [x] + ([grp] if grp else [])
    if err_col:
        dup = df.duplicated(keys).any()
        if dup:
            raise JuneError(f"error='{err_col}' gives one spread per bar, but some bars have several rows; "
                            "use error='sd', 'se' or 'ci' instead")
        s = df[keys + [y, err_col]].rename(columns={y: "value", err_col: "err"})
    else:
        s = _summarise(df, keys, y, stat, error)
    # order= sorts the groups when it names them, otherwise the categories
    orders_groups = bool(grp) and order is not None and set(order) >= set(s[grp].dropna())
    cats = _levels(s[x], None if orders_groups else order)
    levels = _levels(s[grp], order if orders_groups else None) if grp else []

    o = _orient(orient) or "v"  # never turns on its own; the layout check suggests orient="h"
    user_lim = _value_limits(o, xlim, ylim, mark)
    if mark == "bar" and user_lim and (min(user_lim) > 0 or max(user_lim) < 0):
        raise JuneError("bars start at zero, so the value axis must include 0. To zoom in on close values, "
                        "use june.dot(...) with the same arguments: a dot and its error bar for each value")
    n = len(cats)
    if height is None and o == "h":
        height = max(2.4, 0.32 * n * (1 + 0.35 * max(0, len(levels) - 1)) + 1.1)
    fig, ax = _figure(width, height)
    f = Figure(fig, ax, mark, title)
    slot = _slot_points(fig, o, n)

    if grp:
        cmap = _cat_colours(levels, palette)
    elif per_bar:
        cmap = _cat_colours(cats, palette)
    else:
        one = _cat_colours(["_"], palette)["_"]
    pos = np.arange(n)
    drawn = []  # (position, base, value, width, colour) per bar, for barlabels
    hi, lo = (0.0, 0.0) if mark == "bar" else (-np.inf, np.inf)
    if grp and not stack:
        bw = 0.8 / len(levels)
        for i, lv in enumerate(levels):
            sub = s[s[grp] == lv].set_index(x).reindex(cats)
            off = pos - 0.4 + bw * (i + 0.5)
            vals = sub["value"].to_numpy(dtype=float)
            errs = sub["err"].to_numpy(dtype=float) if "err" in sub else None
            _bars(ax, o, off, vals, bw * 0.92, cmap[lv], errs, cap=slot, mark=mark)
            drawn += [(p_, 0.0, v_, bw * 0.92, cmap[lv]) for p_, v_ in zip(off, vals)]
            hi = max(hi, np.nanmax(vals + (np.nan_to_num(errs) if errs is not None else 0)))
            lo = min(lo, np.nanmin(vals - (np.nan_to_num(errs) if errs is not None else 0)))
    elif grp and stack:
        up, down = np.zeros(n), np.zeros(n)
        for lv in levels:
            vals = s[s[grp] == lv].set_index(x).reindex(cats)["value"].to_numpy(dtype=float)
            vals = np.nan_to_num(vals)
            base = np.where(vals >= 0, up, down)
            _bars(ax, o, pos, vals, 0.62, cmap[lv], None, base)
            drawn += [(p_, b_, v_, 0.62, cmap[lv]) for p_, b_, v_ in zip(pos, base, vals)]
            up = np.where(vals >= 0, up + vals, up)
            down = np.where(vals < 0, down + vals, down)
        hi, lo = up.max(), down.min()
    else:
        sub = s.set_index(x).reindex(cats)
        vals = sub["value"].to_numpy(dtype=float)
        errs = sub["err"].to_numpy(dtype=float) if "err" in sub else None
        cols = [cmap[c] for c in cats] if per_bar else [one] * n
        _bars(ax, o, pos, vals, 0.62, cols if per_bar else one, errs, cap=slot, mark=mark)
        drawn += [(p_, 0.0, v_, 0.62, c_) for p_, v_, c_ in zip(pos, vals, cols)]
        hi = np.nanmax(vals + (np.nan_to_num(errs) if errs is not None else 0))
        lo = np.nanmin(vals - (np.nan_to_num(errs) if errs is not None else 0))

    if mark == "dot":
        vlim = user_lim or _roomy(lo, hi)
    else:
        vlim = user_lim or _bar_limits(lo, hi)
    names = [str(c) for c in cats]
    h_label, v_label = _oriented(o, x, y if stat != "count" else "Count", xlabel, ylabel, unit, xunit, yunit)
    if o == "v":
        ax.set_xticks(pos, names)
        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(*vlim)
        ax.yaxis.set_major_formatter(_Numbers(format))
        _grid(ax, x_value=False, y_value=True)
    else:
        ax.set_yticks(pos, names)
        ax.set_ylim(n - 0.4, -0.6)
        ax.set_xlim(*vlim)
        ax.xaxis.set_major_formatter(_Numbers(format))
        _grid(ax, x_value=True, y_value=False)
    _titles(ax, title, h_label, v_label)

    # each coloured bar is already named on its axis, so no legend unless asked
    symbol = "dot" if mark == "dot" else "square"
    spec = _keyed(legend, "inline" if grp else None, cmap if (grp or per_bar) else None, symbol, legend_title,
                  grp or x)
    f.key = dict(column=grp, cmap=cmap, symbol=symbol) if grp else None
    where = _barlabel_choice(barlabels, o, error, stack)
    labels_spec = dict(style="barlabels", where=where, o=o, bars=drawn, fmt=label_format,
                       fixed=bool(user_lim)) if where else None
    return _finish(f, spec, labels_spec)


def _slot_points(fig, o, n):
    """Length in points of one category's slot along the category axis, before the final layout."""
    sp = fig.subplotpars
    inches = fig.get_figwidth() * (sp.right - sp.left) if o == "v" else fig.get_figheight() * (sp.top - sp.bottom)
    return 72 * inches / (n + 0.2)


BARLABEL_PLACES = {"v": ("top", "center", "bottom", "outside"), "h": ("left", "center", "right", "outside")}


def _barlabel_choice(barlabels, o, error, stack):
    """Where value labels go: None, 'auto', or a place that suits the orientation. barlabels= takes True,
    a place ("top"), or (True, "top")."""
    if barlabels is None or barlabels is False:
        return None
    if barlabels is True:
        where = "auto"
    elif isinstance(barlabels, str):
        where = barlabels
    elif isinstance(barlabels, (tuple, builtins.list)) and len(barlabels) == 2 and isinstance(barlabels[0], bool):
        if not barlabels[0]:
            return None
        where = barlabels[1]
    else:
        raise JuneError('barlabels= takes True, a place such as "top", or (True, "top")')
    where = {"centre": "center", "middle": "center"}.get(str(where).strip().lower(), str(where).strip().lower())
    places = BARLABEL_PLACES[o]
    if where != "auto" and where not in places:
        other = "h" if o == "v" else "v"
        if where in BARLABEL_PLACES[other]:
            word = "vertical" if other == "v" else "horizontal"
            raise JuneError(f"barlabels='{where}' is for {word} bars; with orient='{o}' use "
                            f"{', '.join(repr(k) for k in places)}")
        raise JuneError(f"barlabels='{where}': use True (auto) or {', '.join(repr(k) for k in places)}")
    if error is not None:
        raise JuneError("barlabels= can't be used with error bars; the labels would sit where the spread is drawn. "
                        "Drop error= or barlabels=")
    if stack and where not in ("auto", "center"):
        raise JuneError("stacked bars take barlabels='center' (or True), one label in the middle of each part")
    return "center" if stack else where


def _label_decimals(values):
    v = np.abs(np.asarray([x for x in values if np.isfinite(x)], float))
    if not len(v) or np.allclose(v, np.round(v)):
        return 0
    top = v.max()
    return 0 if top >= 100 else 1 if top >= 1 else 2


def _bar_labels(f, spec):
    """Each bar's value inside it (top, center, bottom; left, center, right) or just past its end. Auto puts
    it inside at the end when it fits, outside when it doesn't. Outside labels widen the value axis to fit."""
    fig, ax, o = f.fig, f.ax, spec["o"]
    bars = [b for b in spec["bars"] if np.isfinite(b[2])]
    if not bars:
        return
    fs = mpl.rcParams["legend.fontsize"]
    d = _label_decimals([b[2] for b in bars])
    fmt = spec["fmt"]
    text = lambda v: (fmt.format(v) if fmt else f"{v:,.{d}f}").replace("-", "−")  # noqa: E731
    fig.canvas.draw()
    px = fig.dpi / 72
    vax = (ax.get_ylim(), ax.bbox.height) if o == "v" else (ax.get_xlim(), ax.bbox.width)
    cax = (ax.get_xlim(), ax.bbox.width) if o == "v" else (ax.get_ylim(), ax.bbox.height)
    per_value = vax[1] / abs(vax[0][1] - vax[0][0])
    per_cat = cax[1] / abs(cax[0][1] - cax[0][0])
    inside_pad, outside_pad = 3 * px, 4.5 * px

    plan = []
    for p_, base, val, w, col in bars:
        t = text(val)
        tw, th = _text_in(t, fs) * fig.dpi, fs * 1.0 * px
        along, across = (th, tw) if o == "v" else (tw, th)
        where = spec["where"]
        if where == "auto":
            fits = abs(val) * per_value >= along + 2 * inside_pad and w * per_cat >= across + inside_pad
            where = "end" if fits else "outside"
        plan.append((p_, base, val, col, t, where, along))

    # outside labels need room past the bar ends
    if not spec["fixed"]:
        lo_lim, hi_lim = sorted(vax[0])
        need_hi = max([b + v + (outside_pad + a) / per_value for p_, b, v, c, t, wh, a in plan
                       if wh == "outside" and v >= 0] + [hi_lim])
        need_lo = min([b + v - (outside_pad + a) / per_value for p_, b, v, c, t, wh, a in plan
                       if wh == "outside" and v < 0] + [lo_lim])
        if need_hi > hi_lim or need_lo < lo_lim:
            new = _bar_limits(min(need_lo, 0), max(need_hi, 0))
            (ax.set_ylim if o == "v" else ax.set_xlim)(*new)

    inside_texts = []
    for p_, base, val, col, t, where, _ in plan:
        end, lo_e, hi_e = base + val, min(base, base + val), max(base, base + val)
        if where == "end":
            where = ("top" if val >= 0 else "bottom") if o == "v" else ("right" if val >= 0 else "left")
        if where in ("top", "right"):
            v_at, off, align = hi_e, -inside_pad, "high"
        elif where in ("bottom", "left"):
            v_at, off, align = lo_e, inside_pad, "low"
        elif where == "center":
            v_at, off, align = (lo_e + hi_e) / 2, 0, "mid"
        else:
            v_at, off, align = end, outside_pad if val >= 0 else -outside_pad, "low" if val >= 0 else "high"
        if where == "outside":
            colour = _ink()
        else:
            r, g, b = mpl.colors.to_rgb(col)
            colour = core.INK if 0.299 * r + 0.587 * g + 0.114 * b > 0.55 else "#ffffff"
            inside_texts.append(t)
        if o == "v":
            va = {"high": "top", "low": "bottom", "mid": "center"}[align]
            ax.annotate(t, (p_, v_at), xytext=(0, off / px), textcoords="offset points", ha="center", va=va,
                        fontsize=fs, color=colour, zorder=6, annotation_clip=False)
        else:
            ha = {"high": "right", "low": "left", "mid": "center"}[align]
            ax.annotate(t, (v_at, p_), xytext=(off / px, 0), textcoords="offset points", ha=ha, va="center",
                        fontsize=fs, color=colour, zorder=6, annotation_clip=False)
    f.allow_on_data = tuple(f.allow_on_data) + tuple(sorted(set(inside_texts), key=len, reverse=True))


def _bars(ax, o, pos, vals, w, colour, errs, base=None, cap=0, mark="bar"):
    xy = (pos, vals) if o == "v" else (vals, pos)
    if mark == "dot":
        ax.scatter(*xy, s=42, color=colour, lw=0, zorder=4)
    elif o == "v":
        ax.bar(pos, vals, width=w, color=colour, bottom=base, zorder=2)
    else:
        ax.barh(pos, vals, height=w, color=colour, left=base, zorder=2)
    if errs is not None:
        size = min(3.0, max(1.5, 0.12 * w * cap))  # half a cap, in points
        spread = dict(yerr=errs) if o == "v" else dict(xerr=errs)
        bars = ax.errorbar(*xy, **spread, fmt="none", ecolor=_ink(), elinewidth=0.8, capsize=size,
                           capthick=0.8, zorder=3)
        # a cap that lands on the axis limit is drawn whole, not cut in half
        for part in (*bars.lines[1], *bars.lines[2]):
            part.set_clip_on(False)


@_no_stray_figure
def line(data, x, y, colour=None, color=None, group=None, points=False, band=None, stat="mean",
         order=None, palette=None, title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None, yunit=None,
         legend="auto", legend_title=None, width="full", height=None, xlim=None, ylim=None,
         format=None):
    """Show change over an ordered x, usually time. band= is a pair of columns (low, high) or
    'sd', 'se', 'ci'."""
    df = _frame(data)
    _col(df, x, "x")
    _col(df, y, "y")
    _numeric(df, y, "y")
    df, _ = _dated(df, x)
    grp = _col(df, _group_arg(colour, color, group), "colour")
    keys = [grp, x] if grp else [x]
    _filled(df, *keys, y)
    band_cols = None
    if isinstance(band, (tuple, builtins.list)):
        if len(band) != 2:
            raise JuneError("band= takes two columns, (low, high)")
        band_cols = (_col(df, band[0], "band"), _col(df, band[1], "band"))
        s = df[keys + [y, *band_cols]].rename(columns={y: "value"}).sort_values(keys)
    else:
        if band is not None and band not in ("sd", "se", "ci"):
            raise JuneError(f"band='{band}': use 'sd', 'se', 'ci', or a pair of columns (low, high)")
        s = _summarise(df, keys, y, stat, band, role="band").sort_values(keys)
    levels = _levels(df[grp], order) if grp else ["_"]
    cmap = _cat_colours(levels, palette)

    fig, ax = _figure(width, height)
    f = Figure(fig, ax, "line", title)
    ends = {}
    lo, hi = np.inf, -np.inf
    for lv in levels:
        sub = s[s[grp] == lv] if grp else s
        xs, vals = sub[x].to_numpy(), sub["value"].to_numpy(dtype=float)
        c = cmap[lv]
        if band_cols:
            l_, h_ = sub[band_cols[0]].to_numpy(dtype=float), sub[band_cols[1]].to_numpy(dtype=float)
        elif band:
            e = sub["err"].to_numpy(dtype=float)
            l_, h_ = vals - e, vals + e
        if band:
            ax.fill_between(xs, l_, h_, color=c, alpha=0.18, lw=0, zorder=1)
            lo, hi = min(lo, np.nanmin(l_)), max(hi, np.nanmax(h_))
        ax.plot(xs, vals, color=c, zorder=3, marker="o" if points else None, ms=3.5)
        there = np.isfinite(np.concatenate([[np.nan], vals, [np.nan]]))
        alone = there[1:-1] & ~there[:-2] & ~there[2:]
        if alone.any() and not points:  # a point between two gaps has no line to show it
            ax.plot(xs[alone], vals[alone], color=c, zorder=3, marker="o", ms=3.5, ls="none")
        lo, hi = min(lo, np.nanmin(vals)), max(hi, np.nanmax(vals))
        known = np.flatnonzero(np.isfinite(vals))
        if len(known):
            ends[lv] = (xs[known[-1]], vals[known[-1]])

    ax.set_ylim(*(ylim or _nice_limits(lo, hi)))
    ax.yaxis.set_major_formatter(_Numbers(format))
    xv = s[x].to_numpy()
    if xv.dtype.kind in "iuf":
        ax.set_xlim(*(xlim or _grid_ends(ax.xaxis, xv.min(), xv.max(), integer=_is_years(xv))))
        if _is_years(xv):
            ax.xaxis.set_major_formatter(_Numbers(plain=True))
        else:
            ax.xaxis.set_major_formatter(_Numbers())
    elif xlim:
        ax.set_xlim(*xlim)
    _grid(ax)
    _titles(ax, title, _label(_axis_title(xlabel, x), xunit),
            _label(_axis_title(ylabel, y), unit or yunit))

    if not grp:
        _legend_choice(legend, None, ())
        return _finish(f)
    f.key = dict(column=grp, cmap=cmap, symbol="linedot")
    style = _legend_choice(legend, "inline", ("inline", "direct", "keybox", "plate"))
    if style == "direct":
        return _finish(f, dict(style="direct", ends=ends, colours=cmap))
    return _finish(f, _keyed(style, "inline", cmap, "linedot", legend_title, grp))


@_no_stray_figure
def scatter(data, x, y, colour=None, color=None, group=None, size=None, fit=None, fit_by_group=False, corr=None,
            show_n=False, show_p=False, zero=False,
            order=None, palette=None, breaks=None, title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None,
            yunit=None, legend="auto", legend_title=None, width="full", height=None,
            xlim=None, ylim=None, format=None):
    """Show how two numbers relate. colour= takes a category or a number column. fit= draws a fitted
    line with its 95 % band ('linear', 'exponential' or 'logistic'), corr='spearman' a rank correlation;
    either one always shows its statistic (R², or the measure that suits the model) in an empty corner. With dates
    on x, slopes in fig.stats are per day and the intercept is at the first date."""
    df = _frame(data)
    df, dates = _dated(df, _col(df, x, "x"))
    if not dates:
        _numeric(df, x, "x")
    _col(df, y, "y")
    if _dated(df, y)[1]:
        raise JuneError(f"june.scatter takes dates on the x axis only; use x='{y}'")
    _numeric(df, y, "y")
    grp = _col(df, _group_arg(colour, color, group), "colour")
    sz = _col(df, size, "size")
    if sz:
        _numeric(df, sz, "size")
    if fit not in (None, *FITS):
        raise JuneError(f"fit='{fit}': use {', '.join(repr(k) for k in FITS)}, or leave it out")
    if corr not in (None, "spearman"):
        raise JuneError(f"corr='{corr}': use 'spearman'. For Pearson's r, fit='linear' shows R², which is r squared")
    d = _filled(df, x, y)

    fig, ax = _figure(width, height, 0.62)
    f = Figure(fig, ax, "scatter", title)
    import pandas as pd
    xv = mdates.date2num(d[x]) if dates else d[x].to_numpy(dtype=float)
    first = xv.min() if dates else 0  # fits count days from the first date
    numeric_colour = grp is not None and pd.api.types.is_numeric_dtype(d[grp]) and d[grp].nunique() > 9
    if sz:
        v = d[sz].to_numpy(dtype=float)
        lo_s, hi_s = np.nanmin(v), np.nanmax(v)
        area = lambda q: 10 + 250 * (q - lo_s) / (hi_s - lo_s or 1)  # noqa: E731
        sizes = area(v)
    else:
        sizes = 14
    yv = d[y].to_numpy(dtype=float)
    if fit == "logistic" and len(np.unique(yv)) == 2:
        # two outcomes: nudge the points inward so dense stretches show as a thicker band
        lo_o, hi_o = np.unique(yv)
        nudge = np.random.default_rng(0).uniform(0, 0.06 * (hi_o - lo_o), len(yv))
        yv = np.where(yv == lo_o, yv + nudge, yv - nudge)
    bar_args, cmap = None, None
    if grp and numeric_colour:
        num_style = _legend_choice(legend, "classbar", (*CLASSED, "circles"))
        numbers = d[grp].to_numpy(dtype=float)
        cm, norm, edges = _make_scale(numbers[np.isfinite(numbers)], num_style, _ramp_id(palette, "sequential"), breaks, 6, pale=True)
        if _panel and _panel["scale"]:
            cm, norm, edges = _panel["scale"]
        ax.scatter(xv, yv, c=d[grp], cmap=cm, norm=norm, s=sizes, lw=0, zorder=3)
        bar_args = (cm, norm, _bar_title(legend_title) if legend_title is not None else grp, _edge_fmt(edges))
        f.scale = dict(column=grp, values=numbers, center=None, classes=6, title=bar_args[2], pale=True,
                       palette=_ramp_id(palette, "sequential"))
    elif grp:
        levels = _levels(d[grp], order)
        cmap = _cat_colours(levels, palette)
        for lv in levels:
            m = (d[grp] == lv).to_numpy()
            ax.scatter(xv[m], yv[m], s=sizes[m] if sz else sizes, color=cmap[lv], lw=0, zorder=3,
                       alpha=0.55 if fit == "logistic" else 0.9)
    else:
        one = _cat_colours(["_"], palette)["_"]
        ax.scatter(xv, yv, s=sizes, color=one, lw=0, zorder=3, alpha=0.55 if fit == "logistic" else 1)

    if fit_by_group and (grp is None or numeric_colour):
        raise JuneError("fit_by_group=True needs colour= to name a column of categories")
    parts = [(lv, (d[grp] == lv).to_numpy(), cmap[lv]) for lv in levels] if fit_by_group else \
        [(None, np.ones(len(d), bool), None)]
    f.stats, lines = [], []
    for lv, m, col in parts:
        xs, ys = xv[m] - first, d[y].to_numpy(dtype=float)[m]
        row = {"group": lv, "n": len(xs)}
        if fit:
            res = _fit(fit, xs, ys, lv)
            line_col = col or _ink()
            ax.fill_between(res["gx"] + first, res["lo"], res["hi"], color=col or core.MUTED, alpha=0.15, lw=0, zorder=2)
            ax.plot(res["gx"] + first, res["fy"], color=line_col, lw=1.1, zorder=4)
            row.update({k: v for k, v in res.items() if k not in ("gx", "fy", "lo", "hi")})
        if corr:
            row["rho"], row["rho_p"] = _spearman(xs, ys)
        f.stats.append(row)
        lines.append((_stat_text(row, fit, corr, show_n, show_p, lv), col or _ink()))
    if zero:
        ax.axhline(0, color=core.MUTED, lw=0.8, zorder=2)
    if dates:
        ax.xaxis_date(getattr(d[x].dt, "tz", None))
        edge = 0.02 * (np.ptp(xv) or 1)
        ax.set_xlim(*(xlim or (xv.min() - edge, xv.max() + edge)))
    else:
        ax.set_xlim(*(xlim or _grid_ends(ax.xaxis, xv.min(), xv.max(), integer=_is_years(d[x].to_numpy()))))
        ax.xaxis.set_major_formatter(_Numbers(plain=_is_years(d[x].to_numpy())))
    if fit == "logistic" and not ylim:
        # two outcomes: hug them, as round limits would add values y can't take
        lo_y, hi_y = d[y].min(), d[y].max()
        ylim = (lo_y - 0.05 * (hi_y - lo_y), hi_y + 0.05 * (hi_y - lo_y))
    ax.set_ylim(*(ylim or _roomy(d[y].min(), d[y].max(), zero=zero)))
    ax.yaxis.set_major_formatter(_Numbers(format))
    _grid(ax)
    _titles(ax, title, _label(_axis_title(xlabel, x), xunit),
            _label(_axis_title(ylabel, y), unit or yunit))

    specs = []
    if numeric_colour:
        style = num_style
        if style in CLASSED:
            specs.append(dict(style=style, classes=bar_args, values=d[grp].to_numpy(dtype=float)))
    elif grp:
        f.key = dict(column=grp, cmap=cmap, symbol="dot")
        style = _legend_choice(legend, "inline", ("inline", "keybox", "plate", "circles"))
        if style != "circles":
            specs.append(_keyed(style, "inline", cmap, "dot", legend_title, grp))
    else:
        style = _legend_choice(legend, "circles" if sz else None, ("circles",) if sz else ())
    if sz and style is not None:
        vals = _size_keys(lo_s, hi_s)
        names = [_Numbers()(q) if q != int(q) else f"{int(q):,}" for q in vals]
        size_title = _bar_title(legend_title) if (legend_title is not None and not grp) else sz
        specs.append(dict(style="circles", sizes=(names, [math.sqrt(area(q)) / 2 for q in vals]), title=size_title))
    if fit or corr:
        specs.append(dict(style="stats", lines=lines))
    return _finish(f, *specs)


def _size_keys(lo, hi):
    """Three round values spread across the size range: small, middle, large."""
    ticks = [q for q in MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(lo, hi) if lo <= q <= hi]
    if len(ticks) < 3:
        return ticks or [lo, hi]
    return [ticks[0], ticks[len(ticks) // 2], ticks[-1]]


FITS = {
    "linear": "fit='linear': least-squares line and 95 % band; shows R²",
    "exponential": "fit='exponential': y = a × e^(bx), fitted on log y (every y above zero); shows R² (log y)",
    "logistic": "fit='logistic': logistic regression on a y with two values, drawn in y's units; shows pseudo R²",
}
CORRS = {"spearman": "corr='spearman': rank correlation, no line; shows ρ"}


def _p_two_sided(t, dof=None):
    """Two-sided p for a t statistic (a z statistic when dof is None)."""
    try:
        from scipy import stats
        return float(2 * (stats.t.sf(abs(t), dof) if dof else stats.norm.sf(abs(t))))
    except ImportError:
        return math.erfc(abs(t) / math.sqrt(2))


def _ols(xs, ys):
    """Line, R², slope p and the 95 % band of the line, on a 100-point grid."""
    n = len(xs)
    b, a = np.polyfit(xs, ys, 1)
    resid = ys - (a + b * xs)
    s = math.sqrt((resid ** 2).sum() / (n - 2))
    sxx = ((xs - xs.mean()) ** 2).sum()
    gx = np.linspace(xs.min(), xs.max(), 100)
    fy = a + b * gx
    half = _t975(n - 2) * s * np.sqrt(1 / n + (gx - xs.mean()) ** 2 / sxx)
    sst = ((ys - ys.mean()) ** 2).sum()
    r2 = 1 - (resid ** 2).sum() / sst if sst else 0.0
    p = _p_two_sided(b / (s / math.sqrt(sxx)), n - 2) if s and sxx else 0.0
    return dict(gx=gx, fy=fy, lo=fy - half, hi=fy + half, intercept=a, slope=b, r2=r2, p=p)


def _fit(kind, xs, ys, group=None):
    """A fitted line, its 95 % band, and the statistic that suits the model."""
    where = f" in group '{group}'" if group is not None else ""
    if len(xs) < 3 or np.ptp(xs) == 0:
        raise JuneError(f"fit='{kind}' needs at least three points with different x{where}")
    if kind == "linear":
        return _ols(xs, ys)
    if kind == "exponential":
        if (ys <= 0).any():
            raise JuneError(f"fit='exponential' needs every y above zero{where}; it is fitted on log y")
        res = _ols(xs, np.log(ys))
        for k in ("fy", "lo", "hi"):
            res[k] = np.exp(res[k])
        return res
    return _logistic(xs, ys, where)


def _logistic(xs, ys, where):
    """Logistic regression of a two-valued y on x, drawn in the units of y, with McFadden's pseudo R²."""
    vals = np.unique(ys)
    if len(vals) != 2:
        raise JuneError(f"fit='logistic' needs y with exactly two values, such as 0 and 1{where}; "
                        f"this y has {len(vals)}")
    lo_v, hi_v = vals
    yy = (ys == hi_v).astype(float)
    X = np.column_stack([np.ones_like(xs), xs])
    beta = np.zeros(2)
    for _ in range(100):
        mu = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
        w = np.clip(mu * (1 - mu), 1e-9, None)
        step = np.linalg.solve(X.T @ (X * w[:, None]), X.T @ (yy - mu))
        beta = beta + step
        if np.abs(step).max() < 1e-9:
            break
    if abs(beta[1]) * np.ptp(xs) > 60:
        raise JuneError(f"fit='logistic': x separates the two outcomes completely{where}, so the curve is a step")
    mu = 1 / (1 + np.exp(-(X @ beta)))
    cov = np.linalg.inv(X.T @ (X * (mu * (1 - mu))[:, None]))
    gx = np.linspace(xs.min(), xs.max(), 100)
    G = np.column_stack([np.ones_like(gx), gx])
    eta = G @ beta
    se = np.sqrt(np.einsum("ij,jk,ik->i", G, cov, G))
    to_y = lambda e: lo_v + (hi_v - lo_v) / (1 + np.exp(-e))  # noqa: E731
    eps = 1e-12
    ll = (yy * np.log(mu + eps) + (1 - yy) * np.log(1 - mu + eps)).sum()
    p0 = yy.mean()
    ll0 = len(yy) * (p0 * math.log(p0) + (1 - p0) * math.log(1 - p0))
    return dict(gx=gx, fy=to_y(eta), lo=to_y(eta - 1.96 * se), hi=to_y(eta + 1.96 * se),
                intercept=beta[0], slope=beta[1], odds_ratio=math.exp(beta[1]), pseudo_r2=1 - ll / ll0,
                p=_p_two_sided(beta[1] / math.sqrt(cov[1, 1])))


def _spearman(xs, ys):
    import pandas as pd
    n = len(xs)
    if n < 3:
        raise JuneError("corr='spearman' needs at least three points")
    rx, ry = pd.Series(xs).rank().to_numpy(), pd.Series(ys).rank().to_numpy()
    r = float(np.corrcoef(rx, ry)[0, 1])
    t = r * math.sqrt((n - 2) / max(1e-12, 1 - r * r))
    return r, _p_two_sided(t, n - 2)


def _p_text(p):
    if p < 0.001:
        return "p < 0.001"
    return f"p = {p:.2f}" if p >= 0.01 else f"p = {p:.3f}"


def _stat_text(row, fit, corr, show_n, show_p, group):
    """One line of fit statistics: the measure, then n and p when asked for."""
    bits = []
    if fit == "logistic":
        bits.append(f"pseudo R² = {row['pseudo_r2']:.2f}")
    elif fit == "exponential":
        bits.append(f"R² = {row['r2']:.2f} (log y)")
    elif fit:
        bits.append(f"R² = {row['r2']:.2f}")
    if fit and show_p:
        bits.append(_p_text(row["p"]))
    if corr:
        bits.append(f"ρ = {row['rho']:.2f}".replace("-", "−"))
        if show_p:
            bits.append(_p_text(row["rho_p"]))
    if show_n:
        bits.append(f"n = {row['n']:,}")
    head = f"{group}: " if group is not None else ""
    return head + ", ".join(bits)


def _one_value(v):
    return v.max() - v.min() <= 1e-12 * np.abs(v).max()


def _auto_breaks(v, classes, center=None):
    v = v[np.isfinite(v)]
    if center is None and _one_value(v):
        v = v[0] + np.array([-1, 1]) * (abs(v[0]) / 10 or 1)
    if center is not None:
        m = np.max(np.abs(v - center)) or 1
        half = max(2, classes // 2)
        step = MaxNLocator(nbins=half, steps=[1, 2, 2.5, 5, 10]).tick_values(0, m)
        step = step[1] - step[0]
        k = math.ceil(m / step)
        return [center + step * i for i in range(-k, k + 1)]
    for nbins in range(classes, classes + 8):
        edges = builtins.list(MaxNLocator(nbins=nbins, steps=[1, 2, 2.5, 5, 10]).tick_values(v.min(), v.max()))
        while edges[1] <= v.min() and len(edges) > 3:
            edges.pop(0)
        while edges[-2] >= v.max() and len(edges) > 3:
            edges.pop()
        if 5 <= len(edges) - 1 <= 9:
            break
    return edges


def _jenks(v, classes):
    """Fisher-Jenks natural breaks: the class edges with the least variance inside classes."""
    x = np.sort(v)
    if len(x) > 1000:
        x = x[np.round(np.linspace(0, len(x) - 1, 1000)).astype(int)]
    n, k = len(x), min(classes, len(np.unique(x)))
    s, q = np.concatenate([[0], np.cumsum(x)]), np.concatenate([[0], np.cumsum(x ** 2)])
    cost = lambda i, j: q[j] - q[i] - (s[j] - s[i]) ** 2 / (j - i)  # noqa: E731
    best, cut = np.full((k + 1, n + 1), np.inf), np.zeros((k + 1, n + 1), int)
    best[0, 0] = 0
    for c in range(1, k + 1):
        for j in range(c, n + 1):
            i = np.arange(c - 1, j)
            total = best[c - 1, i] + cost(i, j)
            cut[c, j] = i[total.argmin()]
            best[c, j] = total.min()
    edges, j = [x[-1]], n
    for c in range(k, 0, -1):
        j = cut[c, j]
        edges.append(x[j] if j else x[0])
    return edges[::-1]


def _tidy_edges(edges):
    """Edges rounded to 1 or 5 times a power of ten, moving none by more than a tenth of the narrowest class.
    The outer two round outwards."""
    e = np.unique(np.asarray(edges, dtype=float))
    if len(e) < 2:
        return [float(e[0]), float(e[0]) + 1]
    most = np.diff(e).min() / 5
    unit = 10.0 ** math.floor(math.log10(most) + 1e-9)
    unit *= 5 if 5 * unit <= most * (1 + 1e-9) else 1
    out = [math.floor(e[0] / unit + 1e-9), *(math.floor(v / unit + 0.5) for v in e[1:-1]), math.ceil(e[-1] / unit - 1e-9)]
    return [float(f"{v * unit:.12g}") for v in dict.fromkeys(out)]


def _class_edges(v, breaks, classes, center=None, style=None):
    """Class edges for number colours: breaks= as a list or a method, or round ones."""
    if isinstance(breaks, str):
        how = breaks.strip().lower().rstrip("s")
        if how not in ("quantile", "jenk", "round"):
            raise JuneError(f"breaks='{breaks}': use 'quantiles', 'jenks', 'round' or a list of class edges")
        if how != "round" and _one_value(v):
            how = "round"
        if how == "quantile":
            return _tidy_edges(np.quantile(v, np.linspace(0, 1, classes + 1)))
        if how == "jenk":
            return _tidy_edges(_jenks(v, classes))
        breaks = None
    if breaks is not None:
        return builtins.list(breaks)
    return _sigma_breaks(v, center) if style == "sigma" else _auto_breaks(v, classes, center)


def _make_scale(v, style, pid, breaks, classes, center=None, pale=False):
    """Colormap, norm and class edges for a number column. pale=True leaves out the lightest colour of a
    sequential palette, which hardly shows on the paper."""
    edges = _class_edges(v, breaks, classes, center, style)
    n = len(edges) - 1
    if style in SMOOTH:
        _no_breaks(breaks, style)
        lo, hi = v.min(), v.max()
        if center is not None:
            far = max(abs(lo - center), abs(hi - center))
            lo, hi = center - far, center + far
        return *_smooth(pid, lo, hi, 1 / (n + 1) if pale else 0), edges
    if pale:
        return (mpl.colors.ListedColormap(core.colors(pid, n + 1)[1:]), mpl.colors.BoundaryNorm(edges, n, clip=True), edges)
    return *core.classed(pid, edges), edges


def _sigma_breaks(vals, center):
    """Class edges one standard deviation apart around center, two to four each way."""
    v = vals[np.isfinite(vals)]
    sd = float(v.std(ddof=1)) if len(v) > 1 else 0
    if not sd:
        raise JuneError("legend='sigma' needs values that differ: their standard deviation is 0")
    k = min(4, max(2, math.ceil(np.max(np.abs(v - center)) / sd - 1e-9)))
    return [center + sd * i for i in range(-k, k + 1)]


def _no_breaks(breaks, style):
    if breaks:
        raise JuneError(f"legend='{style}' draws continuous colour, so breaks= has nothing to set; leave breaks= "
                        "out, or use legend='classbar'")


def _edge_fmt(edges):
    step = min(abs(b - a) for a, b in zip(edges, edges[1:]))
    if step >= 1 and all(float(e).is_integer() for e in edges):
        return "{:,.0f}"
    d = max(1, int(math.ceil(-math.log10(step) - 1e-9))) if step < 1 else 1
    exact = lambda k: all(abs(e * 10 ** k - round(e * 10 ** k)) < 1e-6 for e in edges)  # noqa: E731
    d += not exact(d) and exact(d + 1)  # 0.025, 0.05, 0.075
    return "{:,.%df}" % d


@_no_stray_figure
def histogram(data, x, bins="auto", colour=None, color=None, group=None, density=False, gaps=True, kde=False,
              mean=False, median=False, bandwidth=None, order=None,
              palette=None, title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None, yunit=None,
              legend="auto", legend_title=None, width="full", height=None, xlim=None,
              ylim=None, format=None):
    """Show how one number is distributed. With colour=, each group is an outline on the same axes.
    gaps=False lets the bins touch; kde=True adds a smooth density curve; mean= and median= add vertical
    lines, named in the key."""
    df = _frame(data)
    _col(df, x, "x")
    _numeric(df, x, "x")
    grp = _col(df, _group_arg(colour, color, group), "colour")
    d = _filled(df, x)
    edges = np.histogram_bin_edges(d[x].to_numpy(dtype=float), bins=bins)

    fig, ax = _figure(width, height)
    f = Figure(fig, ax, "histogram", title)
    top = 0
    if grp:
        levels = _levels(d[grp], order)
        cmap = _cat_colours(levels, palette)
        for lv in levels:
            vals = d[d[grp] == lv][x].to_numpy(dtype=float)
            counts, _, _ = ax.hist(vals, bins=edges, density=density, histtype="step", color=cmap[lv], lw=1.4,
                                   zorder=3)
            top = max(top, counts.max())
    else:
        one = _cat_colours(["_"], palette)["_"]
        edge = dict(edgecolor=mpl.rcParams["axes.facecolor"], lw=0.5) if gaps else dict(edgecolor="none", lw=0)
        counts, _, _ = ax.hist(d[x].to_numpy(dtype=float), bins=edges, density=density, color=one, zorder=3,
                               **edge)
        top = counts.max()
    groups = [(lv, d[d[grp] == lv][x].to_numpy(dtype=float), cmap[lv]) for lv in levels] if grp else \
        [(None, d[x].to_numpy(dtype=float), _ink())]
    if kde:
        width_bin = edges[1] - edges[0]
        gx = np.linspace(edges[0], edges[-1], 200)
        for lv, vals, col in groups:
            ky = _gaussian_kde(vals, gx, bandwidth) * (1 if density else len(vals) * width_bin)
            ax.plot(gx, ky, color=col, lw=1.4, zorder=4)
            top = max(top, ky.max())
    extra = []
    for show, stat, dash, name in ((mean, np.mean, "-", "Mean"), (median, np.median, (0, (4, 2.5)), "Median")):
        if not show:
            continue
        for lv, vals, col in groups:
            ax.axvline(stat(vals), color=col, lw=1.2, ls=dash, zorder=5)
        extra.append((Line2D([], [], color=_ink(), lw=1.2, ls=dash), name))
    ax.set_ylim(*(ylim or _bar_limits(0, top)))
    ax.set_xlim(*(xlim or _grid_ends(ax.xaxis, edges[0], edges[-1])))
    ax.yaxis.set_major_formatter(_Numbers(format))
    ax.xaxis.set_major_formatter(_Numbers(plain=_is_years(d[x].to_numpy())))
    _grid(ax)
    default_y = "Proportion" if density else "Count"
    _titles(ax, title, _label(_axis_title(xlabel, x), xunit),
            _label(_axis_title(ylabel, default_y), unit or yunit))
    f.extra = extra
    f.key = dict(column=grp, cmap=cmap, symbol="line") if grp else None
    if not grp:
        style = _legend_choice(legend, "inline" if extra else None, ("inline", "keybox", "plate") if extra else ())
        text, align = _placed_title(legend_title)
        return _finish(f, dict(style=style, cmap={}, symbol="line", title=text, align=align, extra=extra) if style else None)
    spec = _keyed(legend, "inline", cmap, "line", legend_title, grp)
    if spec:
        spec["extra"] = extra
    return _finish(f, spec)


def _gaussian_kde(vals, grid, bandwidth=None):
    """Gaussian kernel density on a grid; Scott's rule for the bandwidth unless one is given."""
    v = vals[np.isfinite(vals)]
    if len(v) < 2 and not bandwidth:
        raise JuneError("kde=True needs at least two values")
    bw = float(bandwidth) if bandwidth else 1.06 * v.std(ddof=1) * len(v) ** -0.2
    if bw <= 0:
        raise JuneError("bandwidth= must be a positive number in the units of x")
    u = (grid[:, None] - v[None, :]) / bw
    return np.exp(-0.5 * u ** 2).sum(axis=1) / (len(v) * bw * math.sqrt(2 * math.pi))


@_no_stray_figure
def box(data, x, y, orient="v", points=True, colour=None, color=None, group=None, order=None, palette=None,
        title=None, xlabel="auto", ylabel="auto",
        unit=None, xunit=None, yunit=None, legend=None, width="full", height=None, xlim=None, ylim=None,
        format=None):
    """Compare spread across categories: plain boxes with whiskers, raw values beside them."""
    df = _frame(data)
    _col(df, x, "x")
    _col(df, y, "y")
    _numeric(df, y, "y")
    grp = _group_arg(colour, color, group)
    if grp is not None and grp != x:
        raise JuneError(f"a box chart colours each box by its category: use colour='{x}', or leave colour out")
    d = _filled(df, x, y)
    cats = _levels(d[x], order)
    o = _orient(orient) or "v"
    user_lim = _value_limits(o, xlim, ylim, "box")
    n = len(cats)
    if height is None and o == "h":
        height = max(2.4, 0.42 * n + 1.1)
    fig, ax = _figure(width, height)
    f = Figure(fig, ax, "box", title)
    if grp:
        cmap = _cat_colours(cats, palette)
    else:
        one = _cat_colours(["_"], palette)["_"]
        cmap = {c: one for c in cats}
    groups = [d[d[x] == c][y].to_numpy(dtype=float) for c in cats]
    pos = np.arange(n)
    paper = np.array(mpl.colors.to_rgb(mpl.rcParams["axes.facecolor"]))
    turn = {"orientation": "vertical" if o == "v" else "horizontal"} if _mpl_at_least(3, 10) else {"vert": o == "v"}
    for i, (c, g) in enumerate(zip(cats, groups)):
        col = cmap[c]
        fill = tuple(0.18 * np.array(mpl.colors.to_rgb(col)) + 0.82 * paper)
        ax.boxplot([g], positions=[i], widths=0.42, **turn, patch_artist=True, showfliers=not points,
                   boxprops=dict(facecolor=fill, edgecolor=col, lw=0.9),
                   medianprops=dict(color=col, lw=1.6), whiskerprops=dict(color=col, lw=0.9),
                   capprops=dict(lw=0), flierprops=dict(marker="o", ms=2.5, mfc=core.MUTED, mew=0), zorder=3)
    if points:
        rng = np.random.default_rng(0)
        for i, g in enumerate(groups):
            j = i + 0.33 + rng.uniform(-0.05, 0.05, len(g))
            if o == "v":
                ax.scatter(j, g, s=6, color=core.MUTED, lw=0, alpha=0.7, zorder=2)
            else:
                ax.scatter(g, j, s=6, color=core.MUTED, lw=0, alpha=0.7, zorder=2)
    allv = np.concatenate(groups) if groups else np.array([0.0])
    vlim = user_lim or _roomy(np.nanmin(allv), np.nanmax(allv))
    names = [str(c) for c in cats]
    h_label, v_label = _oriented(o, x, y, xlabel, ylabel, unit, xunit, yunit)
    if o == "v":
        ax.set_xticks(pos, names)
        ax.set_xlim(-0.6, n - 0.4 + (0.2 if points else 0))
        ax.set_ylim(*vlim)
        ax.yaxis.set_major_formatter(_Numbers(format))
        _grid(ax, x_value=False)
    else:
        ax.set_yticks(pos, names)
        ax.set_ylim(n - 0.4 + (0.2 if points else 0), -0.6)
        ax.set_xlim(*vlim)
        ax.xaxis.set_major_formatter(_Numbers(format))
        _grid(ax, y_value=False)
    _titles(ax, title, h_label, v_label)
    return _finish(f, _keyed(legend, None, cmap if grp else None, "square", None, x))


@_no_stray_figure
def raincloud(data, x, y, orient="v", points=True, colour=None, color=None, group=None, bandwidth=None,
              order=None, palette=None, title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None, yunit=None,
              legend=None, width="full", height=None, xlim=None, ylim=None, format=None):
    """Show the shape, the spread and every value per category: a half violin, a plain box and the raw
    values side by side, each category in its own palette colour. The axis names the categories, so
    there is no legend. bandwidth= is the kernel width in data units."""
    df = _frame(data)
    _col(df, x, "x")
    _col(df, y, "y")
    _numeric(df, y, "y")
    grp = _group_arg(colour, color, group)
    if grp is not None and grp != x:
        raise JuneError(f"a raincloud colours each category by itself: use colour='{x}', or leave colour out")
    d = _filled(df, x, y)
    cats = _levels(d[x], order)
    o = _orient(orient) or "v"
    user_lim = _value_limits(o, xlim, ylim, "raincloud")
    groups = [d[d[x] == c][y].to_numpy(dtype=float) for c in cats]
    allv = np.concatenate(groups)
    span = float(allv.max() - allv.min()) or 1.0
    bw = float(bandwidth) if bandwidth else span / 22
    if bw <= 0:
        raise JuneError("bandwidth= must be a positive number in the units of y")
    n = len(cats)
    if height is None and o == "h":
        height = max(2.8, 1.0 * n + 1.2)
    fig, ax = _figure(width, height)
    f = Figure(fig, ax, "raincloud", title)
    cmap = _cat_colours(cats, palette)

    # Epanechnikov kernel; one width scale so groups compare
    dens = []
    for g in groups:
        t = np.linspace(g.min() - bw, g.max() + bw, 120)
        u = (t[:, None] - g[None, :]) / bw
        dens.append((t, (0.75 * np.clip(1 - u ** 2, 0, None)).sum(axis=1) / (len(g) * bw)))
    top = max(k.max() for _, k in dens) or 1.0
    box, gap, cloud, rain = 0.07, 0.04, 0.36, 0.22
    paper = mpl.rcParams["axes.facecolor"]
    rng = np.random.default_rng(0)
    side = -1  # left of a vertical box, above a horizontal one

    def put(cat_pos, values):
        return (cat_pos, values) if o == "v" else (values, cat_pos)

    for i, (c, g) in enumerate(zip(cats, groups)):
        col = cmap[c]
        t, k = dens[i]
        edge = i + side * (box + gap + cloud * k / top)
        base = np.full_like(t, i + side * (box + gap))
        if o == "v":
            ax.fill_betweenx(t, base, edge, color=col, alpha=0.5, lw=0, zorder=2)
        else:
            ax.fill_between(t, base, edge, color=col, alpha=0.5, lw=0, zorder=2)
        ax.plot(*put(edge, t), color=col, lw=0.9, zorder=3)
        if points:
            j = i - side * (box + gap + rng.uniform(0, rain, len(g)))
            ax.scatter(*put(j, g), s=9, color=col, alpha=0.45, lw=0, zorder=3)
        q1, med, q3 = np.percentile(g, [25, 50, 75])
        iqr = q3 - q1
        lo_w, hi_w = g[g >= q1 - 1.5 * iqr].min(), g[g <= q3 + 1.5 * iqr].max()
        ax.plot(*put([i, i], [lo_w, hi_w]), color=_ink(), lw=0.9, zorder=4)
        rect = Rectangle((i - box, q1), 2 * box, q3 - q1) if o == "v" else Rectangle((q1, i - box), q3 - q1, 2 * box)
        rect.set(facecolor=paper, edgecolor=_ink(), lw=0.9, zorder=5)
        ax.add_patch(rect)
        ax.plot(*put([i - box, i + box], [med, med]), color=_ink(), lw=1.6, zorder=6, solid_capstyle="butt")

    # limits follow the data, not the kernel tails, unless there is only one value
    pad = 0.03 * span if np.ptp(allv) else bw
    lo_v = allv.min() - pad
    lo_v = 0.0 if allv.min() >= 0 > lo_v and np.ptp(allv) else lo_v
    vlim = user_lim or _nice_limits(lo_v, allv.max() + pad)
    names = [str(c) for c in cats]
    pos = np.arange(n)
    reach = box + gap + cloud + 0.02, box + gap + rain + 0.06
    h_label, v_label = _oriented(o, x, y, xlabel, ylabel, unit, xunit, yunit)
    if o == "v":
        ax.set_xticks(pos, names)
        ax.set_xlim(-reach[0], n - 1 + reach[1])
        ax.set_ylim(*vlim)
        ax.yaxis.set_major_formatter(_Numbers(format))
        _grid(ax, x_value=False)
    else:
        ax.set_yticks(pos, names)
        ax.set_ylim(n - 1 + reach[1], -reach[0])
        ax.set_xlim(*vlim)
        ax.xaxis.set_major_formatter(_Numbers(format))
        _grid(ax, y_value=False)
    _titles(ax, title, h_label, v_label)
    return _finish(f, _keyed(legend, None, cmap, "square", None, x))


@_no_stray_figure
def ridgeline(data, x, y, overlap=1.8, bandwidth=None, colour=None, color=None, group=None, order=None, palette=None,
              title=None, xlabel="auto", ylabel="auto", unit=None, xunit=None, yunit=None, legend=None, width="full",
              height=None, xlim=None, ylim=None, format=None):
    """Show how a distribution changes over an ordered series: a density curve of x for each category of y, the
    first at the top, all on one height scale. overlap= is how many rows the tallest curve reaches."""
    df = _frame(data)
    _col(df, x, "x")
    _col(df, y, "y")
    import pandas as pd
    if not pd.api.types.is_numeric_dtype(df[x]) and pd.api.types.is_numeric_dtype(df[y]):
        raise JuneError(f"x= takes the numbers and y= the categories in a ridgeline chart: use x='{y}', y='{x}'")
    _numeric(df, x, "x")
    grp = _group_arg(colour, color, group)
    if grp is not None and grp != y:
        raise JuneError(f"a ridgeline chart colours each ridge by its category: use colour='{y}', or leave colour out")
    if isinstance(overlap, bool) or not isinstance(overlap, (int, float)) or not overlap > 0:
        raise JuneError(f"overlap={overlap!r}: give a number above 0, the rows the tallest ridge reaches, for example overlap=1.8")
    lims = _value_limits("h", xlim, ylim, "ridgeline")
    d = _filled(df, x, y)
    cats = _levels(d[y], order)
    groups = [d[d[y] == c][x].to_numpy(dtype=float) for c in cats]
    for c, g in zip(cats, groups):
        if np.ptp(g) == 0 and bandwidth is None:
            raise JuneError(f"a ridge needs at least two different values, but '{c}' has only one; leave it out, or set bandwidth=")
    n = len(cats)
    fig, ax = _figure(width, height or max(2.4, 0.42 * (n - 1 + overlap) + 1.1))
    f = Figure(fig, ax, "ridgeline", title)
    cmap = _cat_colours(cats, palette) if grp else dict.fromkeys(cats, _cat_colours(["_"], palette)["_"])

    v = d[x].to_numpy(dtype=float)
    ends = _grid_ends(ax.xaxis, v.min(), v.max(), integer=_is_years(d[x]))
    ax.set_xlim(*(lims or ends))
    t = np.linspace(*sorted(ax.get_xlim()), 512)
    dens = [_gaussian_kde(g, t, bandwidth) for g in groups]
    top = max(k.max() for k in dens) or 1.0
    for i, (c, k) in enumerate(zip(cats, dens)):
        edge = i - overlap * k / top
        seen = k > 0.003 * top  # leaves the flat tails out
        ax.fill_between(t, i, edge, where=seen, color=cmap[c], lw=0, zorder=2 + i / n)
        ax.plot(t, np.where(seen, edge, np.nan), color=mpl.rcParams["axes.facecolor"], lw=1.2, zorder=2 + i / n)
    ax.set_yticks(np.arange(n), [str(c) for c in cats])
    ax.set_ylim(n - 0.8, min(i - overlap * k.max() / top for i, k in enumerate(dens)) - 0.1)
    ax.xaxis.set_major_formatter(_Numbers(format, plain=_is_years(d[x])))
    _grid(ax, y_value=False)
    ax.yaxis.set_minor_locator(mpl.ticker.FixedLocator(np.arange(0.5, n - 1)))
    _titles(ax, title, *_oriented("h", y, x, xlabel, ylabel, unit, xunit, yunit))
    return _finish(f, _keyed(legend, None, cmap if grp else None, "square", None, y))


@_no_stray_figure
def dumbbell(data, x, start, end, labels=None, order=None, palette=None, title=None, xlabel="auto", ylabel="auto",
             unit=None, xunit=None, yunit=None, legend="auto", legend_title=None, width="full",
             height=None, xlim=None, ylim=None, format=None):
    """Compare two values per category, such as before and after. Sorted by end unless order= is given."""
    df = _frame(data)
    _col(df, x, "x")
    for c, r in ((start, "start"), (end, "end")):
        _col(df, c, r)
        _numeric(df, c, r)
    d = _filled(df, x, start, end)
    if d[x].duplicated().any():
        raise JuneError(f"each category in '{x}' needs one row for a dumbbell; some appear more than once")
    d = d.set_index(x)
    cats = _levels(d.index.to_series(), order) if order else builtins.list(d.sort_values(end).index)[::-1]
    lims = _value_limits("h", xlim, ylim, "dumbbell")
    n = len(cats)
    ramp = core.colors(_ramp_id(palette, "sequential"), 7)
    light, dark = ramp[2], ramp[5]
    fig, ax = _figure(width, height or max(2.4, 0.3 * n + 1.2))
    f = Figure(fig, ax, "dumbbell", title)
    pos = np.arange(n)
    a = d.loc[cats, start].to_numpy(dtype=float)
    b = d.loc[cats, end].to_numpy(dtype=float)
    ax.hlines(pos, a, b, color=core.MUTED, lw=1.2, zorder=2)
    ax.scatter(a, pos, s=36, color=light, lw=0, zorder=3)
    ax.scatter(b, pos, s=36, color=dark, lw=0, zorder=4)
    ax.set_yticks(pos, [str(c) for c in cats])
    ax.set_ylim(n - 0.4, -0.6)
    ax.set_xlim(*(lims or _roomy(min(a.min(), b.min()), max(a.max(), b.max()))))
    ax.xaxis.set_major_formatter(_Numbers(format))
    _grid(ax, y_value=False)
    _titles(ax, title, *_oriented("h", "", "", xlabel, ylabel, unit, xunit, yunit))
    names = labels or (start, end)
    ends = {str(names[0]): light, str(names[1]): dark}
    f.key = dict(column=tuple(names), cmap=ends, symbol="dot")
    return _finish(f, _keyed(legend, "inline", ends, "dot", legend_title, None))


@_no_stray_figure
def heatmap(data, x, y, value, breaks=None, classes=7, palette=None, center=None, labels=False, stat="mean",
            order=None, yorder=None, title=None, xlabel="auto", ylabel="auto", unit=None, legend="auto",
            legend_title=None, width="full", height=None, format=None):
    """Show a number across two categories in classed colour. center= makes the palette diverging
    around that value."""
    df = _frame(data)
    for c, r in ((x, "x"), (y, "y"), (value, "value")):
        _col(df, c, r)
    _numeric(df, value, "value", finite=False)
    _filled(df.assign(**{value: df[value].replace([np.inf, -np.inf], np.nan)}), x, y, value)
    if not 5 <= classes <= 9 and breaks is None:
        raise JuneError("classes= should be between 5 and 9")
    s = _summarise(df, [y, x], value, stat, None)
    xs = _levels(s[x], order)
    ys = _levels(s[y], yorder)
    grid = s.pivot(index=y, columns=x, values="value").reindex(index=ys, columns=xs)
    vals = grid.to_numpy(dtype=float)
    kind_pal = "diverging" if center is not None else "sequential"
    style = _legend_choice(legend, "classbar", CLASSED if center is None else CLASSED + DIVERGING)
    pid = _ramp_id(palette, kind_pal)
    cm, norm, edges = _make_scale(vals[np.isfinite(vals)], style, pid, breaks, classes, center)
    if _panel and _panel["scale"]:
        cm, norm, edges = _panel["scale"]

    w = WIDTHS.get(width, width) if isinstance(width, str) else width
    fig, ax = _figure(width, height or min(9, max(2.6, 0.32 * len(ys) + 1.8)))
    f = Figure(fig, ax, "heatmap", title)
    ax.pcolormesh(np.arange(len(xs) + 1), np.arange(len(ys) + 1), np.ma.masked_invalid(vals), cmap=cm, norm=norm,
                  edgecolor=mpl.rcParams["axes.facecolor"], lw=0.6)
    ax.set_xticks(np.arange(len(xs)) + 0.5, [str(v) for v in xs])
    ax.set_yticks(np.arange(len(ys)) + 0.5, [str(v) for v in ys])
    ax.set_xlim(0, len(xs))
    ax.set_ylim(len(ys), 0)
    ax.tick_params(which="both", length=0)
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    cell_px = 72 * w * 0.8 / max(1, len(xs))
    if max(len(str(v)) for v in xs) * 0.55 * mpl.rcParams["xtick.labelsize"] > cell_px:
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")
    fmt = format or _edge_fmt(edges)
    if labels:
        texts = []
        for i in range(len(ys)):
            for j in range(len(xs)):
                v = vals[i, j]
                if np.isfinite(v):
                    rgb = cm(norm(v))[:3]
                    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
                    t = fmt.format(v)
                    if float(t.replace(",", "")) == 0:
                        t = t.lstrip("-")  # no −0
                    t = t.replace("-", "−")
                    ax.text(j + 0.5, i + 0.5, t, ha="center", va="center", fontsize=mpl.rcParams["xtick.labelsize"],
                            color=core.INK if lum > 0.55 else "white")
                    texts.append(t)
        f.allow_on_data = tuple(sorted(set(texts), key=len, reverse=True))
    _titles(ax, title, _axis_title(xlabel, x), _axis_title(ylabel, y))
    title_ = _bar_title(legend_title) if legend_title is not None else _label(value, unit)
    f.scale = dict(column=value, values=vals.ravel(), center=center, classes=classes, title=title_, palette=pid)
    return _finish(f, dict(style=style, classes=(cm, norm, title_, fmt), values=vals.ravel(), center=center)
                   if style else None)
