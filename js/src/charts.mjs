// The charts. Each reads its data and returns what to draw; layout.mjs lays it out.
import * as d3 from "d3";
import { lineDelay } from "./layout.mjs";
import { makeScale } from "./legends.mjs";
import { still } from "./motion.mjs";
import {
  JuneError, barLimits, binCounts, binEdges, edgeFormat, fitLine, gridEnds, isYears, kde, labelDecimals, niceLimits, sizeKeys, spearman, statText,
  textFormat,
} from "./numbers.mjs";
import {
  CLASSED, DIVERGING, FRAMED, column, dated, filled, fixedTitle, groupOf, isAcross, legendOf, levels, limits, missing, need, numeric, summarise, titleOf,
  unusable,
} from "./read.mjs";
import { colours, pick, rampId, style, textOn, textWidth, write } from "./style.mjs";

const KEYS = ["inline", ...FRAMED];
const radius = (area) => Math.sqrt(area) / 2;  // matplotlib's s is the diameter squared
const roomy = (lo, hi, zero = false) => niceLimits(lo - 0.015 * (hi - lo), hi + 0.015 * (hi - lo), zero);
const random = (seed, lo, hi) => d3.randomUniform.source(d3.randomLcg(seed))(lo, hi);
const dot = (g, x, y, r, fill, opacity = null) => g.append("circle").attr("cx", x).attr("cy", y).attr("r", r).attr("fill", fill).attr("opacity", opacity);
const stroke = (g, d, colour, width) => g.append("path").attr("d", d).attr("fill", "none").attr("stroke", colour).attr("stroke-width", width);

/** Axis titles for a chart that can lie on its side: unit follows the values. */
const sided = (o, across, cat, val) => ({
  xlabel: [titleOf(o.xlabel, across ? val : cat), o.xunit ?? (across ? o.unit : null)],
  ylabel: [titleOf(o.ylabel, across ? cat : val), o.yunit ?? (across ? null : o.unit)],
});

/** Point maker for charts that can lie on their side: (category, value) to [x, y]. */
const turned = (across, sx, sy) => (across ? (cat, val) => [sx(val), sy(cat)] : (cat, val) => [sx(cat), sy(val)]);

// bar and dot

const PLACES = { v: ["top", "center", "bottom", "outside"], h: ["left", "center", "right", "outside"] };

function labelPlace(given, across, o) {
  if (given == null || given === false || (Array.isArray(given) && given[0] === false)) return null;
  let where = given === true ? "auto" : Array.isArray(given) ? given[1] : given;
  if (typeof where !== "string") throw new JuneError('barlabels: takes true, a place such as "top", or [true, "top"]');
  where = where.trim().toLowerCase().replace("centre", "center").replace("middle", "center");
  const [mine, other] = across ? [PLACES.h, PLACES.v] : [PLACES.v, PLACES.h];
  if (where !== "auto" && !mine.includes(where)) {
    throw new JuneError(`barlabels: "${where}"${other.includes(where) ? ` is for ${across ? "vertical" : "horizontal"} bars` : ""}; use `
      + `true (auto) or ${mine.map((p) => `"${p}"`).join(", ")}`);
  }
  if (o.error) throw new JuneError("barlabels: can't be used with error bars; the labels would sit where the spread is drawn");
  if (o.stack && !["auto", "center"].includes(where)) {
    throw new JuneError('stacked bars take barlabels: "center" (or true), one label in the middle of each part');
  }
  return o.stack ? "center" : where;
}

function categorical(mark, data, o) {
  const x = need(data, o, "x", mark);
  const y = need(data, o, "y", mark);
  if (o.stat !== "count") numeric(data, y, "y");
  let grp = column(data, groupOf(o), "colour");
  filled(data, x, y, ...(grp ? [grp] : []));
  const perBar = grp === x;
  if (perBar) {
    if (o.stack) throw new JuneError(`stack: true needs colour: to name a second column; colour: "${x}" colours each bar`);
    grp = null;
  }
  if (o.stack && o.error) throw new JuneError("error bars can't be drawn on stacked bars; leave stack: out for grouped bars");
  if (o.stack && !grp) throw new JuneError("stack: true needs a colour: column to stack");
  const across = isAcross(o.orient);
  const where = labelPlace(o.barlabels, across, o);

  const errColumn = o.error && !["sd", "se", "ci"].includes(o.error) ? column(data, o.error, "error") : null;
  const s = summarise(data, grp ? [x, grp] : [x], y, o.stat, o.error);
  if (errColumn) {
    if (s.some((r) => r.rows.length > 1)) {
      throw new JuneError(`error: "${errColumn}" gives one spread per bar, but some bars have several rows; `
        + 'use error: "sd", "se" or "ci" instead');
    }
    s.forEach((r) => { r.err = r.rows[0][errColumn]; });
  }
  const groups = grp ? levels(s.map((r) => r[grp])) : [];
  const forGroups = grp && o.order && groups.every((v) => o.order.includes(v));
  const cats = levels(s.map((r) => r[x]), forGroups ? null : o.order);
  const names = grp ? levels(s.map((r) => r[grp]), forGroups ? o.order : null) : [];
  const cmap = grp ? pick(names, o.palette) : perBar ? pick(cats, o.palette) : pick(["_"], o.palette);

  const n = cats.length;
  const beside = grp && !o.stack;
  const slot = beside ? 0.8 / names.length : 0.62;
  const bars = d3.sort(s.filter((r) => !missing(r.value)).map((r) => {
    const [i, j] = [cats.indexOf(r[x]), grp ? names.indexOf(r[grp]) : 0];
    return { i, j, v: r.value, err: r.err || 0, colour: cmap.get(grp ? r[grp] : perBar ? r[x] : "_"), from: 0,
      at: beside ? i - 0.4 + slot * (j + 0.5) : i, wide: beside ? slot * 0.92 : slot };
  }), (b) => b.i, (b) => b.j);
  const [up, down] = [new Array(n).fill(0), new Array(n).fill(0)];
  if (o.stack) {
    for (const b of bars) {
      const pile = b.v >= 0 ? up : down;
      b.from = pile[b.i];
      pile[b.i] += b.v;
    }
  }
  const lim = limits(o, across, mark);
  if (mark === "bar" && lim && (d3.min(lim) > 0 || d3.max(lim) < 0)) {
    throw new JuneError("bars start at zero, so the value axis must include 0. To zoom in on close values, use june.dot with the same "
      + "options: a dot and its error bar for each value");
  }
  const hi = o.stack ? d3.max(up) : d3.max(bars, (b) => b.v + b.err);
  const lo = o.stack ? d3.min(down) : d3.min(bars, (b) => b.v - b.err);
  const own = lim ?? (mark === "bar" ? barLimits(Math.min(0, lo), Math.max(0, hi)) : roomy(lo, hi));
  const value = { lim: own, valued: true };
  const band = { names: cats.map(String), lim: across ? [n - 0.4, -0.6] : [-0.6, n - 0.4] };

  // values printed on the bars
  const size = style.size - 1;
  const say = textFormat(o.label_format ?? `,.${labelDecimals(bars.map((b) => b.v))}f`);
  const long = (b) => (across ? textWidth(say(b.v), size) : size);
  const placeOf = (b, perValue, perCat) => {
    if (where !== "auto") return where;
    const fits = Math.abs(b.v) * perValue >= long(b) + 6 && b.wide * perCat >= (across ? size : textWidth(say(b.v), size)) + 3;
    return !fits ? "outside" : across ? (b.v >= 0 ? "right" : "left") : b.v >= 0 ? "top" : "bottom";
  };
  const perUnit = (sx, sy) => {
    const [along, val] = across ? [sy, sx] : [sx, sy];
    return [Math.abs(val(1) - val(0)), Math.abs(along(1) - along(0))];
  };

  return {
    across, x: across ? value : band, y: across ? band : value, ...sided(o, across, x, o.stat === "count" ? "Count" : y),
    key: grp && { column: grp, cmap, symbol: mark === "dot" ? "dot" : "square" },
    legend: legendOf(o, grp ? "inline" : null, grp ? KEYS : []),
    tall: across ? 72 * Math.max(2.4, 0.32 * n * (1 + 0.35 * Math.max(0, names.length - 1)) + 1.1) : null,
    // labels past the bar ends widen the value axis
    fitValue: where && !lim ? (length, breadth) => {
      const perValue = length / (own[1] - own[0]);
      const past = bars.filter((b) => placeOf(b, perValue, breadth / (n + 0.2)) === "outside")
        .map((b) => b.v + (Math.sign(b.v) || 1) * ((4.5 + long(b)) / perValue));
      const [a, b] = [Math.min(own[0], ...past), Math.max(own[1], ...past)];
      return a < own[0] || b > own[1] ? barLimits(Math.min(a, 0), Math.max(b, 0)) : own;
    } : null,
    occupied(sx, sy) {
      const at = turned(across, sx, sy);
      const [perValue, perCat] = perUnit(sx, sy);
      return { boxes: bars.flatMap((b) => {
        const past = where && placeOf(b, perValue, perCat) === "outside" ? (4.5 + long(b)) / perValue : 0;
        const [a, c] = [Math.min(b.from, b.from + b.v), Math.max(b.from, b.from + b.v)];
        const body = mark === "dot" ? [at(b.at - 0.05, b.v), at(b.at + 0.05, b.v)] : [at(b.at - b.wide / 2, a), at(b.at + b.wide / 2, c)];
        return [body.flat(), [...at(b.at - 0.1, b.v - b.err - (b.v < 0 ? past : 0)), ...at(b.at + 0.1, b.v + b.err + (b.v >= 0 ? past : 0))]];
      }) };
    },
    marks(g, sx, sy, move) {
      const at = turned(across, sx, sy);
      const wait = Math.min(0.06, 0.6 / bars.length);
      const [, perCat] = perUnit(sx, sy);
      bars.forEach((b, k) => {
        const delay = 0.2 + (o.stack ? b.i * 0.06 : k * wait);
        const [px, py] = at(b.at, b.v);
        if (mark === "dot") move.pop(dot(g, px, py, radius(42), b.colour), px, py, delay);
        else {
          const [[x0, y0], [x1, y1]] = [at(b.at - b.wide / 2, b.from), at(b.at + b.wide / 2, b.from + b.v)];
          const rect = g.append("rect").attr("x", Math.min(x0, x1)).attr("y", Math.min(y0, y1)).attr("width", Math.abs(x1 - x0))
            .attr("height", Math.abs(y1 - y0)).attr("fill", b.colour);
          if (across) move.grow(rect, "X", sx(0), 0, delay, 0.7);
          else move.grow(rect, "Y", 0, sy(0), delay);  // a stack rises as one, from zero
        }
        if (!b.err) return;
        const [p, q] = [at(b.at, b.v - b.err), at(b.at, b.v + b.err)];
        const cap = Math.min(3, Math.max(1.5, 0.12 * b.wide * perCat));
        const d = across ? `M${p}H${q[0]}M${p[0]},${py - cap}v${2 * cap}M${q[0]},${py - cap}v${2 * cap}`
          : `M${p}V${q[1]}M${px - cap},${p[1]}h${2 * cap}M${px - cap},${q[1]}h${2 * cap}`;
        const err = stroke(g, d, style.ink, 0.8);
        if (mark === "dot") err.lower();
        move.grow(err, "", px, py, delay + (mark === "dot" ? 0.2 : 0.45), 0.5);
      });
    },
    over: where ? (sheet, sx, sy, move) => {
      const at = turned(across, sx, sy);
      const [perValue, perCat] = perUnit(sx, sy);
      const wait = Math.min(0.06, 0.6 / bars.length);
      bars.forEach((b, k) => {
        const place = placeOf(b, perValue, perCat);
        const [low, high] = [Math.min(b.from, b.from + b.v), Math.max(b.from, b.from + b.v)];
        const [v, off, side] = { top: [high, -3, 1], right: [high, -3, 1], bottom: [low, 3, -1], left: [low, 3, -1], center: [(low + high) / 2, 0, 0],
          outside: [b.from + b.v, b.v >= 0 ? 4.5 : -4.5, b.v >= 0 ? -1 : 1] }[place];
        const [px, py] = at(b.at, v);
        const fill = place === "outside" ? style.ink : textOn(b.colour);
        const more = { size, fill, kind: "value" };
        const el = across ? write(sheet, say(b.v), px + off, py + 0.32 * size, { ...more, anchor: ["start", "middle", "end"][side + 1] })
          : write(sheet, say(b.v), px, py - off + { 1: 0.7, 0: 0.32, "-1": 0 }[side] * size, more);
        move.fade(el, 0.65 + (o.stack ? b.i * 0.06 : k * wait), 0, across ? 0 : 3);
      });
    } : null,
  };
}

export const bar = (data, o) => categorical("bar", data, o);
export const dots = (data, o) => categorical("dot", data, o);

// line

export function line(data, o) {
  const x = need(data, o, "x", "line");
  [data] = dated(data, x);
  const y = numeric(data, need(data, o, "y", "line"), "y");
  const grp = column(data, groupOf(o), "colour");
  const pair = Array.isArray(o.band);
  if (pair) {
    if (o.band.length !== 2) throw new JuneError("band: takes two columns, [low, high]");
    o.band.forEach((b) => numeric(data, column(data, b, "band"), "band"));
  } else if (o.band && !["sd", "se", "ci"].includes(o.band)) {
    throw new JuneError(`band: "${o.band}": use "sd", "se", "ci", or a pair of columns [low, high]`);
  }
  filled(data, x, y, ...(grp ? [grp] : []));
  const s = summarise(data, grp ? [grp, x] : [x], y, o.stat, pair ? null : o.band, "band");
  const names = grp ? levels(s.map((r) => r[grp]), o.order) : ["_"];
  const cmap = pick(names, o.palette);
  const xs = s.map((r) => r[x]);
  const isNumber = xs.every((v) => typeof v === "number");
  const isDate = xs.every((v) => v instanceof Date);
  const cats = isNumber || isDate ? null : levels(xs);
  const at = (r) => (cats ? cats.indexOf(r[x]) : +r[x]);
  const known = (r) => !missing(r.value);
  /** A line's points in runs without gaps. */
  const runs = (l) => l.pts.reduce((out, r) => {
    if (!known(r)) out.push([]);
    else out.at(-1).push(r);
    return out;
  }, [[]]).filter((run) => run.length);
  const low = (r) => (pair ? r.rows[0][o.band[0]] : r.value - (r.err || 0));
  const high = (r) => (pair ? r.rows[0][o.band[1]] : r.value + (r.err || 0));
  const lines = names.map((name) => ({ name, colour: cmap.get(name),
    pts: d3.sort(grp ? s.filter((r) => r[grp] === name) : s, at) })).filter((l) => l.pts.some(known));
  const years = isNumber && isYears(xs);
  const ends = isNumber ? gridEnds(d3.min(xs), d3.max(xs), years) : null;
  const [first, last] = d3.extent(s, at);
  const edge = 0.02 * (last - first || (isDate ? 864e5 : 1));
  return {
    x: isNumber ? { lim: o.xlim ?? ends.lim, step: ends.step, plain: years, valued: true }
      : isDate ? { dates: true, lim: o.xlim?.map(Number) ?? [first - edge, last + edge], valued: true }
        : { names: cats.map(String), lim: [-0.5, cats.length - 0.5] },
    y: { lim: o.ylim ?? niceLimits(d3.min(s, low), d3.max(s, high)), valued: true },
    xlabel: [titleOf(o.xlabel, x), o.xunit], ylabel: [titleOf(o.ylabel, y), o.unit ?? o.yunit],
    key: grp && { column: grp, cmap, symbol: "linedot" },
    legend: legendOf(o, grp ? "inline" : null, grp ? ["inline", "direct", ...FRAMED] : []),
    ends: grp && lines.map((l) => ({ name: String(l.name), colour: l.colour, y: l.pts.findLast(known).value, x: at(l.pts.findLast(known)) })),
    occupied: (sx, sy) => ({ lines: lines.flatMap((l) => [(r) => r.value, ...(o.band ? [low, high] : [])]
      .flatMap((v) => runs(l).map((run) => run.map((r) => [sx(at(r)), sy(v(r))])))) }),
    marks(g, sx, sy, move) {
      if (o.band) {
        for (const l of lines) {
          move.fade(g.append("path").attr("fill", l.colour).attr("opacity", 0.18)
            .attr("d", d3.area((r) => sx(at(r)), (r) => sy(low(r)), (r) => sy(high(r))).defined(known)(l.pts)), 0.9);
        }
      }
      for (const [i, l] of lines.entries()) {
        const place = (r) => [sx(at(r)), sy(r.value)];
        const pts = l.pts.filter(known).map(place);
        const delay = lineDelay(i);
        move.draw(stroke(g, runs(l).map((run) => d3.line()(run.map(place))).join(""), l.colour, 1.6).attr("stroke-linejoin", "round"), delay);
        if (move !== still) move.ride(g.append("circle").attr("r", 2.3).attr("fill", l.colour), pts, delay);
        const alone = runs(l).filter((run) => run.length === 1).map((run) => place(run[0]));  // no line to show them
        for (const [px, py] of o.points ? [] : alone) move.pop(dot(g, px, py, 1.75, l.colour), px, py, delay + 0.9);
        if (o.points) pts.forEach(([px, py], k) => move.pop(dot(g, px, py, 1.75, l.colour), px, py, delay + (0.9 * k) / pts.length));
      }
    },
  };
}

// scatter

export function scatter(data, o, shared = {}) {
  const x = need(data, o, "x", "scatter");
  const [rows, dates] = dated(data, x);
  data = rows;
  if (!dates) numeric(data, x, "x");
  const y = need(data, o, "y", "scatter");
  if (dated(data, y)[1]) throw new JuneError(`june.scatter takes dates on the x axis only; use x: "${y}"`);
  numeric(data, y, "y");
  const grp = column(data, groupOf(o), "colour");
  const sized = o.size == null ? null : numeric(data, column(data, o.size, "size"), "size");
  const { fit = null, corr = null } = o;
  if (fit && !["linear", "exponential", "logistic"].includes(fit)) {
    throw new JuneError(`fit: "${fit}": use "linear", "exponential", "logistic", or leave it out`);
  }
  if (corr && corr !== "spearman") {
    throw new JuneError(`corr: "${corr}": use "spearman". For Pearson's r, fit: "linear" shows R², which is r squared`);
  }
  const d = filled(data, x, y, ...(grp ? [grp] : []));
  const [xs, ys] = [d.map((r) => +r[x]), d.map((r) => r[y])];
  const DAY = 864e5;
  const first = dates ? d3.min(xs) : 0;  // fits count days from the first date
  const byNumber = grp !== null && d.every((r) => typeof r[grp] === "number") && new Set(d.map((r) => r[grp])).size > 9;

  const [small, large] = sized ? d3.extent(d, (r) => r[sized]) : [];
  const area = (q) => 10 + (250 * (q - small)) / (large - small || 1);
  const r = d.map((row) => radius(sized ? area(row[sized]) : 14));

  // two outcomes: points moved inward, so dense stretches show as a thicker band
  const outcomes = d3.sort(new Set(ys));
  const two = fit === "logistic" && outcomes.length === 2;
  const nudge = random(0.4, 0, 0.06 * (outcomes.at(-1) - outcomes[0]) || 1);
  const drawn = ys.map((v) => (!two ? v : v === outcomes[0] ? v + nudge() : v - nudge()));

  let cmap = null;
  let scale = null;
  let kind = null;
  if (byNumber) {
    kind = legendOf(o, "classbar", [...CLASSED, "circles"]);
    scale = shared.scale ?? makeScale({ values: d.map((row) => row[grp]), column: grp, classes: 6, breaks: o.breaks, skip: true,
      palette: rampId(o.palette, "sequential"), title: fixedTitle(o.legend_title) ?? grp }, kind);
  } else if (grp) {
    cmap = pick(levels(d.map((row) => row[grp]), o.order), o.palette);
    kind = legendOf(o, "inline", [...KEYS, "circles"]);
  } else kind = legendOf(o, sized ? "circles" : null, sized ? ["circles"] : []);
  const single = pick(["_"], byNumber ? null : o.palette).get("_");
  const fill = d.map((row) => (scale ? scale.colour(row[grp]) : cmap ? cmap.get(row[grp]) : single));

  if (o.fit_by_group && !cmap) throw new JuneError("fit_by_group: true needs colour: to name a column of categories");
  const parts = o.fit_by_group ? [...cmap].map(([name, colour]) => ({ name, colour, keep: d.map((row) => row[grp] === name) }))
    : [{ name: null, colour: null, keep: d.map(() => true) }];
  const stats = !fit && !corr ? [] : parts.map(({ name, colour, keep }) => {
    const [px, py] = [xs.filter((_, i) => keep[i]).map((v) => (dates ? (v - first) / DAY : v)), ys.filter((_, i) => keep[i])];
    const row = { group: name, n: px.length, ...(fit ? fitLine(fit, px, py, name) : {}) };
    if (corr) ({ rho: row.rho, p: row.rho_p } = spearman(px, py));
    if (dates && row.gx) row.gx = Array.from(row.gx, (v) => first + v * DAY);
    return { ...row, colour: colour ?? style.ink, band: colour ?? style.muted };
  });

  const years = !dates && isYears(xs);
  const ends = dates ? null : gridEnds(d3.min(xs), d3.max(xs), years);
  const edge = 0.02 * (d3.max(xs) - d3.min(xs) || DAY);
  const [lo, hi] = d3.extent(ys);
  const keys = sized && kind !== null ? sizeKeys(small, large) : null;
  return {
    ratio: 0.62,
    x: dates ? { dates: true, lim: o.xlim?.map(Number) ?? [d3.min(xs) - edge, d3.max(xs) + edge], valued: true }
      : { lim: o.xlim ?? ends.lim, step: ends.step, plain: years, valued: true },
    y: { lim: o.ylim ?? (two ? [lo - 0.05 * (hi - lo), hi + 0.05 * (hi - lo)] : roomy(lo, hi, o.zero)), valued: true },
    xlabel: [titleOf(o.xlabel, x), o.xunit], ylabel: [titleOf(o.ylabel, y), o.unit ?? o.yunit],
    key: cmap && { column: grp, cmap, symbol: "dot" }, legend: KEYS.includes(kind) ? kind : null,
    scale, scaleLegend: CLASSED.includes(kind) ? kind : null,
    circles: keys && { values: keys.map((q) => d3.format(",")(q)), radii: keys.map((q) => radius(area(q))),
      title: (!grp && fixedTitle(o.legend_title)) || sized },
    stats: stats.map((row) => ({ text: statText(row, o), colour: row.colour })),
    results: stats.map(({ gx, fy, lo: l, hi: h, colour, band, ...row }) => row),
    occupied: (sx, sy) => ({ dots: d.map((_, i) => [sx(xs[i]), sy(drawn[i]), r[i]]),
      lines: stats.filter((q) => q.gx).flatMap((q) => [q.fy, q.lo, q.hi].map((v) => q.gx.map((gx, i) => [sx(gx), sy(v[i])]))) }),
    marks(g, sx, sy, move) {
      if (o.zero) stroke(g, `M${sx.range()[0]},${sy(0)}H${sx.range()[1]}`, style.muted, 0.8);
      stats.filter((q) => q.gx).forEach((q, k) => move.fade(g.append("path").attr("fill", q.band).attr("opacity", 0.15)
        .attr("d", d3.area((_, i) => sx(q.gx[i]), (_, i) => sy(q.lo[i]), (_, i) => sy(q.hi[i]))(q.gx)), 1.4 + 0.12 * k));
      const [left, right] = d3.extent(xs);
      d.forEach((_, i) => {
        const [px, py] = [sx(xs[i]), sy(drawn[i])];
        move.pop(dot(g, px, py, r[i], fill[i], fit === "logistic" ? 0.55 : cmap ? 0.9 : null), px, py,
          0.2 + (0.6 * (xs[i] - left)) / (right - left || 1));
      });
      stats.filter((q) => q.gx).forEach((q, k) => move.draw(stroke(g, d3.line((_, i) => sx(q.gx[i]), (v) => sy(v))(q.fy), q.colour, 1.1),
        0.9 + 0.12 * k));
    },
  };
}

// histogram

export function histogram(data, o) {
  const x = numeric(data, need(data, o, "x", "histogram"), "x");
  const grp = column(data, groupOf(o), "colour");
  const rows = filled(data, x);
  const all = rows.map((r) => r[x]);
  const edges = binEdges(all, o.bins);
  const names = grp ? levels(rows.map((r) => r[grp]), o.order) : ["_"];
  const cmap = pick(names, o.palette);
  const grid = d3.range(200).map((i) => edges[0] + ((edges.at(-1) - edges[0]) * i) / 199);
  const sets = names.map((name) => {
    const v = grp ? rows.filter((r) => r[grp] === name).map((r) => r[x]) : all;
    const wide = d3.pairs(edges, (a, b) => b - a);
    const tall = binCounts(v, edges).map((c, i) => (o.density ? c / (v.length * wide[i]) : c));
    const curve = o.kde ? kde(v, grid, o.bandwidth).map((k) => k * (o.density ? 1 : v.length * wide[0])) : null;
    return { v, tall, curve, colour: cmap.get(name), line: grp ? cmap.get(name) : style.ink };
  });
  const top = d3.max(sets, (s) => Math.max(d3.max(s.tall), s.curve ? d3.max(s.curve) : 0));
  const extra = [["mean", d3.mean, null, "Mean"], ["median", d3.median, "4.8 3", "Median"]].filter(([k]) => o[k]);
  const ends = gridEnds(edges[0], edges.at(-1));
  const outline = (s, sx, sy) => [[sx(edges[0]), sy(0)], ...s.tall.flatMap((t, i) => [[sx(edges[i]), sy(t)], [sx(edges[i + 1]), sy(t)]]),
    [sx(edges.at(-1)), sy(0)]];
  return {
    x: { lim: o.xlim ?? ends.lim, step: ends.step, plain: isYears(all), valued: true },
    y: { lim: o.ylim ?? barLimits(0, top), valued: true },
    xlabel: [titleOf(o.xlabel, x), o.xunit],
    ylabel: [titleOf(o.ylabel, o.density ? "Proportion" : "Count"), o.unit ?? o.yunit],
    key: grp && { column: grp, cmap, symbol: "line" },
    extra: extra.map(([, , dash, name]) => ({ name, colour: style.ink, dash, symbol: "line" })),
    legend: legendOf(o, grp || extra.length ? "inline" : null, grp || extra.length ? KEYS : []),
    occupied: (sx, sy) => ({
      boxes: grp ? [] : sets[0].tall.map((t, i) => [sx(edges[i]), sy(t), sx(edges[i + 1]), sy(0)]),
      lines: sets.flatMap((s) => [...(grp ? [outline(s, sx, sy)] : []), ...(s.curve ? [s.curve.map((k, i) => [sx(grid[i]), sy(k)])] : []),
        ...extra.map(([, stat]) => sy.range().map((v) => [sx(stat(s.v)), v]))]),
    }),
    marks(g, sx, sy, move) {
      const wait = Math.min(0.05, 0.6 / edges.length);
      const settled = grp ? 0.8 : 0.5 + wait * edges.length;
      for (const [n, s] of sets.entries()) {
        if (grp) move.draw(stroke(g, d3.line()(outline(s, sx, sy)), s.colour, 1.4), lineDelay(n));
        else {
          s.tall.forEach((t, i) => move.grow(g.append("rect").attr("x", sx(edges[i])).attr("width", sx(edges[i + 1]) - sx(edges[i]))
            .attr("y", sy(t)).attr("height", sy(0) - sy(t)).attr("fill", s.colour)
            .attr("stroke", o.gaps === false ? s.colour : style.paper).attr("stroke-width", o.gaps === false ? 0.2 : 0.5),
          "Y", 0, sy(0), 0.2 + wait * i));
        }
        if (s.curve) move.draw(stroke(g, d3.line((_, i) => sx(grid[i]), (k) => sy(k))(s.curve), s.line, 1.4), settled + 0.12 * n);
        for (const [, stat, dash] of extra) {
          const at = sx(stat(s.v));
          move.grow(stroke(g, `M${at},${sy.range()[0]}V${sy.range()[1]}`, s.line, 1.2).attr("stroke-dasharray", dash), "Y", 0, sy.range()[0],
            settled + 0.3, 0.6);
        }
      }
    },
  };
}

// box and raincloud

function spreads(chart, data, o) {
  const x = need(data, o, "x", chart);
  const y = numeric(data, need(data, o, "y", chart), "y");
  const grp = groupOf(o);
  if (grp !== null && grp !== x) {
    throw new JuneError(`a ${chart} chart colours each category by itself: use colour: "${x}", or leave colour out`);
  }
  const d = filled(data, x, y);
  const cats = levels(d.map((r) => r[x]), o.order);
  const across = isAcross(o.orient);
  const groups = cats.map((c) => {
    const v = d.filter((r) => r[x] === c).map((r) => r[y]);
    const [q1, med, q3] = [0.25, 0.5, 0.75].map((q) => d3.quantile(v, q));
    const reach = 1.5 * (q3 - q1);
    return { v, q1, med, q3, lo: d3.min(v.filter((a) => a >= q1 - reach)), hi: d3.max(v.filter((a) => a <= q3 + reach)) };
  });
  return { x, y, coloured: grp !== null, cats, across, groups, all: d.map((r) => r[y]), lim: limits(o, across, chart) };
}

/** A box with whiskers at category position i: half its width, and its colours. */
function drawBox(g, at, i, b, half, { fill, edge, whisker, across, move, delay }) {
  const [p, q] = [at(i - half, b.q1), at(i + half, b.q3)];
  const mid = at(i, b.med);
  move.grow(stroke(g, `M${at(i, b.lo)}L${at(i, b.q1)}M${at(i, b.q3)}L${at(i, b.hi)}`, edge, whisker), across ? "X" : "Y", ...mid, delay + 0.25, 0.6);
  move.grow(g.append("rect").attr("x", Math.min(p[0], q[0])).attr("y", Math.min(p[1], q[1])).attr("width", Math.abs(q[0] - p[0]))
    .attr("height", Math.abs(q[1] - p[1])).attr("fill", fill).attr("stroke", edge).attr("stroke-width", 0.9), across ? "X" : "Y", ...mid, delay, 0.6);
  move.fade(stroke(g, `M${at(i - half, b.med)}L${at(i + half, b.med)}`, edge, 1.6), delay);
}

export function box(data, o) {
  const { x, y, coloured, cats, across, groups, all, lim } = spreads("box", data, o);
  const points = o.points !== false;
  const cmap = coloured ? pick(cats, o.palette) : new Map(cats.map((c) => [c, pick(["_"], o.palette).get("_")]));
  const n = cats.length;
  const far = points ? 0.2 : 0;
  const names = { names: cats.map(String), lim: across ? [n - 0.4 + far, -0.6] : [-0.6, n - 0.4 + far] };
  const value = { lim: lim ?? roomy(...d3.extent(all)), valued: true };
  const jitter = random(0.1, 0.28, 0.38);
  const place = groups.map((b, i) => b.v.map(() => i + jitter()));
  return {
    x: across ? value : names, y: across ? names : value, ...sided(o, across, x, y),
    key: coloured ? { column: x, cmap, symbol: "square" } : null, legend: legendOf(o, null, coloured ? KEYS : []), alone: true,
    occupied(sx, sy) {
      const at = turned(across, sx, sy);
      return { boxes: groups.flatMap((b, i) => [[...at(i - 0.21, b.q1), ...at(i + 0.21, b.q3)], [...at(i - 0.02, b.lo), ...at(i + 0.02, b.hi)]]),
        dots: groups.flatMap((b, i) => b.v.map((v, k) => [...at(points ? place[i][k] : i, v), 1.3])) };
    },
    marks(g, sx, sy, move) {
      const at = turned(across, sx, sy);
      groups.forEach((b, i) => {
        const colour = cmap.get(cats[i]);
        const delay = 0.2 + 0.08 * i;
        drawBox(g, at, i, b, 0.21, { fill: d3.interpolateRgb(style.paper, colour)(0.18), edge: colour, whisker: 0.9, across, move, delay });
        b.v.forEach((v, k) => {
          if (!points && v >= b.lo && v <= b.hi) return;
          const [px, py] = at(points ? place[i][k] : i, v);
          move.pop(dot(g, px, py, points ? radius(6) : 1.25, style.muted, points ? 0.7 : null), px, py, delay + 0.4 + (0.4 * k) / b.v.length);
        });
      });
    },
  };
}

export function raincloud(data, o) {
  const { x, y, cats, across, groups, all, lim } = spreads("raincloud", data, o);
  const varies = d3.max(all) > d3.min(all);
  const span = d3.max(all) - d3.min(all) || 1;
  const bw = o.bandwidth ?? span / 22;
  if (!(bw > 0)) throw new JuneError("bandwidth: must be a positive number in the units of y");
  const points = o.points !== false;
  const cmap = pick(cats, o.palette);
  const n = cats.length;
  // Epanechnikov kernel; one width scale, so groups compare
  groups.forEach((b) => {
    const [a, c] = [d3.min(b.v) - bw, d3.max(b.v) + bw];
    b.t = d3.range(120).map((i) => a + ((c - a) * i) / 119);
    b.k = b.t.map((t) => d3.sum(b.v, (v) => 0.75 * Math.max(0, 1 - ((t - v) / bw) ** 2)) / (b.v.length * bw));
  });
  const top = d3.max(groups, (b) => d3.max(b.k)) || 1;
  const [half, gap, cloud, rain] = [0.07, 0.04, 0.36, 0.22];
  const base = (i) => i - half - gap;
  const fall = random(0.1, 0, rain);
  const place = groups.map((b, i) => b.v.map(() => i + half + gap + fall()));
  const pad = varies ? 0.03 * span : bw;
  const low = varies && d3.min(all) >= 0 && d3.min(all) - pad < 0 ? 0 : d3.min(all) - pad;
  const value = { lim: lim ?? niceLimits(low, d3.max(all) + pad), valued: true };
  const [left, right] = [half + gap + cloud + 0.02, half + gap + rain + 0.06];
  const names = { names: cats.map(String), lim: across ? [n - 1 + right, -left] : [-left, n - 1 + right] };
  return {
    x: across ? value : names, y: across ? names : value, ...sided(o, across, x, y),
    key: { column: x, cmap, symbol: "square" }, legend: legendOf(o, null, KEYS), alone: true,
    tall: across ? 72 * Math.max(2.8, n + 1.2) : null,
    occupied(sx, sy) {
      const at = turned(across, sx, sy);
      return { lines: groups.map((b, i) => b.t.map((t, k) => at(base(i) - (cloud * b.k[k]) / top, t))),
        boxes: groups.map((b, i) => [...at(base(i), b.lo), ...at(i + half + gap + (points ? rain : 0), b.hi)]) };
    },
    marks(g, sx, sy, move) {
      const at = turned(across, sx, sy);
      groups.forEach((b, i) => {
        const colour = cmap.get(cats[i]);
        const delay = 0.2 + 0.12 * i;
        const edge = b.t.map((t, k) => at(base(i) - (cloud * b.k[k]) / top, t));
        const from = at(base(i), b.med);
        const cloudy = (el) => move.grow(el, across ? "Y" : "X", ...from, delay);
        cloudy(g.append("path").attr("d", `${d3.line()([at(base(i), b.t[0]), ...edge, at(base(i), b.t.at(-1))])}Z`).attr("fill", colour)
          .attr("opacity", 0.5));
        cloudy(stroke(g, d3.line()(edge), colour, 0.9));
        if (points) {
          b.v.forEach((v, k) => {
            const [px, py] = at(place[i][k], v);
            const [dx, dy] = across ? [0, -9] : [-9, 0];
            move.fade(dot(g, px, py, 1.5, colour, 0.45), delay + 0.5 + (0.5 * k) / b.v.length, dx, dy, 0.45);
          });
        }
        drawBox(g, at, i, b, half, { fill: style.paper, edge: style.ink, whisker: 0.9, across, move, delay: delay + 0.2 });
      });
    },
  };
}

// ridgeline

export function ridgeline(data, o) {
  const [x, y] = [need(data, o, "x", "ridgeline"), need(data, o, "y", "ridgeline")];
  const holds = (name) => data.every((r) => missing(r[name]) || typeof r[name] === "number");
  if (!holds(x) && holds(y)) {
    throw new JuneError(`x: takes the numbers and y: the categories in a ridgeline chart: use x: "${y}", y: "${x}"`);
  }
  numeric(data, x, "x");
  const grp = groupOf(o);
  if (grp !== null && grp !== y) {
    throw new JuneError(`a ridgeline chart colours each ridge by its category: use colour: "${y}", or leave colour out`);
  }
  const { overlap = 1.8 } = o;
  if (typeof overlap !== "number" || !(overlap > 0)) {
    throw new JuneError(`overlap: ${overlap}: give a number above 0, the rows the tallest ridge reaches, for example overlap: 1.8`);
  }
  const given = limits(o, true, "ridgeline");
  const d = filled(data, x, y);
  const cats = levels(d.map((r) => r[y]), o.order);
  const groups = cats.map((c) => d.filter((r) => r[y] === c).map((r) => r[x]));
  const flat = cats.find((_, i) => d3.min(groups[i]) === d3.max(groups[i]));
  if (flat !== undefined && o.bandwidth == null) {
    throw new JuneError(`a ridge needs at least two different values, but "${flat}" has only one; leave it out, or set bandwidth:`);
  }
  const n = cats.length;
  const cmap = grp ? pick(cats, o.palette) : new Map(cats.map((c) => [c, pick(["_"], o.palette).get("_")]));

  const all = d.map((r) => r[x]);
  const years = isYears(all);
  const ends = gridEnds(d3.min(all), d3.max(all), years);
  const lim = given ?? ends.lim;
  const [from, to] = d3.extent(lim);
  const t = d3.range(512).map((i) => from + ((to - from) * i) / 511);
  const dens = groups.map((v) => kde(v, t, o.bandwidth));
  const top = d3.max(dens, (k) => d3.max(k)) || 1;
  // [x, y] along each ridge, without its flat tails
  const edges = dens.map((k, i) => t.map((q, j) => [q, i - (overlap * k[j]) / top, k[j] > 0.003 * top]));
  const high = d3.min(edges, (e) => d3.min(e, (p) => p[1]));
  return {
    x: { lim, step: ends.step, plain: years, valued: true },
    y: { names: cats.map(String), lim: [n - 0.8, high - 0.1], minor: d3.range(0.5, n - 1) },
    ...sided(o, true, y, x),
    key: grp ? { column: y, cmap, symbol: "square" } : null, legend: legendOf(o, null, grp ? KEYS : []), alone: true,
    tall: 72 * Math.max(2.4, 0.42 * (n - 1 + overlap) + 1.1),
    occupied: (sx, sy) => ({ boxes: edges.flatMap((e, i) => d3.pairs(e.filter((p) => p[2]))
      .map(([a, b]) => [sx(a[0]), sy(Math.min(a[1], b[1])), sx(b[0]), sy(i)])) }),
    marks(g, sx, sy, move) {
      edges.forEach((e, i) => {
        const shown = (p) => p[2];
        const rise = (el) => move.grow(el, "Y", 0, sy(i), 0.2 + 0.08 * i);
        rise(g.append("path").attr("fill", cmap.get(cats[i])).attr("d", d3.area((p) => sx(p[0]), sy(i), (p) => sy(p[1])).defined(shown)(e)));
        rise(stroke(g, d3.line((p) => sx(p[0]), (p) => sy(p[1])).defined(shown)(e), style.paper, 1.2));
      });
    },
  };
}

// dumbbell and heatmap

export function dumbbell(data, o) {
  const x = need(data, o, "x", "dumbbell");
  const start = numeric(data, need(data, o, "start", "dumbbell"), "start");
  const end = numeric(data, need(data, o, "end", "dumbbell"), "end");
  const d = filled(data, x, start, end);
  if (new Set(d.map((r) => r[x])).size < d.length) {
    throw new JuneError(`each category in "${x}" needs one row for a dumbbell; some appear more than once`);
  }
  const rows = o.order ? levels(d.map((r) => r[x]), o.order).map((c) => d.find((r) => r[x] === c)) : d3.sort(d, (r) => -r[end]);
  const ramp = colours(rampId(o.palette, "sequential"), 7);
  const names = (o.labels ?? [start, end]).map(String);
  const cmap = new Map([[names[0], ramp[2]], [names[1], ramp[5]]]);
  const n = rows.length;
  const [lo, hi] = d3.extent(rows.flatMap((r) => [r[start], r[end]]));
  const lim = limits(o, true, "dumbbell");
  return {
    x: { lim: lim ?? roomy(lo, hi), valued: true }, y: { names: rows.map((r) => String(r[x])), lim: [n - 0.4, -0.6] },
    xlabel: [titleOf(o.xlabel, ""), o.xunit ?? o.unit], ylabel: [titleOf(o.ylabel, ""), o.yunit],
    key: { column: names.join(", "), cmap, symbol: "dot", fixed: true }, legend: legendOf(o, "inline", KEYS),
    tall: 72 * Math.max(2.4, 0.3 * n + 1.2),
    occupied: (sx, sy) => ({ boxes: rows.map((r, i) => [sx(r[start]) - 3, sy(i) - 3, sx(r[end]) + 3, sy(i) + 3]) }),
    marks(g, sx, sy, move) {
      rows.forEach((r, i) => {
        const [a, b, at] = [sx(r[start]), sx(r[end]), sy(i)];
        const delay = 0.2 + 0.05 * i;
        move.draw(stroke(g, `M${a},${at}H${b}`, style.muted, 1.2), delay + 0.2, 0.5);
        move.pop(dot(g, a, at, 3, ramp[2]), a, at, delay);
        move.pop(dot(g, b, at, 3, ramp[5]), b, at, delay + 0.6);
      });
    },
  };
}

export function heatmap(data, o, shared = {}) {
  const x = need(data, o, "x", "heatmap");
  const y = need(data, o, "y", "heatmap");
  const value = numeric(data, need(data, o, "value", "heatmap"), "value", false);
  filled(data, x, y, value);
  const { classes = 7, center = null } = o;
  if (!o.breaks && !(classes >= 5 && classes <= 9)) throw new JuneError("classes: should be between 5 and 9");
  const s = summarise(data, [y, x], value, o.stat);
  const across = levels(s.map((r) => r[x]), o.order);
  const down = levels(s.map((r) => r[y]), o.yorder);
  const cells = s.map((r) => ({ i: across.indexOf(r[x]), j: down.indexOf(r[y]), v: r.value })).filter((c) => !unusable(c.v));
  const kind = legendOf(o, "classbar", center === null ? CLASSED : [...CLASSED, ...DIVERGING]);
  const scale = shared.scale ?? makeScale({ values: cells.map((c) => c.v), column: value, center, classes, breaks: o.breaks,
    palette: rampId(o.palette, center === null ? "sequential" : "diverging"), title: fixedTitle(o.legend_title) ?? [value, o.unit] }, kind);
  const say = o.format ? textFormat(o.format) : scale.edges ? edgeFormat(scale.edges) : scale.format;
  return {
    bare: true, unclipped: true,
    x: { names: across.map(String), lim: [0, across.length], offset: 0.5 }, y: { names: down.map(String), lim: [down.length, 0], offset: 0.5 },
    xlabel: [titleOf(o.xlabel, x)], ylabel: [titleOf(o.ylabel, y)],
    legend: null, scale, scaleLegend: kind, tall: 72 * Math.min(9, Math.max(2.6, 0.32 * down.length + 1.8)),
    marks(g, sx, sy, move) {
      const last = across.length + down.length;
      for (const c of cells) {
        move.fade(g.append("rect").attr("x", sx(c.i)).attr("y", sy(c.j)).attr("width", sx(c.i + 1) - sx(c.i)).attr("height", sy(c.j + 1) - sy(c.j))
          .attr("fill", scale.colour(c.v)).attr("stroke", style.paper).attr("stroke-width", 0.6), 0.1 + (0.8 * (c.i + c.j)) / last, 0, 0, 0.5);
      }
    },
    over: o.labels ? (sheet, sx, sy, move) => {
      const size = style.size - 1;
      for (const c of cells) {
        const text = say(c.v).replace(/^−(?=0(\.0*)?$)/, "");
        move.fade(write(sheet, text, sx(c.i + 0.5), sy(c.j + 0.5) + 0.32 * size, { size, fill: textOn(scale.colour(c.v)), kind: "value" }),
          0.3 + (0.8 * (c.i + c.j)) / (across.length + down.length));
      }
    } : null,
  };
}
