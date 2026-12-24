// Several charts in one figure, with shared legends, colours and scales.
import * as d3 from "d3";
import { layout, natural, paint } from "./layout.mjs";
import { centred, keyItems, keyLegend, makeScale, scaleLegend } from "./legends.mjs";
import { motion, still } from "./motion.mjs";
import { JuneError } from "./numbers.mjs";
import { CLASSED, DIVERGING, FRAMED, fixedTitle, legendName, placedTitle } from "./read.mjs";
import { pick, style, write } from "./style.mjs";

const GAP = 14;
const PAD = 4.3;
const KEYS = ["inline", ...FRAMED];

/** What to draw for rows of charts: {w, h, cells, draw(sheet)}. */
export function arrange(rows, o, w) {
  const s = style.size;
  const { specs, hide, key, scale } = share(rows.flat().map((f) => f.june.spec), o);
  oneArrowAndBar(rows, specs).forEach((more, i) => hide[i].push(...more));
  const xlabel = o.xlabel ? [o.xlabel, o.xunit ?? (o.ylabel ? null : o.unit)] : "";
  const ylabel = o.ylabel ? [o.ylabel, o.yunit ?? o.unit] : "";
  const left = PAD + (ylabel ? 1.25 * s + 5 : 0);
  const bar = scale && scaleLegend(scale.kind, scale.scale, 0.9 * (w - left - PAD), w);
  const area = w - left - PAD - (bar?.side ? bar.w + 14 : 0);
  const keys = key && keyLegend(key.items, area, key.kind === "inline" ? null : key.kind, key.title);
  const over = key?.kind === "inline";
  const under = [...(keys && !over ? [keys] : []), ...(bar && !bar.side ? [bar] : [])];
  const top = PAD + (o.title ? 1.2 * (s + 3) + 7 : 0) + (over ? keys.h + 9 : 0);
  const bottom = PAD + (xlabel ? 1.3 * s + 7 : 0) + d3.sum(under, (k) => k.h + 10);

  let n = 0;
  const cells = rows.flatMap((row, r) => {
    const cw = (area - GAP * (row.length - 1)) / row.length;
    return row.map((_, j) => {
      const [x, i] = [j * (cw + GAP), n++];
      return { spec: specs[i], r, w: cw, x, starts: Math.round(x), ends: Math.round(x + cw), panel: { hide: hide[i],
        letter: o.letters ? `(${String.fromCharCode(97 + i)})` : "", titleSize: o.title ? s + 1 : s + 3, noX: !!xlabel, noY: !!ylabel,
        more: { left: 0, right: 0, top: 0, bottom: 0 } } };
    });
  });

  // match margins along rows and down columns, so plot areas line up
  const lay = (tall) => cells.forEach((c) => {
    c.l = layout(c.spec, c.w, tall ? tall[c.r] : natural(c.spec, c.w), { ...c.panel, grow: !tall });
  });
  const most = (c, group, side) => d3.max(cells.filter((d) => d[group] === c[group]), (d) => d.l.m[side]);
  lay();
  let tall = rows.map((_, r) => {
    const row = cells.filter((c) => c.r === r);
    const high = d3.max(row, (c) => c.l.h);
    return row.every((c) => c.spec.map) ? high : Math.max(high, most(row[0], "r", "top") + most(row[0], "r", "bottom") + 100.8);
  });
  if (o.height) {
    const room = o.height * 72 - top - bottom - GAP * (rows.length - 1);
    tall = tall.map((h) => (h * room) / d3.sum(tall));
  }
  for (let pass = 0; pass < 5; pass++) {
    lay(tall);
    const add = cells.map((c) => ({ left: most(c, "starts", "left"), right: most(c, "ends", "right"), top: most(c, "r", "top"),
      bottom: most(c, "r", "bottom") }));
    cells.forEach((c, i) => { for (const k in add[i]) c.panel.more[k] += add[i][k] - c.l.m[k]; });
  }
  lay(tall);
  if (cells.some((c) => c.l.h - c.l.m.top - c.l.m.bottom < 30)) {
    throw new JuneError("the panels are too short for their titles and legends; pass a larger height:, or leave it out");
  }

  const high = d3.sum(tall) + GAP * (rows.length - 1);
  const h = Math.max(top + high + bottom, bar?.side ? top + bar.h + PAD : 0);
  const mid = left + area / 2;
  return { w, h, cells, draw(sheet) {
    if (o.title) write(sheet, o.title, mid, PAD + 0.8 * (s + 3), { size: s + 3 });
    if (over) keys.paint(sheet, mid - keys.w / 2, top - keys.h - 5);
    const moves = [];
    let turn = 0;  // panels start one after another
    for (const c of cells) {
      sheet.move = o.animate || c.spec.options.animate ? motion(0.2 * turn++) : still;
      paint(sheet, c.l, left + c.x, top + d3.sum(tall.slice(0, c.r)) + GAP * c.r);
      moves.push(...sheet.move.moves);
    }
    write(sheet, xlabel, mid, top + high + 7 + 0.8 * s);
    write(sheet, ylabel, PAD + 0.8 * s, top + high / 2, { turn: -90 });
    if (bar?.side) bar.paint(sheet, w - PAD - bar.w, Math.max(top, top + (high - bar.h) / 2));
    let y = h - PAD - d3.sum(under, (k) => k.h) - 10 * (under.length - 1);
    for (const k of under) {
      k.paint(sheet, centred(k, left, left + area), y);
      y += k.h + 10;
    }
    return moves;
  } };
}

/** The furniture each panel leaves out. Maps turned the same way share the north arrow of the last map in the first row;
 *  maps of one place at one size share the scale bar of the first map in the last row. */
function oneArrowAndBar(rows, specs) {
  const cells = rows.flatMap((row, r) => row.map(() => ({ r, n: row.length }))).map((c, i) => ({ ...c, i, map: specs[i].map }));
  const out = cells.map(() => []);
  for (const part of ["north", "scalebar"]) {
    const has = cells.filter((c) => (part === "north" ? c.map?.north : c.map?.bar));
    for (const [, same] of d3.groups(has, (c) => (part === "north" ? c.map.north : `${c.n} ${c.map.place}`))) {
      const row = (part === "north" ? d3.min : d3.max)(same, (c) => c.r);
      const there = same.filter((c) => c.r === row);
      const keep = there.at(part === "north" ? -1 : 0);
      same.filter((c) => c !== keep).forEach((c) => out[c.i].push(part));
    }
  }
  return out;
}

const one = (names) => (new Set(names).size === 1 ? names[0] : null);
const usual = (p) => legendName(p.options.legend) === "auto";

/** Decide which panels share a legend, give shared categories one colour and shared numbers one scale. */
function share(given, o) {
  const kind = legendName(o.legend);
  if (["direct", "circles"].includes(kind)) {
    throw new JuneError(`legend: "${kind}" belongs to one chart: set it on that chart, and use legend: "each" here`);
  }
  if (![null, "auto", "each", ...KEYS, ...CLASSED, ...DIVERGING].includes(kind)) {
    throw new JuneError(`legend: "${o.legend}": use "auto", "each", null, or a style from june.list("legends")`);
  }
  const specs = given.map((p) => ({ ...p }));
  const keyed = specs.filter((p) => p.key && !p.alone);
  const scaled = specs.filter((p) => p.scale);
  // left to itself, a legend is shared by two or more charts on one column, none with a legend: of its own
  const shared = (ps, of) => (ps.length > 1 && one(ps.map((p) => p[of].column)) !== null && ps.every(usual) ? ps : []);
  let [byKey, byScale] = [[], []];
  if (kind === "auto") [byKey, byScale] = [shared(keyed, "key"), shared(scaled, "scale")];
  else if (KEYS.includes(kind)) {
    byKey = specs.filter((p) => !p.alone && (p.key || p.extra?.length));
    if (!byKey.length) throw new JuneError(`legend: "${kind}" has nothing to name: no panel has groups (colour:)`);
  } else if (kind && kind !== "each") {
    byScale = scaled;
    if (!byScale.length) {
      throw new JuneError(`legend: "${kind}" needs a panel coloured by a number; for groups use "inline", "keybox" or "plate"`);
    }
  }
  const redo = (p, options, more) => Object.assign(p, p.prepare(options, more), { options });

  const colour = new Map();
  for (const set of KEYS.includes(kind) ? [keyed] : d3.groups(keyed, (p) => p.key.column).map(([, ps]) => ps)) {
    const fixed = set.filter((p) => p.key.fixed).flatMap((p) => [...p.key.cmap]);
    const free = set.filter((p) => !p.key.fixed);
    const names = [...new Set(free.flatMap((p) => [...p.key.cmap.keys()]))];
    const palettes = free.map((p) => p.key.palette ?? p.options.palette).filter((p) => p != null);
    const pins = Object.assign({}, ...palettes.filter((p) => !Array.isArray(p) && typeof p === "object").toReversed());
    const palette = palettes.find((p) => Array.isArray(p) || typeof p === "string") ?? (Object.keys(pins).length ? pins : null);
    const cmap = names.length ? pick(names, palette) : new Map();
    names.filter((n) => n in pins).forEach((n) => cmap.set(n, pins[n]));
    [...cmap, ...fixed].forEach(([n, c]) => colour.set(n, c));
    if (set.length > 1) {
      free.forEach((p) => redo(p, { ...p.options, palette: Object.fromEntries([...p.key.cmap.keys()].map((n) => [n, cmap.get(n)])) }));
    }
  }

  let key = null;
  if (byKey.length) {
    const style_ = kind === "auto" ? "inline" : kind;
    const symbols = [...new Set(byKey.filter((p) => p.key).map((p) => p.key.symbol))];
    const symbol = symbols.length === 1 ? symbols[0] : symbols.every((q) => q.startsWith("line")) ? "line" : "square";
    const items = d3.groups(byKey.flatMap(keyItems), (i) => i.name).map(([, same]) => same[0]);
    const [text, place] = placedTitle(o.legend_title);
    const column = one(byKey.filter((p) => p.key).map((p) => (p.key.fixed ? "" : p.key.column)));
    key = { kind: style_, title: [text ?? (style_ === "inline" ? "" : column ?? ""), place],
      items: items.map((i) => ("dash" in i ? i : { ...i, symbol, colour: colour.get(i.name) ?? i.colour })) };
  }

  let scale = null;
  if (byScale.length) {
    const columns = [...new Set(byScale.map((p) => p.scale.column))];
    if (columns.length > 1 && o.legend_title == null) {
      throw new JuneError(`one legend needs one variable, but the panels are coloured by ${columns.join(", ")}; use legend: "each", `
        + "or name what they share with legend_title:");
    }
    const centres = new Set(byScale.map((p) => p.scale.center));
    if (centres.size > 1) throw new JuneError('one legend needs the same center: on every chart; use legend: "each" to keep them apart');
    const style_ = kind === "auto" ? "classbar" : kind;
    const first = byScale[0].scale;
    if (DIVERGING.includes(style_) && first.center === null) {
      throw new JuneError(`legend: "${style_}" needs values around a centre: give each heatmap center:, for example center: 0`);
    }
    const all = makeScale({ ...first, values: byScale.flatMap((p) => p.scale.values), classes: d3.max(byScale, (p) => p.scale.classes),
      breaks: byScale.map((p) => p.scale.breaks).find((b) => b), skip: byScale.some((p) => p.scale.skip),
      title: fixedTitle(o.legend_title) ?? first.title }, style_);
    all.missing = byScale.some((p) => p.scale.missing);
    byScale.forEach((p) => redo(p, p.options, { scale: all }));
    scale = { kind: style_, scale: all };
  }
  return { specs, key, scale, hide: specs.map((p) => (kind === null ? ["key", "scale", "circles", "all"]
    : [...(byKey.includes(p) ? ["key"] : []), ...(byScale.includes(p) ? ["scale"] : [])])) };
}
