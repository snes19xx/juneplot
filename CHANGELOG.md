# Changelog

## Unreleased

- Python: charts set the default style when `june.use()` has not been called. They failed before.
- d3: `extent` accepts a layer.
- d3: smoother borders on maps.
- Map legends are placed in the corner that needs the least extra space.
- Smaller caps and thinner lines on error bars.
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
