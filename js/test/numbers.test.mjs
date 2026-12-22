// The same limits, bins and spreads as the Python package; python-reference.json holds its answers.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { divRamp, ramp } from "../src/colour.mjs";
import { barLimits, binCounts, binEdges, classBreaks, classEdges, fitLine, gridEnds, kde, niceLimits, sigmaBreaks, spearman, spread } from "../src/numbers.mjs";
import PALETTES from "../src/palettes.mjs";

const ref = JSON.parse(readFileSync(new URL("python-reference.json", import.meta.url)));
const close = (got, want, tol = 1e-6) => got.length === want.length
  && got.every((g, i) => Math.abs(g - want[i]) <= tol * Math.max(1e-9, ...want.map(Math.abs)));
const all = (rows, run) => {
  const bad = rows.filter((row) => !run(row));
  assert.equal(bad.length, 0, `${bad.length} of ${rows.length} differ, first ${JSON.stringify(bad[0])?.slice(0, 200)}`);
};

test("round limits", () => all(ref.nice, ([lo, hi, a, b]) => close(niceLimits(lo, hi), [a, b])));
test("bar limits", () => all(ref.bar, ([lo, hi, a, b]) => close(barLimits(lo, hi), [a, b])));
test("x axis ends", () => all(ref.grid, ([lo, hi, a, b, whole]) => close(gridEnds(lo, hi, whole).lim, [a, b])));
test("sd, se and ci", () => all(ref.spread, ([v, ...want]) => close(["sd", "se", "ci"].map((h) => spread(v, h)), want)));
test("histogram bins", () => all(ref.bins, ([v, edges, counts]) => close(binEdges(v), edges)
  && close(binCounts(v, binEdges(v)), counts)));
test("density curve", () => all(ref.kde, ([v, grid, want]) => close(kde(v, grid), want)));
test("classes for number colours", () => all(ref.breaks, ([lo, hi, center, want]) => close(classBreaks([lo, hi], 7, center), want)));
test("quantile and natural breaks", () => all(ref.methods, ([v, how, k, want]) => close(classEdges(v, how, k), want)));
test("sigma classes", () => all(ref.sigma, ([v, center, want]) => close(sigmaBreaks(v, center), want)));
test("fits", () => all(ref.fits, ([kind, xs, ys, want, points]) => {
  const fit = fitLine(kind, xs, ys);
  return Object.entries(want).every(([k, v]) => Math.abs(fit[k] - v) < 2e-6 * Math.max(1, Math.abs(v)))
    && close(["fy", "lo", "hi"].flatMap((k) => [0, 50, 99].map((i) => fit[k][i])), points, 1e-5);
}));
test("spearman", () => all(ref.spearman, ([xs, ys, rho, p]) => close([spearman(xs, ys).rho, spearman(xs, ys).p], [rho, p])));
test("colour ramps", () => all(ref.ramps, ([id, n, want]) => {
  const seq = PALETTES.sequential.find((q) => q.id === id);
  const p = seq ?? PALETTES.diverging.find((q) => q.id === id);
  return (seq ? ramp : divRamp)(p.anchors, p.fixed ?? n).join() === want.join();
}));
