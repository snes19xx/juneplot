// Colour ramps, spaced evenly in OKLab. The same results as the Python package.
const s2lin = (c) => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
const lin2s = (c) => { c = Math.max(0, Math.min(1, c)); return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055; };
const hexLin = (h) => [1, 3, 5].map((i) => s2lin(parseInt(h.slice(i, i + 2), 16) / 255));

export function labFromLin([r, g, b]) {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
  ];
}

export const lab = (h) => labFromLin(hexLin(h));

export function hexFromLab([L, a, b]) {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3;
  const rgb = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
  ];
  return "#" + rgb.map((c) => Math.round(lin2s(c) * 255).toString(16).padStart(2, "0")).join("");
}

// n samples spaced evenly by OKLab path length through the anchors
export function ramp(anchors, n) {
  const pts = anchors.map(lab);
  const seg = pts.slice(1).map((p, i) => Math.hypot(...p.map((v, k) => v - pts[i][k])));
  const total = seg.reduce((a, b) => a + b, 0);
  const out = [];
  for (let j = 0; j < n; j++) {
    let d = (total * j) / (n - 1), i = 0;
    while (i < seg.length - 1 && d > seg[i]) { d -= seg[i]; i++; }
    const t = seg[i] ? Math.min(1, d / seg[i]) : 0;
    out.push(hexFromLab(pts[i].map((v, k) => v + (pts[i + 1][k] - v) * t)));
  }
  return out;
}

// point on an arm (mid -> pole, L monotonic either way) where OKLab L equals target
function atL(arm, target) {
  const pts = arm.map(lab);
  for (let i = 1; i < pts.length; i++) {
    const [a, b] = [pts[i - 1], pts[i]];
    if ((target - a[0]) * (target - b[0]) <= 0) {
      const t = a[0] === b[0] ? 0 : (a[0] - target) / (a[0] - b[0]);
      return hexFromLab(a.map((v, k) => v + (b[k] - v) * t));
    }
  }
  const near = Math.abs(target - pts[0][0]) < Math.abs(target - pts.at(-1)[0]);
  return hexFromLab(pts[near ? 0 : pts.length - 1]);
}

// diverging: both arms sampled at the same lightness targets, so the ramp is symmetric
// in L whatever the anchors; the pole nearer the midpoint in L sets how far both ends go.
// Works for a light midpoint (poles darken) or a dark one (poles brighten).
export function divRamp(anchors, n) {
  const m = (anchors.length - 1) / 2;
  const left = anchors.slice(0, m + 1).reverse(), right = anchors.slice(m);
  const Lmid = lab(anchors[m])[0];
  const ends = [lab(left.at(-1))[0], lab(right.at(-1))[0]];
  const Lend = ends[0] < Lmid ? Math.max(...ends) : Math.min(...ends);
  const half = Math.floor(n / 2);
  const targets = Array.from({ length: half }, (_, i) =>
    Lmid - (Lmid - Lend) * (n % 2 ? i + 1 : i + 0.5) / (n % 2 ? half : half - 0.5));
  const l = targets.map((t) => atL(left, t)).reverse();
  const r = targets.map((t) => atL(right, t));
  return n % 2 ? [...l, anchors[m], ...r] : [...l, ...r];
}

// n x n bivariate grid, rows = y (low -> high), cols = x; corners [low-low, high-x, high-y, high-high]
export function bivGrid(corners, n) {
  const [a, b, c, d] = corners.map(lab);
  return Array.from({ length: n }, (_, j) => Array.from({ length: n }, (_, i) => {
    const u = i / (n - 1), v = j / (n - 1);
    return hexFromLab(a.map((_, k) => a[k] * (1 - u) * (1 - v) + b[k] * u * (1 - v) + c[k] * (1 - u) * v + d[k] * u * v));
  }));
}

// Game Boy Color: 5 bits per channel, expanded back to 8 bits
export const snap5 = (h) => "#" + [1, 3, 5].map((i) => {
  const c = Math.round((parseInt(h.slice(i, i + 2), 16) * 31) / 255);
  return ((c << 3) | (c >> 2)).toString(16).padStart(2, "0");
}).join("");
