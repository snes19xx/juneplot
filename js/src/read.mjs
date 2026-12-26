// Reading a call: option names, columns, groups and summaries, with errors that say what to do.
import * as d3 from "d3";
import { JuneError, spread } from "./numbers.mjs";

const TEXT = ["title", "xlabel", "ylabel", "unit", "xunit", "yunit"];
const COMMON = [...TEXT, "legend", "legend_title", "width", "height", "order", "palette", "xlim", "ylim", "format", "animate"];
const GROUPS = ["colour", "color", "group"];
export const OPTIONS = {
  use: ["paper", "size", "dpi", "fonts", "colours", "colors"],
  bar: ["x", "y", "orient", ...GROUPS, "stack", "error", "stat", "barlabels", "label_format", ...COMMON],
  dot: ["x", "y", "orient", ...GROUPS, "error", "stat", ...COMMON],
  line: ["x", "y", ...GROUPS, "points", "band", "stat", ...COMMON],
  scatter: ["x", "y", ...GROUPS, "size", "fit", "fit_by_group", "corr", "show_n", "show_p", "zero", "breaks", ...COMMON],
  histogram: ["x", "bins", ...GROUPS, "density", "gaps", "kde", "mean", "median", "bandwidth", ...COMMON],
  box: ["x", "y", "orient", "points", ...GROUPS, ...COMMON],
  raincloud: ["x", "y", "orient", "points", ...GROUPS, "bandwidth", ...COMMON],
  ridgeline: ["x", "y", "overlap", "bandwidth", ...GROUPS, ...COMMON],
  dumbbell: ["x", "start", "end", "labels", ...COMMON],
  heatmap: ["x", "y", "value", "breaks", "classes", "center", "labels", "stat", "order", "yorder", "palette", "title", "xlabel",
    "ylabel", "unit", "legend", "legend_title", "width", "height", "format", "animate"],
  map: [...GROUPS, "size", "base", "outline", "labels", "region", "borders", "extent", "inset", "rotate", "north", "scalebar", "crs", "breaks", "classes", "center",
    "order", "palette", "title", "unit", "legend", "legend_title", "width", "height", "format", "animate"],
  hexmap: [...GROUPS, "region", "borders", "gaps", "labels", "label_format", "layout", "rotate", "breaks", "classes", "center", "order", "palette",
    "title", "unit", "legend", "legend_title", "width", "height", "format", "animate"],
  overlay: ["title", "width", "height", "animate"],
  multipanel: [...TEXT, "legend", "legend_title", "letters", "width", "height", "animate"],
};

export function read(name, options) {
  const allowed = OPTIONS[name];
  const out = {};
  for (const [key, value] of Object.entries(options ?? {})) {
    const k = key.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`);  // legendTitle works too
    if (!allowed.includes(k)) {
      const close = d3.least(allowed, (a) => distance(a, k));
      throw new JuneError(`june.${name} has no option "${key}".${distance(close, k) < 4 ? ` Did you mean ${close}?` : ""} `
        + `It takes: ${allowed.join(", ")}`);
    }
    if (value !== undefined) out[k] = value;
  }
  return out;
}

export function distance(a, b) {
  let row = d3.range(b.length + 1);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) {
      next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    row = next;
  }
  return row[b.length];
}

/** The column an option names, checked against the data. */
export function column(rows, name, role) {
  if (name == null) return null;
  if (Array.isArray(rows) && !rows.length) throw new JuneError("the data has no rows");
  if (!Array.isArray(rows) || typeof rows[0] !== "object") {
    throw new JuneError('data must be an array of rows, for example [{colony: "Atka Bay", mass: 11.4}, ...]');
  }
  if (typeof name !== "string") throw new JuneError(`${role}: takes a column name as text, for example ${role}: "mass"`);
  const names = Object.keys(rows[0]);
  if (!names.includes(name)) {
    const close = names.filter((n) => distance(n.toLowerCase(), name.toLowerCase()) < 3);
    throw new JuneError(`${role}: "${name}" is not a column.${close.length ? ` Did you mean "${close[0]}"?` : ""} `
      + `The columns are: ${names.join(", ")}`);
  }
  return name;
}

export function need(rows, o, role, chart) {
  if (o[role] == null) throw new JuneError(`june.${chart} needs ${role}: with a column name as text, for example ${role}: "mass"`);
  return column(rows, o[role], role);
}

export const missing = (v) => v == null || v === "" || Number.isNaN(v) || (v instanceof Date && Number.isNaN(+v));
export const unusable = (v) => missing(v) || Math.abs(v) === Infinity;

const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];

/** The date a text stands for, in UTC, or null. The same forms as _date_of in charts.py. */
export function dateOf(text) {
  const t = text.trim();
  let [y, mo, d, h, mi, s, away] = [0, 0, 1, 0, 0, 0, 0];
  let m = /^(\d{4})([-/])(\d{1,2})\2(\d{1,2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/.exec(t);
  if (m) {
    [y, mo, d, h, mi, s] = [m[1], m[3], m[4], m[5] ?? 0, m[6] ?? 0, m[7] ?? 0].map(Number);
    if (m[8] && m[8] !== "Z") away = Number(`${m[8][0]}1`) * (Number(m[8].slice(1, 3)) * 60 + Number(m[8].slice(-2)));
  } else if ((m = /^(\d{4})-(\d{2})$/.exec(t))) [y, mo] = [Number(m[1]), Number(m[2])];
  else if ((m = /^(?:(\d{1,2}) )?([A-Za-z]{3,9})\.? (?:(\d{1,2}), ?)?(\d{4})$/.exec(t))) {
    const name = m[2].toLowerCase();
    if (m[1] && m[3]) return null;
    [y, mo, d] = [Number(m[4]), MONTHS.findIndex((k) => name === k || name === k.slice(0, 3) || (name === "sept" && k === "september")) + 1,
      Number(m[1] ?? m[3] ?? 1)];
  } else return null;
  const at = new Date(Date.UTC(y, mo - 1, d, h, mi, s));
  const real = at.getUTCMonth() === mo - 1 && at.getUTCDate() === d && h < 24 && mi < 60 && s < 60;
  return real ? new Date(+at - away * 60000) : null;
}

/** The rows with a column of dates written as text turned into dates, and whether the column holds dates. */
export function dated(rows, name) {
  const known = [...new Set(rows.map((r) => r[name]).filter((v) => !missing(v)))];
  if (known.length && known.every((v) => v instanceof Date)) return [rows, true];
  if (!known.length || !known.every((v) => typeof v === "string")) return [rows, false];
  if (known.every((v) => /^\s*\d{1,2}([/.-])\d{1,2}\1(\d{2}|\d{4})\s*$/.test(v))) {
    throw new JuneError(`"${name}" holds dates such as "${known[0]}", which don't say whether the day or the month comes first. Convert the `
      + 'column, for example with d3.utcParse("%d/%m/%Y")');
  }
  // 2010-11, 2011-12 are seasons, not months
  if (known.every((v) => /^\d{4}-\d{2}$/.test(v) && Number(v.slice(5)) === (Number(v.slice(0, 4)) + 1) % 100)) return [rows, false];
  const dates = new Map(known.map((v) => [v, dateOf(v)]));
  if ([...dates.values()].includes(null)) return [rows, false];
  return [rows.map((r) => ({ ...r, [name]: dates.get(r[name]) ?? null })), true];
}

/** The rows with a value in every named column. */
export function filled(rows, ...names) {
  const kept = rows.filter((r) => !names.some((n) => unusable(r[n])));
  if (kept.length) return kept;
  const none = names.find((n) => rows.every((r) => unusable(r[n])));
  throw new JuneError(none === undefined ? `no row has a value in all of ${names.join(", ")}` : `every value of "${none}" is missing`);
}

export function numeric(rows, name, role, finite = true) {
  const bad = rows.find((r) => !missing(r[name]) && typeof r[name] !== "number");
  if (bad) {
    throw new JuneError(`${role}: "${name}" must hold numbers, but holds ${JSON.stringify(bad[name])}. `
      + "If the rows come from d3.csv, pass d3.autoType: d3.csv(url, d3.autoType)");
  }
  if (finite && rows.some((r) => Math.abs(r[name]) === Infinity)) {
    throw new JuneError(`${role}: "${name}" holds infinite values, often from a division by zero; replace them or leave those rows out`);
  }
  return name;
}

export function groupOf(o) {
  const given = [...new Set(GROUPS.map((k) => o[k]).filter((v) => v != null))];
  if (given.length > 1) throw new JuneError("give the grouping column once, as colour: (or color:, or group:)");
  return given[0] ?? null;
}

export function levels(values, order) {
  const present = [...new Set(values.filter((v) => !missing(v)))];
  if (!order) return present.every((v) => typeof v === "number") ? d3.sort(present) : present;
  const left = present.filter((v) => !order.includes(v));
  if (left.length) throw new JuneError(`order: leaves out ${left.join(", ")}; list every category`);
  return order.filter((v) => present.includes(v));
}

const STATS = { mean: d3.mean, median: d3.median, sum: d3.sum, count: (v) => v.length };

/** One entry per key: the statistic of y, NaN when all of it is missing, and its spread. */
export function summarise(rows, keys, y, stat = "mean", error = null, role = "error") {
  if (!STATS[stat]) throw new JuneError(`stat: "${stat}": use "mean", "median", "sum" or "count"`);
  const computed = ["sd", "se", "ci"].includes(error);
  if (computed && ["sum", "count"].includes(stat)) {
    throw new JuneError(`${role}: "${error}" is the spread of the values around their mean, which says nothing about a `
      + `${stat}; drop ${role}:, or use stat: "mean" or "median"`);
  }
  const kept = rows.filter((r) => keys.every((k) => !missing(r[k])));
  const known = (rs) => rs.map((r) => r[y]).filter((v) => !missing(v));
  const groups = d3.groups(kept, (r) => JSON.stringify(keys.map((k) => r[k])));
  if (computed && groups.every(([, rs]) => known(rs).length < 2)) {
    const hint = error in rows[0] ? ` To use the column "${error}", give it another name, such as "spread".` : "";
    throw new JuneError(`${role}: "${error}" is calculated from several rows for each ${keys.join(" and ")}, but there is only one of each. `
      + `Use a column of spreads instead, or drop ${role}:.${hint}`);
  }
  return groups.map(([, rs]) => {
    const v = known(rs);
    return { ...Object.fromEntries(keys.map((k) => [k, rs[0][k]])), value: v.length || stat === "count" ? STATS[stat](v) : NaN, err: computed ? spread(v, error) : 0,
      rows: rs };
  });
}

/** An axis title: left out or "auto" is the column's name; null or "" is none. */
export const titleOf = (given, name) => (given === undefined || given === "auto" ? name : given ?? "");

export function isAcross(orient = "v") {
  const across = { v: false, h: true, vertical: false, horizontal: true }[String(orient).toLowerCase()];
  if (across === undefined) throw new JuneError(`orient: "${orient}": use "v" or "h"`);
  return across;
}

/** The limits given for the value axis; the category axis takes none. */
export function limits(o, across, chart) {
  const [value, other] = across ? ["xlim", "ylim"] : ["ylim", "xlim"];
  if (o[other]) {
    throw new JuneError(`${other}: sets the axis that holds the categories in a ${across ? "horizontal" : "vertical"} ${chart} chart; `
      + `set the values with ${value}:`);
  }
  return o[value];
}

const ALIASES = { inlinekey: "inline", directlabels: "direct", box: "keybox", classes: "classbar", nestedcircles: "circles",
  colorbar: "colourbar", hairlinecolourbar: "colourbar", hairlinecolorbar: "colourbar", histogramlegend: "histogram",
  polaritybar: "polarity", sigmaladder: "sigma", graduatedlines: "lines", bivariatesquare: "bisquare",
  square: "bisquare", bivariatediamond: "bidiamond", diamond: "bidiamond" };
export const SMOOTH = ["colourbar", "ruler"];
export const CLASSED = ["classbar", "ladder", ...SMOOTH, "histogram", "dotstrip", "wedge", "ledger"];
export const DIVERGING = ["polarity", "sigma"];
export const FRAMED = ["keybox", "plate"];

export const legendName = (given) => {
  if (given === null || given === false) return null;
  const k = String(given).toLowerCase().replace(/[^a-z]/g, "");
  return given === undefined || given === true || k === "auto" ? "auto" : ALIASES[k] ?? k;
};

export function legendOf(o, fallback, allowed) {
  const k = legendName(o.legend);
  if (k === null) return null;
  if (k === "auto") return fallback;
  if (allowed.includes(k)) return k;
  if (DIVERGING.includes(k) && allowed.includes("classbar")) {
    throw new JuneError(`legend: "${o.legend}" needs values around a centre, set with center: on june.heatmap or june.map, `
      + "for example center: 0");
  }
  throw new JuneError(allowed.length ? `legend: "${o.legend}" doesn't fit this chart; use ${allowed.map((a) => `"${a}"`).join(", ")} or null`
    : `legend: "${o.legend}" has nothing to name: this chart has no groups (colour:)`);
}

/** legend_title: "pod" is centred, ["pod", "left"] goes left. */
export function placedTitle(title) {
  if (!Array.isArray(title)) return [title, "center"];
  if (title.length !== 2 || !["left", "center", "right"].includes(title[1])) {
    throw new JuneError('legend_title: give the text, or [text, place] with "left", "center" or "right"');
  }
  return title;
}

export function fixedTitle(title) {
  if (Array.isArray(title)) {
    throw new JuneError("legend_title: [text, place] is for legends of groups (inline, keybox, plate); this legend's title stays in its "
      + "place, so give the text alone");
  }
  return title;
}
