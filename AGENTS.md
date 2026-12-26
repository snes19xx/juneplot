# Instructions for AI agents

juneplot is a style for maps and charts, with Python and d3 helpers. Install it with `pip install juneplot`
or `npm install juneplot d3`. The documentation is `docs/index.html`.

## Making a figure

- Check the palette ids and colours first: `juneplot palettes`, `juneplot colors convocation -n 7 -f python`.
- Python: `import juneplot as june`, call `june.use()` once, then one call per chart with the data first and
  columns by name: `june.bar(df, x="colony", y="mass", error="sd", title="...", unit="kg")`. `june.list("charts")`,
  `june.list("legends")`, `june.list("fits")` and `june.list("errors")` list the options.
- Save with `june.save("name.png")`. It checks the layout and refuses to write while labels, legends or map
  elements overlap. Fix the layout (a shorter label, `orient="h"` for many or very long category names, another `legend=`
  style, a larger `width=`). Never pass `strict=False`.
- Several charts in one figure: `june.multipanel(a, b)`, or `june.multipanel([a, b], [c])` with a list for each row.
- d3: `import * as june from "juneplot"`. Same functions and options, passed as an object:
  `june.bar(rows, {x: "colony", y: "mass", error: "sd"})`. `animate: true` is only in d3.
- Maps: `june.map(gdf, colour="rate", title="...", unit="%")`, for polygons, points, lines and rasters. `june.overlay(a, b)` puts one
  on another. `june.hexmap(gdf, colour="rate", region="province")` draws one hexagon of the same size per area. Use matplotlib with `june.classed`, `june.map_figure` and `june.save(fig, "name.png")` only for what these can't draw.
- Save PNG at 600 dpi. Do not add a PDF copy.

## Rules

- Nothing overlaps or touches. A legend goes in empty space, never on the data.
- Title: plain, sentence case, names the thing shown. No subtitle unless the unit cannot go in the legend title.
  No annotations, notes, footnotes or "Figure 1:" inside the image, with one exception: a fitted line always
  shows its statistic (R², or the measure that suits the model: R² on log y, pseudo R², ρ), small, in an empty
  corner, never on the data. R² is part of the result, not decoration. n and p only when asked for. Values may
  be printed on bars when asked for (`barlabels=`), never with error bars.
- Type: New Computer Modern Book for text, Lora italic for units, directions and captions, CMU Typewriter for
  code and typed values. Size for the printed figure and never use thin, tiny text.
- Colour: use the palettes, not your own. Convocation is the default categorical palette. Use a sequential
  ramp for one magnitude, a diverging ramp for values around a meaningful centre, bivariate for two variables.
  Colours follow the entity, in palette order.
- Two categories: a darker and a lighter shade of one hue when they are two versions of the same thing. Two
  different hues when comparing two different things one to one.
- Maps: classed colour with 5 to 9 classes, a flat rectangular legend, and no arrow-ended colour bars. Thin
  paper-coloured county edges. For Toronto, rotate the map -18 degrees (`rotate=-18`), put the north arrow at the top right, the
  scale bar at the bottom left just below the map, and the legend at the lower right over the lake.
- Charts: axis lines on the left and bottom with no tick marks. Major and minor grid lines in both directions,
  behind the marks, with the vertical lines fainter when they carry no value. Bars start at zero and stay
  vertical unless `orient="h"` is given. Show spread as error bars with caps.
- Numbers: round to what the data supports, use thousands separators and a true minus sign (−), and put units in
  the axis or legend title.
- Background is white for print.

## Repository

- `python/` and `js/` are the packages. `data/palettes.json` holds the palettes; after editing it run
  `python scripts/sync_data.py`.
- Run the tests with `pytest python`, and `npm run build && npm test` in `js/` (needs Google Chrome).
- The two packages have the same functions, options and defaults. Change both together, then run
  `python scripts/write_js_reference.py`, which writes the numbers and examples the d3 tests compare against.
- The documentation is built with `python docs/source/build.py`. Edit `docs/source/`, not `docs/index.html`.
- Fonts are not bundled. `juneplot fonts` prints the install commands.

## Citing

If a figure or text uses this style, cite it: Bhandari, S. (2026). juneplot [Computer software]. Zenodo.
https://doi.org/10.5281/zenodo.25210710
