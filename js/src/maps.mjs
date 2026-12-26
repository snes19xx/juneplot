// Maps from GeoJSON: polygons, points and lines, over a grey base, with a scale bar, north arrow, inset and names.
import * as d3 from "d3";
import { around, place } from "./hexgrid.mjs";
import { circlesLegend, linesLegend, makeScale, twoWayLegend } from "./legends.mjs";
import { JuneError, labelDecimals, sizeKeys, textFormat } from "./numbers.mjs";
import {
  CLASSED, DIVERGING, FRAMED, column, filled, fixedTitle, groupOf, legendOf, levels, missing, numeric, unusable,
} from "./read.mjs";
import { bivariate, pick, rampId, style, textOn, textWidth, write } from "./style.mjs";

const NORTH = ["arrow", "half_dart", "tilted_dart", "paper_plane", "star", "meridian"];
const SCALEBARS = ["alternating", "hairline", "double", "plain"];
const SMALL = 277;  // points; narrower maps get the plain scale bar
const EARTH = 6371008.8;
const FINE = 1000;  // planar coordinates are kept at this scale
export const NO_DATA = "No data";

/** Paper with a share of ink in it. */
export const grey = (share) => d3.interpolateRgb(style.paper, style.ink)(share);

// reading GeoJSON

function features(data, role, raw = false) {
  const list = Array.isArray(data) ? data : data?.type === "FeatureCollection" ? data.features : data?.type === "Feature" ? [data]
    : data?.coordinates || data?.geometries ? [{ type: "Feature", properties: {}, geometry: data }] : null;
  if (!list) {
    throw new JuneError(`${role} must be GeoJSON, for example the result of await d3.json("tracts.geojson")`
      + `${typeof data === "string" ? ". Files, and rasters, can't be read by name in d3" : ""}`);
  }
  const kept = list.filter((f) => f?.geometry?.coordinates?.length || f?.geometry?.geometries?.length);
  if (!kept.length) throw new JuneError(`${role} has no shapes to draw`);
  let [x, y] = [0, 0];
  for (let c = kept[0].geometry.coordinates; ; c = c[0]) {
    if (typeof c[0] === "number") {
      [x, y] = c;
      break;
    }
  }
  if (Math.abs(x) > 360 || Math.abs(y) > 90) {
    throw new JuneError(`${role} must be in longitude and latitude, as GeoJSON is; these coordinates are projected (${x}, ${y})`);
  }
  return raw ? kept : kept.map(rewound);
}

// d3 reads a ring wound the wrong way as everything outside it
function rewound(f) {
  const turn = (rings) => {
    const area = d3.geoArea({ type: "Polygon", coordinates: [rings[0]] });
    return rings.map((r, i) => {
      const big = i ? d3.geoArea({ type: "Polygon", coordinates: [r] }) < 2 * Math.PI : area > 2 * Math.PI;
      return big ? r.toReversed() : r;
    });
  };
  const { type, coordinates } = f.geometry;
  if (type === "Polygon") return { ...f, geometry: { type, coordinates: turn(coordinates) } };
  if (type === "MultiPolygon") return { ...f, geometry: { type, coordinates: coordinates.map(turn) } };
  return f;
}

function kindOf(list) {
  const kinds = [...new Set(list.map((f) => f.geometry.type.replace("Multi", "")))];
  if (kinds.length > 1) {
    throw new JuneError(`the data mix ${kinds.sort().join(" and ")} shapes; draw each kind with its own june.map and combine them with `
      + "june.overlay");
  }
  if (!["Polygon", "Point", "LineString"].includes(kinds[0])) throw new JuneError(`june.map draws polygons, points and lines, not ${kinds[0]}`);
  return kinds[0];
}

const collection = (list) => ({ type: "FeatureCollection", features: list });
const listed = (x) => (x == null ? [] : Array.isArray(x) && x[0]?.type !== "Feature" ? x : [x]);

// projecting: planar coordinates at a fixed scale, y down

function suited(list, given, rotate) {
  if (given && typeof given !== "function") throw new JuneError("crs: takes a d3 projection, for example d3.geoAlbers()");
  const [[w, s], [e, n]] = d3.geoBounds(collection(list));
  const wide = e >= w ? e - w : e - w + 360;
  const [lon, lat] = [w + wide / 2, (s + n) / 2];
  const world = wide > 150;
  const projection = given ?? (world ? d3.geoNaturalEarth1() : wide > 9 || n - s > 15 ? d3.geoAzimuthalEqualArea().rotate([-lon, -lat])
    : d3.geoTransverseMercator().rotate([-lon, -lat]));
  if (projection.angle) projection.angle(rotate);
  projection.scale(FINE).translate([0, 0]);
  projection.precision?.(0.05);
  projection.clipExtent?.(null);
  return { projection, world, centre: [lon, lat] };
}

/** The outlines of a shape as arrays of planar points. */
function planar(projection, shape) {
  const lines = [];
  const at = (x, y) => lines.at(-1).push([x, y]);
  d3.geoPath(projection, { moveTo: (x, y) => { lines.push([[x, y]]); }, lineTo: at, closePath() { lines.at(-1).push(lines.at(-1)[0]); },
    arc() {}, beginPath() {} })(shape);
  return lines;
}

// line segments that belong to one shape only: the outer edge of a layer whose shapes share their corners
function outerEdges(list) {
  const seen = new Map();
  const key = ([x, y]) => `${x.toFixed(6)},${y.toFixed(6)}`;
  const rings = list.flatMap((f) => (f.geometry.type === "Polygon" ? f.geometry.coordinates : f.geometry.coordinates.flat()));
  if (list.length === 1) return rings;
  for (const ring of rings) {
    for (const [a, b] of d3.pairs(ring)) {
      const id = [key(a), key(b)].sort().join(" ");
      seen.set(id, (seen.get(id) ?? 0) + 1);
    }
  }
  const out = [];
  for (const ring of rings) {
    let run = null;
    for (const [a, b] of d3.pairs(ring)) {
      if (seen.get([key(a), key(b)].sort().join(" ")) > 1) run = null;
      else if (run) run.push(b);
      else out.push(run = [a, b]);
    }
  }
  // borders that don't quite meet leave short pieces inside the layer
  const long = out.map((run) => d3.geoLength({ type: "LineString", coordinates: run }));
  return out.filter((_, i) => long[i] > d3.sum(long) / 400);
}

// composing

const LAYER = ["colour", "color", "group", "size", "labels", "breaks", "classes", "center", "order", "palette", "unit", "legend", "legend_title",
  "format", "region", "borders"];

/** What june.map draws for one or more layers: [{data, o}]. The first sets the projection, rotation and extent. A layer of june.hexmap
 *  has its hexagons in hex. */
export function compose(layers, o, shared = {}) {
  const lists = layers.map((l) => l.hex?.shapes ?? features(l.data, "data"));
  const rotate = Number(o.rotate ?? 0);
  const { projection, world, centre } = layers[0].hex ? { projection: d3.geoIdentity().scale(FINE), world: false, centre: [0, 0] }
    : suited(lists[0], o.crs, rotate);
  const north = furniture("north", o.north ?? (rotate ? "tilted_dart" : false), NORTH, "arrow");
  const bar = furniture("scalebar", o.scalebar ?? true, SCALEBARS, "auto");
  const base = listed(o.base).map((g) => features(g, "base"));
  const outline = listed(o.outline).map((g) => features(g, "outline"));
  const seen = { used: 0, columns: new Map(), keys: [], scales: [] };
  const parts = layers.map((l, i) => layer(lists[i], l.o, i, projection, shared, seen, l.hex));

  const bounds = (list) => d3.geoPath(projection).bounds(collection(list));
  let boxes = [...lists, ...outline].map(bounds);
  if (o.extent) {
    const e = o.extent;
    const four = Array.isArray(e) && e.length === 4 && e.every((v) => typeof v === "number");
    const edge = (a, b) => d3.range(21).map((k) => [a[0] + ((b[0] - a[0]) * k) / 20, a[1] + ((b[1] - a[1]) * k) / 20]);
    const [a, b, c, d] = four ? e : [];
    boxes = [four ? bounds([{ type: "Feature", properties: {}, geometry: { type: "LineString",
      coordinates: [...edge([a, b], [c, b]), ...edge([c, b], [c, d]), ...edge([c, d], [a, d]), ...edge([a, d], [a, b])] } }]) : bounds(features(e, "extent"))];
  }
  let [x0, y0] = [d3.min(boxes, (b) => b[0][0]), d3.min(boxes, (b) => b[0][1])];
  let [x1, y1] = [d3.max(boxes, (b) => b[1][0]), d3.max(boxes, (b) => b[1][1])];
  const onePoint = x0 === x1 && y0 === y1;
  for (const [[a, b], [c, d]] of o.extent ? [] : base.map(bounds)) {
    // a base the data spread across is shown whole; a larger one is cropped to the data
    if (onePoint || (x1 - x0 > (c - a) / 2 && y1 - y0 > (d - b) / 2)) [x0, y0, x1, y1] = [Math.min(x0, a), Math.min(y0, b), Math.max(x1, c), Math.max(y1, d)];
  }
  const globe = world ? { type: "Sphere" } : null;
  if (globe && !o.extent) [[x0, y0], [x1, y1]] = d3.geoPath(projection).bounds(globe);
  if (x0 === x1 && y0 === y1) {
    const around = (500 * FINE) / EARTH;
    [x0, y0, x1, y1] = [x0 - around, y0 - around, x1 + around, y1 + around];
  }
  const pad = 0.015 * Math.max(x1 - x0, y1 - y0);
  const box = [[x0 - pad, x1 + pad], [y0 - pad, y1 + pad]];
  const edges = outline.flatMap((list) => (kindOf(list) === "Polygon" ? outerEdges(list) : list.map((f) => f.geometry.coordinates)))
    .map((coordinates) => ({ type: "LineString", coordinates }));

  const [key, ...moreKeys] = seen.keys;
  const [scale, ...moreScales] = seen.scales;
  const framed = [...parts.flatMap((p) => p.framed), ...(o.inset ? [insetMap(features(o.inset, "inset"), projection)] : []),
    ...(north ? [northArrow(north, rotate)] : [])];
  const onPage = (sx, sy) => {
    const k = sx(1) - sx(0);
    return d3.geoPath(projection.scale(FINE * k).translate([sx(0), sy(0)]));
  };
  const back = () => projection.scale(FINE).translate([0, 0]);
  const land = base.filter((list) => kindOf(list) === "Polygon").map((list) => list.flatMap((f) => planar(projection, f)));
  const baseShapes = (sx, sy) => land.map((lines) => ({ areas: lines.map((l) => l.map(([x, y]) => [sx(x), sy(y)])) }));
  return {
    map: { shape: (box[1][1] - box[1][0]) / (box[0][1] - box[0][0]), box, bar: world ? null : bar, metres: EARTH / FINE,
      stretch: stretch(projection, centre), north: north && `${north} ${rotate}`,
      place: [bar, rotate, ...centre, ...box.flat()].map((v) => (typeof v === "number" ? v.toFixed(3) : v)).join() },
    bare: true, x: { names: [], lim: box[0] }, y: { names: [], lim: box[1].toReversed() }, xlabel: "", ylabel: "",
    key: null, legend: null, ...key, scale: null, scaleLegend: null, ...scale, moreKeys, moreScales, framed,
    occupied: (sx, sy) => ({ ...merge(parts.map((p) => p.occupied(sx, sy))), base: baseShapes(sx, sy) }),
    marks(g, sx, sy, move) {
      const path = onPage(sx, sy);
      if (globe) {
        const el = g.append("path").attr("class", "june-globe").attr("d", path(globe)).attr("fill", "none").attr("stroke", grey(0.35)).attr("stroke-width", 0.6);
        move.fade(el, 0, 0, 0, 0.6);
      }
      base.forEach((list, k) => {
        const kind = kindOf(list);
        const lines = kind === "LineString";
        const el = g.append("path").attr("d", path.pointRadius(1)(collection(list))).attr("fill", lines ? "none" : grey(kind === "Point" ? 0.3 : [0.1, 0.15, 0.2][k % 3]))
          .attr("stroke", lines ? grey(0.22) : kind === "Polygon" ? style.paper : null).attr("stroke-width", 0.5);
        move.fade(el, 0, 0, 0, 0.6);
      });
      parts.forEach((p) => p.marks(g, path, sx, sy, move));
      if (edges.length) {
        const el = g.append("path").attr("d", path({ type: "GeometryCollection", geometries: edges })).attr("fill", "none").attr("stroke", style.ink)
          .attr("stroke-width", 0.8).attr("stroke-linejoin", "round");
        move.fade(el, 0.9, 0, 0, 0.6);
      }
      back();
    },
    over(sheet, sx, sy, move, placed) {
      const taken = [...placed];
      parts.forEach((p) => p.names(sheet, sx, sy, move, taken));
    },
  };
}

export const layerOptions = (o) => Object.fromEntries(Object.entries(o).filter(([k]) => LAYER.includes(k)));

// how far the projection stretches lengths at the centre, 1 for the ones chosen here
function stretch(projection, [lon, lat]) {
  const [a, b] = [projection([lon, lat]), projection([lon, lat + 0.01])];
  return a && b ? Math.hypot(a[0] - b[0], a[1] - b[1]) / (FINE * 0.01 * (Math.PI / 180)) : 1;
}

function furniture(name, given, styles, usual) {
  if (given === false || given === null) return null;
  const k = given === true ? usual : String(given).toLowerCase().replaceAll(" ", "_");
  if (k !== usual && !styles.includes(k)) throw new JuneError(`${name}: "${given}": use ${styles.map((s) => `"${s}"`).join(", ")}, true or false`);
  return k;
}

const merge = (all) => ({ boxes: all.flatMap((a) => a.boxes ?? []), dots: all.flatMap((a) => a.dots ?? []), lines: all.flatMap((a) => a.lines ?? []),
  areas: all.flatMap((a) => a.areas ?? []) });

// one layer

function layer(list, o, i, projection, shared, seen, hex) {
  const kind = kindOf(list);
  const rows = list.map((f) => f.properties ?? {});
  const given = groupOf(o);
  const size = o.size == null ? null : numeric(rows, column(rows, o.size, "size"), "size");
  const circles = size !== null && kind === "Polygon";
  const sizes = size && rows.map((r) => (missing(r[size]) ? NaN : r[size]));
  if (sizes?.some((v) => v < 0)) throw new JuneError(`size: "${size}" has negative values, which a size can't show`);
  const framed = [];
  const out = { framed };
  let taken = 1;
  const sizeStyles = size ? ["circles", "lines"] : [];
  let fill;
  let kindOfLegend;
  if (given === null) {
    kindOfLegend = legendOf(o, size ? "circles" : null, sizeStyles);
    const alone = o.palette == null ? pick(["_"], null, seen.used).get("_") : [...pick(d3.range(i + 1).map(String), o.palette).values()][i];
    fill = rows.map(() => alone);
  } else if (Array.isArray(given)) {
    fill = twoColours(rows, given, o, framed);
    kindOfLegend = "circles";
  } else {
    column(rows, given, "colour");
    const values = rows.map((r) => r[given]);
    const known = values.filter((v) => !unusable(v));
    const gaps = known.length < values.length;
    if (known.length && known.every((v) => typeof v === "number")) {
      const center = o.center ?? null;
      kindOfLegend = legendOf(o, "classbar", [...CLASSED, ...(center === null ? [] : DIVERGING), ...sizeStyles]);
      const scale = (seen.scales.length ? null : shared.scale) ?? { ...makeScale({ values: known, column: given, center, classes: o.classes ?? 6, breaks: o.breaks, skip: center === null,
        palette: rampId(o.palette, center === null ? "sequential" : "diverging"), title: fixedTitle(o.legend_title) ?? [given, o.unit] },
      kindOfLegend), missing: gaps };
      seen.scales.push({ scale, scaleLegend: [...CLASSED, ...DIVERGING].includes(kindOfLegend) ? kindOfLegend : null });
      fill = values.map((v) => (unusable(v) ? grey(0.13) : scale.colour(v)));
    } else {
      if (!known.length) throw new JuneError("every value to colour by is missing");
      const { column: shares, colours: cmap, fresh } = categoryColours(given, levels(values, o.order), o, shared, seen);
      if (o.palette == null) taken = fresh;
      kindOfLegend = legendOf(o, "keybox", ["inline", ...FRAMED, ...sizeStyles]);
      fill = values.map((v) => (missing(v) ? grey(0.13) : cmap.get(v)));
      const symbol = kind === "LineString" ? "line" : kind === "Polygon" && !circles ? "square" : "dot";
      const legend = ["inline", ...FRAMED].includes(kindOfLegend) ? kindOfLegend : null;
      const extra = gaps ? [{ name: NO_DATA, colour: grey(0.13), symbol }] : [];
      const old = shares.shown;
      if (old && legend === old.legend && o.legend_title == null) {
        old.key.cmap = shares.cmap;
        if (!old.extra.length) old.extra = extra.map((e) => ({ ...e, symbol: old.key.symbol }));
      } else if (legend || !seen.keys.length) {
        const shown = { key: { column: given, cmap, symbol, palette: o.palette }, legend, extra, legendTitle: o.legend_title };
        seen.keys.push(shown);
        if (legend) shares.shown = shown;
      }
    }
  }
  seen.used += taken;

  const sizeTitle = (given === null && fixedTitle(o.legend_title)) || size;
  const [lo, hi] = d3.extent(sizes?.filter((v) => !Number.isNaN(v)) ?? []);
  const say = d3.format(",");
  const wide = (q) => 0.4 + (3.6 * (q - lo)) / (hi - lo || 1);
  const radius = (q) => Math.sqrt(Math.max(1.5, (420 * q) / (hi || 1))) / 2;
  if (size && kindOfLegend !== null) {
    const keys = sizeKeys(lo, hi).filter((q) => kind === "LineString" || q > 0);
    framed.push(kind === "LineString" ? linesLegend({ values: keys.map(say), widths: keys.map(wide), title: sizeTitle })
      : circlesLegend({ values: keys.map(say), radii: keys.map(radius), title: sizeTitle }));
  }

  if (o.borders != null && !["paper", "ink"].includes(o.borders)) throw new JuneError(`borders: "${o.borders}": use "paper" or "ink"`);
  if (o.region != null && kind !== "Polygon") {
    throw new JuneError(`region: draws borders between groups of polygons; these data are ${kind === "Point" ? "points" : "lines"}`);
  }
  const flat = list.map((f) => planar(projection, f));
  const split = o.region == null || hex ? [] : regionBorders(flat, regionsOf(rows, o.region));
  const centres = kind === "Point" ? list.map((f) => projection(f.geometry.type === "Point" ? f.geometry.coordinates : f.geometry.coordinates[0]))
    : kind === "Polygon" && (circles || o.labels) ? flat.map(middle) : flat.map((lines) => lines[0]?.[Math.floor(lines[0].length / 2)] ?? [0, 0]);
  const r = rows.map((_, k) => (!size ? 1.87 : Number.isNaN(sizes[k]) ? 0 : radius(sizes[k])));
  const dots = kind === "Point" || circles;
  const names = o.labels == null ? null : rows.map((row) => row[column(rows, o.labels, "labels")]);
  return { ...out,
    occupied(sx, sy) {
      const at = ([x, y]) => [sx(x), sy(y)];
      const shapes = kind === "Polygon" ? { areas: flat.flatMap((lines) => lines.map((l) => l.map(at))) } : kind === "LineString"
        ? { lines: flat.flatMap((lines) => lines.map((l) => l.map(at))) } : {};
      return { ...shapes, dots: dots ? centres.map((c, k) => [...at(c), r[k]]) : [] };
    },
    marks(g, path, sx, sy, move) {
      const [left, right] = sx.range();
      const wait = (x) => 0.2 + 0.7 * Math.max(0, Math.min(1, (x - left) / (right - left)));
      if (kind !== "Point") {
        list.forEach((f, k) => {
          const el = g.append("path").attr("d", path(f)).attr("stroke-linejoin", "round").attr("stroke-linecap", "round");
          if (kind === "Polygon") {
            el.attr("fill", circles ? grey(0.07) : fill[k]).attr("stroke", style.paper);
            // browsers draw a line thinner than a pixel in steps, so a pixel at half strength stands in for a hairline
            if (hex) el.attr("stroke-width", hex.edge(sx)).attr("stroke", hex.gaps ? null : style.paper);
            else if (list.length < 800) el.attr("stroke-width", 0.75).attr("stroke-opacity", 0.5);
            else el.attr("stroke-width", 0.12);
            move.fade(el, circles ? 0 : wait(sx(centres[k][0])), 0, 0, 0.5);
          } else {
            el.attr("fill", "none").attr("stroke", fill[k]).attr("stroke-width", !size ? 1 : Number.isNaN(sizes[k]) ? 0.2 : wide(sizes[k]));
            move.draw(el, 0.2 + (0.6 * k) / list.length);
          }
        });
      }
      if (hex) hex.borders(g, sx, sy, move);
      if (split.length) {
        const ink = o.borders === "ink";
        move.fade(g.append("path").attr("class", "june-regions").attr("d", split.map((run) => d3.line()(run.map(([x, y]) => [sx(x), sy(y)]))).join(""))
          .attr("fill", "none").attr("stroke", ink ? style.ink : style.paper).attr("stroke-linejoin", "round").attr("stroke-linecap", "round")
          .attr("stroke-width", ink ? 0.8 : Math.min(1.6, 0.42 + (0.18 * (right - left)) / 72)), 0.9);
      }
      if (!dots) return;
      for (const k of d3.sort(d3.range(list.length), (q) => -r[q])) {
        if (!r[k]) continue;
        const [x, y] = [sx(centres[k][0]), sy(centres[k][1])];
        move.pop(g.append("circle").attr("cx", x).attr("cy", y).attr("r", r[k]).attr("fill", fill[k]).attr("stroke", style.paper)
          .attr("stroke-width", 0.35).attr("opacity", size ? 0.88 : null), x, y, wait(x));
      }
    },
    names(sheet, sx, sy, move, taken) {
      if (hex) hex.labels(sheet, sx, sy, move, fill);
      else if (names) placeNames({ names, kind: dots ? "Point" : kind, centres, flat, r, fill }, sheet, sx, sy, move, taken);
    } };
}

// hexagons

const regionsOf = (rows, name) => rows.map((r) => (missing(r[column(rows, name, "region")]) ? "" : r[name]));

/** The lines between polygons of different regions, without the outer edge of the layer. */
function regionBorders(flat, region) {
  const boxes = flat.map((lines) => [0, 1].map((k) => d3.extent(lines.flat(), (p) => p[k])));
  const near = 5e-4 * d3.max([0, 1], (k) => d3.max(boxes, (b) => b[k][1]) - d3.min(boxes, (b) => b[k][0]));
  const names = [...new Set(region)];
  const holds = (j, [x, y]) => {
    const [[a, b], [c, d]] = boxes[j];
    return x >= a && x <= b && y >= c && y <= d && flat[j].filter((l) => d3.polygonContains(l, [x, y])).length % 2 === 1;
  };
  const out = [];
  flat.forEach((lines, i) => lines.forEach((line) => {
    let run = null;
    for (const [a, b] of d3.pairs(line)) {
      const long = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (!long) continue;
      // just past the middle of the edge, on both sides: which region is there
      const beside = [1, -1].map((s) => [(a[0] + b[0]) / 2 - (s * near * (b[1] - a[1])) / long, (a[1] + b[1]) / 2 + (s * near * (b[0] - a[0])) / long]);
      const other = region.some((r, j) => r !== region[i] && names.indexOf(r) > names.indexOf(region[i]) && beside.some((p) => holds(j, p)));
      if (!other) run = null;
      else if (run) run.push(b);
      else out.push(run = [a, b]);
    }
  }));
  return out;
}

const middleOf = ([q, r]) => [q + 0.5 * (r & 1), (r * Math.sqrt(3)) / 2];

function corners([x, y], share = 1) {
  const [a, b] = [share / 2, share / Math.sqrt(3)];
  return [[x, y - b], [x + a, y - b / 2], [x + a, y + b / 2], [x, y + b], [x - a, y + b / 2], [x - a, y - b / 2]];
}

/** What june.hexmap draws: one hexagon per area. Returns prepare(options, shared), so the layout is worked out once. */
export function hexagons(data, o) {
  const given = groupOf(o);
  if (Array.isArray(given)) throw new JuneError("june.hexmap takes one colour column; for two, use june.map");
  const { rows, cells } = hexCells(data, o);
  const region = o.region == null ? null : regionsOf(rows, o.region);
  if (given !== null) column(rows, given, "colour");
  if (o.labels != null) column(rows, o.labels, "labels");
  const named = o.labels != null && o.labels === o.region;
  if (named && given !== null && given !== o.region) {
    throw new JuneError(`labels: "${o.labels}" names the regions across their hexagons, which would cover the "${given}" colours. Use `
      + `colour: "${o.region}", or show the names on a second hex map with june.multipanel`);
  }
  const middles = cells.map(middleOf);
  const shapes = rows.map((properties, i) => {
    const ring = corners(middles[i], o.gaps ? 0.92 : 1);
    return { type: "Feature", properties, geometry: { type: "Polygon", coordinates: [[...ring, ring[0]]] } };
  });
  const ink = o.borders === "ink";
  const wide = (sx) => Math.abs(sx(FINE) - sx(0));  // points across a hexagon
  const hex = { shapes, gaps: o.gaps,
    edge: (sx) => (o.gaps ? 0 : Math.min(1.2, 0.024 * wide(sx) + 0.3) * (ink ? 0.65 : 1)),
    borders(g, sx, sy, move) {
      if (!region) return;
      const where = new Map(cells.map((c, i) => [c.join(), region[i]]));
      const lines = cells.flatMap((c, i) => {
        const [, right, , , downLeft, downRight] = around(c);
        const k = corners(middles[i]).map(([x, y]) => [sx(x * FINE), sy(y * FINE)]);
        return [[right, 1, 2], [downRight, 2, 3], [downLeft, 3, 4]]
          .filter(([other]) => where.has(other.join()) && where.get(other.join()) !== region[i]).map(([, a, b]) => `M${k[a]}L${k[b]}`);
      });
      const w = wide(sx);
      move.fade(g.append("path").attr("class", "june-regions").attr("d", lines.join("") || null).attr("fill", "none")
        .attr("stroke", ink ? style.ink : style.paper).attr("stroke-linecap", "round")
        .attr("stroke-width", ink ? Math.min(1.1, 0.4 + 0.02 * w) : Math.min(3.2, 0.55 + 0.082 * w) + (o.gaps ? 0.08 * w : 0)), 0.9);
    },
    labels(sheet, sx, sy, move, fill) {
      if (o.labels == null) return;
      const at = ([x, y]) => [sx(x * FINE), sy(y * FINE)];
      if (named) nameRegions({ cells, region, fill, wide: wide(sx) }, sheet, at, move);
      else labelHexagons(rows.map((r) => r[o.labels]), { o, middles, fill, wide: wide(sx) }, sheet, at, move);
    } };
  return (opts, shared) => {
    // names on the regions say what the key would
    const legend = named && given !== null && (opts.legend === undefined || String(opts.legend).toLowerCase() === "auto") ? { legend: null } : {};
    const all = { ...opts, ...legend, labels: null, rotate: 0, north: false, scalebar: false };
    return compose([{ hex, o: all }], all, shared);
  };
}

/** The rows to draw and the [col, row] of each. */
function hexCells(data, o) {
  const shapes = data?.type || data?.[0]?.type === "Feature";
  if (o.layout == null) {
    if (Array.isArray(data) && !shapes) {
      throw new JuneError('june.hexmap needs shapes to work out the layout, as GeoJSON; or give the positions in the data with layout: ["col", "row"]');
    }
    const list = features(data, "data", true);
    const rows = list.map((f) => f.properties ?? {});
    if (list.some((f) => !["Polygon", "MultiPolygon"].includes(f.geometry.type))) {
      throw new JuneError("june.hexmap draws one hexagon per polygon; these data are not polygons");
    }
    const groups = o.region == null ? null : rows.map((r) => (missing(r[column(rows, o.region, "region")]) ? null : r[o.region]));
    const areas = list.map(({ geometry: { type, coordinates } }) => (type === "Polygon" ? [coordinates] : coordinates));
    return { rows, cells: place(areas, Number(o.rotate ?? 0), groups) };
  }
  if (!Array.isArray(o.layout) || o.layout.length !== 2) throw new JuneError('layout: takes two columns, ["col", "row"]');
  const all = shapes ? (data.features ?? [data].flat()).map((f) => f.properties ?? {}) : data;
  for (const name of o.layout) numeric(all, column(all, name, "layout"), "layout");
  const rows = filled(all, ...o.layout);
  const cells = rows.map((r) => o.layout.map((name) => r[name]));
  if (!cells.flat().every(Number.isInteger)) {
    throw new JuneError("layout: columns must hold whole numbers; rows count down from the top, and odd rows sit half a hexagon to the right");
  }
  const seen = new Set();
  for (const c of cells) {
    if (seen.has(c.join())) throw new JuneError(`layout: puts two rows in one place, column ${c[0]} and row ${c[1]}`);
    seen.add(c.join());
  }
  return { rows, cells };
}

function labelHexagons(values, { o, middles, fill, wide }, sheet, at, move) {
  const known = values.filter((v) => !missing(v));
  const numbers = known.every((v) => typeof v === "number");
  const say = numbers ? textFormat(o.label_format ?? `,.${labelDecimals(known)}f`) : o.label_format ? textFormat(o.label_format) : String;
  const texts = values.map((v) => (missing(v) ? "" : say(v)));
  const usual = style.size - 1;
  const longest = d3.greatest(texts, (t) => textWidth(t, usual)) ?? "";
  const size = Math.min(usual, (usual * 0.88 * wide) / Math.max(1e-9, textWidth(longest, usual)));
  if (size < 6) {
    throw new JuneError(`labels: "${o.labels}" don't fit in the hexagons: "${longest}" would be smaller than 6 pt. Use a larger width:, `
      + "a column of short names, or a shorter label_format:");
  }
  texts.forEach((t, i) => {
    const [x, y] = at(middles[i]);
    move.fade(write(sheet, t, x, y + 0.33 * size, { size, kind: "value", fill: textOn(fill[i]) }), 1);
  });
}

/** Each region's name on the row of hexagons nearest its middle that is long enough. */
function nameRegions({ cells, region, fill, wide }, sheet, at, move) {
  const size = style.size + 0.5;
  for (const name of new Set(region.filter((r) => r !== ""))) {
    const own = d3.sort(cells.filter((_, i) => region[i] === name), (c) => c[1], (c) => c[0]);
    const [mx, my] = [0, 1].map((k) => d3.mean(own, (c) => middleOf(c)[k]));
    const need = (textWidth(String(name), size) + 10) / wide;
    const runs = [];
    for (const [q, r] of own) {
      const last = runs.at(-1)?.at(-1);
      if (last && last[1] === r && last[0] === q - 1) runs.at(-1).push([q, r]);
      else runs.push([[q, r]]);
    }
    const spots = runs.map((run) => {
      const [[a, y], [b]] = [middleOf(run[0]), middleOf(run.at(-1))];
      const slack = (b - a) / 2 + 0.5 - need / 2;
      const mid = (a + b) / 2;
      const x = Math.min(Math.max(mx, mid - slack), mid + slack);
      return { slack, x, y, far: Math.hypot(x - mx, y - my) };
    }).filter((s) => s.slack >= 0);
    if (!spots.length) {
      throw new JuneError(`the name "${name}" is wider than its region. Use a larger width: or shorter names, or leave labels: out to get a legend`);
    }
    const { x, y } = d3.least(spots, (s) => s.far);
    const under = fill[region.indexOf(name)];
    const [px, py] = at([x, y]);
    // a thick edge in the region's colour hides the lines behind the letters
    move.fade(write(sheet, String(name), px, py + 0.33 * size, { size, kind: "value", fill: textOn(under) })?.attr("stroke", under).attr("stroke-width", 6)
      .attr("stroke-linejoin", "round").attr("paint-order", "stroke"), 1);
  }
}

/** Colours for a category column: those of an earlier map for the same column, then the palette's next ones. */
function categoryColours(name, names, o, shared, seen) {
  const palette = (seen.keys.length ? null : shared.palette) ?? o.palette;
  const old = palette == null ? seen.columns.get(name) : null;
  const column = old ?? { cmap: new Map() };
  const fresh = names.filter((n) => !column.cmap.has(n));
  pick(fresh, palette, seen.used).forEach((c, n) => column.cmap.set(n, c));
  if (!seen.columns.has(name)) seen.columns.set(name, column);
  return { column, colours: new Map(names.map((n) => [n, column.cmap.get(n)])), fresh: fresh.length };
}

function twoColours(rows, given, o, framed) {
  if (given.length !== 2) throw new JuneError('colour: takes one column, or a pair of number columns: colour: ["income", "heat"]');
  if (o.center != null || o.breaks != null) {
    throw new JuneError("center: and breaks: are for one colour column; two columns are each cut into thirds");
  }
  const cols = given.map((c) => numeric(rows, column(rows, c, "colour"), "colour"));
  const grid = bivariate(rampId(o.palette, "bivariate"));
  const cuts = cols.map((c) => {
    const v = rows.map((r) => r[c]).filter((x) => !missing(x));
    return [d3.quantile(v, 1 / 3), d3.quantile(v, 2 / 3)];
  });
  const ok = rows.map((r) => cols.every((c) => !missing(r[c])));
  const kind = legendOf(o, "bisquare", ["bisquare", "bidiamond"]);
  const names = o.legend_title ?? cols;
  if (!Array.isArray(names) || names.length !== 2) throw new JuneError('legend_title: names both variables here: ["Income", "Heat"]');
  if (kind) framed.push(twoWayLegend({ grid, names, diamond: kind === "bidiamond", missing: ok.every(Boolean) ? null : [NO_DATA, grey(0.13)] }));
  return rows.map((r, k) => (ok[k] ? grid[d3.bisectRight(cuts[1], r[cols[1]])][d3.bisectRight(cuts[0], r[cols[0]])] : grey(0.13)));
}

// names

const crossing = (line, y) => d3.pairs(line).filter(([a, b]) => (a[1] > y) !== (b[1] > y)).map(([a, b]) => a[0] + ((y - a[1]) / (b[1] - a[1])) * (b[0] - a[0]));

/** The point of a polygon with the most room around it: the widest gap over a set of heights. */
function middle(lines) {
  const big = d3.greatest(lines, (l) => Math.abs(d3.polygonArea(l)));
  if (!big) return [0, 0];
  const [lo, hi] = d3.extent(big, (p) => p[1]);
  let best = [0, big[0]];
  d3.range(1, 24).forEach((k) => {
    const y = lo + ((hi - lo) * k) / 24;
    const xs = d3.sort(lines.flatMap((l) => crossing(l, y)));
    for (let i = 0; i + 1 < xs.length; i += 2) {
      const room = Math.min(xs[i + 1] - xs[i], 3 * Math.min(y - lo, hi - y));
      if (room > best[0]) best = [room, [(xs[i] + xs[i + 1]) / 2, y]];
    }
  });
  return best[1];
}

function placeNames({ names, kind, centres, flat, r, fill }, sheet, sx, sy, move, taken) {
  const s = style.size - 1;
  const [[left, right], [bottom, top]] = [sx.range(), sy.range()];
  const at = ([x, y]) => [sx(x), sy(y)];
  if (kind === "Point") centres.forEach((c, k) => taken.push([at(c)[0] - r[k], at(c)[1] - r[k], at(c)[0] + r[k], at(c)[1] + r[k]]));
  const order = d3.sort(d3.range(names.length), (k) => (kind === "Point" ? -r[k] : -d3.sum(flat[k], (l) => Math.abs(d3.polygonArea(l)))));
  for (const k of order) {
    if (missing(names[k])) continue;
    const text = String(names[k]);
    const [w, [x, y]] = [textWidth(text, s), at(centres[k])];
    const off = r[k] + 4.5;
    const box = (cx, cy) => [cx - w / 2, cy - s / 2, cx + w / 2, cy + s / 2];
    const tries = kind === "Point" ? [box(x + off + w / 2, y), box(x - off - w / 2, y), box(x, y - off - s / 2), box(x, y + off + s / 2)]
      : kind === "LineString" ? [box(x, y - s)] : [box(x, y)];
    const spot = tries.find((b) => b[0] > left + 4 && b[2] < right - 4 && b[1] > top + 4 && b[3] < bottom - 4
      && !taken.some((t) => b[0] - 4 < t[2] && t[0] - 4 < b[2] && b[1] - 4 < t[3] && t[1] - 4 < b[3])
      && (kind !== "Polygon" || holds(flat[k].map((l) => l.map(at)), b)));
    if (!spot) continue;
    taken.push(spot);
    move.fade(write(sheet, text, (spot[0] + spot[2]) / 2, (spot[1] + spot[3]) / 2 + 0.32 * s, { size: s, kind: "value",
      fill: kind === "Polygon" ? textOn(fill[k]) : style.ink }), 1, 0, 3);
  }
}

/** Whether a box lies inside a polygon: its rows cross no edge, and its middle is inside. */
function holds(lines, [x0, y0, x1, y1]) {
  return d3.range(5).every((k) => {
    const xs = lines.flatMap((l) => crossing(l, y0 + ((y1 - y0) * k) / 4));
    return xs.filter((x) => x < x0).length % 2 === 1 && !xs.some((x) => x >= x0 && x <= x1);
  });
}

// inset, north arrow, scale bar

function insetMap(list, main) {
  const { projection } = suited(list, null, 0);
  const [[x0, y0], [x1, y1]] = d3.geoPath(projection).bounds(collection(list));
  const shape = (y1 - y0) / (x1 - x0);
  return { keep: true, inset: true, sized(room) {
    const h = Math.min(0.2 * room * shape, 0.24 * room);
    return { w: h / shape, h };
  }, paint(sheet, x, y, { w }, corners) {
    const k = w / (x1 - x0);
    projection.scale(FINE * k).translate([x - x0 * k, y - y0 * k]);
    const path = d3.geoPath(projection);
    const lines = kindOf(list) === "LineString";
    sheet.g.append("path").attr("d", path(collection(list))).attr("fill", lines ? "none" : grey(0.16)).attr("stroke", lines ? grey(0.4) : style.paper)
      .attr("stroke-width", 0.25);
    const seen = corners.map((c) => main.invert(c)).filter(Boolean).map((c) => projection(c));
    const [[a, c], [b, d]] = [d3.extent(seen, (p) => p[0]), d3.extent(seen, (p) => p[1])];
    const red = pick(["_", "red"], null).get("red");
    const mark = sheet.g.append("rect");
    if (c - a < 4) mark.attr("x", (a + c) / 2 - 2.2).attr("y", (b + d) / 2 - 2.2).attr("width", 4.4).attr("height", 4.4).attr("fill", red);
    else mark.attr("x", a).attr("y", b).attr("width", c - a).attr("height", d - b).attr("fill", "none").attr("stroke", red);
    projection.scale(FINE).translate([0, 0]);
  } };
}

function northArrow(kind, rotate) {
  const s = style.size - 1;
  const size = 20;
  return { keep: true, north: true, w: 18, h: 26 + s, paint(sheet, x, y) {
    const [cx, cy] = [x + 9, y + 14.5 + s];
    const g = sheet.g.append("g").attr("transform", `translate(${cx},${cy})rotate(${-rotate})`);
    const shape = (pts, fill, width = 0.6) => g.append("path").attr("d", `M${pts.map(([a, b]) => `${a * size},${-b * size}`).join("L")}Z`)
      .attr("fill", fill).attr("stroke", width ? style.ink : null).attr("stroke-width", width).attr("stroke-linejoin", "round");
    const line = (a, b, width) => g.append("line").attr("y1", -a * size).attr("y2", -b * size).attr("stroke", style.ink).attr("stroke-width", width);
    const star = (r1, r2, turn) => d3.range(8).map((i) => {
      const [r, t] = [i % 2 ? r2 : r1, turn + (i * Math.PI) / 4];
      return [r * Math.sin(t), r * Math.cos(t)];
    });
    if (kind === "arrow") {
      line(-0.5, 0.42, 0.8);
      shape([[0, 0.5], [-0.1, 0.28], [0, 0.34], [0.1, 0.28]], style.ink);
    } else if (kind === "half_dart") {
      shape([[0, 0.5], [-0.17, -0.45], [0, -0.3]], style.paper);
      shape([[0, 0.5], [0.17, -0.45], [0, -0.3]], style.ink);
    } else if (kind === "tilted_dart") shape([[0, 0.5], [0.28, -0.45], [0, -0.22], [-0.28, -0.45]], style.ink, 0);
    else if (kind === "paper_plane") {
      shape([[0, 0.5], [-0.3, -0.38], [-0.035, -0.25]], style.paper);
      shape([[0, 0.5], [0.3, -0.38], [0.035, -0.25]], grey(0.35));
      shape([[0, 0.5], [-0.035, -0.25], [0, -0.5], [0.035, -0.25]], style.ink, 0.4);
    } else if (kind === "star") {
      shape(star(0.34, 0.07, Math.PI / 4), "none", 0.4);
      shape(star(0.5, 0.09, 0), style.ink, 0.4);
    } else {
      line(-0.5, 0.5, 0.5);
      g.append("circle").attr("r", 0.08 * size).attr("fill", style.paper).attr("stroke", style.ink).attr("stroke-width", 0.6);
    }
    const t = (rotate * Math.PI) / 180;
    const slanted = ["tilted_dart", "meridian"].includes(kind);
    write(sheet, kind === "meridian" ? "n" : "N", cx - 0.5 * size * Math.sin(t), cy - 0.5 * size * Math.cos(t) - 3, { size: style.size + 1,
      italic: slanted, kind: "key" });
  } };
}

/** The largest 1, 2 or 5 times a power of ten that fits. */
function round(length) {
  const power = Number(`1e${Math.floor(Math.log10(length))}`);
  return [5, 2, 1].map((k) => k * power).find((v) => v <= length * (1 + 1e-9));
}

/** A scale bar for axes of `wide` points and `metres` metres across, holding a map `own` metres across. */
export function scaleBar(style_, wide, metres, own) {
  const kind = style_ === "auto" ? (wide < SMALL ? "plain" : "alternating") : style_;
  const plain = kind === "plain";
  const s = style.size - 1;
  const named = (v) => (v >= 1000 ? `${d3.format(",")(v / 1000)} km` : `${v} m`);
  let length = round(0.28 * own);
  while ((wide * length) / metres < (plain ? 16 : textWidth(`0${named(length)}`, s) / 2 + 8)) length = round(2.5 * length);  // room for both numbers
  const label = named(length);
  const long = (wide * length) / metres;
  if (plain) {
    return { left: 0, w: long + 6 + textWidth(label, s), h: 1.1 * s, paint(sheet, x, y, move) {
      const g = sheet.g.append("g");
      g.append("line").attr("class", "june-scale").attr("x1", x).attr("x2", x + long).attr("y1", y + 0.6 * s).attr("y2", y + 0.6 * s)
        .attr("stroke", style.ink);
      write(sheet, label, x + long + 5, y + 0.92 * s, { size: s, kind: "key", anchor: "start" });
      move.grow(g, "X", x, 0, 0.1, 0.6);
    } };
  }
  const left = 0.6 * s;
  return { left, w: left + long + textWidth(label, s) / 2 + 4, h: (kind === "double" ? 3.1 : 1.9) * s + 4, paint(sheet, x0, y0, move) {
    const [x, y] = [x0 + left, y0 + s + 6];
    const g = sheet.g.append("g");
    const rule = (a, b, c, d, width) => g.append("line").attr("x1", a).attr("y1", b).attr("x2", c).attr("y2", d).attr("stroke", style.ink)
      .attr("stroke-width", width);
    if (kind === "alternating") {
      d3.range(4).forEach((i) => g.append("rect").attr("x", x + (i * long) / 4).attr("y", y).attr("width", long / 4).attr("height", 3.4)
        .attr("fill", i % 2 ? style.paper : style.ink).attr("stroke", style.ink).attr("stroke-width", 0.5));
    } else {
      rule(x, y + 3, x + long, y + 3, 0.8);
      [0, 0.5, 1].forEach((k) => rule(x + k * long, y + 3, x + k * long, y + 3 - (k === 0.5 ? 2.6 : 4), 0.6));
    }
    const text = { size: s, kind: "key" };
    write(sheet, "0", x, y - 3, text);
    write(sheet, label, x + long, y - 3, text);
    if (kind === "double") {
      const miles = round((length / 1609.344) * 1000) / 1000;
      const far = (miles * 1609.344 * long) / length;
      [0, 0.5, 1].forEach((k) => rule(x + k * far, y + 3, x + k * far, y + 3 + (k === 0.5 ? 2.6 : 4), 0.6));
      write(sheet, "0", x, y + 9 + 0.7 * s, text);
      write(sheet, `${d3.format(",")(miles)} mi`, x + far, y + 9 + 0.7 * s, text);
    }
    move.grow(g, "X", x, 0, 0.1, 0.6);
  } };
}
