"""Several june charts in one figure: june.multipanel(a, b) or june.multipanel([a, b], [c])."""

import io
import math
import re
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure as _MplFigure
from matplotlib.transforms import Bbox

from . import charts as C
from . import core
from .maps import no_data_key

KEYS = ("inline", "keybox", "plate")
PAD, GAP = 0.06, 0.2  # inches: outer edge, between panels


class _Strip:
    """A title, axis title or legend drawn by itself, cropped to its ink; w and h in inches."""

    def __init__(self, fig, *parts):
        artist, name, *more = parts
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        box = Bbox.union([a.get_tightbbox(r) if hasattr(a, "get_tightbbox") else a.get_window_extent(r) for a in (artist, *more)])
        self.fig, self.name = fig, name
        self.box = Bbox(box.get_points() / fig.dpi).padded(0.02)
        self.w, self.h = self.box.width, self.box.height
        self.mid = self.w / 2  # what is centred, from the left edge

    def image(self, dpi):
        return _image(self.fig, dpi, bbox_inches=self.box)


class MultiPanel(C.Figure):
    """Charts laid out together. panels holds the redrawn june figures, so panels[0].ax is the first
    chart's matplotlib axes; changes to it show the next time the figure is shown or saved."""

    def __init__(self, title, panels, parts, size):
        super().__init__(None, None, "multipanel", title)
        self.panels, self.parts, self.size = panels, parts, size

    def check(self):
        problems = []
        for i, f in enumerate(self.panels, 1):
            problems += [f"panel {i}: {s}" for s in f.check() if not _only_turned(s, f.turned)]
        for part, x, y in self.parts:
            if isinstance(part, _Strip) and (x < 0 or x + part.w > self.size[0] + 0.01):
                problems.append(f"{part.name} runs off the figure edge")
        return problems

    def explain(self, problems):
        text = C._explain(problems)
        if any(s.startswith("panel ") for s in problems):
            text += "\n  - the panels may be too narrow: stack them, june.multipanel([a], [b]), or use a smaller size="
        return text

    def image(self, dpi):
        from PIL import Image
        paper = mpl.colors.to_hex(self.rc["savefig.facecolor"])
        sheet = Image.new("RGB", tuple(round(s * dpi) for s in self.size), paper)
        for part, x, y in self.parts:
            img = part.image(dpi) if isinstance(part, _Strip) else _image(part.fig, dpi)
            sheet.paste(img, (round(x * dpi), round(y * dpi)))
        return sheet

    def width_in(self):
        return self.size[0]

    def png(self, dpi):
        buf = io.BytesIO()
        self.image(dpi).save(buf, format="png", dpi=(dpi, dpi))
        return buf.getvalue()

    def write(self, path, dpi):
        path = Path(path).with_suffix(".png")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.png(dpi))
        print(f"-> {path} ({dpi} dpi), layout clean")

    def plot(self):
        if C._in_notebook():
            return super().plot()
        problems = self.check()
        if problems:
            print(self.explain(problems))
        fig = plt.figure(figsize=self.size)
        fig.add_axes([0, 0, 1, 1]).imshow(self.image(200))
        fig.axes[0].set_axis_off()
        plt.show()
        return self


def _only_turned(problem, turned):
    """Two tick labels, one at 45 degrees: their upright boxes cross, their ink does not."""
    m = re.fullmatch(r"tick '(.*)' touches tick '(.*)'", problem)
    return bool(m) and not turned.isdisjoint(m.groups())


def _image(fig, dpi, **kw):
    from PIL import Image
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, **kw)
    return Image.open(buf).convert("RGB")


def multipanel(*charts, title=None, legend="auto", legend_title=None, xlabel=None, ylabel=None, unit=None,
               xunit=None, yunit=None, letters=False, width="full", height=None):
    """Put charts in one figure: multipanel(a, b) side by side, multipanel([a, b], [c]) with each list a
    row. What is set here belongs to the whole figure: title=, xlabel=, ylabel=, and legend= (one legend
    for every panel in that style; "each" keeps each panel's own; None shows none)."""
    rows = _rows(charts)
    given = [f for row in rows for f in row]
    style = _style(legend)
    plan = _plan(given, style, legend_title)
    plan["hide"] = [h + more for h, more in zip(plan["hide"], _one_arrow_and_bar(rows))]

    w = _width(width)
    body = mpl.rcParams["font.size"]
    if ylabel:
        ylab = _text_strip(w, C._label(ylabel, yunit or unit), body, "the shared y title", rotation=90)
    if xlabel:
        xlab = _text_strip(w, C._label(xlabel, xunit or (None if ylabel else unit)), body, "the shared x title")
    head = [_text_strip(w, title, body + 3, "the main title")] if title else []
    head += plan["top"](w) if plan["top"] else []
    foot = [xlab] if xlabel else []
    foot += plan["bottom"](w) if plan["bottom"] else []
    side = plan["side"](w) if plan["side"] else None

    left = PAD + (ylab.w + 0.08 if ylabel else 0)
    right = PAD + (side.w + 0.15 if side else 0)
    top = PAD + sum(s.h + 0.1 for s in head)
    bottom = PAD + sum(s.h + 0.12 for s in foot)
    area = w - left - right
    room = float(height) - top - bottom - GAP * (len(rows) - 1) if height else None
    hidden = dict(hide=plan["hide"], no_x=bool(xlabel), no_y=bool(ylabel), scale=plan["scale"])
    with mpl.rc_context({"axes.titlesize": body + 1} if title else {}):
        panels, sizes = _draw(rows, plan["palettes"], area, room, hidden, letters)

    parts, y = [], PAD
    mid = left + area / 2
    for s in head:
        parts.append((s, mid - s.w / 2, y))
        y += s.h + 0.1
    y0, k = y, 0
    for row, h in zip(rows, sizes):
        cell = (area - GAP * (len(row) - 1)) / len(row)
        for j in range(len(row)):
            parts.append((panels[k], left + j * (cell + GAP), y))
            k += 1
        y += h + GAP
    y += -GAP + 0.12
    middle = (y0 + y - 0.12) / 2
    if ylabel:
        parts.append((ylab, PAD, middle - ylab.h / 2))
    if side:
        parts.append((side, w - PAD - side.w, max(y0, middle - side.h / 2)))
        y = max(y, y0 + side.h + 0.12)
    for s in foot:
        parts.append((s, max(PAD, min(mid - s.mid, w - PAD - s.w)), y))
        y += s.h + 0.12
    m = MultiPanel(title, panels, parts, (w, float(y - 0.12 + PAD)))
    for f in given:
        if f in C._waiting:
            C._waiting.remove(f)
    return C._made(m)


# reading the call

def _rows(charts):
    if len(charts) == 1 and isinstance(charts[0], (list, tuple)) and any(isinstance(c, (list, tuple)) for c in charts[0]):
        charts = tuple(charts[0])
    if any(isinstance(c, (list, tuple)) for c in charts):
        rows = [list(c) if isinstance(c, (list, tuple)) else [c] for c in charts]
    else:
        rows = [list(charts)]
    if not all(rows):
        raise C.JuneError("june.multipanel needs charts in every row, for example june.multipanel([a, b], [c])")
    for f in (f for row in rows for f in row):
        if isinstance(f, MultiPanel):
            raise C.JuneError("a multipanel can't go inside another one; give its charts directly")
        if not isinstance(f, C.Figure):
            raise C.JuneError(f"june.multipanel takes june charts, not {type(f).__name__}: "
                              "a = june.bar(...), then june.multipanel(a, b)")
    return rows


def _style(legend):
    if legend is None or legend is False:
        return None
    k = "".join(ch for ch in str(legend).lower() if ch.isalnum())
    k = C._ALIASES.get(k, k)
    if legend is True or k == "auto":
        return "auto"
    if k in ("direct", "circles"):
        raise C.JuneError(f"legend='{k}' belongs to one chart: set it on that chart, and use legend='each' here")
    if k not in ("each", *KEYS, *C.CLASSED, *C.DIVERGING):
        raise C.JuneError(f"legend='{legend}': use 'auto', 'each', None, or a style from june.list('legends')")
    return k


def _width(width):
    if isinstance(width, str) and width not in C.WIDTHS:
        raise C.JuneError(f"width='{width}': use 'full', 'half', or a number of inches")
    return C.WIDTHS[width] if isinstance(width, str) else float(width)


# colours and legends shared between panels

def _own_legend(f):
    return f.call[1].get("legend", "auto") not in ("auto", True)


def _shared(given, of):
    """The charts to share one legend under legend='auto': two or more, all on one column, none with a
    legend= of its own."""
    fs = [f for f in given if getattr(f, of)]
    same = len({getattr(f, of)["column"] for f in fs}) == 1
    return fs if len(fs) > 1 and same and not any(_own_legend(f) for f in fs) else []


def _plan(given, style, legend_title):
    plan = dict(top=None, bottom=None, side=None, hide=[()] * len(given), scale=[None] * len(given),
                palettes=[None] * len(given))
    keyed = [f for f in given if f.key]
    scaled = [f for f in given if f.scale]
    if style is None:
        plan["hide"] = [("key", "scale", "circles", "all")] * len(given)
    key_fs = scale_fs = []
    if style == "auto":
        key_fs, scale_fs = _shared(given, "key"), _shared(given, "scale")
    elif style in KEYS:
        key_fs = [f for f in given if f.key or f.extra]
        if not key_fs:
            raise C.JuneError(f"legend='{style}' has nothing to name: no panel has groups (colour=)")
    elif style and style != "each":
        scale_fs = scaled
        if not scale_fs:
            raise C.JuneError(f"legend='{style}' needs a panel coloured by a number; for groups use 'inline', "
                              "'keybox' or 'plate'")

    if style in KEYS:
        colours = _one_palette(keyed, given, plan)
    else:
        colours = {}
        for col in dict.fromkeys(f.key["column"] for f in keyed):
            same = [f for f in keyed if f.key["column"] == col]
            colours.update(_one_palette(same, given, plan) if len(same) > 1 else {})
    if key_fs:
        plan["hide"] = [h + ("key",) if f in key_fs else h for f, h in zip(given, plan["hide"])]
        kind = style if style in KEYS else "inline"
        cols = {f.key["column"] for f in key_fs if f.key}
        text, align = C._placed_title(legend_title)
        name = text if text is not None else (
            next(iter(cols)) if kind != "inline" and len(cols) == 1 and isinstance(next(iter(cols)), str) else None)
        plan["top" if kind == "inline" else "bottom"] = lambda w: [_key_strip(w, kind, colours, key_fs, name, align)]
    if scale_fs:
        kind = style if style not in ("auto", None) else "classbar"
        args = _one_scale(scale_fs, kind, legend_title)
        plan["hide"] = [h + ("scale",) if f in scale_fs else h for f, h in zip(given, plan["hide"])]
        plan["scale"] = [args["scale"] if f in scale_fs else None for f in given]
        if kind in C.BESIDE:
            plan["side"] = lambda w: _scale_strip(w, kind, args)
        else:
            plan["bottom"] = lambda w: [_scale_strip(w, kind, args)]
    return plan


def _one_arrow_and_bar(rows):
    """The furniture each panel leaves out. Maps turned the same way share the north arrow of the last map in the first
    row; maps of one place at one size share the scale bar of the first map in the last row."""
    cells = [(f, r, len(row)) for r, row in enumerate(rows) for f in row]
    out = [()] * len(cells)
    for part in ("north", "scalebar"):
        groups = {}
        for i, (f, r, n) in enumerate(cells):
            if f.map and f.map["north" if part == "north" else "bar"]:
                same = f.map["north"] if part == "north" else (f.map["bar"], f.map["place"], n)
                groups.setdefault(same, []).append(i)
        for same in groups.values():
            row = (min if part == "north" else max)(cells[i][1] for i in same)
            there = [i for i in same if cells[i][1] == row]
            keep = there[-1] if part == "north" else there[0]
            for i in same:
                out[i] += () if i == keep else (part,)
    return out


def _one_palette(fs, given, plan):
    """One colour per category over all of fs, written into the plan; returns {category: colour}."""
    names, asked, pins = [], None, {}
    for f in fs:
        if f.kind == "dumbbell":
            pins.update(f.key["cmap"])
            continue
        names += [lv for lv in f.key["cmap"] if lv not in names]
        pal = f.key.get("palette", f.call[1].get("palette"))
        if isinstance(pal, dict):
            pins.update({k: v for k, v in pal.items() if k not in pins})
        elif asked is None:
            asked = pal
    out = C._cat_colours([n for n in names if n not in pins] if asked else names, asked or pins or None)
    out = {**{n: out.get(n, pins.get(n)) for n in names}, **pins}
    for i, f in enumerate(given):
        if f in fs and f.kind != "dumbbell":
            plan["palettes"][i] = {n: out[n] for n in f.key["cmap"]}
    return out


def _one_scale(fs, kind, legend_title):
    """One set of classes, or one continuous range, over the values of every chart in fs."""
    cols = list(dict.fromkeys(f.scale["column"] for f in fs))
    if len(cols) > 1 and legend_title is None:
        raise C.JuneError(f"one legend needs one variable, but the panels are coloured by {', '.join(cols)}; use legend='each', "
                          "or name what they share with legend_title=")
    centres = {f.scale["center"] for f in fs}
    if len(centres) > 1:
        raise C.JuneError("one legend needs the same center= on every chart; use legend='each' to keep them apart")
    center = centres.pop()
    if kind in C.DIVERGING and center is None:
        raise C.JuneError(f"legend='{kind}' needs values around a centre: give each heatmap center=, for example "
                          "center=0")
    v = np.concatenate([f.scale["values"] for f in fs])
    v = v[np.isfinite(v)]
    s = fs[0].scale
    breaks = next((f.call[1].get("breaks") for f in fs if f.call[1].get("breaks")), None)
    cm, norm, edges = C._make_scale(v, kind, s["palette"], breaks, max(f.scale["classes"] for f in fs), center,
                                    any(f.scale.get("pale") for f in fs))
    name = C._bar_title(legend_title) if legend_title is not None else s["title"]
    return dict(scale=(cm, norm, edges), classes=(cm, norm, name, C._edge_fmt(edges)), values=v, center=center,
                missing=any(f.scale.get("missing") for f in fs))


# title, axis titles and legends as strips

def _scratch(w):
    fig = _MplFigure(figsize=(w, 8), dpi=300)  # finer text widths than 100
    FigureCanvasAgg(fig)
    return fig


def _text_strip(w, text, size, name, rotation=0):
    fig = _scratch(w)
    return _Strip(fig, fig.text(0.5, 0.5, text, fontsize=size, rotation=rotation, ha="center", va="center"), name)


def _key_strip(w, kind, colours, fs, title, align):
    symbols = {f.key["symbol"] for f in fs if f.key} or {"line"}
    if symbols == {"line", "linedot"}:
        symbols = {"line"}
    symbol = symbols.pop() if len(symbols) == 1 else "square"
    shown = {n for f in fs if f.key for n in f.key["cmap"]}
    handles, labels = C._handles({n: c for n, c in colours.items() if n in shown}, symbol, kind)
    for f in fs:
        for h, name in f.extra:
            if name not in labels:
                handles.append(h)
                labels.append(name)
    fig = _scratch(w)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    kw = C._legend_kw(kind, symbol, len(handles))
    if kind == "inline":
        kw = dict(frameon=False, columnspacing=2.2, handlelength=1.8 if "line" in symbol else 1.0, handleheight=1.0)
    ncol = len(handles)
    while True:
        leg = ax.legend(handles, labels, title=title, loc="center", **{**kw, "ncol": ncol, "alignment": align})
        C._frame_legend(leg, kind)
        fig.canvas.draw()
        if leg.get_window_extent().width <= (w - 2 * PAD) * fig.dpi or ncol == 1:
            break
        ncol = math.ceil(ncol / 2)
    if kind == "plate":
        C._plate_inner(fig, ax, leg)
    return _Strip(fig, leg, "the shared legend")


def _scale_strip(w, kind, args):
    fig = _scratch(w)
    fig.subplots_adjust(left=0.02, right=0.98)
    if kind in ("classbar", "ladder"):
        cax = (C._class_bar if kind == "classbar" else C._ladder)(fig, None, *args["classes"])
    else:
        cax = C._value_legend(fig, kind, *args["classes"], args["values"], args["center"])
    if args["missing"]:
        strip = _Strip(fig, cax, "the shared legend", no_data_key(cax, kind))
        q = cax.get_position()
        strip.mid = (q.x0 + q.x1) / 2 * fig.get_figwidth() - strip.box.x0
        return strip
    return _Strip(fig, cax, "the shared legend")


# drawing the panels

def _draw(rows, palettes, area, room, hidden, letters):
    """Redraw every chart at its panel's size, then again with margins matched, so plot areas line up
    along rows and down columns. Returns the charts and the row heights in inches."""
    cells = []
    for r, row in enumerate(rows):
        w = (area - GAP * (len(row) - 1)) / len(row)
        for j, f in enumerate(row):
            x = j * (w + GAP)
            cells.append(dict(f=f, row=r, w=w, starts=round(x, 2), ends=round(x + w, 2), h=None,
                              margins=np.zeros(4)))
    heights = None
    for _ in range(4):
        done = []
        for i, c in enumerate(cells):
            done.append(_redraw(c, palettes[i], {k: v[i] if isinstance(v, list) else v for k, v in hidden.items()},
                                f"({chr(97 + i)})" if letters else None))
        final = [f.fig.get_figheight() for f in done]
        if heights is None:
            heights = [_row_height([(f, h) for f, h, c in zip(done, final, cells) if c["row"] == r])
                       for r in range(len(rows))]
            if room is not None:
                heights = [h * room / sum(heights) for h in heights]
        moved = 0
        ends = [_margins(f) for f in done]
        for i, c in enumerate(cells):
            ask = heights[c["row"]] - (final[i] - done[i].asked)
            if ask < 1:
                raise C.JuneError("the panels are too short for their titles and legends; pass a larger height=, "
                                  "or leave it out")
            grow = np.zeros(4)
            for side, group in enumerate(("starts", "ends", "row", "row")):
                grow[side] = max(e[side] for e, o in zip(ends, cells) if o[group] == c[group]) - ends[i][side]
            moved = max(moved, abs(final[i] - heights[c["row"]]), grow.max())
            c["h"], c["margins"] = ask, c["margins"] + grow
        if moved < 0.01:
            break
    return done, heights


def _row_height(drawn):
    """The tallest chart, or more when titles and legends would leave the plot areas under 1.4 inches. A map
    already has the height its shape needs."""
    if all(f.map for f, _ in drawn):
        return max(h for _, h in drawn)
    space = [_margins(f) for f, _ in drawn]
    need = max(m[2] for m in space) + max(m[3] for m in space) + 1.4 + max(h - f.asked for f, h in drawn)
    return max(need, *(h for _, h in drawn))


def _margins(f):
    """Left, right, top and bottom space around the plot area, in inches."""
    p, (w, h) = f.ax.get_position(), f.fig.get_size_inches()
    return np.array([p.x0 * w, (1 - p.x1) * w, (1 - p.y1) * h, p.y0 * h])


def _redraw(cell, palette, options, letter):
    chart, args = cell["f"].call
    args = {**args, "width": cell["w"], "height": cell["h"]}
    layers = args.pop("maps", ())  # june.overlay
    if palette and not layers:
        args["palette"] = palette
    C._panel = dict(margins=cell["margins"], letter=letter, palette=palette, **options)
    try:
        return chart(*layers, **args)
    finally:
        C._panel = None
