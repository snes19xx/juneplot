# Instructions for AI agents

juneplot is a style for maps and charts, with Python and d3 helpers. Install it with `pip install juneplot`
or `npm install juneplot d3`. The guide with every recipe is in `docs/index.html`.

## Making a figure

- Check the palette ids and colours first: `juneplot palettes`, `juneplot colors convocation -n 7 -f python`.
- Python: call `jp.use()` once, build the figure, and save with `jp.save(fig, "name.png")`. It checks the layout
  and refuses to write while labels, legends or map elements overlap. Fix the layout. Never pass `strict=False`.
- Save PNG at 600 dpi. Do not add a PDF copy.

## Rules

- Nothing overlaps or touches. A legend goes in empty space, never on the data.
- Title: plain, sentence case, names the thing shown. No subtitle unless the unit cannot go in the legend title.
  No annotations, notes, footnotes or "Figure 1:" inside the image.
- Type: New Computer Modern Book for text, Lora italic for units, directions and captions, CMU Typewriter for
  code and typed values. Size for the printed figure and never use thin, tiny text.
- Colour: use the palettes, not your own. Convocation is the default categorical palette. Use a sequential
  ramp for one magnitude, a diverging ramp for values around a meaningful centre, bivariate for two variables.
  Colours follow the entity, in palette order.
- Two categories: a darker and a lighter shade of one hue when they are two versions of the same thing. Two
  different hues when comparing two different things one to one.
- Maps: classed colour with 5 to 9 classes, a flat rectangular legend, and no arrow-ended colour bars. Thin
  paper-coloured county edges. For Toronto, rotate the map 17 degrees, put the north arrow at the top right, the
  scale bar at the bottom left just below the map, and the legend at the lower right over the lake.
- Charts: axis lines on the left and bottom with no tick marks. Major and minor grid lines in both directions,
  behind the marks, with the vertical lines fainter when they carry no value. Bars start at zero. Show spread
  as error lines.
- Numbers: round to what the data supports, use thousands separators and a true minus sign (−), and put units in
  the axis or legend title.
- Background is white for print.

## Repository

- `python/` and `js/` are the packages. `data/palettes.json` holds the palettes; after editing it run
  `python scripts/sync_data.py`.
- Run the tests with `pytest python`.
- Fonts are not bundled. `juneplot fonts` prints the install commands.

## Citing

If a figure or text uses this style, cite it: Bhandari, S. (2026). juneplot [Computer software]. Zenodo.
https://doi.org/10.5281/zenodo.25210710
