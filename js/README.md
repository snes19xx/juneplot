# juneplot (d3)

`src/juneplot.js` exports a factory that takes d3 and returns the chart functions. Every chart returns an SVG node.

```js
import * as d3 from "d3";
import makeJunePlot from "juneplot";

const junePlot = makeJunePlot(d3);
document.body.append(junePlot.raincloud(data, { x: "group", y: "value", title: "Title" }));
```

In a plain page, load d3 first, then `src/juneplot.js`; it defines `junePlot` globally.

Palettes are in `src/palettes.json`. Fonts are not bundled. See `NOTICE.md` at the repository root.
