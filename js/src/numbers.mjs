// Axis limits, ticks and statistics, matched to the Python package.
import * as d3 from "d3";

export class JuneError extends Error {
  constructor(message) {
    super(message);
    this.name = "JuneError";
  }
}

const STEPS = [1, 2, 2.5, 5, 10];
const tenTo = (k) => Number(`1e${k}`);  // 10 ** -4 is inexact in some engines
const near = (a, b) => Math.abs(a - b) < 1e-10;

// matplotlib's MaxNLocator
export function ticks(lo, hi, nbins, integer = false) {
  const dv = Math.abs(hi - lo) || 1;
  const mean = (hi + lo) / 2;
  const offset = Math.abs(mean) / dv < 100 ? 0 : Math.sign(mean) * tenTo(Math.floor(Math.log10(Math.abs(mean))));
  const scale = tenTo(Math.floor(Math.log10(dv / nbins)));
  const [a, b] = [lo - offset, hi - offset];
  let steps = [...STEPS.slice(0, -1).map((s) => 0.1 * s), ...STEPS, 10 * STEPS[1]].map((s) => s * scale);
  if (integer) steps = steps.filter((s) => s < 1 || Math.abs(s - Math.round(s)) < 0.001);
  let i = steps.findIndex((s) => s >= (b - a) / nbins);
  if (i < 0) i = steps.length - 1;
  let out = [];
  for (; i >= 0; i--) {
    let step = steps[i];
    if (integer && Math.floor(b) - Math.ceil(a) >= 1) step = Math.max(1, step);
    const base = Math.floor(a / step) * step;
    const edge = (x, up) => {
      const d = Math.floor(x / step);
      const m = x / step - d;
      return up ? (near(m, 0) ? d : d + 1) : (near(m, 1) ? d + 1 : d);
    };
    out = d3.range(edge(a - base, false), edge(b - base, true) + 1).map((k) => k * step + base);
    if (out.filter((t) => t <= b + 1e-12 && t >= a - 1e-12).length >= 2) break;
  }
  return out.map((t) => t + offset);
}

export function niceLimits(lo, hi, zero = false, nbins = 6) {
  if (zero) [lo, hi] = [Math.min(0, lo), Math.max(0, hi)];
  if (lo === hi) [lo, hi] = [lo - 1, hi + 1];
  const t = ticks(lo, hi, nbins);
  return [d3.max(t.filter((v) => v <= lo + 1e-12)), d3.min(t.filter((v) => v >= hi - 1e-12))];
}

export function barLimits(lo, hi) {
  let [a, b] = niceLimits(lo, hi, true);
  const t = ticks(a, b, 6);
  const step = t[1] - t[0];
  const room = 0.03 * (b - a);
  if (hi > 0 && b - hi < room) b += step / 2;
  if (lo < 0 && lo - a < room) a -= step / 2;
  return [a, b];
}

// first cell whole, no label in the corner: the left end is an odd half step
export function gridEnds(lo, hi, integer = false) {
  if (lo === hi) [lo, hi] = [lo - 1, hi + 1];
  const t = ticks(lo, hi, 7, integer);
  const step = t.length > 1 ? t[1] - t[0] : 1;
  const half = step / 2;
  let k = Math.floor((lo - 0.1 * half) / half + 1e-9);
  if (k % 2 === 0) k -= 1;
  const m = Math.ceil((hi + 0.1 * half) / half - 1e-9);
  return { lim: [k * half, m * half], step };
}

export const multiples = (step, [lo, hi]) =>
  d3.range(Math.ceil(lo / step - 1e-9), Math.floor(hi / step + 1e-9) + 1).map((k) => +(k * step).toPrecision(12));

export const isYears = (v) => v.length > 0 && v.every(Number.isInteger) && d3.min(v) >= 1000 && d3.max(v) <= 2999;

// thousands separators, a true minus sign, only the decimals the step needs
export function numberFormat(locs, plain = false) {
  let d = 0;
  while (d < 6 && !locs.every((v) => Math.abs(v * tenTo(d) - Math.round(v * tenTo(d))) < 1e-6)) d++;
  const f = d3.format(`${plain ? "" : ","}.${d}f`);
  return (x) => f(Math.abs(x) < tenTo(-(d + 2)) ? 0 : x).replace("-", "−");
}

function logGamma(z) {
  const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2,
    -0.5395239384953e-5];
  const t = z + 5.5 - (z + 0.5) * Math.log(z + 5.5);
  return -t + Math.log((2.5066282746310005 * c.reduce((s, v, i) => s + v / (z + 1 + i), 1.000000000190015)) / z);
}

// two-sided tail of t, by the incomplete beta's continued fraction
function tTail(t, dof) {
  const [a, b, x] = [dof / 2, 0.5, dof / (dof + t * t)];
  const front = Math.exp(logGamma(a + b) - logGamma(a) - logGamma(b) + a * Math.log(x) + b * Math.log(1 - x));
  const cf = (p, q, u) => {
    let c = 1;
    let d = 1 / (1 - ((p + q) * u) / (p + 1));
    let h = d;
    for (let m = 1; m < 300; m++) {
      const even = (m * (q - m) * u) / ((p + 2 * m - 1) * (p + 2 * m));
      d = 1 / (1 + even * d);
      c = 1 + even / c;
      h *= d * c;
      const odd = (-(p + m) * (p + q + m) * u) / ((p + 2 * m) * (p + 2 * m + 1));
      d = 1 / (1 + odd * d);
      c = 1 + odd / c;
      h *= d * c;
      if (Math.abs(d * c - 1) < 1e-14) break;
    }
    return h;
  };
  return x < (a + 1) / (a + b + 2) ? (front * cf(a, b, x)) / a : 1 - (front * cf(b, a, 1 - x)) / b;
}

export function t975(dof) {
  let [lo, hi] = [0.5, 20];
  for (let i = 0; i < 80; i++) {
    const mid = (lo + hi) / 2;
    if (tTail(mid, dof) > 0.05) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

export function spread(values, how) {
  const n = values.length;
  if (n < 2) return NaN;
  const sd = d3.deviation(values);
  if (how === "sd") return sd;
  return how === "se" ? sd / Math.sqrt(n) : (sd / Math.sqrt(n)) * t975(n - 1);
}

// numpy's histogram_bin_edges(bins="auto")
export function binEdges(v, bins = "auto") {
  if (Array.isArray(bins)) return bins;
  let [lo, hi] = d3.extent(v);
  if (lo === hi) [lo, hi] = [lo - 0.5, hi + 0.5];
  let n = bins;
  if (bins === "auto") {
    const s = d3.sort(v);
    const sturges = (hi - lo) / (Math.log2(v.length) + 1);
    const fd = (2 * (d3.quantileSorted(s, 0.75) - d3.quantileSorted(s, 0.25))) / Math.cbrt(v.length);
    let width = fd ? Math.min(fd, sturges) : sturges;
    if (v.every(Number.isInteger)) width = Math.max(width, 1);
    n = Math.max(1, Math.ceil((hi - lo) / width));
  }
  const step = (hi - lo) / n;  // numpy's order, or values on an edge change bins
  return d3.range(n + 1).map((i) => (i === n ? hi : lo + step * i));
}

export function binCounts(v, edges) {
  const out = new Array(edges.length - 1).fill(0);
  for (const x of v) {
    if (x < edges[0] || x > edges.at(-1)) continue;
    out[Math.min(out.length - 1, d3.bisectRight(edges, x) - 1)]++;
  }
  return out;
}

export function kde(v, grid, bandwidth) {
  if (v.length < 2 && !bandwidth) throw new JuneError("kde: true needs at least two values");
  const bw = bandwidth ?? 1.06 * d3.deviation(v) * v.length ** -0.2;
  if (!(bw > 0)) throw new JuneError("bandwidth: must be a positive number in the units of x");
  const k = 1 / (v.length * bw * Math.sqrt(2 * Math.PI));
  return grid.map((g) => k * d3.sum(v, (x) => Math.exp(-0.5 * ((g - x) / bw) ** 2)));
}

// classes for number colours

function oneValue(v) {
  const [lo, hi] = d3.extent(v);
  return hi - lo <= 1e-12 * Math.max(Math.abs(lo), Math.abs(hi));
}

export function classBreaks(v, classes, center = null) {
  let [lo, hi] = d3.extent(v);
  if (center === null && oneValue(v)) {
    const around = Math.abs(lo) / 10 || 1;
    [lo, hi] = [lo - around, lo + around];
  }
  if (center !== null) {
    const m = d3.max(v, (x) => Math.abs(x - center)) || 1;
    const t = ticks(0, m, Math.max(2, Math.floor(classes / 2)));
    const step = t[1] - t[0];
    const k = Math.ceil(m / step - 1e-9);
    return d3.range(-k, k + 1).map((i) => tidy(center + step * i));
  }
  let edges;
  for (let n = classes; n < classes + 8; n++) {
    edges = ticks(lo, hi, n);
    while (edges[1] <= lo && edges.length > 3) edges.shift();
    while (edges.at(-2) >= hi && edges.length > 3) edges.pop();
    if (edges.length >= 6 && edges.length <= 10) break;
  }
  return edges.map(tidy);
}

const tidy = (x) => +x.toPrecision(12);

/** Fisher-Jenks natural breaks: the class edges with the least variance inside classes. */
export function jenks(values, classes) {
  let x = d3.sort(values);
  if (x.length > 1000) x = d3.range(1000).map((i) => x[halfEven((i * (x.length - 1)) / 999)]);
  const [n, k] = [x.length, Math.min(classes, new Set(x).size)];
  const [s, q] = [(v) => v, (v) => v * v].map((f) => [0, ...d3.cumsum(x, f)]);
  const best = d3.range(k + 1).map(() => new Float64Array(n + 1).fill(Infinity));
  const cut = d3.range(k + 1).map(() => new Int32Array(n + 1));
  best[0][0] = 0;
  for (let c = 1; c <= k; c++) {
    for (let j = c; j <= n; j++) {
      for (let i = c - 1; i < j; i++) {
        const total = best[c - 1][i] + (q[j] - q[i] - (s[j] - s[i]) ** 2 / (j - i));
        if (total < best[c][j]) [best[c][j], cut[c][j]] = [total, i];
      }
    }
  }
  const edges = [x[n - 1]];
  for (let [c, j] = [k, n]; c > 0; c--) {
    j = cut[c][j];
    edges.push(x[j]);
  }
  return edges.reverse();
}

const halfEven = (v) => (v % 1 === 0.5 && Math.floor(v) % 2 === 0 ? Math.floor(v) : Math.round(v));  // as numpy rounds

/** Edges rounded to 1 or 5 times a power of ten, moving none by more than a tenth of the narrowest class. */
export function tidyEdges(edges) {
  const e = d3.sort(new Set(edges));
  if (e.length < 2) return [e[0], e[0] + 1];
  const most = d3.min(d3.pairs(e), ([a, b]) => b - a) / 5;
  let unit = tenTo(Math.floor(Math.log10(most) + 1e-9));
  if (5 * unit <= most * (1 + 1e-9)) unit *= 5;
  const out = [Math.floor(e[0] / unit + 1e-9), ...e.slice(1, -1).map((v) => Math.floor(v / unit + 0.5)), Math.ceil(e.at(-1) / unit - 1e-9)];
  return [...new Set(out)].map((v) => tidy(v * unit));
}

/** Class edges for number colours: breaks as a list or a method, or round ones. */
export function classEdges(v, breaks, classes, center = null, kind = null) {
  if (typeof breaks === "string") {
    let how = breaks.trim().toLowerCase().replace(/s$/, "");
    if (["quantile", "jenk"].includes(how) && oneValue(v)) how = "round";
    if (how === "quantile") return tidyEdges(d3.range(classes + 1).map((i) => d3.quantile(v, i / classes)));
    if (how === "jenk") return tidyEdges(jenks(v, classes));
    if (how !== "round") throw new JuneError(`breaks: "${breaks}": use "quantiles", "jenks", "round" or a list of class edges`);
  } else if (breaks) return breaks;
  return kind === "sigma" ? sigmaBreaks(v, center) : classBreaks(v, classes, center);
}

/** Edges one standard deviation apart around center, two to four each way. */
export function sigmaBreaks(v, center) {
  const sd = v.length > 1 ? d3.deviation(v) : 0;
  if (!sd) throw new JuneError('legend: "sigma" needs values that differ: their standard deviation is 0');
  const k = Math.min(4, Math.max(2, Math.ceil(d3.max(v, (x) => Math.abs(x - center)) / sd - 1e-9)));
  return d3.range(-k, k + 1).map((i) => center + sd * i);
}

export function edgeFormat(edges) {
  const step = d3.min(d3.pairs(edges), ([a, b]) => Math.abs(b - a));
  let d = step >= 1 ? (edges.every(Number.isInteger) ? 0 : 1) : Math.max(1, Math.ceil(-Math.log10(step) - 1e-9));
  const exact = (k) => edges.every((e) => Math.abs(e * tenTo(k) - Math.round(e * tenTo(k))) < 1e-6);
  if (d && !exact(d) && exact(d + 1)) d++;  // 0.025, 0.05, 0.075
  return textFormat(`,.${d}f`);
}

/** A number format: a function, a d3 format (",.1f"), or Python's form ("{:,.1f} kg"). */
export function textFormat(format) {
  if (typeof format === "function") return format;
  const [, before, spec, after] = /^([^{]*)\{:?([^}]*)\}(.*)$/s.exec(format) ?? [null, "", format, ""];
  const f = d3.format(spec);
  return (v) => `${before}${f(v)}${after}`.replace("-", "−");
}

export function labelDecimals(values) {
  const v = values.map(Math.abs);
  if (v.every((x) => Math.abs(x - Math.round(x)) < 1e-8 + 1e-5 * Math.round(x))) return 0;
  return d3.max(v) >= 100 ? 0 : d3.max(v) >= 1 ? 1 : 2;
}

/** Three round values across a range: small, middle, large. */
export function sizeKeys(lo, hi) {
  const t = ticks(lo, hi, 6).filter((q) => q >= lo && q <= hi).map(tidy);
  return t.length < 3 ? (t.length ? t : [lo, hi]) : [t[0], t[Math.floor(t.length / 2)], t.at(-1)];
}

// fits

const normalTail = (z) => {
  const x = Math.abs(z) / Math.SQRT2;
  const t = 1 / (1 + 0.5 * x);
  const c = [-1.26551223, 1.00002368, 0.37409196, 0.09678418, -0.18628806, 0.27886807, -1.13520398, 1.48851587,
    -0.82215223, 0.17087277];
  return t * Math.exp(-x * x + c.reduceRight((s, k) => k + t * s, 0));
};

function leastSquares(xs, ys) {
  const n = xs.length;
  const [mx, my] = [d3.mean(xs), d3.mean(ys)];
  const sxx = d3.sum(xs, (x) => (x - mx) ** 2);
  const slope = d3.sum(xs, (x, i) => (x - mx) * (ys[i] - my)) / sxx;
  const intercept = my - slope * mx;
  const sse = d3.sum(xs, (x, i) => (ys[i] - intercept - slope * x) ** 2);
  const sst = d3.sum(ys, (y) => (y - my) ** 2);
  const s = Math.sqrt(sse / (n - 2));
  const gx = along(xs);
  const half = gx.map((g) => t975(n - 2) * s * Math.sqrt(1 / n + (g - mx) ** 2 / sxx));
  const fy = gx.map((g) => intercept + slope * g);
  return { gx, fy, lo: fy.map((f, i) => f - half[i]), hi: fy.map((f, i) => f + half[i]), intercept, slope,
    r2: sst ? 1 - sse / sst : 0, p: s ? tTail(Math.abs(slope / (s / Math.sqrt(sxx))), n - 2) : 0 };
}

const along = (xs) => {
  const [a, b] = d3.extent(xs);
  return d3.range(100).map((i) => a + ((b - a) * i) / 99);
};

function logistic(xs, ys, where) {
  const vals = d3.sort(new Set(ys));
  if (vals.length !== 2) {
    throw new JuneError(`fit: "logistic" needs y with exactly two values, such as 0 and 1${where}; this y has ${vals.length}`);
  }
  const yy = ys.map((y) => (y === vals[1] ? 1 : 0));
  const m = d3.mean(xs);  // centred, so the solve stays stable
  const mu = (b, x) => 1 / (1 + Math.exp(-Math.max(-30, Math.min(30, b[0] + b[1] * (x - m)))));
  const information = (b) => {
    const w = xs.map((x) => Math.max(1e-9, mu(b, x) * (1 - mu(b, x))));
    const [p, q, r] = [0, 1, 2].map((k) => d3.sum(xs, (x, i) => w[i] * (x - m) ** k));
    const det = p * r - q * q;
    return [r / det, -q / det, p / det];
  };
  let b = [0, 0];
  for (let k = 0; k < 100; k++) {
    const [u, v] = [0, 1].map((j) => d3.sum(xs, (x, i) => (yy[i] - mu(b, x)) * (x - m) ** j));
    const [a, c, d] = information(b);
    const step = [a * u + c * v, c * u + d * v];
    b = [b[0] + step[0], b[1] + step[1]];
    if (Math.max(...step.map(Math.abs)) < 1e-9) break;
  }
  const [lo, hi] = d3.extent(xs);
  if (Math.abs(b[1]) * (hi - lo) > 60 || b.some(Number.isNaN)) {
    throw new JuneError(`fit: "logistic": x separates the two outcomes completely${where}, so the curve is a step`);
  }
  const [a, c, d] = information(b);
  const gx = along(xs);
  const toY = (e) => vals[0] + (vals[1] - vals[0]) / (1 + Math.exp(-e));
  const eta = gx.map((g) => b[0] + b[1] * (g - m));
  const se = gx.map((g) => Math.sqrt(a + 2 * c * (g - m) + d * (g - m) ** 2));
  const p0 = d3.mean(yy);
  const ll = d3.sum(xs, (x, i) => Math.log((yy[i] ? mu(b, x) : 1 - mu(b, x)) + 1e-12));
  const ll0 = yy.length * (p0 * Math.log(p0) + (1 - p0) * Math.log(1 - p0));
  return { gx, fy: eta.map(toY), lo: eta.map((e, i) => toY(e - 1.96 * se[i])), hi: eta.map((e, i) => toY(e + 1.96 * se[i])),
    intercept: b[0] - b[1] * m, slope: b[1], odds_ratio: Math.exp(b[1]), pseudo_r2: 1 - ll / ll0,
    p: normalTail(b[1] / Math.sqrt(d)) };
}

/** A fitted line, its 95 % band, and the statistic that suits the model. */
export function fitLine(kind, xs, ys, group = null) {
  const where = group === null ? "" : ` in group "${group}"`;
  if (xs.length < 3 || new Set(xs).size < 2) {
    throw new JuneError(`fit: "${kind}" needs at least three points with different x${where}`);
  }
  if (kind === "linear") return leastSquares(xs, ys);
  if (kind === "logistic") return logistic(xs, ys, where);
  if (ys.some((y) => y <= 0)) throw new JuneError(`fit: "exponential" needs every y above zero${where}; it is fitted on log y`);
  const fit = leastSquares(xs, ys.map(Math.log));
  return { ...fit, fy: fit.fy.map(Math.exp), lo: fit.lo.map(Math.exp), hi: fit.hi.map(Math.exp) };
}

function ranks(v) {
  const order = d3.sort(d3.range(v.length), (i) => v[i]);
  const out = [];
  for (let i = 0; i < order.length;) {
    let j = i;
    while (j < order.length && v[order[j]] === v[order[i]]) j++;
    for (let k = i; k < j; k++) out[order[k]] = (i + j + 1) / 2;
    i = j;
  }
  return out;
}

export function spearman(xs, ys) {
  const n = xs.length;
  if (n < 3) throw new JuneError('corr: "spearman" needs at least three points');
  const [a, b] = [ranks(xs), ranks(ys)];
  const m = (n + 1) / 2;
  const rho = d3.sum(a, (r, i) => (r - m) * (b[i] - m)) / Math.sqrt(d3.sum(a, (r) => (r - m) ** 2) * d3.sum(b, (r) => (r - m) ** 2));
  return { rho, p: tTail(Math.abs(rho * Math.sqrt((n - 2) / Math.max(1e-12, 1 - rho * rho))), n - 2) };
}

const pText = (p) => (p < 0.001 ? "p < 0.001" : `p = ${p.toFixed(p >= 0.01 ? 2 : 3)}`);

/** One line of statistics: the measure, then p and n when asked for. */
export function statText(row, { fit, corr, show_n, show_p }) {
  const bits = [];
  if (fit === "logistic") bits.push(`pseudo R² = ${row.pseudo_r2.toFixed(2)}`);
  else if (fit) bits.push(`R² = ${row.r2.toFixed(2)}${fit === "exponential" ? " (log y)" : ""}`);
  if (fit && show_p) bits.push(pText(row.p));
  if (corr) bits.push(`ρ = ${row.rho.toFixed(2).replace("-", "−")}`);
  if (corr && show_p) bits.push(pText(row.rho_p));
  if (show_n) bits.push(`n = ${d3.format(",")(row.n)}`);
  return `${row.group === null ? "" : `${row.group}: `}${bits.join(", ")}`;
}
