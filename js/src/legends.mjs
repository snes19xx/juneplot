// Legends. Each is measured first, then painted at (x, y): {w, h, paint(sheet, x, y)}, in points.
import * as d3 from "d3";
import { JuneError, binCounts, classEdges, edgeFormat, textFormat, ticks } from "./numbers.mjs";
import { SMOOTH, placedTitle } from "./read.mjs";
import { colours, labelWidth, style, textWidth, write } from "./style.mjs";

// keys of groups

export const keyItems = (spec) => [
  ...(spec.key ? [...spec.key.cmap].map(([name, colour]) => ({ name: String(name), colour, symbol: spec.key.symbol })) : []),
  ...(spec.extra ?? []),
];

/** Keys in as few rows as fit in width; frame is null, "keybox" or "plate". */
export function keyLegend(items, width, frame, titled = "", most = items.length) {
  const [title, align] = placedTitle(titled);
  const s = style.size - 1;
  const mark = (items.some((i) => i.symbol.startsWith("line")) ? 1.8 : frame === "plate" ? 2 : 1) * s;
  const [gap, row, edge] = [frame ? 1.6 * s : 2.2 * s, 1.55 * s, frame === "plate" ? 1.3 * s : frame ? 0.9 * s : 0];
  const slanted = frame === "plate";
  const titleSize = style.size + (slanted ? 1 : 0);
  const head = title ? 1.6 * style.size : 0;
  let cols = most;
  let k;
  for (;;) {
    const rows = Math.ceil(items.length / cols);
    const wide = d3.range(cols).map((c) => d3.max(items.slice(c * rows, (c + 1) * rows), (i) => mark + 0.8 * s + textWidth(i.name, s)) ?? 0)
      .filter((v) => v);
    const keys = d3.sum(wide) + gap * (wide.length - 1);
    k = { rows, wide, keys, w: Math.max(keys, title ? textWidth(title, titleSize, slanted) : 0) + 2 * edge,
      h: rows * row - 0.45 * s + head + 2 * edge };
    if (k.w <= width || cols === 1) break;
    cols = Math.ceil(cols / 2);
  }
  return { w: k.w, h: k.h, paint(sheet, x, y) {
    if (frame) {
      const box = (inset, stroke, width_) => sheet.g.append("rect").attr("x", x + inset).attr("y", y + inset).attr("width", k.w - 2 * inset)
        .attr("height", k.h - 2 * inset).attr("fill", inset ? "none" : style.paper).attr("stroke", stroke).attr("stroke-width", width_);
      box(0, slanted ? style.ink : style.rule, slanted ? 1 : 0.8);
      if (slanted) box(3, style.ink, 0.4);
    }
    const [at, anchor] = { left: [edge, "start"], center: [k.w / 2, "middle"], right: [k.w - edge, "end"] }[align];
    if (title) write(sheet, title, x + at, y + edge + 0.75 * style.size, { anchor, kind: "key", size: titleSize, italic: slanted });
    const indent = { left: 0, center: 0.5, right: 1 }[align] * (k.w - 2 * edge - k.keys);
    items.forEach((item, i) => {
      const [c, r] = [Math.floor(i / k.rows), i % k.rows];
      const left = x + edge + indent + d3.sum(k.wide.slice(0, c)) + gap * c;
      const mid = y + edge + head + r * row + 0.55 * s;
      symbol(sheet.g, item, left, mid, s, slanted);
      write(sheet, item.name, left + mark + 0.8 * s, mid + 0.32 * s, { size: s, anchor: "start", kind: "key" });
    });
  } };
}

function symbol(g, item, x, y, s, plate) {
  if (item.symbol === "square") {
    g.append("rect").attr("x", x).attr("y", y - s / 2).attr("width", plate ? 2 * s : s).attr("height", s).attr("fill", item.colour)
      .attr("stroke", plate ? style.ink : null).attr("stroke-width", 0.5);
    return;
  }
  if (item.symbol !== "dot") {
    g.append("line").attr("x1", x).attr("x2", x + 1.8 * s).attr("y1", y).attr("y2", y).attr("stroke", item.colour)
      .attr("stroke-width", item.dash !== undefined ? 1.2 : 2).attr("stroke-dasharray", item.dash ?? null);
  }
  if (item.symbol !== "line") {
    const r = item.symbol === "dot" ? 3 : 2.75;
    g.append("circle").attr("cx", x + (item.symbol === "dot" ? 0.5 : 0.9) * s).attr("cy", y).attr("r", r).attr("fill", item.colour)
      .attr("stroke", item.symbol === "dot" ? null : style.paper);
  }
}

// colour by number: a scale is {colour(v), cols, edges} in classes, or {colour(v), cols, domain} when smooth

/** skip leaves out the palest class, so light dots still show on paper. */
export function makeScale({ values, column, center = null, classes, breaks, palette, title, skip = false }, kind) {
  const smooth = SMOOTH.includes(kind);
  if (smooth && breaks) {
    throw new JuneError(`legend: "${kind}" draws continuous colour, so breaks: has nothing to set; leave breaks: out, or use `
      + 'legend: "classbar"');
  }
  const edges = classEdges(values, breaks, classes, center, kind);
  const n = edges.length - 1;
  const about = { values, column, center, classes, breaks, palette, title, skip, format: edgeFormat(edges) };
  if (!smooth) {
    const cols = skip ? colours(palette, n + 1).slice(1) : colours(palette, n);
    return { ...about, edges, cols, colour: (v) => cols[classOf(edges, v)] };
  }
  let [lo, hi] = d3.extent(values);
  if (center !== null) {
    const far = Math.max(Math.abs(lo - center), Math.abs(hi - center));
    [lo, hi] = [center - far, center + far];
  }
  if (!(hi > lo)) hi = lo + 1;
  const all = colours(palette, 255);
  const cols = skip ? all.slice(Math.round(255 / (n + 1))) : all;
  return { ...about, domain: [lo, hi], cols,
    colour: (v) => cols[Math.round(Math.max(0, Math.min(1, (v - lo) / (hi - lo))) * (cols.length - 1))] };
}

const classOf = (edges, v) => Math.max(0, Math.min(edges.length - 2, d3.bisectRight(edges, v) - 1));

/** Several legends as one: under each other on a common middle, or side by side. */
export function together(all, gap, across = false) {
  if (all.length < 2) return all[0] ?? null;
  const middle = (l) => l.mid ?? l.w / 2;
  const [w, h] = ["w", "h"].map((k) => (all.map((l) => l[k])));
  const mid = d3.max(all, middle);
  const size = across ? { w: d3.sum(w) + gap * (all.length - 1), h: d3.max(h), side: true }
    : { w: mid + d3.max(all, (l) => l.w - middle(l)), h: d3.sum(h) + gap * (all.length - 1), mid };
  return { ...size, paint(sheet, x, y) {
    let at = 0;
    for (const l of all) {
      if (across) l.paint(sheet, x + at, y + (size.h - l.h) / 2);
      else l.paint(sheet, x + mid - middle(l), y + at);
      at += (across ? l.w : l.h) + gap;
    }
  } };
}

const small = () => style.size - 1;
const muted = (more) => ({ size: small(), fill: style.muted, kind: "key", ...more });

/** Labels centred at xs, leaving out any that would touch the one before. */
function tickLabels(sheet, xs, texts, y) {
  let last = -1e9;
  xs.forEach((x, i) => {
    const half = textWidth(texts[i], small()) / 2;
    if (x - half < last + 3) return;
    write(sheet, texts[i], x, y, muted());
    last = x + half;
  });
}

const rect = (g, x, y, w, h, fill) => g.append("rect").attr("x", x).attr("y", y).attr("width", Math.max(0, w)).attr("height", h).attr("fill", fill);
const rule = (g, x1, y1, x2, y2, width = 0.5, stroke = style.muted) => g.append("line").attr("x1", x1).attr("x2", x2).attr("y1", y1)
  .attr("y2", y2).attr("stroke", stroke).attr("stroke-width", width);

/** The left edge of a legend between left and right: its bar in the middle, a No data key to the right of it. */
export const centred = (l, left, right) => Math.max(left, Math.min((left + right) / 2 - (l.mid ?? l.w / 2), right - l.w));

/** The legend of a colour scale. side is true for the ones that stand beside the chart. */
export function scaleLegend(kind, scale, room, figure) {
  const make = { classbar, ladder, colourbar: smoothBar, ruler: smoothBar, histogram: counts, dotstrip: counts, wedge, ledger, polarity,
    sigma }[kind];
  const longest = scale.edges ? d3.max(scale.edges, (e) => textWidth(scale.format(e), small())) : 0;
  const w = Math.min(room, Math.max(0.45 * figure, scale.edges ? (scale.edges.length - 1) * (longest + 6) : 0));
  const side = ["ladder", "ledger", "sigma"].includes(kind);
  const legend = make(scale, w, kind);
  if (!scale.missing) return { side, ...legend };
  // a grey key for shapes with no value
  const s = small();
  const key = 1.5 * s + textWidth("No data", s);
  return { side, mid: legend.w / 2, w: side ? Math.max(legend.w, key) : legend.w + 1.8 * s + key, h: legend.h + (side ? 2.2 * s : 0), paint(sheet, x, y) {
    legend.paint(sheet, x, y);
    const [kx, ky] = side ? [x, y + legend.h + 1.2 * s] : [x + legend.w + 1.8 * s, y + titleRow()];
    rect(sheet.g, kx, ky, 0.95 * s, 0.95 * s, d3.interpolateRgb(style.paper, style.ink)(0.13));
    write(sheet, "No data", kx + 1.5 * s, ky + 0.8 * s, muted({ anchor: "start", fill: style.ink }));
  } };
}

const titleRow = () => 1.45 * style.size;
const heading = (sheet, scale, x, y, more) => write(sheet, scale.title, x, y + 0.8 * style.size, { anchor: "start", kind: "key", ...more });

function classbar(scale, w) {
  const n = scale.cols.length;
  const top = titleRow();
  return { w, h: top + 8 + 3 + 1.05 * small(), paint(sheet, x, y) {
    heading(sheet, scale, x, y);
    scale.cols.forEach((c, i) => rect(sheet.g, x + (w * i) / n, y + top, w / n + 0.05, 8, c));
    const inner = d3.range(1, n);
    inner.forEach((i) => rule(sheet.g, x + (w * i) / n, y + top + 8, x + (w * i) / n, y + top + 10));
    tickLabels(sheet, inner.map((i) => x + (w * i) / n), inner.map((i) => scale.format(scale.edges[i])), y + top + 11 + 0.8 * small());
  } };
}

function ladder(scale) {
  const s = small();
  const [n, step, top] = [scale.cols.length, Math.max(12.2, 1.3 * s), titleRow() + 0.9 * s];
  const inner = d3.range(1, n);
  const w = Math.max(labelWidth(scale.title, style.size), 20 + d3.max(inner, (i) => textWidth(scale.format(scale.edges[i]), s)),
    20 + textWidth("higher", s, true));
  return { w, h: top + n * step + 0.9 * s, paint(sheet, x, y) {
    heading(sheet, scale, x, y);
    scale.cols.toReversed().forEach((c, k) => rect(sheet.g, x, y + top + k * step, 13, step + 0.05, c));
    inner.forEach((i) => {
      const at = y + top + (n - i) * step;
      rule(sheet.g, x + 13, at, x + 16, at);
      write(sheet, scale.format(scale.edges[i]), x + 19, at + 0.32 * s, muted({ anchor: "start" }));
    });
    write(sheet, "higher", x + 19, y + top, muted({ anchor: "start", italic: true }));
    write(sheet, "lower", x + 19, y + top + n * step + 0.65 * s, muted({ anchor: "start", italic: true }));
  } };
}

function gradient(sheet, scale, x, y, w, h) {
  const id = `june-${sheet.id}-${sheet.clips++}`;
  const g = sheet.g.append("linearGradient").attr("id", id);
  d3.range(33).forEach((i) => g.append("stop").attr("offset", i / 32).attr("stop-color", scale.cols[Math.round((i / 32) * (scale.cols.length - 1))]));
  rect(sheet.g, x, y, w, h, `url(#${id})`);
}

function smoothBar(scale, w, kind) {
  const s = small();
  const [lo, hi] = scale.domain;
  const major = ticks(lo, hi, 5).filter((t) => t >= lo - 1e-9 && t <= hi + 1e-9).map((t) => +t.toPrecision(12));
  const label = major.length > 1 ? edgeFormat(major) : scale.format;
  const at = (v) => ((v - lo) / (hi - lo)) * w;
  const ruler = kind === "ruler";
  const top = titleRow() + (ruler ? 1.2 * s + 5 : 0);
  const [thick, long] = ruler ? [8, 6] : [5, 4];
  return { w, h: top + thick + long + 1.2 * s, paint(sheet, x, y) {
    heading(sheet, scale, x, y, { italic: !ruler });
    const under = y + top + thick;
    gradient(sheet, scale, x, y + top, w, thick);
    if (ruler) {
      rule(sheet.g, x, under, x + w, under, 0.6);
      const step = major.length > 1 ? major[1] - major[0] : hi - lo;
      const from = major[0] ?? lo;
      d3.range(Math.ceil(((lo - from) / step) * 10 - 1e-9), Math.floor(((hi - from) / step) * 10 + 1e-9) + 1).forEach((i) => {
        const px = x + at(from + (i * step) / 10);
        rule(sheet.g, px, under, px, under + (i % 10 === 0 ? 6 : i % 5 === 0 ? 4 : 2.5), i % 10 === 0 ? 0.7 : 0.4);
      });
      const mean = d3.mean(scale.values);
      const px = x + at(mean);
      const text = `mean ${edgeFormat([0, step / 10])(mean)}`;
      const right = at(mean) + 6 + textWidth(text, s, true) <= w;
      sheet.g.append("path").attr("d", `M${px},${y + top - 1}l-3,-5h6z`).attr("fill", style.ink);
      write(sheet, text, px + (right ? 6 : -6), y + top - 2, muted({ anchor: right ? "start" : "end", italic: true }));
    } else major.forEach((t) => rule(sheet.g, x + at(t), under, x + at(t), under + 4));
    tickLabels(sheet, major.map((t) => x + at(t)), major.map(label), under + long + s);
  } };
}

/** Classes to scale, under a histogram of the values or one dot for each. */
function counts(scale, w, kind) {
  const s = small();
  const { edges, cols } = scale;
  const [lo, hi] = [edges[0], edges.at(-1)];
  const at = (v) => ((v - lo) / (hi - lo)) * w;
  const v = scale.values.map((q) => Math.max(lo, Math.min(hi, q)));
  const dots = kind === "dotstrip";
  const top = titleRow() + (dots ? 24 : 36);
  return { w, h: top + 7 + 1.25 * s, paint(sheet, x, y) {
    heading(sheet, scale, x, y);
    cols.forEach((c, i) => rect(sheet.g, x + at(edges[i]), y + top, at(edges[i + 1]) - at(edges[i]) + 0.05, dots ? 7 : 6, c));
    if (dots) {
      const jitter = d3.randomUniform.source(d3.randomLcg(0.2))(4, 21);
      v.forEach((q) => sheet.g.append("circle").attr("cx", x + at(q)).attr("cy", y + top - jitter()).attr("r", 1.35).attr("fill", scale.colour(q))
        .attr("stroke", style.paper).attr("stroke-width", 0.35));
    } else {
      const bars = cols.flatMap((c, i) => {
        const k = Math.max(1, Math.round((30 * (edges[i + 1] - edges[i])) / (hi - lo)));
        const cuts = d3.range(k + 1).map((j) => edges[i] + ((edges[i + 1] - edges[i]) * j) / k);
        const here = v.filter((q) => q >= edges[i] && (q < edges[i + 1] || i === cols.length - 1));
        return binCounts(here, cuts).map((g, j) => [cuts[j], cuts[j + 1], g / (cuts[j + 1] - cuts[j]), c]);
      });
      const most = d3.max(bars, (b) => b[2]) || 1;
      bars.forEach(([a, b, h, c]) => rect(sheet.g, x + at(a) + 0.3, y + top - 3 - (h / most) * 33, at(b) - at(a) - 0.6, (h / most) * 33, c));
      rule(sheet.g, x, y + top - 2.7, x + w, y + top - 2.7);
    }
    tickLabels(sheet, edges.slice(1, -1).map((e) => x + at(e)), edges.slice(1, -1).map(scale.format), y + top + 8 + s);
  } };
}

function wedge(scale, w) {
  const s = small();
  const n = scale.cols.length;
  const top = titleRow() + 26;
  return { w, h: top + 1.25 * s, paint(sheet, x, y) {
    heading(sheet, scale, x, y);
    scale.cols.forEach((c, i) => {
      const h = 5 + (19 * i) / Math.max(1, n - 1);
      rect(sheet.g, x + (w * i) / n, y + top - h, w / n - (i < n - 1 ? 1 : 0), h, c);
    });
    rule(sheet.g, x, y + top, x + w, y + top);
    tickLabels(sheet, d3.range(1, n).map((i) => x + (w * i) / n), scale.edges.slice(1, -1).map(scale.format), y + top + 1.1 * s);
  } };
}

function ledger(scale) {
  const s = small();
  const step = 1.75 * s;
  const n = d3.rollup(scale.values, (v) => v.length, (v) => classOf(scale.edges, v));
  const rows = scale.cols.map((c, i) => ({ c, span: `${scale.format(scale.edges[i])} to ${scale.format(scale.edges[i + 1])}`,
    n: d3.format(",")(n.get(i) ?? 0) })).toReversed();
  const w = Math.max(40 + d3.max(rows, (r) => textWidth(r.span, s)) + d3.max(rows, (r) => textWidth(r.n, s)),
    labelWidth(scale.title, style.size) + 14 + s);
  const top = titleRow();
  return { w, h: top + rows.length * step, paint(sheet, x, y) {
    heading(sheet, scale, x, y);
    write(sheet, "n", x + w, y + 0.8 * style.size, muted({ anchor: "end", italic: true }));
    rows.forEach((r, i) => {
      const at = y + top + i * step;
      rule(sheet.g, x, at, x + w, at, 0.5, style.rule);
      rect(sheet.g, x, at + 0.22 * step, 18, 0.56 * step, r.c);
      write(sheet, r.span, x + 26, at + step / 2 + 0.32 * s, muted({ anchor: "start", fill: style.ink }));
      write(sheet, r.n, x + w, at + step / 2 + 0.32 * s, muted({ anchor: "end" }));
    });
  } };
}

function polarity(scale, w) {
  const s = small();
  const n = scale.cols.length;
  const top = titleRow() + 4;
  const centre = d3.scaleLinear(scale.edges, d3.range(n + 1).map((i) => (w * i) / n))(scale.center);
  return { w, h: top + 9 + 5 + 2.4 * s, paint(sheet, x, y) {
    write(sheet, scale.title, x + w / 2, y + 0.8 * style.size, { kind: "key" });
    scale.cols.forEach((c, i) => rect(sheet.g, x + (w * i) / n, y + top, w / n + 0.05, 9, c));
    rule(sheet.g, x + centre, y + top - 3.5, x + centre, y + top + 12.5, 1.1, style.ink);
    tickLabels(sheet, d3.range(1, n).map((i) => x + (w * i) / n), scale.edges.slice(1, -1).map(scale.format), y + top + 14 + 0.7 * s);
    const words = y + top + 14 + 2.05 * s;
    for (const [text, at, anchor, from, sign] of [["lower", x, "start", x + centre - 6, -1], ["higher", x + w, "end", x + centre + 6, 1]]) {
      write(sheet, text, at, words, muted({ anchor, italic: true, fill: style.ink }));
      const to = at - sign * (textWidth(text, s, true) + 5);
      rule(sheet.g, from, words - 0.28 * s, to, words - 0.28 * s);
      sheet.g.append("path").attr("d", `M${to - sign * 3},${words - 0.28 * s - 1.8}L${to},${words - 0.28 * s}l${-sign * 3},1.8`).attr("fill", "none")
        .attr("stroke", style.muted).attr("stroke-width", 0.5);
    }
  } };
}

function sigma(scale) {
  const s = small();
  const sd = d3.deviation(scale.values) || 1;
  const z = scale.edges.map((e) => (e - scale.center) / sd);
  const said = z.map((q) => (Math.abs(q) < 0.05 ? "0" : `${q > 0 ? "+" : "−"}${Math.abs(q).toFixed(1)}σ`));
  const [n, step, top] = [scale.cols.length, Math.max(12.5, 1.35 * s), titleRow() + 0.9 * s];
  const w = Math.max(labelWidth(scale.title, style.size), 26 + d3.max(said, (t) => textWidth(t, s)), 22 + textWidth("higher", s, true));
  return { w, h: top + n * step + 0.9 * s, paint(sheet, x, y) {
    heading(sheet, scale, x, y);
    scale.cols.toReversed().forEach((c, k) => rect(sheet.g, x, y + top + k * step, 13, step + 0.05, c));
    d3.range(1, n).forEach((i) => {
      const [at, mid] = [y + top + (n - i) * step, Math.abs(z[i]) < 1e-9];
      rule(sheet.g, x + (mid ? -2 : 13), at, x + (mid ? 18 : 16), at, mid ? 1 : 0.5, mid ? style.ink : style.muted);
      write(sheet, said[i], x + 21, at + 0.32 * s, muted({ anchor: "start" }));
    });
    write(sheet, "higher", x + 21, y + top, muted({ anchor: "start", italic: true }));
    write(sheet, "lower", x + 21, y + top + n * step + 0.65 * s, muted({ anchor: "start", italic: true }));
  } };
}

// sizes and statistics

/** Nested circles on one baseline, values on hairline leaders. */
export function circlesLegend({ values, radii, title }) {
  const s = small();
  const most = d3.max(radii);
  const cx = most + 1;
  let last = -1e9;
  const rows = d3.sort(d3.zip(values, radii), (d) => d[1]).map(([v, r]) => {
    last = Math.max(1 + 2 * r, last + 1.3 * s);
    return { v, r, up: last };
  });
  const lead = most + 14;
  const head = title ? 1.8 * s : 2;
  const body = last + 0.7 * s;
  const w = Math.max(cx + lead + 3 + d3.max(values, (v) => textWidth(v, s)), title ? textWidth(title, style.size) : 0);
  return { w, h: body + head, paint(sheet, x, y) {
    const base = y + head + body;
    rows.forEach(({ v, r, up }) => {
      sheet.g.append("circle").attr("cx", x + cx).attr("cy", base - 1 - r).attr("r", r).attr("fill", "none").attr("stroke", style.ink)
        .attr("stroke-width", 0.7);
      sheet.g.append("path").attr("d", `M${x + cx},${base - 1 - 2 * r}h${most + 6}L${x + cx + lead},${base - up}`).attr("fill", "none")
        .attr("stroke", style.ink).attr("stroke-width", 0.4);
      write(sheet, v, x + cx + lead + 3, base - up + 0.32 * s, { size: s, anchor: "start", kind: "key" });
    });
    if (title) write(sheet, title, x, y + 0.8 * style.size, { anchor: "start", kind: "key" });
  } };
}

/** Line widths with a value beside each. */
export function linesLegend({ values, widths, title }) {
  const s = small();
  const step = 1.6 * s;
  const head = title ? 1.5 * style.size : 0;
  return { w: Math.max(32 + d3.max(values, (v) => textWidth(v, s)), title ? textWidth(title, style.size) : 0), h: head + step * values.length,
    paint(sheet, x, y) {
      if (title) write(sheet, title, x, y + 0.8 * style.size, { anchor: "start", kind: "key" });
      values.toReversed().forEach((v, i) => {
        const at = y + head + step * (i + 0.5);
        rule(sheet.g, x, at, x + 24, at, widths.at(-1 - i), style.ink);
        write(sheet, v, x + 32, at + 0.32 * s, { size: s, anchor: "start", kind: "key" });
      });
    } };
}

/** The 3 x 3 key of two variables, upright or on its corner. missing is [text, colour] or null. */
export function twoWayLegend({ grid, names, diamond, missing }) {
  const s = small();
  const cell = 15;
  const side = 3 * cell;
  const half = side / Math.SQRT2;
  const [a, b] = names.map((n) => textWidth(n, s));
  const foot = 1.7 * s;
  const lead = 1.6 * s;
  const w = diamond ? Math.max(2 * half, a + b + 26) : Math.max(side, a + 12) + lead;
  const h = (diamond ? 2 * half : Math.max(side, b + 12)) + foot;
  return { w, h: h + (missing ? 1.7 * s : 0), paint(sheet, x, y) {
    const base = y + h - foot;
    const g = sheet.g.append("g").attr("transform", diamond ? `translate(${x + w / 2},${base})rotate(-45)` : `translate(${x + lead},${base})`);
    grid.forEach((row, r) => row.forEach((c, k) => rect(g, k * cell, -(r + 1) * cell, cell + 0.05, cell + 0.05, c)));
    const text = { size: s, kind: "key" };
    const arrow = (x1, y1, x2, y2) => {
      const t = Math.atan2(y2 - y1, x2 - x1);
      const tip = [0.45, -0.45].map((d) => `${x2 - 4 * Math.cos(t + d)},${y2 - 4 * Math.sin(t + d)}`);
      sheet.g.append("path").attr("d", `M${x1},${y1}L${x2},${y2}M${tip[0]}L${x2},${y2}L${tip[1]}`).attr("fill", "none").attr("stroke", style.ink)
        .attr("stroke-width", 0.6);
    };
    if (diamond) {
      // the first variable grows to the right, the second to the left
      write(sheet, names[0], x + w, y + h - 0.25 * s, { ...text, anchor: "end" });
      write(sheet, names[1], x, y + h - 0.25 * s, { ...text, anchor: "start" });
      for (const d of [1, -1]) arrow(x + w / 2 + d * 8, base - 0.5, x + w / 2 + d * (half - 4), base - half + 9);
    } else {
      write(sheet, names[0], x + lead, y + h - 0.25 * s, { ...text, anchor: "start" });
      write(sheet, names[1], x + 0.95 * s, base, { ...text, anchor: "start", turn: -90 });
      arrow(x + lead + a + 3, y + h - 0.55 * s, x + lead + a + 12, y + h - 0.55 * s);
      arrow(x + 0.65 * s, base - b - 3, x + 0.65 * s, base - b - 12);
    }
    if (missing) {
      rect(sheet.g, x, y + h + 0.6 * s, 0.95 * s, 0.95 * s, missing[1]);
      write(sheet, missing[0], x + 1.5 * s, y + h + 1.4 * s, { ...text, anchor: "start" });
    }
  } };
}

export function statsLegend(lines) {
  const s = small();
  return { w: d3.max(lines, (l) => textWidth(l.text, s)) + 2, h: 1.4 * s * lines.length, paint(sheet, x, y) {
    return lines.map((l, i) => write(sheet, l.text, x, y + 1.4 * s * i + s, { size: s, anchor: "start", fill: l.colour, kind: "key" }));
  } };
}

export { textFormat };
