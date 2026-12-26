// Where the hexagons of june.hexmap go: one cell per area, near its place and beside its neighbours.
// python/src/juneplot/hexgrid.py is the same code line for line, so both languages give the same layout. Change both together.
import * as d3 from "d3";

const ROOT3 = Math.sqrt(3);
const SMOOTH = 0.3;
const id = ([q, r]) => `${q},${r}`;
const mod = (a, b) => ((a % b) + b) % b;

/** A [col, row] for each area, odd rows half a cell to the right, row 0 at the top. An area is a list of polygons,
 *  a polygon a list of rings, a ring a list of [lon, lat]. groups: areas with the same one are kept together. */
export function place(lonlat, rotate = 0, groups = null) {
  const areas = projected(lonlat, rotate);
  const n = areas.length;
  const measured = areas.map(size);
  const sizes = measured.map(([a]) => a);
  const centres = measured.map(([, c]) => c);
  const touch = neighbours(areas, sizes);
  const parts = partsOf(touch);
  const of = (list, part) => part.map((i) => list[i]);
  const { w, x0, y0, cells: first } = fit(of(areas, parts[0]), of(centres, parts[0]), d3.sum(of(sizes, parts[0])));
  const at = ([q, r]) => [x0 + (q + 0.5 * (r & 1)) * w, y0 + (r * w * ROOT3) / 2];
  const cells = Array(n).fill(null);
  const home = centres.map((c) => [...c]);
  assign(of(centres, parts[0]), first, at).forEach((c, k) => { cells[parts[0][k]] = c; });
  for (const part of parts.slice(1)) {
    const taken = cells.filter((c) => c);
    const scale = Math.sqrt((((part.length * ROOT3) / 2) * w * w) / Math.max(d3.sum(of(sizes, part)), 1e-300));
    const own = of(centres, part);
    const mid = [d3.mean(own, (c) => c[0]), d3.mean(own, (c) => c[1])];
    const to = pulled(mid, taken.map(at), (0.6 * Math.sqrt(part.length) + 3) * w);
    const moved = ([x, y]) => [(x - mid[0]) * scale + to[0], (y - mid[1]) * scale + to[1]];
    part.forEach((i, k) => { home[i] = moved(own[k]); });
    const shape = of(areas, part).map((a) => a.map((p) => p.map((r) => r.map(moved))));
    assign(of(home, part), island(shape, to, part.length, taken, at, w, x0, y0), at).forEach((c, k) => { cells[part[k]] = c; });
  }
  swap(cells, home, touch, parts, groups, at, w);
  return fromZero(cells);
}

/** Planar coordinates, y down: equal-area around the middle of the data, Equal Earth for the world. */
export function projected(areas, rotate) {
  const rings = areas.flat(2);
  const filled = Array(360).fill(false);
  for (const r of rings) {
    const [lo, hi] = d3.extent(r, (p) => p[0]);
    for (let k = Math.floor(lo); k <= Math.floor(hi); k++) filled[(k + 720) % 360] = true;
  }
  let [gap, end, run] = [0, 0, 0];
  for (let k = 0; k < 720; k++) {
    run = filled[k % 360] ? 0 : run + 1;
    if (run > gap) [gap, end] = [run, k + 1];
  }
  gap = Math.min(gap, 359);
  const lon0 = end + (360 - gap) / 2;
  const rad = Math.PI / 180;
  const lat0 = ((d3.min(rings, (r) => d3.min(r, (p) => p[1])) + d3.max(rings, (r) => d3.max(r, (p) => p[1]))) / 2) * rad;
  const [cos, sin] = [Math.cos(rotate * rad), Math.sin(rotate * rad)];
  const flat = ([a, b]) => {
    const [lon, lat] = [(mod(a - lon0 + 900, 360) - 180) * rad, b * rad];
    let [x, y] = [0, 0];
    if (360 - gap > 150) {
      const t = Math.asin((ROOT3 / 2) * Math.sin(lat));
      const t2 = t * t;
      const t6 = t2 * t2 * t2;
      x = (lon * Math.cos(t)) / ((ROOT3 / 2) * (1.340264 - 3 * 0.081106 * t2 + t6 * (7 * 0.000893 + 9 * 0.003796 * t2)));
      y = t * (1.340264 - 0.081106 * t2 + t6 * (0.000893 + 0.003796 * t2));
    } else {
      const k = Math.sqrt(2 / (1 + Math.sin(lat0) * Math.sin(lat) + Math.cos(lat0) * Math.cos(lat) * Math.cos(lon)));
      x = k * Math.cos(lat) * Math.sin(lon);
      y = k * (Math.cos(lat0) * Math.sin(lat) - Math.sin(lat0) * Math.cos(lat) * Math.cos(lon));
    }
    return [x * cos - y * sin, -(x * sin + y * cos)];
  };
  return areas.map((a) => a.map((p) => p.map((r) => r.map(flat))));
}

/** Area and centroid; holes count against. */
function size(area) {
  let [total, sx, sy] = [0, 0, 0];
  for (const p of area) {
    p.forEach((r, i) => {
      const [ox, oy] = r[0];
      let [a, mx, my] = [0, 0, 0];
      for (let k = 0; k + 1 < r.length; k++) {
        const [x, y, u, v] = [r[k][0] - ox, r[k][1] - oy, r[k + 1][0] - ox, r[k + 1][1] - oy];
        const cross = x * v - u * y;
        a += cross;
        mx += (x + u) * cross;
        my += (y + v) * cross;
      }
      a /= 2;
      const sign = (a > 0 ? 1 : -1) * (i === 0 ? 1 : -1);
      total += sign * a;
      sx += sign * (mx / 6 + a * ox);
      sy += sign * (my / 6 + a * oy);
    });
  }
  return total <= 0 ? [0, [...area[0][0][0]]] : [total, [sx / total, sy / total]];
}

/** Which areas share a border. Points along the borders are compared, so borders needn't match exactly. */
function neighbours(areas, sizes) {
  const step = 0.05 * Math.sqrt(d3.sort(sizes)[Math.floor(sizes.length / 2)] || 1e-12);
  const near = new Map();
  const spots = areas.map((a, i) => {
    const own = [];
    for (const r of a.flat()) {
      const along = [0];
      for (let k = 1; k < r.length; k++) along.push(along[k - 1] + Math.hypot(r[k][0] - r[k - 1][0], r[k][1] - r[k - 1][1]));
      let k = 0;
      for (let m = 0; m <= Math.floor(along.at(-1) / step); m++) {
        const d = m * step;
        while (k + 2 < along.length && along[k + 1] <= d) k++;
        const t = (d - along[k]) / (along[k + 1] - along[k] || 1);
        const q = [0, 1].map((e) => Math.floor((r[k][e] + t * (r[k + 1][e] - r[k][e])) / step));
        own.push(q);
        if (!near.has(id(q))) near.set(id(q), new Set());
        near.get(id(q)).add(i);
      }
    }
    return own;
  });
  const touch = areas.map(() => new Set());
  const count = new Map();
  spots.forEach((own, i) => {
    for (const [x, y] of own) {
      const beside = new Set();
      for (let dx = -1; dx < 2; dx++) for (let dy = -1; dy < 2; dy++) near.get(id([x + dx, y + dy]))?.forEach((j) => beside.add(j));
      for (const j of beside) {
        if (j === i) continue;
        const pair = id([Math.min(i, j), Math.max(i, j)]);
        count.set(pair, (count.get(pair) ?? 0) + 1);
      }
    }
  });
  for (const [pair, k] of count) {
    if (k < 10) continue;
    const [i, j] = pair.split(",").map(Number);
    touch[i].add(j);
    touch[j].add(i);
  }
  return touch;
}

/** Groups of areas joined by borders, the largest first. */
function partsOf(touch) {
  const seen = new Set();
  const out = [];
  touch.forEach((_, i) => {
    if (seen.has(i)) return;
    const part = [i];
    seen.add(i);
    for (let k = 0; k < part.length; k++) {
      for (const j of d3.sort(touch[part[k]])) {
        if (!seen.has(j)) part.push(j);
        seen.add(j);
      }
    }
    out.push(d3.sort(part));
  });
  return out.sort((p, q) => q.length - p.length || p[0] - q[0]);
}

const edgesOf = (areas) => areas.flat(2).flatMap((r) => d3.pairs(r));

/** Whether each x on the line y is inside the outlines. */
function inside(edges, y, xs) {
  const cross = d3.sort(edges.filter(([a, b]) => (a[1] > y) !== (b[1] > y))
    .map(([a, b]) => a[0] + ((y - a[1]) / (b[1] - a[1])) * (b[0] - a[0])));
  return xs.map((x) => d3.bisectRight(cross, x) % 2 === 1);
}

/** The grid whose cells inside the outline are as many as the areas and closest to them: its cell width, origin and cells. */
function fit(areas, centres, total) {
  const n = areas.length;
  const edges = edgesOf(areas);
  const points = areas.flat(3);
  const [x0, x1] = d3.extent(points, (p) => p[0]);
  const [y0, y1] = d3.extent(points, (p) => p[1]);
  const usual = Math.sqrt(((total / n) * 2) / ROOT3);
  let best = null;
  for (let k = 0; k < 60; k++) {
    // sizes around the usual one, then smaller until enough cells fit
    const w = k < 21 ? usual * (1 + Math.floor((k + 1) / 2) * (k % 2 ? 0.01 : -0.01)) : usual * (0.9 - 0.02 * (k - 20));
    if (k >= 21 && (best || w <= 0)) break;
    const h = (w * ROOT3) / 2;
    for (let a = 0; a < 5; a++) {
      for (let b = 0; b < 5; b++) {
        const [ox, oy] = [x0 + (a / 5 - 1) * w, y0 + (b / 5 - 1) * h];
        const qs = d3.range(Math.ceil((x1 - ox) / w) + 1);
        const cells = d3.range(Math.ceil((y1 - oy) / h) + 1).flatMap((r) => {
          const keep = inside(edges, oy + r * h, qs.map((q) => ox + (q + 0.5 * (r & 1)) * w));
          return qs.filter((q) => keep[q]).map((q) => [q, r]);
        });
        if (cells.length < n) continue;
        const have = new Set(cells.map(id));
        const openSides = d3.sum(cells, (q) => around(q).filter((o) => !have.has(id(o))).length);  // few on a smooth outline
        const xy = cells.map(([q, r]) => [ox + (q + 0.5 * (r & 1)) * w, oy + r * h]);
        const perCell = xy.map(() => Infinity);
        let far = 0;
        for (const [x, y] of centres) {
          let least = Infinity;
          xy.forEach(([u, v], j) => {
            const d = (x - u) ** 2 + (y - v) ** 2;
            if (d < least) least = d;
            if (d < perCell[j]) perCell[j] = d;
          });
          far += least;
        }
        const off = Math.floor(((d3.sum(perCell) + far) / (w * w) + SMOOTH * openSides) * 1e6 + 0.5);
        const spare = cells.length - n;
        if (!best || spare < best.spare || (spare === best.spare && off < best.off)) best = { spare, off, w, x0: ox, y0: oy, cells };
      }
    }
  }
  if (best) return best;
  // slivers: a block of cells around the middle
  const k = Math.ceil(Math.sqrt(n));
  const from = ([q, r]) => (q + 0.5 * (r & 1)) ** 2 + 0.75 * r ** 2;
  const cells = d3.range(-k, k + 1).flatMap((r) => d3.range(-k, k + 1).map((q) => [q, r]))
    .sort((a, b) => from(a) - from(b) || a[1] - b[1] || a[0] - b[0]).slice(0, n);
  return { w: usual || 1, x0: d3.mean(centres, (c) => c[0]), y0: d3.mean(centres, (c) => c[1]), cells };
}

export function around([q, r]) {
  const s = r & 1;
  return [[q - 1, r], [q + 1, r], [q - 1 + s, r - 1], [q + s, r - 1], [q - 1 + s, r + 1], [q + s, r + 1]];
}

/** The middle of an island, brought closer when it is further than `most` from the rest. */
function pulled(mid, taken, most) {
  const far = taken.map(([x, y]) => Math.hypot(x - mid[0], y - mid[1]));
  const d = d3.min(far);
  if (d <= most) return mid;
  const [x, y] = taken[far.indexOf(d)];
  return [x + ((mid[0] - x) * most) / d, y + ((mid[1] - y) * most) / d];
}

/** n free cells for a part that stands apart, a cell of space around it: those inside its outline, then the nearest. */
function island(shape, mid, n, taken, at, w, x0, y0) {
  const edges = edgesOf(shape);
  const blocked = new Set(taken.flatMap((c) => [c, ...around(c)]).map(id));
  const [row, col] = [Math.floor((mid[1] - y0) / ((w * ROOT3) / 2) + 0.5), Math.floor((mid[0] - x0) / w + 0.5)];
  for (let reach = Math.ceil(Math.sqrt(n)) + 3; ; reach *= 2) {
    const free = d3.range(row - reach, row + reach + 1).flatMap((r) => {
      const cells = d3.range(col - reach, col + reach + 1).map((q) => [q, r]).filter((c) => !blocked.has(id(c)));
      const ok = inside(edges, at([0, r])[1], cells.map((c) => at(c)[0]));
      return cells.map((c, k) => {
        const [x, y] = at(c);
        return { c, out: ok[k] ? 0 : 1, far: Math.floor((((x - mid[0]) ** 2 + (y - mid[1]) ** 2) / (w * w)) * 1e6 + 0.5) };
      });
    }).sort((a, b) => a.out - b.out || a.far - b.far || a.c[1] - b.c[1] || a.c[0] - b.c[0]);
    if (free.length >= n && (reach > 60 || free[n - 1].far <= (0.8 * reach) ** 2 * 1e6)) return free.slice(0, n).map((f) => f.c);
  }
}

/** A cell for each point with the least total squared distance (the Hungarian method). There may be spare cells. */
function assign(points, cells, at) {
  const xy = cells.map(at);
  const cost = points.map(([x, y]) => xy.map(([u, v]) => (x - u) ** 2 + (y - v) ** 2));
  const top = d3.max(cost, (r) => d3.max(r)) || 1;
  const [n, m] = [points.length, cells.length];
  const [u, v, owner] = [Array(n + 1).fill(0), Array(m + 1).fill(0), Array(m + 1).fill(0)];
  for (let i = 1; i <= n; i++) {
    owner[0] = i;
    let j0 = 0;
    const [low, way, used] = [Array(m + 1).fill(Infinity), Array(m + 1).fill(0), Array(m + 1).fill(false)];
    do {
      used[j0] = true;
      const i0 = owner[j0];
      let [d, j1] = [Infinity, 0];
      for (let j = 1; j <= m; j++) {
        if (used[j]) continue;
        const now = cost[i0 - 1][j - 1] / top - u[i0] - v[j];
        if (now < low[j]) [low[j], way[j]] = [now, j0];
        if (low[j] < d) [d, j1] = [low[j], j];
      }
      for (let j = 0; j <= m; j++) {
        if (used[j]) {
          u[owner[j]] += d;
          v[j] -= d;
        } else low[j] -= d;
      }
      j0 = j1;
    } while (owner[j0] !== 0);
    while (j0) {
      owner[j0] = owner[way[j0]];
      j0 = way[j0];
    }
  }
  const out = Array(n);
  for (let j = 1; j <= m; j++) if (owner[j]) out[owner[j] - 1] = cells[j - 1];
  return out;
}

/** Swap areas so that more neighbours touch and groups hold together, without moving them far (simulated annealing). */
function swap(cells, home, touch, parts, groups, at, w) {
  const n = cells.length;
  const part = [];
  parts.forEach((p, k) => p.forEach((i) => { part[i] = k; }));
  if (parts[0].length < 3) return;
  const group = groups ?? cells.map(() => null);
  const slot = [...cells];
  const index = new Map(slot.map((c, s) => [id(c), s]));
  const beside = slot.map((q) => around(q).map((c) => index.get(id(c))).filter((s) => s !== undefined));
  const xy = slot.map(at);
  const who = d3.range(n);
  let state = 20261226;
  const random = () => {
    state = (state * 1664525 + 1013904223) % 4294967296;
    return state / 4294967296;
  };
  const worth = (s, i, skip) => {
    let out = (-0.28 * ((xy[s][0] - home[i][0]) ** 2 + (xy[s][1] - home[i][1]) ** 2)) / (w * w);
    for (const b of beside[s]) {
      if (b === skip) continue;
      const j = who[b];
      if (touch[i].has(j)) out += 1;
      if (group[i] !== null && group[i] === group[j]) out += 0.8;
    }
    return out;
  };
  const steps = Math.max(5000, Math.min(240000, 600 * n));
  for (let k = 0; k < steps; k++) {
    const heat = 0.7 * (1 - k / steps) + 0.01;
    const a = Math.floor(random() * n);
    const [near, pick] = [random() < 0.8, random()];
    const b = near && beside[a].length ? beside[a][Math.floor(pick * beside[a].length)] : Math.floor(pick * n);
    const [i, j, luck] = [who[a], who[b], random()];
    if (a === b || part[i] !== part[j]) continue;
    const gain = worth(b, i, a) + worth(a, j, b) - worth(a, i, b) - worth(b, j, a);
    if (gain > 0 || luck < Math.exp(gain / heat)) [who[a], who[b]] = [j, i];
  }
  who.forEach((i, s) => { cells[i] = slot[s]; });
}

function fromZero(cells) {
  const top = d3.min(cells, (c) => c[1]);
  // odd rows stay half a cell to the right
  const even = top & 1 ? cells.map(([q, r]) => [q + (r & 1), r]) : cells;
  const left = d3.min(even, (c) => c[0]);
  return even.map(([q, r]) => [q - left, r - top]);
}
