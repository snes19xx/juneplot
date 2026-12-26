// One chart's layout: margins, scales, ticks and legends, then painting. All lengths in points.
import * as d3 from "d3";
import { centred, circlesLegend, keyItems, keyLegend, scaleLegend, statsLegend, together } from "./legends.mjs";
import { still } from "./motion.mjs";
import { multiples, numberFormat, textFormat, ticks } from "./numbers.mjs";
import { scaleBar } from "./maps.mjs";
import { FRAMED } from "./read.mjs";
import { labelWidth, parts, style, textWidth, wrapped, write } from "./style.mjs";

export const natural = (spec, w) => spec.tall ?? Math.max(172.8, (spec.ratio ?? 0.6) * w);
export const lineDelay = (i) => 0.2 + 0.12 * i;

const inside = (v, lim) => v >= Math.min(...lim) - 1e-9 && v <= Math.max(...lim) + 1e-9;

function axisTicks(axis, length) {
  if (axis.names) {
    const major = axis.names.map((_, i) => i + (axis.offset ?? 0));
    return { major, minor: axis.minor ?? d3.range(-0.5, axis.names.length).filter((v) => inside(v, axis.lim)), labels: axis.names };
  }
  if (axis.dates) {
    const scale = d3.scaleUtc().domain(axis.lim);
    const major = scale.ticks(Math.max(2, Math.min(8, Math.floor(length / (5 * style.size)))));
    return { major: major.map(Number), minor: d3.pairs(major, (a, b) => (+a + +b) / 2), labels: major.map(scale.tickFormat()) };
  }
  const room = Math.floor(length / ((style.size - 1) * (axis.isX ? 3 : 2)));
  const all = axis.step ? multiples(axis.step, axis.lim) : ticks(...d3.sort(axis.lim), Math.min(9, Math.max(1, room)));
  const step = all[1] - all[0];
  const major = all.filter((t) => inside(t, axis.lim));
  const minor = d3.range(-1, major.length).map((i) => (major[0] ?? 0) + (i + 0.5) * step).filter((t) => inside(t, axis.lim));
  return { major, minor, labels: major.map(axis.format ? textFormat(axis.format) : numberFormat(major, axis.plain)) };
}

/** Crowded x labels: names break into up to three lines, then turn 45 degrees; numbers keep every second or third. */
function fitLabels(tx, sx, names, size) {
  const crowded = (lines) => {
    const shown = lines.map((l, i) => [sx(tx.major[i]), d3.max(l, (t) => textWidth(t, size)) / 2]).filter(([, half]) => half);
    return d3.pairs(shown).some(([[a, p], [b, q]]) => a + p + 3 > b - q);
  };
  const plain = tx.labels.map((t) => [t]);
  if (!crowded(plain)) return { lines: plain, turn: 0 };
  if (names) {
    const step = d3.min(d3.pairs(tx.major), ([a, b]) => sx(b) - sx(a));
    const split = tx.labels.map((t) => wrapped(t, step - 3.6, size));
    // turned names need a line's height between them; tight ones are reported
    const apart = step * Math.SQRT1_2;
    return crowded(split) || split.some((l) => l.length > 3) ? { lines: plain, turn: -45, tight: apart < size } : { lines: split, turn: 0 };
  }
  const every = [2, 3, 4].find((k) => !crowded(plain.map(([t], i) => [i % k ? "" : t]))) ?? 4;
  return { lines: plain.map(([t], i) => [i % every ? "" : t]), turn: 0 };
}

/** Leave out a first date that would run into the lowest y label. */
function clearCorner(fit, tx, sx, size) {
  if (tx.major.length > 2 && sx(tx.major[0]) - textWidth(fit.lines[0][0], size) / 2 < sx.range()[0] - 2) fit.lines[0] = [""];
}

// empty corners

/** Whether a mark comes inside the box. marks: {boxes: [[x0, y0, x1, y1]], dots: [[x, y, r]], lines: [[[x, y], ...]], and areas, lines
 *  that are filled} */
function taken([x0, y0, x1, y1], { boxes = [], dots = [], lines = [], areas = [] }) {
  return boxes.some(([a, b, c, d]) => Math.min(a, c) < x1 && Math.max(a, c) > x0 && Math.min(b, d) < y1 && Math.max(b, d) > y0)
    || dots.some(([x, y, r]) => Math.hypot(x - Math.max(x0, Math.min(x1, x)), y - Math.max(y0, Math.min(y1, y))) < r)
    || areas.reduce((odd, pts) => odd !== d3.polygonContains(pts, [(x0 + x1) / 2, (y0 + y1) / 2]), false)
    || [...lines, ...areas].some((pts) => d3.pairs(pts).some(([p, q]) => crosses(p, q, x0, y0, x1, y1)));
}

function crosses([ax, ay], [bx, by], x0, y0, x1, y1) {
  let [from, to] = [0, 1];
  for (const [d, near, far] of [[bx - ax, x0 - ax, x1 - ax], [by - ay, y0 - ay, y1 - ay]]) {
    if (d === 0) {
      if (near > 0 || far < 0) return false;
    } else {
      const [s, t] = d3.sort([near / d, far / d]);
      [from, to] = [Math.max(from, s), Math.min(to, t)];
      if (from > to) return false;
    }
  }
  return true;
}

const clear = () => Math.max(6, style.size - 1);

function corner(legend, { x0, y0, x1, y1 }, marks, placed) {
  const c = clear();
  const { w, h } = legend;
  if (w + 2 * c > x1 - x0 || h + 2 * c > y1 - y0) return null;
  const spots = [[x1 - c - w, y0 + c], [x0 + c, y0 + c], [x1 - c - w, y1 - c - h], [x0 + c, y1 - c - h]];
  return spots.find(([x, y]) => {
    const box = [x - c, y - c, x + w + c, y + h + c];
    return !taken(box, marks) && !taken(box, { boxes: placed }) && !(marks.base ?? []).some((b) => taken(box, b));
  }) ?? (marks.base?.length ? corner(legend, { x0, y0, x1, y1 }, { ...marks, base: null }, placed) : null);
}

/** A map's key in the corner where it has to move out of the frame the least: {at, side, extra}. only is a choice made before. */
function slide(shape, { x0, y0, x1, y1 }, marks, placed, sides, only = null) {
  const c = clear();
  const { w, h } = shape;
  const busy = [marks, { boxes: placed }, ...(marks.base ?? [])];
  const tries = d3.cross(sides, ["right", "left"]).filter(([side, end]) => !only || (side === only.side && end === only.end)).map(([side, end]) => {
    const x = end === "right" ? x1 - c - w : x0 + c;
    let extra = 0;
    const y = () => (side === "top" ? y0 + c - extra : y1 - c - h + extra);
    while (extra < h + 2 * c && busy.some((m) => taken([x - c, y() - c, x + w + c, y() + h + c], m))) extra += 1;
    return { at: [x, y()], side, end, extra, legend: shape };
  });
  return d3.least(tries, cost);
}
// the left is the scale bar's side, so a key goes there only when that saves most of its height
const cost = (t) => t.extra + (t.end === "left" ? 0.7 * t.legend.h : 0);

/** Where a scale bar goes: its left end at the map's leftmost point, as high under the map as there is room, within the
 *  lower third of the map. */
function underTheLeft(bar, { x0, y0, x1, y1 }, marks) {
  const all = [marks, ...(marks.base ?? [])];
  const dots = (marks.dots ?? []).filter(([,, r]) => r);
  const points = all.flatMap((m) => [...(m.lines ?? []), ...(m.areas ?? [])].flat())
    .concat(dots.flatMap(([x, y, r]) => [[x - r, y - r], [x + r, y + r]])).filter(([x, y]) => x >= x0 && x <= x1 && y >= y0 && y <= y1);
  // a map cropped by its frame starts at the frame
  const cut = all.some((m) => [...(m.lines ?? []), ...(m.areas ?? [])].some((l) => d3.pairs(l).some(([p, q]) => crosses(p, q, x0 - 1, y0, x0, y1))));
  const x = (cut || !points.length ? x0 : d3.min(points, (p) => p[0])) - bar.left;
  const [high, low] = [d3.min(points, (p) => p[1]) ?? y0, d3.max(points, (p) => p[1]) ?? y1];
  let y = low - (low - high) / 3;
  while (y < y1 + 6 && all.some((m) => taken([x - 4, y - 6, x + bar.w + 4, Math.min(y1, y + bar.h + 2)], m))) y += 1;
  return [x, y];
}

// layout

function framedLegends(spec, keys, hide, width) {
  const out = [];
  for (const k of keys.filter((q) => FRAMED.includes(q.legend))) {
    const items = keyItems(k);
    const column = k.key && !k.key.fixed ? k.key.column : "";
    const [text, place] = [k.legendTitle].flat();
    const title = [text ?? column, place ?? "center"];
    // one row first, then folded
    out.push([items.length, items.length > 3 ? 2 : 1].map((most) => keyLegend(items, width - 2 * clear(), k.legend, title, most)));
  }
  if (spec.circles && !hide.includes("circles")) out.push([circlesLegend(spec.circles)]);
  for (const l of spec.framed ?? []) {
    if (l.north && hide.includes("north")) continue;
    if (l.keep || !hide.includes("circles")) out.push([l.sized ? { ...l, ...l.sized(width) } : l]);
  }
  if (spec.stats?.length) out.push([statsLegend(spec.stats)]);
  return out;
}

/** Widen a map's extent to the shape of its axes, so it is never stretched. */
function widened([[x0, x1], [y0, y1]], pw, ph) {
  const unit = Math.max((x1 - x0) / pw, (y1 - y0) / ph);
  const [mx, my] = [(x0 + x1) / 2, (y0 + y1) / 2];
  return [[mx - (unit * pw) / 2, mx + (unit * pw) / 2], [my + (unit * ph) / 2, my - (unit * ph) / 2]];
}

/** Lay a chart out at w x h points. panel carries what june.multipanel sets. A chart by itself grows taller
 *  when a legend needs room above the marks. */
export function layout(spec, w, h, panel = null) {
  const s = style.size;
  const small = s - 1;
  const pad = 0.5 * s;
  const grow = !panel || panel.grow;
  const hide = panel?.hide ?? [];
  const more = panel?.more ?? { left: 0, right: 0, top: 0, bottom: 0 };
  const titleSize = panel?.titleSize ?? s + 3;
  const named = `${panel?.letter ? `${panel.letter} ` : ""}${spec.title}`.trim();
  const title = !named ? [] : panel ? wrapped(named, w - 14, titleSize) : [named];
  const xlabel = panel?.noX ? "" : spec.xlabel;
  const ylabel = panel?.noY ? "" : spec.ylabel;
  const legend = hide.includes("key") ? null : spec.legend;
  const all = !hide.includes("all");
  const keys = [{ key: spec.key, extra: spec.extra, legend, legendTitle: spec.legendTitle ?? spec.options.legend_title },
    ...(all ? spec.moreKeys ?? [] : [])];
  const scales = [...(hide.includes("scale") ? [] : [spec]), ...(all ? spec.moreScales ?? [] : [])].filter((q) => q.scaleLegend);
  const c = clear();
  const bands = [];
  let barBelow = 0;  // how far the scale bar reaches under the map
  let inset = null;  // an inset map under the scale bar: {legend, at, extra}
  let beside = null;  // a north arrow at the top right, level with the title

  let m = { left: 40, right: 10, top: 20, bottom: 30 };
  let out;
  for (let pass = 0; pass < 9; pass++) {
    const [slid, full] = [bands.filter((b) => b.side), bands.filter((b) => !b.side)];
    const banded = d3.sum(full, (b) => b.legend.h + 3 * c) + (d3.max(slid, (b) => (b.side === "top" ? b.extra : 0)) ?? 0);
    const keyBelow = d3.max(slid, (b) => (b.side === "bottom" ? b.extra : 0)) ?? 0;
    const scaleKeys = scales.map((q) => scaleLegend(q.scaleLegend, q.scale, w - m.left - m.right, w));
    const sideKey = together(scaleKeys.filter((l) => l.side), 18, true);
    const under = together(scaleKeys.filter((l) => !l.side), 10);
    let tall = grow ? h + banded : h;
    if (spec.map && grow && !spec.options.height) tall = m.top + m.bottom + (w - m.left - m.right) * Math.min(spec.map.shape, 1.15);
    if (grow && sideKey) tall = Math.max(tall, sideKey.h + 21.6);
    const [pw, ph] = [w - m.left - m.right, tall - m.top - m.bottom];
    const x = { ...spec.x, isX: true, format: spec.x.valued && (spec.formatX || !spec.y.valued) ? spec.options.format : null };
    const y = { ...spec.y, format: spec.y.valued ? spec.options.format : null };
    if (spec.fitValue) {
      if (spec.across) x.lim = spec.fitValue(pw, ph);
      else y.lim = spec.fitValue(ph, pw);
    }
    if (spec.map) [x.lim, y.lim] = widened(spec.map.box, pw, ph);
    const metres = spec.map ? spec.map.metres / spec.map.stretch : 1;
    const bar = spec.map?.bar && !hide.includes("scalebar") ? scaleBar(spec.map.bar, pw, (x.lim[1] - x.lim[0]) * metres, (spec.map.box[0][1] - spec.map.box[0][0]) * metres) : null;
    const oneRow = barBelow > 0 && under && bar.w + 24 + under.w <= pw;
    const [tx, ty] = [axisTicks(x, pw), axisTicks(y, ph)];
    const sx = d3.scaleLinear(x.lim, [m.left, m.left + pw]);
    const fit = fitLabels(tx, sx, !!x.names, small);
    if (x.dates) clearCorner(fit, tx, sx, small);
    // the first map's row is nearest the chart
    const inline = together(keys.filter((k) => k.legend === "inline").map((k) => keyLegend(keyItems(k), pw, null, k.legendTitle ?? ""))
      .toReversed(), 8);

    const lastWide = d3.max(fit.lines.at(-1) ?? [""], (t) => textWidth(t, small)) ?? 0;
    const over = fit.turn || !tx.major.length ? 0 : sx(tx.major.at(-1) ?? 0) + lastWide / 2 - (m.left + pw);
    const names = legend === "direct" ? 13 + d3.max(spec.ends, (e) => textWidth(e.name, small)) : 0;
    const labelTall = spec.map ? 0 : fit.turn ? d3.max(fit.lines, ([t]) => textWidth(t, small)) * Math.SQRT1_2 + 0.8 * small
      : (d3.max(fit.lines, (l) => l.length) ?? 1) * 1.2 * small;
    const lean = fit.turn ? d3.max(fit.lines, ([t], i) => textWidth(t, small) * Math.SQRT1_2 - (sx(tx.major[i]) - m.left)) : 0;
    const yWide = d3.max(ty.labels, (t) => textWidth(t, small)) ?? 0;
    const rows = oneRow ? Math.max(under.h, barBelow) + 8 : (barBelow ? barBelow + 4 : 0) + (under ? under.h + (spec.map ? 10 : 14) : 0);
    const next = {
      left: (spec.map ? pad : Math.max(pad + (parts(ylabel).length ? 1.25 * s + 3 : 0) + yWide + 3.5, pad + lean)) + more.left,
      right: pad + Math.max(0, over, names) + (sideKey ? sideKey.w + 18 : 0) + more.right,
      top: Math.max(pad + (title.length ? title.length * 1.2 * titleSize + 6 : 0.4 * small) + (inline ? inline.h + 6 : 0), beside ? beside.h + 5 : 0)
        + banded + more.top,
      bottom: pad + (spec.map ? 0 : 3.5) + labelTall + (parts(xlabel).length ? 1.4 * s + 2 : 0)
        + Math.max(rows, keyBelow) + (inset?.extra ?? 0) + more.bottom,
    };
    const settled = Object.keys(m).every((k) => Math.abs(m[k] - next[k]) < 0.05);
    m = next;

    // legends in empty corners, or in a band opened above the marks
    const area = { x0: m.left, x1: w - m.right, y0: m.top, y1: tall - m.bottom };
    const marks = spec.occupied?.(d3.scaleLinear(x.lim, [area.x0, area.x1]), d3.scaleLinear(y.lim, [area.y1, area.y0])) ?? {};
    const spots = [];
    let opened = false;
    const barAt = bar && underTheLeft(bar, area, marks);
    const barBox = bar ? [[barAt[0], barAt[1], barAt[0] + bar.w, barAt[1] + bar.h]] : [];
    if (bar) {
      const reach = Math.max(0, barAt[1] + bar.h - area.y1);
      if (Math.abs(reach - barBelow) > 0.05) [barBelow, opened] = [reach, true];
    }
    framedLegends(spec, keys, hide, area.x1 - area.x0).forEach((shapes, i) => {
      const band = bands.find((b) => b.i === i);
      if (band && !band.side) return;
      const placed = [...barBox, ...spots.map(({ at, legend: l }) => [at[0], at[1], at[0] + l.w, at[1] + l.h])];
      if (band) {
        const now = slide(band.legend, area, marks, placed, [band.side], band);
        if (Math.abs(now.extra - band.extra) > 0.05) opened = true;
        Object.assign(band, now);
        spots.push(now);
        return;
      }
      if (beside && shapes[0].north) {
        spots.push({ at: [area.x1 - beside.w, area.y0 - banded - 1 - beside.h], legend: beside });
        return;
      }
      for (const shape of shapes) {
        const at = corner(shape, area, marks, placed);
        if (at) {
          spots.push({ at, legend: shape });
          return;
        }
      }
      if (shapes[0].inset) {
        const [l, x] = [shapes[0], bar ? barAt[0] + bar.left : area.x0];
        const keyLeft = !under ? Infinity : oneRow ? area.x1 - under.w : centred(under, area.x0, area.x1);
        const y = area.y1 + (x + l.w + 12 > keyLeft ? rows + 4 : barBelow + 8);
        const extra = Math.max(0, y + l.h - area.y1 - rows);
        opened ||= !inset || Math.abs(inset.extra - extra) > 0.05;
        inset = { extra };
        spots.push({ at: [x, y], legend: l });
        return;
      }
      const over = Math.max(inline?.w ?? 0, ...title.map((t) => textWidth(t, titleSize)));
      if (pass && shapes[0].north && (area.x0 + area.x1 + over) / 2 < area.x1 - shapes[0].w - 8) {
        [beside, opened] = [shapes[0], true];
      } else if (pass && spec.map) {
        const sides = under || inset || spec.framed?.some((l) => l.inset) ? ["top"] : ["top", "bottom"];
        const fits = shapes.filter((l) => l.w + 2 * c <= area.x1 - area.x0);
        const best = d3.least((fits.length ? fits : shapes.slice(-1)).map((l) => slide(l, area, marks, placed, sides)), cost);
        bands.push({ i, ...best });
        spots.push(best);
        opened = true;
      } else if (pass) {
        bands.push({ i, legend: shapes.find((l) => l.w + 2 * c <= area.x1 - area.x0) ?? shapes.at(-1) });
        opened = true;
      }
    });
    let top = area.y0;
    for (const b of bands.filter((q) => !q.side)) {
      top -= b.legend.h + 3 * c;
      spots.push({ at: [area.x1 - c - b.legend.w, top + c], legend: b.legend });
    }
    out = { spec, w, h: tall, m, x, y, tx, ty, fit, title, titleSize, xlabel, ylabel, legend, inline, labelTall, more, spots, sideKey, under,
      banded, bar, barAt, oneRow, extra: inset?.extra ?? 0 };
    if (settled && !opened && pass > 1) break;
  }
  return out;
}

export function paint(sheet, l, x0, y0) {
  const { spec, w, h, m, x, y, tx, ty, fit } = l;
  const s = style.size;
  const small = s - 1;
  const [left, right, top, bottom] = [x0 + m.left, x0 + w - m.right, y0 + m.top, y0 + h - m.bottom];
  const sx = d3.scaleLinear(x.lim, [left, right]);
  const sy = d3.scaleLinear(y.lim, [bottom, top]);
  const g = sheet.g.append("g");
  const move = sheet.move ?? still;

  if (!spec.bare) {
    for (const [t, scale, across, valued] of [[tx, sx, false, x.valued], [ty, sy, true, y.valued]]) {
      const a = valued ? 1 : 0.45;
      for (const [at, width, alpha] of [[t.minor, 0.3, 0.7 * a], [t.major, 0.5, a]]) {
        const d = at.map((v) => (across ? `M${left},${scale(v)}H${right}` : `M${scale(v)},${bottom}V${top}`)).join("");
        const lines = g.append("path").attr("d", d || null).attr("stroke", style.rule).attr("stroke-width", width).attr("opacity", alpha);
        if (across) move.grow(lines, "X", left, 0, 0, 0.6);
        else move.grow(lines, "Y", 0, bottom, 0, 0.6);
      }
    }
  }
  const id = `june-${sheet.id}-${sheet.clips++}`;
  g.append("clipPath").attr("id", id).append("rect").attr("x", left).attr("y", top - 1).attr("width", right - left)
    .attr("height", bottom - top + 2);
  spec.marks(g.append("g").attr("clip-path", spec.unclipped ? null : `url(#${id})`), sx, sy, move);
  if (!spec.bare) {
    const axis = (d) => g.append("path").attr("d", d).attr("stroke", style.muted).attr("stroke-width", 0.6).attr("stroke-linecap", "square");
    move.grow(axis(`M${left},${bottom}V${top}`), "Y", 0, bottom, 0, 0.6);
    move.grow(axis(`M${left},${bottom}H${right}`), "X", left, 0, 0, 0.6);
  }
  spec.over?.(sheet, sx, sy, move, [...l.spots, ...(l.bar ? [{ at: l.barAt, legend: l.bar }] : [])]
    .map(({ at, legend: k }) => [x0 + at[0], y0 + at[1], x0 + at[0] + k.w, y0 + at[1] + k.h]));

  const tick = { size: small, fill: style.muted, kind: "tick" };
  fit.lines.forEach((lines, i) => {
    const at = sx(tx.major[i]);
    if (fit.turn) {
      write(sheet, lines[0], at + 0.35 * small, bottom + 3.5 + 0.6 * small, { ...tick, anchor: "end", turn: fit.turn });
      if (fit.tight) sheet.boxes.at(-1).turned = false;
    }
    else lines.forEach((t, k) => write(sheet, t, at, bottom + 3.5 + (0.75 + 1.2 * k) * small, tick));
  });
  ty.labels.forEach((t, i) => write(sheet, t, left - 3.5, sy(ty.major[i]) + 0.32 * small, { ...tick, anchor: "end" }));

  write(sheet, l.xlabel, (left + right) / 2, bottom + 3.5 + l.labelTall + 2 + 0.95 * s);
  write(sheet, l.ylabel, x0 + 0.5 * s + l.more.left + 0.8 * s, (top + bottom) / 2, { turn: -90 });
  let up = top - l.banded - 6 - 0.2 * small;
  if (l.inline) {
    const at = top - l.banded - 5 - l.inline.h;
    l.inline.paint(sheet, (left + right) / 2 - l.inline.w / 2, at);
    up = at - 6;
  }
  l.title.toReversed().forEach((t, i) => write(sheet, t, (left + right) / 2, up - 1.2 * l.titleSize * i, { size: l.titleSize }));
  if (l.legend === "direct") direct(sheet, spec.ends, sx, sy, move);
  const corners = d3.cross([0, 0.5, 1], [0, 0.5, 1], (a, b) => [x.lim[0] + a * (x.lim[1] - x.lim[0]), y.lim[0] + b * (y.lim[1] - y.lim[0])]);
  for (const { at, legend } of l.spots) {
    legend.paint(sheet, x0 + at[0], y0 + at[1], legend, corners)?.forEach?.((el) => move.fade(el, 1.2));
  }
  l.bar?.paint(sheet, x0 + l.barAt[0], y0 + l.barAt[1], move);
  if (l.sideKey) l.sideKey.paint(sheet, x0 + w - 0.5 * s - l.sideKey.w, Math.max(y0 + 7, (top + bottom - l.sideKey.h) / 2));
  if (l.under) l.under.paint(sheet, l.oneRow ? right - l.under.w : spec.map ? centred(l.under, left, right) : left, y0 + h - 5 - l.extra - l.under.h);
}

function direct(sheet, ends, sx, sy, move) {
  const size = style.size - 1;
  const at = d3.sort(ends, (e) => sy(e.y)).map((e) => ({ ...e, py: sy(e.y), ny: sy(e.y) }));
  const gap = Math.max(1.35 * size, 0.9 * size + 3.5);
  for (let k = 0; k < 200; k++) {
    let moved = false;
    for (const [a, b] of d3.pairs(at)) {
      const push = (gap - (b.ny - a.ny)) / 2;
      if (push > 0.01) [a.ny, b.ny, moved] = [a.ny - push, b.ny + push, true];
    }
    if (!moved) break;
  }
  for (const e of at) {
    const px = sx(e.x);
    const delay = lineDelay(ends.findIndex((d) => d.name === e.name)) + 0.8;
    move.pop(sheet.g.append("circle").attr("cx", px).attr("cy", e.py).attr("r", 2.3).attr("fill", e.colour), px, e.py, delay);
    if (Math.abs(e.ny - e.py) > 0.5) {
      move.fade(sheet.g.append("path").attr("d", `M${px + 4},${e.py}L${px + 8},${e.ny}`).attr("stroke", style.muted)
        .attr("stroke-width", 0.4), delay + 0.1);
    }
    move.fade(write(sheet, e.name, px + 13, e.ny + 0.32 * size, { size, anchor: "start" }), delay + 0.1, 0, 4);
  }
}

export { labelWidth };
