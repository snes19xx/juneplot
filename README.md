# juneplot

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25210710.svg)](https://doi.org/10.5281/zenodo.25210710)
[![PyPI](https://img.shields.io/pypi/v/juneplot?logo=python&logoColor=white&label=PyPI)](https://pypi.org/project/juneplot/)
[![npm](https://img.shields.io/npm/v/juneplot?logo=javascript&logoColor=white&label=npm)](https://www.npmjs.com/package/juneplot)

A custom style for maps and charts: colour palettes, typography, legends and chart helpers. juneplot is part of
June, my custom visualization engine. June brings the map, chart and styling conventions I have used for years
into one wrapper. I named it June because I like the name.

| Folder    | What                                                        |
| --------- | ----------------------------------------------------------- |
| `python/` | matplotlib and geopandas helpers                            |
| `js/`     | d3 chart functions that return SVG                          |
| `data/`   | `palettes.json`, the palette definitions both packages read |
| `docs/`   | the built guide, `index.html`, served by GitHub Pages       |

## Install

Python 3.10 or newer, from [PyPI](https://pypi.org/project/juneplot/):

```sh
pip install juneplot            # add geopandas for maps: pip install "juneplot[maps]"
```

JavaScript, from [npm](https://www.npmjs.com/package/juneplot), with d3 version 7:

```sh
npm install juneplot d3
```

From a clone, install the Python package with `pip install ./python`.

## Fonts

The style uses three typefaces: New Computer Modern Book for text, Lora italic for italics and CMU Typewriter for
code and typed values. They are not bundled. Print the install commands with:

```sh
juneplot fonts
```

Run them, then restart Python so matplotlib finds the fonts. To register font files from a folder instead, use
`jp.use(fonts_dir="path/to/fonts")`.

## Python

```python
import juneplot as jp

jp.use()                                          # sets the style for every figure that follows
colours = jp.colors("convocation")                # the default categorical palette
cm, norm = jp.classed("varsity", [0, 10, 20, 30, 40, 50, 70])    # one colour per class
```

A classed map:

```python
fig, ax = jp.map_figure(gdf.total_bounds, width_in=7.2)          # gdf: a GeoDataFrame in a projected CRS
gdf.plot(ax=ax, column="rate", cmap=cm, norm=norm, edgecolor="white", linewidth=0.3)
ax.set_title("Non-white births, 1979")
jp.class_bar(fig, [0.05, 0.08, 0.4, 0.04], cm, norm, "Per cent of births")
jp.save(fig, "births.png")                        # refuses to write while labels or legends overlap
```

| Call | What it does |
| --- | --- |
| `jp.use(paper="white", base=9, fonts_dir=None)` | sets the style; paper is `white`, `cream` or `dark` |
| `jp.colors(id, n=None)` | hex list for a palette; ramps are sampled to `n` classes |
| `jp.cmap(id, n=None)` | matplotlib colormap |
| `jp.classed(id, edges)` | colormap and norm with one class per interval |
| `jp.names()` | every palette id, by kind |
| `jp.class_bar`, `jp.key_legend`, `jp.place_legend` | legends |
| `jp.map_figure`, `jp.scalebar`, `jp.north_arrow` | map figure and map elements |
| `jp.check(fig)`, `jp.save(fig, path)` | layout check, and a save that runs it first |

## Command line

```text
$ juneplot --help
usage: juneplot [-h] [--version] command ...

Palettes and typography for publication-quality maps and charts. Use it from
Python with `import juneplot as jp`.

positional arguments:
  command
    palettes  list palette ids
    colors    print the colours of one palette
    fonts     print the commands that install the typefaces

options:
  -h, --help  show this help message and exit
  --version   show program's version number and exit

Run `juneplot <command> --help` for the options of one command.
```

```text
$ juneplot palettes diverging
senate
orchard
garden
...

$ juneplot colors varsity -n 4 -f d3
d3.scaleQuantize().range(["#f1f3f7", "#90a7c9", "#3f5d90", "#0f1d3a"]);
```

`juneplot colors` takes `-n` for the number of classes and `-f` for the format: `hex`, `python` or `d3`.
`python -m juneplot` does the same as `juneplot`.

## JavaScript

```js
import * as d3 from "d3";
import makeJunePlot from "juneplot";

const junePlot = makeJunePlot(d3);
document.body.append(junePlot.raincloud(data, { x: "group", y: "value", title: "Title" }));
```

Every chart returns an SVG node. The charts are `bar`, `barh`, `line`, `area`, `scatter`, `density`, `histogram`,
`boxh`, `donut`, `waterfall`, `treemap`, `radar`, `sankey`, `heatmap`, `dotplot`, `ecdf`, `likert`, `funnel`,
`ridgeline`, `raincloud`, `beeswarm`, `slope`, `dumbbell`, `bump`, `stream`, `forest`, `calendar` and `strip`.
Shared options are `width`, `height`, `title`, `caption`, `xLabel`, `yLabel` and `colors`. In a plain page, load d3,
then `src/juneplot.js`, which defines `junePlot` globally.

## Cite

If you use this in your work, please cite it. GitHub's "Cite this repository" button reads `CITATION.cff`,
and each tagged release gets a Zenodo DOI.

## Licences

Code: MIT (`LICENSE`). Palettes and guide text: CC BY 4.0 (`LICENSE-CONTENT.md`).
Typefaces and example data have their own terms (`NOTICE.md`). The packages bundle neither; the built guide embeds both.
