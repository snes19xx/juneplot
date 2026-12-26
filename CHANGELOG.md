# Changelog

## Unreleased

- Python: long category names wrap with matplotlib 3.11 when the house fonts are not installed. They were turned 45 degrees.

## 0.2.2 (2026-12-26)

- Add `hexmap`, in Python and d3: one hexagon of the same size per area, with borders between regions, gaps, labels, or your own layout.
- `map` has `region` and `borders`, for thick borders between groups of polygons.
- `scatter` accepts dates on the x axis, also with `fit` and `corr`. Slopes in `fig.stats` are per day.
- `line` and `scatter` read dates stored as text, such as `2024-03-01` or `1 March 2024`. Dates such as `03/04/2024` raise a `JuneError`,
  because the day and month can't be told apart.
- Long category names break into lines, or are turned 45 degrees, in single charts too. Before, this was only done in a `multipanel`, and names
  broke at every space.
- The first date on an axis no longer touches the lowest y label.
- A line chart draws a point that has no neighbours as a dot.
- Charts of a single value have plain tick numbers.

## 0.2.1 (2026-12-24)

- Add `ridgeline`, in Python and d3.
- Python: charts set the default style when `june.use()` has not been called. They failed before.
- d3: `extent` accepts a layer.
- d3: smoother borders on maps.
- Map legends are placed in the corner that needs the least extra space.
- Smaller caps and thinner lines on error bars.
- `overlay` draws the legends of all its maps. It kept one key of two, and in Python two colour bars were drawn on top of each other.
- `overlay` gives each map its own colours: a map takes the next colours of the palette, unless it has a `palette` of its own. Maps
  coloured by the same column share colours and a key.
- Python: an `overlay` can be used in a `multipanel`.
- Class labels in steps such as 0.25 and 0.025 are no longer rounded.
- Heatmaps and maps where every value is the same get round classes. They failed in d3.
- A map of a single point is drawn, with 1 km around it. It failed in Python.
- Empty data, missing columns of values and infinite values raise a `JuneError` that names the column.
- Rainclouds where every value is the same are no longer cut off.
- d3: a category with a missing value keeps its place on the axis, and a line breaks at a missing value, as in Python.
- Python: `stat="sum"` leaves out a bar when all of its values are missing. It was drawn as 0.
- Documentation: the style guide is now the design guide, `docs/guide.html`, drawn with juneplot.

## 0.2.0 (2026-12-22)

Python:

- Add chart functions: `bar`, `dot`, `line`, `scatter`, `histogram`, `box`, `raincloud`, `dumbbell` and `heatmap`.
- Add `multipanel` for figures with several charts.
- Add `map` for polygons, points, lines and rasters, and `overlay` to combine maps. Install with `pip install "juneplot[maps]"`.
- Add `breaks="quantiles"` and `"jenks"` for heatmaps, scatter charts and maps.
- Add eighteen legend styles, fitted lines, and `june.list` to list the options.
- `save` can be called without a figure, to save the most recent chart.
- Fix false layout warnings with matplotlib layout engines.
- Fix scale bars and north arrows being cut off outside the map.
- pandas is now required.
- The functions of 0.1 are unchanged.

d3:

- **Changed:** `import ... from "juneplot"` now loads new chart functions with the same names and options as in Python.
  The functions of 0.1 have moved to `juneplot/charts`.
- Add `animate`, `check` and `save`.
- Add `map` and `overlay` for GeoJSON.

Documentation:

- Add documentation for both packages, at https://snes19xx.github.io/juneplot/. The style guide has moved to
  `docs/style.html`.

## 0.1.1

Add the `juneplot` command-line tool, the README usage guide and the project metadata.

## 0.1.0

First packaging of the Python and d3 code and the palette data.
