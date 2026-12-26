"""Build the documentation: docs/index.html and docs/img/, for Python and d3 in one page. Runs the examples in
examples.py and turns them into d3 with to_d3.py.

    pip install -e python pygments
    (cd js && npm install && npm run build)
    python scripts/write_js_reference.py
    python docs/source/build.py

Needs Google Chrome, and four fonts in docs/source/fonts/ that are not in the repository: newcm10-book.woff2,
lora-italic.woff2, cmuntt.woff2 and cmunss.woff2.
"""

import base64
import contextlib
import html
import inspect
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = ROOT / "docs"
FONTS = HERE / "fonts"
sys.path[:0] = [str(ROOT / "python/src"), str(HERE)]

import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402
from pygments import highlight  # noqa: E402
from pygments.formatters import HtmlFormatter  # noqa: E402
from pygments.lexers import JavascriptLexer, PythonLexer  # noqa: E402

import examples as X  # noqa: E402
import juneplot as june  # noqa: E402
from juneplot import cli  # noqa: E402
from to_d3 import inline, to_d3  # noqa: E402

IMG = DOCS / "img"
VERSION = june.__version__.split(".dev")[0]
SNIPPETS = {**X.CHARTS, **X.LEGENDS, **X.MULTI, **X.MAPS, **X.PAPERS}
# an example that goes on from another one's charts
AFTER = {"multi_rows": "multi_row", "multi_stacked": "multi_legend"}
SHARED = ("order", "palette", "title", "xlabel", "ylabel", "unit", "xunit", "yunit", "legend", "legend_title", "width", "height", "xlim",
          "ylim", "format", "color", "group")


# HTML

def esc(s):
    return html.escape(str(s), quote=True)


def lit(source, lang):
    """Highlighted code: calls and option names marked, for the page's own colours."""
    lexer = PythonLexer() if lang == "py" else JavascriptLexer()
    body = highlight(source, lexer, HtmlFormatter(nowrap=True)).rstrip("\n")
    name = "n" if lang == "py" else "nx"
    body = re.sub(rf'<span class="{name}">(\w+)</span>(?=<span class="p">\()', r'<span class="call">\1</span>', body)
    if lang == "py":
        return re.sub(r'<span class="n">(\w+)</span>(?=<span class="o">=</span>)', r'<span class="opt">\1</span>', body)
    return re.sub(r'<span class="nx">(\w+)</span>(?=<span class="o">:</span>)', r'<span class="opt">\1</span>', body)


COPY = ('<button class="copy" type="button" aria-label="Copy"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="page" '
        'd="M9 9h10v11H9zM5 15V4h10"/><path class="tick" d="M5 13l5 5 9-11"/></svg><span>copied</span></button>')


def block(body, cls):
    return f'<div class="code {cls}">{COPY}<pre>{body}</pre></div>'


def python(source):
    return block(lit(source.strip("\n"), "py"), "py")


def d3(source):
    return block(lit(source.strip("\n"), "js"), "js")


def both(source):
    source = inspect.cleandoc(source)
    return python(source) + d3(to_d3(source))


def shell(text, cls=""):
    return block(esc(text.strip("\n")), f"plain {cls}")


def span(source):
    """Inline code in each language, or once when they agree."""
    other = inline(source)
    if other == source:
        return f"<code>{esc(source)}</code>"
    return f'<code class="py">{esc(source)}</code><code class="js">{esc(other)}</code>'


def md(s):
    """`code` (Python, shown as d3 when d3 is chosen), *italic* and [text](#place)."""
    bits = re.split(r"`([^`]+)`", s)
    out = []
    for i, bit in enumerate(bits):
        if i % 2:
            out.append(span(bit))
            continue
        bit = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc(bit))
        out.append(re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', bit))
    return "".join(out)


def p(*paras, cls=""):
    return "".join(f'<p{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{md(x)}</p>' for x in paras)


def only(lang, *parts):
    return f'<div class="{lang}">{"".join(parts)}</div>'


def table(head, rows, cls=""):
    th = "".join(f"<th>{esc(x)}</th>" for x in head)
    tr = "".join("<tr>" + "".join(f"<td>{md(x)}</td>" for x in r) + "</tr>" for r in rows)
    return f'<div class="wide"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


NAV = []


def h(level, id_, title):
    NAV.append((level, id_, title))
    return f'<h{level} id="{id_}"><a href="#{id_}">{esc(title)}</a></h{level}>'


# figures: the Python one is a picture, the d3 one is drawn by the page

def figure(name, caption, cls=""):
    with Image.open(IMG / f"{name}.png") as im:
        w, tall = im.size
    alt = esc(re.sub(r"[`*]", "", caption))
    live = (f'<div class="js live" data-name="{name}" style="aspect-ratio:{w}/{tall}"></div>', '<button class="replay js" type="button">Replay</button>')
    drawn, again = live if name in SNIPPETS else ("", "")
    return (f'<figure class="{cls}"><img class="py" src="img/{name}.png" width="{w}" height="{tall}" alt="{alt}" loading="lazy">{drawn}'
            f'<figcaption><span>{md(caption)}</span>{again}</figcaption></figure>')


def example(name, caption):
    return both(SNIPPETS[name]) + figure(name, caption)


# running the examples

NS, OUT = {}, {}


def run(source):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        exec(inspect.cleandoc(source), NS)
    return said.getvalue().rstrip()


def draw_examples():
    IMG.mkdir(exist_ok=True)
    for old in IMG.glob("*.png"):
        old.unlink()
    june.use(fonts=Path.home() / ".local/share/fonts")
    NS["june"] = june
    NS.update(X.make_data())
    NS.update(X.make_maps())
    for name, source in SNIPPETS.items():
        if name != "quickstart" and not name.startswith("paper_"):
            june.use()
        run(source.replace('june.save("chicks.png")', ""))
        june.save(IMG / f"{name}.png", dpi=220)
        plt.close("all")
        if name in TILES.values():
            with Image.open(IMG / f"{name}.png") as im:
                im.resize((520, round(520 * im.height / im.width)), Image.LANCZOS).save(IMG / f"tile_{name}.png", optimize=True)
    june.use()
    with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
        shutil.copy(X.FOLDER / "elevation.tif", folder)
        run(X.RASTER)
        june.save(IMG / "map_raster.png", dpi=220)
        plt.close("all")
    for what in ("charts", "legends", "fits", "papers", "errors"):
        OUT[what] = run(f'june.list("{what}")')
    OUT["said"] = run(X.ERRORS).splitlines()
    chart = june.bar(NS["pastimes"], x="pastime", y="share", width="half", title="Favourite ways to spend a rainy afternoon")
    try:
        chart.save("/tmp/juneplot-docs-refused.png")
    except june.LayoutError as e:
        OUT["layout"] = f"LayoutError: {shorter(str(e))}"
    plt.close("all")
    got = subprocess.run(["node", str(HERE / "d3_output.mjs")], input=json.dumps([c for c, _ in D3_ERRORS]), capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(f"d3_output.mjs failed; it needs Google Chrome and a built js/dist/june.js\n{got.stderr}")
    OUT["d3"] = json.loads(got.stdout)


def shorter(message):
    lines = message.splitlines()
    cut = lines.index("Try:")
    return "\n".join(lines[:4] + (["  ..."] if cut > 4 else []) + lines[cut:])


PY_ERRORS = [line.strip().removeprefix("lambda: ").rstrip(",") for line in X.ERRORS.splitlines() if line.strip().startswith("lambda")]
D3_ERRORS = [(code, code) for code in [
    'june.bar(chicks, {x: "colony", y: "Mass"})',
    'june.bar(chicks, {x: "colony", y: chicks.map((d) => d.mass)})',
    'june.bar(chicks, {x: "colony", y: "mass", orient: "sideways"})',
    'june.bar(chicks, {x: "colony", y: "mass", ylim: [8, 14]})',
    'june.bar(chicks, {x: "colony", y: "mass", tittle: "Chicks"})',
    'june.use({colours: {categorical: "varsity"}})',
]]

TILES = {"bar": "bar_grouped", "dot": "dot", "line": "line", "scatter": "scatter_fit", "histogram": "histogram_kde", "box": "box",
         "raincloud": "raincloud", "ridgeline": "ridgeline", "dumbbell": "dumbbell", "heatmap": "heatmap", "multipanel": "multi_rows", "map": "map_rotated", "hexmap": "hexmap"}


def catalogue(what):
    return (shell(f'>>> june.list("{what}")\n{OUT[what]}', "py")
            + (shell(f'june.list("{what}")\n\n{OUT["d3"][what]}', "js") if what in OUT["d3"] else ""))


# sections

BUTTON_GITHUB = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path class="draw" d="M9 19c-4.5 1.4-4.5-2.2-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 '
                 '2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12 12 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 '
                 '4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg>')
BUTTON_CITE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path class="draw" d="M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h7"/></svg>')


def link_button(href, label, icon, wash):
    return f'<a class="boil" style="--wash:var(--{wash})" href="{href}"><i class="pen"></i>{icon}{label}</a>'


def sec_start():
    tiles = "".join(f'<a class="tile" href="#{"" if k in ("map", "hexmap", "multipanel") else "c-"}{k}"><img src="img/tile_{v}.png" alt="" loading="lazy">'
                    f"<span>{k}</span></a>" for k, v in TILES.items())
    return "".join([
        '<header class="top"><h1>juneplot</h1>',
        p("juneplot is a wrapper for matplotlib and d3 for making publication-quality charts and maps. It sets the fonts, colours, grid, legends and "
          "number formats, and checks for overlapping text before saving a figure.", cls="lead"),
        f'<div class="links">{link_button("https://github.com/snes19xx/juneplot", "View on GitHub", BUTTON_GITHUB, "navy")}'
        f'{link_button("#cite", "Cite", BUTTON_CITE, "green")}</div>', "</header>",
        p("For advice on choosing chart types, palettes and legends, and on placing map elements, see the [design guide](guide.html)."),
        shell("pip install juneplot", "py"), shell("npm install juneplot d3", "js"),
        python(SNIPPETS["quickstart"]),
        d3('import * as june from "juneplot";\n\nconst chart = ' + to_d3(SNIPPETS["quickstart"]).split("june.use();\n")[1]
           .split("\njune.save")[0] + "\n\ndocument.body.append(chart);"),
        figure("quickstart", "Mean chick mass by colony. Error bars show one standard deviation."),
        only("py", p("The chart examples on this page use made-up data, loaded as pandas DataFrames. The maps show real data, loaded as GeoDataFrames.", cls="secondary")),
        only("js", p("The chart examples on this page use made-up data, loaded as arrays of objects. The maps show real data, loaded as GeoJSON.", cls="secondary")),
        h(2, "gallery", "Charts"), f'<div class="tiles">{tiles}</div>',
    ])


def sec_install():
    return "".join([
        h(2, "install", "Installation"),
        only("py", p("Requires Python 3.10 or newer. matplotlib, numpy and pandas are installed as dependencies."),
             shell("pip install juneplot"),
             p("Maps also need geopandas and rasterio:"), shell("pip install \"juneplot[maps]\"")),
        only("js", p("Requires d3 version 7. The package is an ES module and can be used with a bundler or an import map."),
             shell("npm install juneplot d3"),
             p("For pages that don't use modules, `dist/june.js` includes d3 and defines a global `june` object:"),
             d3('<script src="juneplot/dist/june.js"></script>')),
        h(3, "fonts", "Fonts"),
        p("juneplot uses three fonts, which have to be installed separately:"),
        "<ul>" + "".join(f"<li>{md(x)}</li>" for x in [
            "New Computer Modern Book for text", "Lora Italic for units and captions", "CMU Typewriter for code"]) + "</ul>",
        only("py", p("Run `juneplot fonts` to print the install commands. To load the fonts from a folder instead, pass its path to `june.use`:"),
             python('june.use(fonts="path/to/fonts")')),
        only("js", p("To load the fonts from your site, put `newcm10-book.woff2` and `lora-italic.woff2` in a folder and pass its path to "
                     "`june.use`. The call returns a promise. Wait for it before drawing, because text is measured when a chart is drawn:"),
             d3('await june.use({fonts: "/fonts"});')),
        h(3, "two-languages", "Python and d3 syntax"),
        p("Function names, option names and defaults are the same in both packages. In d3, options are passed as an object."),
        '<div class="wide"><table class="pairs"><thead><tr><th>Python</th><th>d3</th></tr></thead><tbody>' + "".join(
            f"<tr><td><code>{esc(a)}</code></td><td><code>{esc(b)}</code></td></tr>" for a, b in [
                ('june.bar(df, x="colony", y="mass")', 'june.bar(rows, {x: "colony", y: "mass"})'),
                ('june.multipanel([a, b], [c], title="Birds")', 'june.multipanel([a, b], [c], {title: "Birds"})'),
                ("ylim=(0, 40)", "ylim: [0, 40]"), ("True, False, None", "true, false, null")])
        + "<tr><td>pandas DataFrame, or a dict of columns</td><td>array of objects</td></tr>"
          "<tr><td>returns a <code>june.Figure</code></td><td>returns an SVG node</td></tr></tbody></table></div>",
    ])


def sec_grammar():
    return "".join([
        h(2, "grammar", "Usage"),
        only("py", p("Each chart type is a function. The first argument is the data. `x`, `y` and `colour` take column names as strings.")),
        only("js", p("Each chart type is a function. The first argument is the data and the second is an object of options. `x`, `y` and `colour` "
                     "take column names as strings. Data read with `d3.csv` should be parsed with `d3.autoType`, so that numbers are not left as "
                     "text.")),
        both('june.line(orcas, x="year", y="whales", colour="pod", title="Southern Resident orcas")'),
        only("py", p("Call `june.use` once before drawing. It sets the paper colour, text size and default palettes.")),
        only("js", p("`june.use` sets the paper colour, text size and default palettes for all charts drawn after it. Calling it is optional.")),
        only("py", p("The returned figure has the matplotlib figure and axes as `fig.fig` and `fig.ax`, which can be used for further changes.")),
        only("js", p("The returned SVG node can be changed with d3, for example `d3.select(chart)`.")),
        h(3, "parts", "Default style"),
        p("These settings are applied to every chart. Only the ones listed under [Style settings](#use) and [Common options](#options) can be "
          "changed."),
        table(["Element", "Style"], [
            ["Background", "White, cream or dark."],
            ["Title", "Centred above the chart, 3 pt larger than the text size."],
            ["Axis titles", "Column name or given title, followed by the unit in italic."],
            ["Axes", "Lines on the left and bottom, without tick marks."],
            ["Grid", "Major and minor lines in both directions, drawn behind the data. Lines for a category axis are lighter."],
            ["Colours", "Assigned to categories in palette order."],
            ["Legend", "Under the title by default. See [Legends](#legends)."],
            ["Numbers", "Thousands separators and a minus sign (−). The number of decimals follows the tick spacing."],
            ["Bars", "The value axis always includes zero."]]),
    ])


def api(name, summary, rows, sign=True):
    return ((signature(name) if sign else "") + p(*([summary] if isinstance(summary, str) else summary))
            + (options(rows) if rows else ""))


def signature(name):
    params = inspect.signature(getattr(june, name)).parameters.values()
    own = [q for q in params if q.name not in SHARED and (name != "use" or q.name not in ("base", "fonts_dir", "colors"))]
    more = any(q.name in SHARED for q in params)
    first = [q.name for q in own if q.default is q.empty and q.kind is not q.VAR_POSITIONAL]
    rest = [q for q in own if q.default is not q.empty]
    if name in ("multipanel", "overlay"):
        many = "charts" if name == "multipanel" else "maps"
        py, js = f"june.{name}(*{many}, ...)", f"june.{name}(...{many}, {{...}})"
    else:
        py = f"june.{name}({', '.join(first + [f'{q.name}={q.default!r}'.replace(chr(39), chr(34)) for q in rest] + (['...'] if more else []))})"
        named = [f for f in first if f != "data"] + [inline(f"{q.name}={q.default!r}") for q in rest]
        rows = ("geojson, " if name in ("map", "hexmap") else "rows, ") if "data" in first else ""
        js = f"june.{name}({rows}{{{', '.join(named + (['...'] if more else []) )}}})".replace("'", '"')
    return f'<div class="sign"><code class="py">{esc(py)}</code><code class="js">{esc(js)}</code></div>'


def options(rows):
    return "<dl>" + "".join(f"<dt>{', '.join(span(n) for n in name.split(', '))}</dt><dd>{md(text)}</dd>" for name, text in rows) + "</dl>"


def sec_setup():
    return "".join([
        h(2, "use", "Style settings"),
        api("use", "Sets the style for all charts drawn afterwards. Options that are left out are reset to their defaults.", [
            ("paper", 'Background colour: `"white"` (default), `"cream"` or `"dark"`.'),
            ("size", "Text size in points. Default 9. Titles are 3 pt larger. Tick labels and legend text are 1 pt smaller."),
            ("dpi", "Resolution of saved PNG files. Default 600."),
            ("fonts", "Path to a folder of font files."),
            ("colours", "Default palettes, as a mapping from palette type to palette id. The types are `categorical`, `sequential`, `diverging` "
                        "and `bivariate`.")]),
        both('june.use(paper="cream", size=11, colours={"categorical": "botanical", "sequential": "sage"})'),
        h(3, "papers", "Paper"),
        p("The `lamplight` palette is designed for the dark background."),
        both(SNIPPETS["paper_dark"]),
        f'<div class="trio">{"".join(figure(f"paper_{k}", f"`paper={chr(34)}{k}{chr(34)}`", "true") for k in ("white", "cream", "dark"))}</div>',
        h(3, "list", "june.list"),
        p('`june.list` prints the available `"charts"`, `"colours"`, `"legends"`, `"fits"` or `"papers"` and returns their names. For colours, '
          '`kind` limits the list to one palette type: `june.list("colours", kind="diverging")`.'),
        catalogue("charts"),
    ])


def sec_options():
    return "".join([
        h(2, "options", "Common options"),
        p("These options are available for all chart types, unless noted in the chart reference."),
        table(["Option", "Default", "Description"], [
            ["`title`", "`None`", "Chart title."],
            ["`xlabel`, `ylabel`", '`"auto"`', '`"auto"` uses the column name. `None` removes the axis title.'],
            ["`unit`", "`None`", "Unit of the value axis, added after the axis title in italic."],
            ["`xunit`, `yunit`", "`None`", "Unit of the x or y axis."],
            ["`colour`", "`None`", "Column used to group the data by colour. `color` and `group` are accepted as aliases."],
            ["`order`", "`None`", "List of categories or groups in the order to draw them. The default is the order in the data."],
            ["`palette`", "`None`", 'Palette id, list of colours, or mapping from category to colour, such as `{"J pod": "#1e3765"}`. The default '
                                   "palette is set by `june.use`."],
            ["`legend`", '`"auto"`', "Legend style, or `None` for no legend. See [Legends](#legends)."],
            ["`legend_title`", "`None`", 'Legend title, centred by default. Use `("pod", "left")` or `("pod", "right")` to align it.'],
            ["`width`", '`"full"`', '`"full"` (7.2 in), `"half"` (3.5 in) or a number in inches.'],
            ["`height`", "`None`", "Height in inches. The default depends on the width and chart type."],
            ["`xlim`, `ylim`", "`None`", "Axis limits, such as `ylim=(0, 40)`."],
            ["`format`", "`None`", 'Number format for the value axis, such as `"{:.1f}"`.']]),
        p("`xlabel`, `xunit` and `xlim` refer to the horizontal axis and `ylabel`, `yunit` and `ylim` to the vertical axis, including when "
          '`orient="h"`. `unit` is applied to the axis that shows the values.'),
        only("js", p('The d3 package also has `animate`, described under [Animation](#animation). Number formats can be written as d3 formats, such '
                     'as `",.1f"`, and option names can be written in camel case, such as `legendTitle`.')),
    ])


def sec_charts():
    def chart(name, summary, rows, shown, note=""):
        return h(3, f"c-{name}", name.capitalize()) + api(name, summary, rows) + note + "".join(example(*s) for s in shown)
    category = ("x, y", "Category column and value column.")
    orient = ("orient", '`"v"` (vertical, default) or `"h"` (horizontal).')
    return "".join([
        h(2, "charts", "Chart reference"),
        chart("bar", "Draws a bar for each category. If a category has several rows, they are combined with `stat`.", [
            category, orient,
            ("colour", "Second category column, for grouped or stacked bars. If it is the same column as `x`, each bar gets its own colour."),
            ("stack", "If `True`, stacks the groups. Default `False`."),
            ("error", 'Error bars: `"sd"` (standard deviation), `"se"` (standard error), `"ci"` (95% confidence interval), or the name of a column '
                      'with the values. `"sd"`, `"se"` and `"ci"` are calculated from the rows of each bar, so each bar needs more than one.'),
            ("stat", '`"mean"` (default), `"median"`, `"sum"` or `"count"`.'),
            ("barlabels", "Prints the value on each bar. `True` places it inside the bar if there is room and outside if not. The position can also be "
                          'given: `"top"`, `"center"`, `"bottom"` or `"outside"` for vertical bars, and `"left"`, `"center"`, `"right"` or '
                          '`"outside"` for horizontal bars. Cannot be combined with `error`.'),
            ("label_format", 'Number format for the bar labels, such as `"{:.0f}%"`.')], [
            ("bar_per", "Bars coloured by category, with 95% confidence intervals."),
            ("bar_h", "Horizontal bars."),
            ("bar_grouped", "Grouped bars."),
            ("bar_stacked", "Stacked bars."),
            ("bar_labels", "Bar labels with automatic placement."),
            ("bar_labels_center", "Centred bar labels on stacked bars."),
            ("bar_labels_outside", "Bar labels outside the bars."),
            ("bar_labels_h", "Bar labels on horizontal bars, aligned right.")]),
        chart("dot", "Draws a dot for each category, with optional error bars. The value axis is fitted to the data and does not have to include "
                     "zero, so small differences are easier to see than in a bar chart. Takes the same options as `june.bar`, except `stack`, "
                     "`barlabels` and `label_format`.", (), [
            ("dot", "Mean body temperature with 95% confidence intervals.")]),
        chart("line", "Draws a line for each group over an ordered x variable, such as time.", [
            ("x, y", "Column for the x axis (numbers, years, dates or categories) and value column."),
            ("colour", "Column with the groups. One line is drawn for each."),
            ("points", "If `True`, marks each value with a dot. Default `False`."),
            ("band", 'Shaded band around the line: `"sd"`, `"se"`, `"ci"`, or a pair of columns with the lower and upper values, such as '
                     '`("low", "high")`.'),
            ("stat", 'How rows with the same x are combined: `"mean"` (default), `"median"`, `"sum"` or `"count"`.')], [
            ("line", "Three groups."), ("line_band", "Yearly mean with a 95% confidence interval.")]),
        chart("scatter", "Draws a point for each row. A fitted line or rank correlation can be added, and its statistic is printed in an empty corner "
                         "of the chart: R² for linear fits, R² on log y for exponential fits, McFadden's pseudo R² for logistic fits, and ρ for "
                         "Spearman correlations.", [
            ("x, y", "Numeric columns."),
            ("colour", "Column for the point colours. Categories are coloured by group. Numbers are coloured by class."),
            ("breaks", 'Classes for a numeric `colour` column: a list of class edges, `"quantiles"` or `"jenks"`.'),
            ("size", "Numeric column for the point size."),
            ("fit", 'Fitted line with a 95% confidence band: `"linear"`, `"exponential"` (requires y above zero) or `"logistic"` (requires y with '
                    "exactly two values)."),
            ("fit_by_group", "If `True`, fits a separate line to each `colour` group. Default `False`."),
            ("corr", '`"spearman"` prints the Spearman rank correlation. No line is drawn.'),
            ("show_n, show_p", "If `True`, prints the sample size or the p value with the statistic. Default `False`."),
            ("zero", "If `True`, draws a horizontal line at y = 0. Default `False`.")], [
            ("scatter_fit", "Linear fit with a 95% confidence band."),
            ("scatter_logistic", "Logistic regression of germination on soil temperature, fitted separately for each plant."),
            ("scatter_spearman", "Spearman rank correlation with its p value."), ("scatter_groups", "Points coloured by group."),
            ("scatter_numeric", "Points coloured by a numeric column."), ("scatter_zero", "Residuals with a line at zero.")],
            only("py", p("The fitted values (slope, intercept, R², p and n) are available as `fig.stats`."))
            + only("js", p("The fitted values (slope, intercept, R², p and n) are available as `chart.june.stats`."))),
        chart("histogram", "Draws the distribution of a numeric column. With `colour`, each group is drawn as an outline using the same bins.", [
            ("x", "Numeric column."), ("bins", '`"auto"` (default), the number of bins, or a list of bin edges.'),
            ("density", "If `True`, scales the bars so that their area sums to 1. Default `False`."),
            ("gaps", "If `False`, removes the gaps between bars. Default `True`."),
            ("kde", "If `True`, adds a Gaussian kernel density curve. Default `False`."),
            ("bandwidth", "Bandwidth of the density curve, in the units of x."),
            ("mean, median", "If `True`, draws a vertical line at the mean (solid) or median (dashed). Default `False`.")], [
            ("histogram", "Histogram of one variable."), ("histogram_kde", "Histogram with a density curve, mean and median."),
            ("histogram_groups", "Histograms of three groups with density curves and means.")]),
        chart("box", "Draws a box plot for each category. The box shows the first quartile, median and third quartile. The whiskers extend to the "
                     "furthest values within 1.5 times the interquartile range.", [
            category, orient,
            ("points", "If `True` (default), draws all values beside the box. If `False`, draws only the outliers."),
            ("colour", "The `x` column, to give each box its own colour.")], [("box", "Box plots coloured by category.")]),
        chart("raincloud", "Draws a density curve, a box plot and the individual values for each category.", [
            category, orient, ("points", "If `False`, leaves out the individual values. Default `True`."),
            ("bandwidth", "Bandwidth of the density curves, in the units of y. The default is 1/22 of the data range.")], [
            ("raincloud", "Vertical raincloud plot."), ("raincloud_h", "Horizontal raincloud plot.")]),
        chart("ridgeline", "Draws a density curve for each category, one above the other, all on the same height scale. It suits an ordered series, such "
                           "as months.", [
            ("x", "Numeric column."), ("y", "Category column. The first category is at the top."),
            ("overlap", "Height of the tallest curve, in rows. Default 1.8. With 1 or less, the curves do not overlap."),
            ("bandwidth", "Bandwidth of the density curves, in the units of x. The default is set for each category by Scott's rule."),
            ("colour", "The `y` column, to give each curve its own colour.")], [("ridgeline", "Night temperatures in six months.")]),
        chart("dumbbell", "Draws two values for each category, joined by a line. Categories are sorted by the `end` value unless `order` is given.", [
            ("x", "Category column."), ("start, end", "Columns with the two values."),
            ("labels", "Names for the two values in the legend. The default is the column names."),
            ("palette", "Sequential palette used for the two colours.")], [("dumbbell", "Arrival dates in 1980 and 2020.")]),
        chart("heatmap", "Draws a grid of cells coloured by value.", [
            ("x, y", "Columns for the horizontal and vertical categories."), ("value", "Numeric column for the cell colour."),
            ("center", "Centre value for a diverging palette, such as `0`. Without it, a sequential palette is used."),
            ("classes", "Number of colour classes, from 5 to 9. Default 7. The actual number can differ, because class edges are rounded."),
            ("breaks", 'List of class edges, `"quantiles"` or `"jenks"`.'),
            ("labels", "If `True`, prints the value in each cell. Default `False`."),
            ("order, yorder", "Order of the horizontal and vertical categories.")], [
            ("heatmap", "Heatmap with a sequential palette."), ("heatmap_div", "Heatmap with a diverging palette centred on zero.")]),
    ])


def sec_maps():
    return "".join([
        h(2, "map", "Maps"),
        signature("map"),
        only("py", p("Draws polygons, points, lines or a raster. The data is a GeoDataFrame or the path of a file. What is drawn depends on the "
                     "geometry type.")),
        only("js", p("Draws polygons, points or lines from GeoJSON, for example the result of `d3.json`. What is drawn depends on the geometry type. "
                     "Coordinates must be longitude and latitude. Rasters are only supported in Python.")),
        options([
            ("colour", "Column for the colour. Categories are coloured by group and numbers by class. A list of two numeric columns draws a bivariate "
                       "map."),
            ("size", "Numeric column for the size of circles or the width of lines. For polygons, circles are drawn at their centres."),
            ("base", "List of layers to draw in grey below the data."),
            ("outline", "Layer whose outer boundary is drawn on top of the data."),
            ("labels", "Column with names to print on the map. Names that don't fit are left out."),
            ("region", "Column of groups of polygons. Thick borders are drawn between the groups."),
            ("borders", 'Colour of the borders between regions: `"paper"` or `"ink"`. Default `"paper"`.'),
            ("extent", "Area to show: a layer, or a list with the west, south, east and north limits in the coordinates of the data."),
            ("inset", "Layer for a small overview map. The area of the main map is marked on it."),
            ("rotate", "Rotation in degrees, anticlockwise. Default 0."),
            ("north", 'North arrow: `"arrow"`, `"half_dart"`, `"tilted_dart"`, `"paper_plane"`, `"star"`, `"meridian"` or `False`. By default, an arrow '
                      "is only added to rotated maps."),
            ("scalebar", 'Scale bar: `"alternating"`, `"hairline"`, `"double"` (kilometres and miles), `"plain"` or `False`. The default is '
                         '`"alternating"`, or `"plain"` for maps narrower than 4 inches. World maps are drawn without one.'),
            ("classes", "Number of colour classes. Default 6. The actual number can differ, because class edges are rounded."),
            ("breaks", 'List of class edges, `"quantiles"` or `"jenks"`. The default is rounded classes of equal width.'),
            ("center", "Centre value for a diverging palette, such as `0`.")]),
        only("py", p("`crs` sets the projection. By default, projected data keep their projection. Longitude and latitude are converted to the local UTM "
                     "zone, to an equal-area projection for larger areas, and to Natural Earth for world maps. World maps have a thin outline of the globe.")),
        only("js", p("`crs` takes a d3 projection. By default, a transverse Mercator projection centred on the data is used, an equal-area projection for "
                     "larger areas, and Natural Earth for world maps. World maps have a thin outline of the globe.")),
        p("Shapes with missing values are drawn in grey and listed as “No data” in the legend."),
        h(3, "map-polygons", "Polygons"),
        example("map_polygons", "Numeric column with a list of class edges. World maps are drawn in the Natural Earth projection."),
        example("map_rotated", "Rotated map with an outline."),
        example("map_categories", "Categorical column."),
        example("map_center", "Diverging palette centred on zero, with a list of class edges."),
        example("map_two", "Two numeric columns. Each is divided into three classes with the same number of polygons."),
        h(3, "map-points", "Points and lines"),
        p("A base layer is shown whole when the data spread across at least half of its width and height. Otherwise the map is cropped to the "
          "data."),
        example("map_points", "Points coloured by category and sized by population in millions, over a base layer."),
        example("map_depth", "Points coloured by a numeric column."),
        example("map_circles", "Circles at the centres of polygons."),
        example("map_lines", "Lines coloured by category. Their width shows the wind speed in km/h."),
        h(3, "map-places", "Labels, extent and inset"),
        example("map_labels", "Labels from a column, and classes with equal numbers of states."),
        example("map_extent", "Part of a city, with an inset map and a list of class edges."),
        h(3, "map-north", "North arrows and scale bars"),
        p("The north arrow is placed in an empty corner, or at the top right next to the title. The scale bar starts at the leftmost point of the map and is placed in the space below it. A colour "
          "legend is centred below the map, or placed at the right when it shares a row with the scale bar. An inset map is placed in an empty "
          "corner, or below the scale bar."),
        example("map_north", "The six north arrows. In a map with `rotate`, the arrow is turned with the map."),
        example("map_scalebars", "The four scale bars."),
        only("py", h(3, "map-raster", "Rasters"),
             p("Rasters are read with rasterio. Cells without data are left blank."),
             python(X.RASTER), figure("map_raster", "Raster with a continuous colour scale and an outline.", "still")),
        h(3, "overlay", "Overlay"),
        signature("overlay"),
        p("Draws two or more maps on top of each other, with the first at the bottom. The first map sets the projection, rotation and extent. "
          "Each map takes the next colours of the palette, unless it has a `palette` of its own. Maps coloured by the same column share colours and "
          "a legend."),
        example("map_overlay", "Points over a map of polygons."),
        h(3, "hexmap", "Hex map"),
        signature("hexmap"),
        p("Draws each polygon as one hexagon. All hexagons have the same size, so small areas are as visible as large ones. The hexagons are placed "
          "close to the position of their area and next to its neighbours where possible, so positions are approximate. Islands are placed "
          "one cell away from the rest, and distant ones are moved closer. A hex map has no scale bar or north arrow."),
        options([
            ("region", "Column of groups, such as provinces. The areas of a group are kept together where possible, and thick borders are drawn between "
                       "the groups."),
            ("borders", 'Colour of the borders between regions: `"paper"` or `"ink"`. Default `"paper"`.'),
            ("gaps", "`True` leaves space between the hexagons. Default `False`."),
            ("labels", "Column to print in each hexagon. The column of `region` is printed once for each region, and replaces the legend; it can't be "
                       "combined with colours from another column."),
            ("label_format", 'Number format of the labels, such as `"{:.1f}"`.'),
            ("layout", "Two columns of whole numbers with the column and row of each hexagon, to use your own layout. Rows are counted from the top, "
                       "and odd rows are moved half a hexagon to the right. The data doesn't need shapes then."),
            ("rotate", "Rotation of the map in degrees, anticlockwise, before the hexagons are placed. Default 0.")]),
        p("`breaks`, `classes` and `center` are the same as in `june.map`."),
        example("hexmap", "Numeric column, with borders between regions."),
        example("hexmap_names", "Regions with their names."),
        example("hexmap_values", "Values in the hexagons, and dark borders."),
        example("hexmap_panels", "Map and hex map of the same data."),
        h(3, "map-panels", "Maps in a multipanel figure"),
        p("Maps can be combined with `june.multipanel`, with other maps or with charts. Maps with the same rotation share one north arrow, and "
          "maps of the same area share one scale bar. Maps of the same column share one legend. For different columns, set `legend` and "
          "`legend_title`."),
        example("map_panels", "Two maps with one legend and one scale bar."),
    ])


def sec_legends():
    kinds = [
        ("Groups", [("inline", "One row under the title. Default for groups."), ("direct", "Group names at the ends of the lines. Line charts only."),
                    ("keybox", "Keys inside a thin frame."), ("plate", "Keys inside a double frame, with an italic title.")]),
        ("Numeric colour", [("classbar", "Horizontal bar with classes of equal width. Default for numeric colour."),
                            ("ladder", "Vertical bar beside the chart."), ("colourbar", "Continuous colour bar."),
                            ("ruler", "Continuous colour bar with minor ticks and a marker at the mean."),
                            ("histogram", "Class bar with a histogram of the values."), ("dotstrip", "Class bar with a dot for each value."),
                            ("wedge", "Classes drawn as bars of increasing height."), ("ledger", "Table of class ranges and counts, beside the chart.")]),
        ("Diverging colour", [("polarity", "Class bar with a line at the centre value and labels for lower and higher."),
                              ("sigma", "Vertical bar labelled in standard deviations from the centre value.")]),
        ("Two variables", [("bisquare", "Square of 3 by 3 classes. Default for maps with two `colour` columns."),
                           ("bidiamond", "The same square turned by 45 degrees.")]),
        ("Size", [("circles", "Nested circles for three sizes. Default for `size`."),
                  ("lines", "Line widths for three values. Default for `size` on a map of lines.")])]
    captions = {
        "inline": "Inline legend.", "direct": "Direct labels.", "keybox": "Key box, placed above the bars because no corner was empty.",
        "plate": "Plate legend in an empty corner.", "ladder": "Ladder legend.", "colourbar": "Continuous colour bar.",
        "ruler": "Ruler legend with the mean of the cell values.", "histogram": "Histogram legend.", "dotstrip": "Dot strip legend.",
        "wedge": "Wedge legend.", "ledger": "Ledger legend with the number of cells in each class.", "polarity": "Polarity legend.",
        "sigma": "Sigma legend.", "circles": "Nested circles for point size."}
    rows = [[f"{group if not i else ''}", f'`"{k}"`', text] for group, items in kinds for i, (k, text) in enumerate(items)]
    out = [h(2, "legends", "Legends"),
           p("The `legend` option takes one of the styles below, or `None`. The position is set by the style."),
           table(["Used for", "Style", "Description"], rows),
           p("`keybox`, `plate` and `circles` are placed in an empty corner of the chart. If no corner is empty, the figure is made taller and the "
             "legend is placed above the data. On a map, the legend is moved to the corner that needs the least extra space."),
           p("`colourbar` and `ruler` change the chart to a continuous colour scale and cannot be combined with `breaks`. `polarity` and `sigma` "
             "are for heatmaps and maps with `center`.")]
    for _, items in kinds:
        for k, _ in items:
            if f"legend_{k}" in SNIPPETS:
                out += [h(4, f"l-{k}", k), example(f"legend_{k}", captions[k])]
    return "".join(out)


def sec_multipanel():
    return "".join([
        h(2, "multipanel", "Multipanel figures"),
        signature("multipanel"),
        p("Combines several charts in one figure. Charts passed as separate arguments are placed in one row. To use several rows, pass each row as a "
          "list."),
        example("multi_row", "Three charts in one row, 11 inches wide."),
        example("multi_rows", "Two rows, with a figure title and panel letters."),
        p("Charts are redrawn at the size of their panel with the same text size, and their axes are aligned. The `width` and `height` of the "
          "individual charts are ignored. The default figure width is 7.2 inches. Use a larger `width` for three or more charts in a row."),
        h(3, "one-for-all", "Figure options"),
        p("Options passed to `june.multipanel` apply to the whole figure. Options passed to a chart apply to its panel."),
        table(["Option", "Description"], [
            ["`title`", "Figure title, above the panel titles."],
            ["`legend`", '`"auto"` (default) draws one shared legend if all panels are coloured by the same column, and separate legends otherwise. A '
                         'legend style draws one shared legend in that style. `"each"` draws a legend for each panel. `None` draws no legends.'],
            ["`legend_title`", "Title of the shared legend."],
            ["`xlabel`, `ylabel`, `unit`", "Shared axis title. Replaces the axis titles of the panels."],
            ["`letters`", "If `True`, adds (a), (b), (c) to the panel titles. Default `False`."],
            ["`width`, `height`", "Size of the figure in inches."]]),
        p("When a legend is shared, each category has the same colour in all panels, and numeric colours use the same classes."),
        example("multi_legend", "Shared legend."),
        example("multi_stacked", "Shared key box and y-axis title."),
        example("multi_scale", "Two heatmaps with a shared colour scale."),
        p("In narrow panels, long titles and category names are wrapped. Category names that still don't fit are rotated by 45 degrees, and some "
          "number labels are left out."),
        only("py", p("In a notebook, charts and maps that are combined in the same cell are only shown as part of the combined figure.")),
    ])


def sec_animation():
    return only("js",
        h(2, "animation", "Animation"),
        p("Set `animate` to `true` to animate a chart when it is scrolled into view. The grid is drawn first, followed by the data and the labels. "
          "The animation plays once. `june.replay` plays it again."),
        d3('const chart = june.line(orcas, {x: "year", y: "whales",\n  colour: "pod",\n  legend: "direct",\n  animate: true,\n});\n\n'
           "june.replay(chart);"),
        p("In a multipanel figure, `animate` is applied to all panels. Animations are turned off when the browser is set to reduce motion and when "
          "the page is printed. The d3 examples on this page are drawn with `animate: true`."))


def sec_saving():
    def calls(rows):
        return ('<div class="wide"><table><thead><tr><th>Call</th><th>Description</th></tr></thead><tbody>' + "".join(
            f"<tr><td><code>{esc(a)}</code></td><td>{esc(b)}</td></tr>" for a, b in rows) + "</tbody></table></div>")
    return "".join([
        h(2, "saving", "Saving"),
        only("py", p("In a notebook, charts are shown when the cell finishes. In a script, use `june.plot()`. Figures are saved as PNG."),
             calls([('june.save("chicks.png")', "Saves the most recent chart."), ('fig.save("chicks.png")', "Saves the chart stored in fig."),
                    ('june.save(figure, "map.png")', "Checks and saves a matplotlib figure."), ("june.plot()", "Shows the most recent chart.")])),
        only("js", p("Charts are returned as SVG nodes and can be added to a page with `append`. `june.save` downloads a chart as PNG or SVG, depending "
                     "on the file name."),
             calls([('june.save("chicks.png")', "Downloads the most recent chart."), ('june.save(chart, "chicks.svg")', "Downloads the given chart."),
                    ("june.check(chart)", "Returns a list of layout problems. The list is empty if there are none.")])),
        h(3, "check", "Layout check"),
        p("Before saving, juneplot checks whether any titles, labels or legends overlap or extend past the edge of the figure. If they do, the file is "
          "not saved and an error lists the problems and possible fixes."),
        shell(OUT["layout"], "py"), shell(shorter(OUT["d3"]["layout"]), "js"),
        only("py", p("The check also reports text and legends that cover the data. It can be run on any matplotlib figure with `june.check(figure)`, "
                     "which returns the problems as a list.")),
    ])


def sec_errors():
    def pairs(calls, said, lang):
        return "".join(f'<li><pre>{lit(c, lang)}</pre><p>{esc(s)}</p></li>' for c, s in zip(calls, said))
    return "".join([
        h(2, "errors", "Errors"),
        p("Invalid arguments raise `june.JuneError`. Examples of calls and their error messages:"),
        f'<ul class="said py">{pairs(PY_ERRORS, [s.removeprefix("JuneError: ") for s in OUT["said"]], "py")}</ul>',
        f'<ul class="said js">{pairs([c for c, _ in D3_ERRORS], [s.removeprefix("JuneError: ") for s in OUT["d3"]["errors"]], "js")}</ul>',
        only("py", p('Figures that fail the layout check raise `june.LayoutError`. `june.list("errors")` lists the types of error.')),
    ])


# plain descriptions; the ones in palettes.json are for the palette sheet
NOTES = {
    "convocation": "Navy, red, green, ochre, plum, sage and periwinkle. Default.", "botanical": "Greens with red-brown and brass.",
    "reading_room": "Dark, muted colours.", "fig": "Browns.", "atlas": "Pale colours for large filled areas.",
    "herbarium": "Land cover classes. Each colour has a fixed class.", "zoning": "Land use classes. Each colour has a fixed class.",
    "lamplight": "Lighter version of Convocation for dark backgrounds.",
    "sage": "Grey-green.", "fernglade": "Yellow-green to dark green.", "matcha": "Yellow-green, less saturated than Fernglade.",
    "cedar": "Grey-olive.", "varsity": "Pale blue to dark navy. Default.", "slate": "Blue-grey.", "peacoat": "Grey-blue.",
    "oxblood": "Pink to dark red.", "rosewood": "Dusty pink to near-black red.", "terracotta": "Apricot to rust.", "ember": "Amber to dark orange-red.",
    "brass": "Cream to dark ochre.", "umber": "Cream to dark brown.", "fig_seq": "Light brown to dark red-brown.", "mulberry": "Pink to dark purple.",
    "inkwash": "Warm grey.", "convocation_seq": "Cream, gold, sage and teal to navy.", "parchment": "Cream through olive to near-black.",
    "moorland": "Cream through olive to brown.", "lichen": "Cream through sage to slate blue.", "harbour": "Pale blue through teal to dark blue.",
    "twilight": "Pink through mauve and plum to dark blue.", "kiln": "Grey-white through rose and brick to burgundy.",
    "senate": "Navy to red. Default.", "orchard": "Olive to plum.", "garden": "Sage to dusty red.", "ledger": "Slate to ochre.",
    "thermal": "Grey-blue to rust.", "fig_sage": "Brown to grey-green.", "brass_peacoat": "Gold to grey-blue.",
    "mulberry_fern": "Purple-pink to green.", "earth_water": "Brown to teal.", "oxblood_olive": "Red to olive.",
    "sage_mulberry": "Green and purple-pink.", "navy_brass": "Navy and brass.", "fern_rosewood": "Green and dusty red.",
    "harbour_ember": "Teal and orange."}
THEMES = {"johto": "Colours based on Pokémon Gold, Silver and Crystal, limited to the 15-bit colours of the Game Boy Color.",
          "hyrule": "Colours based on The Legend of Zelda: Ocarina of Time and Majora's Mask.",
          "after_dark": "Neon and night-light colours for dark backgrounds. The sequential palettes run from dark to light."}


def light(colour):
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b > 150


def palette(pal, cols, kind, names=None):
    cells = "".join(f'<i style="background:{c}" class="{"lt" if light(c) else ""}" title="{esc(names[i] if names and i < len(names) else "")}">'
                    f"<b>{c}</b></i>" for i, c in enumerate(cols))
    note = NOTES.get(pal["id"])
    return (f'<div class="pal"><p><code>{pal["id"]}</code> <span>{esc(pal["name"])}</span></p><div class="strip {kind}">{cells}</div>'
            + (f'<p class="secondary">{esc(note)}</p>' if note else "") + "</div>")


def sec_palettes():
    P = june.PALETTES
    out = [h(2, "palettes", "Palettes"),
           p("Palettes are selected by id, with the `palette` option of a chart or the `colours` option of `june.use`. `june.colours` returns the "
             "colours of a palette as hex codes. For sequential and diverging palettes, the second argument is the number of colours."),
           python('june.colours("convocation")\njune.colours("varsity", 5)'), d3('june.colours("convocation");\njune.colours("varsity", 5);'),
           h(3, "p-categorical", "Categorical"), p("Colours are assigned to categories in the order shown.")]
    out += [palette(x, june.colors(x["id"]), "cat", x.get("names")) for x in P["categorical"]]
    out += [h(3, "p-sequential", "Sequential"),
            p("Sequential and diverging palettes can be sampled at any number of classes. They are interpolated in the OKLab colour space, so the steps "
              "are perceptually even. They are shown here with 7 classes.")]
    out += [palette(x, june.colors(x["id"], 7), "ramp") for x in P["sequential"]]
    out += [h(3, "p-diverging", "Diverging"), p("Both sides of a diverging palette have the same lightness at each step.")]
    out += [palette(x, june.colors(x["id"], 7), "ramp") for x in P["diverging"]]
    out += [h(3, "p-bivariate", "Bivariate"), p("Palettes for two variables. The first variable increases from left to right and the second from bottom "
                                               "to top.")]
    out.append('<div class="bivs">')
    for x in P["bivariate"]:
        grid = "".join(f'<i style="background:{c}" title="{c}"></i>' for row in june.biv_grid(x["corners"], 3)[::-1] for c in row)
        out.append(f'<div class="pal"><p><code>{x["id"]}</code></p><div class="biv">{grid}</div><p class="secondary">{esc(NOTES[x["id"]])}</p></div>')
    out.append("</div>")
    out.append(h(3, "p-themes", "Themed palettes"))
    for th in P["themes"]:
        out.append(f'<h4 id="p-{th["id"]}">{esc(th["name"])}</h4>{p(THEMES[th["id"]])}')
        for kind in ("categorical", "sequential", "diverging"):
            out += [palette(x, june.colors(x["id"], None if kind == "categorical" else 7), "cat" if kind == "categorical" else "ramp") for x in th[kind]]
    return "".join(out)


def sec_python():
    groups = [
        ("Colour", [("colors", "Returns the colours of a palette. Same as `june.colours`."), ("names", "Returns all palette ids by type."),
                    ("cmap", "Returns a palette as a matplotlib colormap, continuous or with `n` classes."),
                    ("classed", "Returns a colormap and norm for a list of class edges."),
                    ("ramp", "Interpolates between a list of colours."), ("div_ramp", "Interpolates a diverging palette from a list of colours."),
                    ("biv_grid", "Returns a grid of colours from four corner colours.")]),
        ("Legends", [("class_bar", "Adds a class bar to a figure."), ("key_legend", "Adds a legend with square or line keys."),
                     ("place_legend", "Moves a legend to an empty area of the axes."), ("free_spot", "Finds an empty area of the axes.")]),
        ("Maps", [("map_figure", "Creates a figure with the proportions of a map extent."), ("map_axes", "Adds map axes to an existing figure."),
                  ("rotate", "Rotates a GeoDataFrame around a point."), ("scalebar", "Adds a scale bar."),
                  ("north_arrow", "Adds a north arrow. Five styles are available.")]),
        ("Layout", [("check", "Returns the layout problems of a figure."), ("data_mask", "Returns a boolean image of the area covered by data.")])]
    out = [h(2, "matplotlib", "Matplotlib functions"),
           p("These functions work on any matplotlib figure and can be used for figures that juneplot does not have a function for.")]
    for group, items in groups:
        out.append(h(3, f"m-{group.lower()}", group))
        out.append(options([(f"june.{n}", text) for n, text in items]))
    out += [h(2, "command-line", "Command line"),
            p("The `juneplot` command lists palettes and prints their colours."),
            shell("\n\n".join(command(*a) for a in (("palettes", "bivariate"), ("colors", "convocation", "-n", "4"),
                                                    ("colors", "varsity", "-n", "5", "-f", "python")))),
            p("`juneplot fonts` prints the commands for installing the fonts.")]
    return only("py", *out)


def sec_issues():
    items = lambda *texts: "<ul>" + "".join(f"<li>{md(t)}</li>" for t in texts) + "</ul>"  # noqa: E731
    return "".join([
        h(2, "issues", "Known issues"),
        only("py", items(
            "If text appears in DejaVu Serif after the fonts are installed, the matplotlib font cache is out of date. Pass the font folder to "
            '`june.use(fonts="path/to/fonts")`.')),
        only("js", p("No known issues.")),
    ])


def command(*argv):
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.suppress(SystemExit):
        cli.main(list(argv))
    return f"$ juneplot {' '.join(argv)}\n{said.getvalue().rstrip()}"


def sec_cite():
    return "".join([
        h(2, "cite", "Citation and licence"),
        p("To cite juneplot:"),
        '<p class="cite">Bhandari, S. (2026). <em>juneplot</em> [Computer software]. Zenodo. '
        '<a href="https://doi.org/10.5281/zenodo.25210710">https://doi.org/10.5281/zenodo.25210710</a></p>',
        p("The code is released under the MIT licence. The palettes and documentation are released under CC BY 4.0. The fonts are distributed under "
          "their own licences."),
        p("Data in the example maps: boundaries and cities from Natural Earth; life expectancy, urban population and population change from the "
          "World Bank (CC BY 4.0); populations of states and provinces from Wikidata; earthquakes from the U.S. Geological Survey; hurricane tracks "
          "(HURDAT2) and elevation (ETOPO) from NOAA; Toronto neighbourhoods and their populations from City of Toronto Open Data. Contains "
          "information licensed under the Open Government Licence – Toronto. Boundaries are simplified."),
    ])


# the page

def font(family, path, slant="normal"):
    data = base64.b64encode(path.read_bytes()).decode()
    return (f"@font-face{{font-family:'{family}';font-style:{slant};font-display:block;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


def navigation():
    one_language = {"map-raster": "py", "animation": "js", "matplotlib": "py", "command-line": "py"}
    out = []
    parent = ""
    for level, id_, title in NAV:
        if level > 3:
            continue
        parent = id_ if level == 2 else parent
        out.append(f'<li class="n{level} {one_language.get(id_, one_language.get(parent, ""))}"><a href="#{id_}">{esc(title)}</a></li>')
    return "".join(out)


def page(body):
    fonts = "".join([font("CMU Serif", FONTS / "newcm10-book.woff2"), font("Lora", FONTS / "lora-italic.woff2", "italic"),
                     font("CMU Typewriter Text", FONTS / "cmuntt.woff2"), font("CMU Sans Serif", FONTS / "cmunss.woff2")])
    source = {k: to_d3(v.replace("import juneplot as june\n", "").replace('june.save("chicks.png")', "")) for k, v in SNIPPETS.items()}
    css, script = ((HERE / f).read_text() for f in ("page.css", "page.js"))
    switch = ('<div class="switch" role="group" aria-label="Language"><button type="button" data-lang="py">Python</button>'
              '<button type="button" data-lang="js">d3</button></div>')
    boil = "".join(f'<filter id="pen-{k}"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="2" seed="{s}"/>'
                   '<feDisplacementMap in="SourceGraphic" scale="3"/></filter>' for k, s in (("a", 3), ("b", 8), ("c", 14)))
    return f"""<!doctype html>
<html lang="en" data-lang="py">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>juneplot documentation</title>
<meta name="description" content="juneplot is a wrapper for matplotlib and d3 for making publication-quality charts.">
<style>{fonts}
{css}</style>
<script>try {{ document.documentElement.dataset.lang = new URLSearchParams(location.search).get("lang") === "d3" ? "js"
  : localStorage.getItem("juneplot-lang") || "py"; }} catch {{}}</script>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">{boil}</svg>
<nav aria-label="Contents">
<div class="brand"><a href="#top">juneplot</a> <span>{VERSION}</span></div>
{switch}
<button class="menu" type="button" aria-expanded="false">Contents</button>
<div class="contents"><input id="filter" type="search" placeholder="Find" aria-label="Find in the contents"><ul>{navigation()}</ul></div>
</nav>
<main id="top">{body}</main>
<script>{(ROOT / "js/dist/june.js").read_text().replace("</script", "<" + chr(92) + "/script")}</script>
<script>{(ROOT / "js/test/demo.js").read_text()}</script>
<script>const SNIPPETS = {json.dumps(source, ensure_ascii=False)};
const AFTER = {json.dumps(AFTER)};
{script}</script>
</body>
</html>
"""


def main():
    draw_examples()
    body = "".join([sec_start(), sec_install(), sec_grammar(), sec_setup(), sec_options(), sec_charts(), sec_legends(), sec_multipanel(), sec_maps(),
                    sec_palettes(), sec_animation(), sec_saving(), sec_errors(), sec_python(), sec_issues(), sec_cite()])
    out = DOCS / "index.html"
    out.write_text(page(body))
    print("->", out, f"{out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
