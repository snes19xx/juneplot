// juneplot for d3: one call per chart, the same names as the Python package.
//   june.bar(rows, {x: "colony", y: "mass", error: "sd", title: "..."})
// Every chart is an SVG node. Lengths are in points, 72 to the inch.
import * as d3 from "d3";
import * as charts from "./charts.mjs";
import { layout, natural, paint } from "./layout.mjs";
import { motion, onView } from "./motion.mjs";
import { compose, hexagons, layerOptions } from "./maps.mjs";
import { arrange } from "./multipanel.mjs";
import { JuneError } from "./numbers.mjs";
import { read } from "./read.mjs";
import { PALETTES, PAPER, SERIF, colours, paletteRows, setStyle, style } from "./style.mjs";

export { JuneError, PALETTES, colours, colours as colors };
export const version = "0.2.2";

const WIDTHS = { full: 7.2, half: 3.5 };
let current = null;
let fontCss = "";

// setup

/** Set the style for every chart that follows. Await it when fonts names a folder of woff2 files. */
export function use(options = {}) {
  const o = read("use", options);
  setStyle(o);
  return o.fonts ? loadFonts(String(o.fonts)) : Promise.resolve();
}

async function loadFonts(folder) {
  const files = [["CMU Serif", "newcm10-book.woff2", "normal"], ["Lora", "lora-italic.woff2", "italic"]];
  const css = await Promise.all(files.map(async ([family, file, slant]) => {
    const got = await fetch(`${folder.replace(/\/$/, "")}/${file}`);
    if (!got.ok) throw new JuneError(`fonts: no ${file} in ${folder}`);
    const data = await got.arrayBuffer();
    document.fonts.add(await new FontFace(family, data, { style: slant }).load());
    const text = btoa(Array.from(new Uint8Array(data), (b) => String.fromCharCode(b)).join(""));
    return `@font-face{font-family:'${family}';font-style:${slant};src:url(data:font/woff2;base64,${text})}`;
  }));
  fontCss = css.join("");
}

const CATALOGUES = {
  charts: {
    bar: "compare amounts across categories",
    dot: "compare means across categories when they are close (a dot and its error bar)",
    line: "show change over an ordered x, usually time",
    scatter: "show how two numbers relate",
    histogram: "show how one number is distributed",
    box: "compare spread across categories",
    dumbbell: "compare two values per category (before and after)",
    heatmap: "show a number across two categories",
    raincloud: "show the shape, spread and every value per category",
    ridgeline: "show how a distribution changes over an ordered series, such as months",
    map: "draw polygons, points or lines from GeoJSON",
    hexmap: "draw areas as hexagons of one size, near their places on the map",
    overlay: "draw maps on top of each other: june.overlay(a, b)",
    multipanel: "put several charts in one figure: june.multipanel(a, b) or june.multipanel([a, b], [c])",
  },
  legends: {
    inline: "one row under the title; symbols match the marks; default for groups in every chart",
    direct: "each line named at its end, beside a dot of its colour; line",
    keybox: "square keys in a hairline frame, one row if it fits, in empty space; any chart with groups",
    plate: "double frame, italic title, outlined keys, in empty space; any chart with groups",
    classbar: "equal-width classes in a flat bar under the chart; default for heatmap and number colours",
    ladder: "touching vertical steps beside the chart, 'higher' and 'lower'; heatmap, number colours",
    colourbar: "thin continuous bar under the chart; the colours become continuous too; heatmap, number colours",
    ruler: "continuous graduated scale with a pointer at the mean; heatmap, number colours",
    histogram: "bars above the classes show how many values fall in each; heatmap, number colours",
    dotstrip: "one dot per value above classes drawn to scale; heatmap, number colours",
    wedge: "steps that grow taller with the value; heatmap, number colours",
    ledger: "a table beside the chart: key, range and count; heatmap, number colours",
    polarity: "diverging classes with a heavy centre tick, 'lower' and 'higher'; heatmap with center:",
    sigma: "diverging steps beside the chart, in standard deviations from the centre; heatmap with center:",
    circles: "nested circles with values on leaders; default for scatter and map with size:",
    lines: "line widths with a value beside each; default for a map of lines with size:",
    bisquare: "3 x 3 square of two variables; default for a map with two colour columns",
    bidiamond: "the same square on its corner; map with two colour columns",
    null: "no legend; any chart",
  },
  fits: {
    linear: 'fit: "linear": least-squares line and 95 % band; shows R²',
    exponential: 'fit: "exponential": y = a × e^(bx), fitted on log y (every y above zero); shows R² (log y)',
    logistic: 'fit: "logistic": logistic regression on a y with two values, drawn in y\'s units; shows pseudo R²',
    spearman: 'corr: "spearman": rank correlation, no line; shows ρ',
    "by group": "fit_by_group: true: one line and statistic per colour: group, in its colour",
  },
  papers: PAPER,
};

/** Print a catalogue and return its names: "charts", "colours", "legends", "fits" or "papers". */
export function list(what = "charts", kind = null) {
  if (kind && typeof kind === "object") kind = kind.kind;
  const name = String(what).toLowerCase().replace(/^(colou?r|palette)s?$/, "colours");
  const rows = name === "colours" ? paletteRows(kind) : CATALOGUES[name] ?? CATALOGUES[`${name}s`];
  if (!rows) throw new JuneError(`june.list("${what}"): use "charts", "colours", "legends", "fits" or "papers"`);
  const wide = d3.max(Object.keys(rows), (k) => k.length);
  console.log(Object.entries(rows).map(([k, v]) => `${k.padEnd(wide)}  ${v}`).join("\n"));
  return Object.keys(rows);
}

// charts

function chart(kind, make) {
  return (data, options) => render(kind, read(kind, options), (opts, shared) => make(data, opts, shared));
}

function render(kind, o, prepare) {
  const spec = { ...prepare(o), kind, title: o.title ?? "", prepare, options: o };
  const w = inches(o.width);
  const l = layout(spec, w, o.height ? o.height * 72 : natural(spec, w));
  return finish(w, l.h, (sheet) => {
    if (o.animate) sheet.move = motion();
    paint(sheet, l, 0, 0);
    return sheet.move?.moves;
  }, { spec, stats: spec.results ?? [] });
}

/** Compare amounts across categories. error: is a column or "sd", "se", "ci". */
export const bar = chart("bar", charts.bar);
/** Like bar, but each value is a dot with its error bar, so the axis can zoom in on close values. */
export const dot = chart("dot", charts.dots);
/** Show change over an ordered x, usually time. band: is [low, high] columns or "sd", "se", "ci". */
export const line = chart("line", charts.line);
/** Show how two numbers relate, with a fitted line (fit:) or a rank correlation (corr:). */
export const scatter = chart("scatter", charts.scatter);
/** Show how one number is distributed. With colour:, each group is an outline on the same axes. */
export const histogram = chart("histogram", charts.histogram);
/** Compare spread across categories: plain boxes with whiskers, raw values beside them. */
export const box = chart("box", charts.box);
/** Show the shape, the spread and every value per category. */
export const raincloud = chart("raincloud", charts.raincloud);
/** Show how a distribution changes over an ordered series: a density curve of x for each category of y. */
export const ridgeline = chart("ridgeline", charts.ridgeline);
/** Compare two values per category, such as before and after. */
export const dumbbell = chart("dumbbell", charts.dumbbell);
/** Show a number across two categories in classed colour. center: makes the palette diverging. */
export const heatmap = chart("heatmap", charts.heatmap);

/** Draw polygons, points or lines from GeoJSON. colour: is a property of categories or numbers, or two number
 *  properties; size: is a number for circles or line widths. */
export function map(data, options) {
  const o = read("map", options);
  return render("map", o, (opts, shared) => ({ ...compose([{ data, o: opts }], opts, shared), layers: [{ data, o: layerOptions(o) }] }));
}

/** Draw each area as one hexagon of the same size, near its place on the map. region: keeps groups together, with borders between them;
 *  labels: prints a column in each hexagon, or once per region; layout: is your own [col, row] columns. */
export function hexmap(data, options) {
  const o = read("hexmap", options);
  return render("hexmap", o, hexagons(data, o));
}

/** Draw maps on top of each other, the first at the bottom. The first sets the projection, rotation and extent. */
export function overlay(...args) {
  const last = args.at(-1);
  const o = read("overlay", last && !Array.isArray(last) && !last.june ? args.pop() : {});
  const maps = args.flat();
  if (maps.some((f) => f?.june?.spec?.kind === "hexmap")) {
    throw new JuneError("a hex map has no real positions to put other maps on; show it beside a map with june.multipanel(a, b)");
  }
  if (!maps.every((f) => f?.june?.spec?.layers)) {
    throw new JuneError("june.overlay takes maps: const a = june.map(...), then june.overlay(a, b)");
  }
  if (maps.length < 2) throw new JuneError("june.overlay needs two or more maps");
  const [first, ...rest] = maps.map((f) => f.june.spec.options);
  const frame = { ...first };
  const all = (key) => [first, ...rest].flatMap((q) => (q[key] == null ? [] : Array.isArray(q[key]) && q[key][0]?.type !== "Feature" ? q[key] : [q[key]]));
  for (const key of ["base", "outline"]) frame[key] = all(key);
  for (const key of ["inset", "north", "extent"]) frame[key] ??= rest.map((q) => q[key]).find((v) => v != null);
  const layers = maps.flatMap((f) => f.june.spec.layers);
  const { base, outline, inset, north, extent, rotate, scalebar, crs } = frame;
  return render("map", o, (opts, shared) => ({ ...compose(layers, { base, outline, inset, north, extent, rotate, scalebar, crs },
    { ...shared, palette: opts.palette }), layers }));
}

/** Charts in one figure: multipanel(a, b) side by side, multipanel([a, b], [c]) with each array a row.
 *  Options come last and belong to the whole figure. */
export function multipanel(...args) {
  const last = args.at(-1);
  const plain = last && !Array.isArray(last) && !last.june && Object.getPrototypeOf(last) === Object.prototype;
  const o = read("multipanel", plain ? args.pop() : {});
  const rows = args.some(Array.isArray) ? args.map((a) => (Array.isArray(a) ? a : [a])) : [args];
  if (!rows.every((r) => r.length)) {
    throw new JuneError("june.multipanel needs charts in every row, for example june.multipanel([a, b], [c])");
  }
  for (const f of rows.flat()) {
    if (f?.june?.panels) throw new JuneError("a multipanel can't go inside another one; give its charts directly");
    if (!f?.june) throw new JuneError("june.multipanel takes june charts: const a = june.bar(...), then june.multipanel(a, b)");
  }
  const { w, h, cells, draw } = arrange(rows, o, inches(o.width));
  return finish(w, h, draw, { panels: rows.flat(), cells });
}

function inches(width = "full") {
  const w = WIDTHS[width] ?? Number(width);
  if (!(w > 0)) throw new JuneError(`width: "${width}": use "full", "half", or a number of inches`);
  return w * 72;
}

// the SVG, the check, saving

let count = 0;
function finish(w, h, draw, about) {
  const svg = d3.create("svg").attr("xmlns", "http://www.w3.org/2000/svg").attr("viewBox", `0 0 ${w} ${h}`)
    .attr("width", (w * 96) / 72).attr("height", (h * 96) / 72).attr("font-family", SERIF)
    .style("max-width", "100%").style("height", "auto");
  svg.append("rect").attr("width", w).attr("height", h).attr("fill", style.paper);
  const sheet = { g: svg.append("g"), boxes: [], id: ++count, clips: 0 };
  const moves = draw(sheet);
  const node = svg.node();
  node.june = { ...about, w, h, boxes: sheet.boxes, dpi: style.dpi };
  current = node;
  const problems = check(node);
  if (problems.length) console.warn(explain(problems));
  onView(node, moves ?? []);
  return node;
}

const ours = (node) => {
  if (!node?.june) throw new JuneError("no june chart yet; make one first, for example june.bar(rows, {x: ..., y: ...})");
  return node.june;
};

/** Play an animated chart again. */
export function replay(node = current) {
  const about = ours(node);
  if (!about.replay) throw new JuneError("this chart has nothing to replay: make it with animate: true");
  about.replay();
}

/** The layout problems of a chart, as text; an empty array when it is clean. */
export function check(node = current) {
  const { boxes, w, h } = ours(node);
  const out = boxes.filter((b) => b.x0 < -0.5 || b.y0 < -0.5 || b.x1 > w + 0.5 || b.y1 > h + 0.5)
    .map((b) => `${b.kind} "${b.text}" runs off the figure edge`);
  boxes.forEach((a, i) => boxes.slice(i + 1).forEach((b) => {
    if (a.kind === "tick" && b.kind === "tick" && (a.turned || b.turned)) return;  // their upright boxes cross, not their ink
    if (a.kind === "key" && b.kind === "key") return;
    const gap = a.kind === b.kind && a.kind !== "text" ? 0 : 1.5;
    if (a.x0 - gap < b.x1 && b.x0 - gap < a.x1 && a.y0 - gap < b.y1 && b.y0 - gap < a.y1) {
      out.push(`${a.kind} "${a.text}" touches ${b.kind} "${b.text}"`);
    }
  }));
  return out;
}

function explain(problems) {
  const text = problems.join(" ");
  const hints = [];
  if (text.includes("runs off")) hints.push("something is too wide for the figure: shorten it, or pass a larger width:");
  if (text.includes('tick "') && text.includes("touches")) hints.push('axis labels collide: try orient: "h" for long names, or a larger width:');
  if (!hints.length) hints.push("elements are too close: try a larger width: or height:");
  return [`the layout has ${problems.length} problem(s):`, ...problems.map((p) => `  - ${p}`), "Try:", ...hints.map((t) => `  - ${t}`)].join("\n");
}

/** Download a chart: june.save("name.svg") or "name.png" takes the latest, june.save(chart, "name.png") any.
 *  Refuses while anything overlaps. */
export async function save(node, name, { dpi } = {}) {
  if (typeof node === "string") [node, name] = [current, node];
  const { w, h, dpi: usual } = ours(node);
  const problems = check(node);
  if (problems.length) throw new JuneError(explain(problems));
  const copy = node.cloneNode(true);
  d3.select(copy).selectAll(".june-tip").remove();
  if (fontCss) d3.select(copy).insert("style", ":first-child").text(fontCss);
  let blob = new Blob([new XMLSerializer().serializeToString(copy)], { type: "image/svg+xml" });
  if (!name.endsWith(".svg")) {
    const scale = (dpi ?? usual) / 72;
    const img = new Image();
    img.src = URL.createObjectURL(blob);
    await img.decode();
    const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(w * scale), height: Math.round(h * scale) });
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    blob = await new Promise((done) => { canvas.toBlob(done, "image/png"); });
    name = name.endsWith(".png") ? name : `${name}.png`;
  }
  Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name }).click();
  return name;
}

setStyle({});
