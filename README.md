# juneplot

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25210710.svg)](https://doi.org/10.5281/zenodo.25210710)
[![PyPI](https://img.shields.io/pypi/v/juneplot?logo=python&logoColor=white&label=PyPI)](https://pypi.org/project/juneplot/)
[![npm](https://img.shields.io/npm/v/juneplot?logo=javascript&logoColor=white&label=npm)](https://www.npmjs.com/package/juneplot)

A custom style for maps and charts: colour palettes, typography, legends and chart helpers. juneplot is part of
June, my custom visualization engine. June brings the map, chart and styling conventions I have used for years
into one wrapper. I named it June because I like the name.

The documentation for Python and d3 is in `docs/index.html`.

| Folder    | What                                                                                       |
| --------- | ------------------------------------------------------------------------------------------ |
| `python/` | the Python package, for matplotlib                                                         |
| `js/`     | the JavaScript package, for d3                                                             |
| `data/`   | `palettes.json`, the palette definitions both packages read                                |
| `docs/`   | the documentation (`index.html`), the style guide (`style.html`) and their page source      |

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
`june.use(fonts="path/to/fonts")`.

## Python

```python
import juneplot as june

june.use()                                        # sets the style for the charts that follow
june.bar(df, x="colony", y="mass",
         error="sd",
         title="Chick mass by colony",
         unit="kg")
june.save("chicks.png")
```

The charts are `bar`, `dot`, `line`, `scatter`, `histogram`, `box`, `raincloud`, `dumbbell` and `heatmap`. `multipanel`
combines them in one figure:

```python
a = june.bar(df, x="colony", y="mass")
b = june.histogram(df, x="mass")
june.multipanel(a, b, title="Penguins")
```

`june.save` checks the layout first and does not write a figure with overlapping text. Maps are made with matplotlib and
geopandas, using the palettes and map functions:

```python
cm, norm = june.classed("varsity", [0, 10, 20, 30, 40, 50, 70])    # one colour per class
fig, ax = june.map_figure(gdf.total_bounds, width_in=7.2)          # gdf: a GeoDataFrame in a projected CRS
gdf.plot(ax=ax, column="rate", cmap=cm, norm=norm, edgecolor="white", linewidth=0.3)
ax.set_title("Non-white births, 1979")
june.class_bar(fig, [0.05, 0.08, 0.4, 0.04], cm, norm, "Per cent of births")
june.save(fig, "births.png")
```

## Command line

```text
$ juneplot --help
usage: juneplot [-h] [--version] command ...

Palettes and typography for publication-quality maps and charts. Use it from
Python with `import juneplot as june`.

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

The charts, options and defaults are the same as in Python. Options are passed as an object:

```js
import * as d3 from "d3";
import * as june from "juneplot";

const rows = await d3.csv("chicks.csv", d3.autoType);
const chart = june.bar(rows, {x: "colony", y: "mass", error: "sd", title: "Chick mass by colony", unit: "kg", animate: true});
document.body.append(chart);
```

Charts are returned as SVG nodes. `animate: true` animates a chart when it is scrolled into view. For pages without
modules, `dist/june.js` includes d3 and defines a global `june`.

The chart functions of version 0.1 are still available from `juneplot/charts`.

## Cite

If you use this in your work, please cite it. GitHub's "Cite this repository" button reads `CITATION.cff`,
and each tagged release gets a Zenodo DOI.

## Licences

Code: MIT (`LICENSE`). Palettes and documentation: CC BY 4.0 (`LICENSE-CONTENT.md`).
Typefaces and example data have their own terms (`NOTICE.md`). The packages do not include them; the pages in `docs/` embed the fonts.
