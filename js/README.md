# juneplot for d3

The d3 version of juneplot. Function names, option names and defaults are the same as in the Python package, with options
passed as an object. All charts, maps and options are in the [documentation](https://snes19xx.github.io/juneplot/?lang=d3).

| Python | d3 |
| --- | --- |
| `june.bar(df, x="colony", y="mass", error="sd")` | `june.bar(rows, {x: "colony", y: "mass", error: "sd"})` |
| `june.multipanel([a, b], [c], title="Birds")` | `june.multipanel([a, b], [c], {title: "Birds"})` |
| `legend_title=("pod", "left")` | `legend_title: ["pod", "left"]` |
| `True`, `None` | `true`, `null` |
| `june.use(size=11, paper="cream")` | `june.use({size: 11, paper: "cream"})` |

```js
import * as june from "juneplot";        // needs d3 7 beside it

const rows = await d3.csv("chicks.csv", d3.autoType);
document.body.append(june.bar(rows, {x: "colony", y: "mass", error: "sd", title: "Chick mass", unit: "kg"}));
```

For pages without modules, `dist/june.js` includes d3 and defines a global `june`. Charts are returned as SVG nodes.

- **Charts:** `bar`, `dot`, `line`, `scatter`, `histogram`, `box`, `raincloud`, `ridgeline`, `dumbbell`, `heatmap`, `map`, `overlay` and `multipanel`, with the
  options, legends, fits and palettes of the Python package. `june.list("charts")` and `june.list("legends")` name them.
- **`animate: true`** animates a chart when it is scrolled into view, and `june.replay(chart)` plays it again. Not available in
  Python. Turned off when the browser is set to reduce motion.
- **`june.save("name.png")`** or `"name.svg"` downloads the most recent chart, and `june.save(chart, "name.png")` a given chart. Charts
  with overlapping text are not saved. `june.check(chart)` lists the problems.
- **Fonts:** `await june.use({fonts: "fonts"})` loads `newcm10-book.woff2` and `lora-italic.woff2` from that folder.
  Without it, fonts installed on the computer are used.

`src/juneplot.js` is the earlier chart collection (`juneplot/charts`), unchanged.

## Working on it

```bash
npm install && npm run build     # writes dist/june.js, which try.html needs
npm test                         # numbers against Python's, charts in Google Chrome
open try.html                    # a page to play with
```
