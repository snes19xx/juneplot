// The style set by june.use, colours, and text that remembers its box.
import * as d3 from "d3";
import { bivGrid, divRamp, ramp } from "./colour.mjs";
import { JuneError } from "./numbers.mjs";
import PALETTES from "./palettes.mjs";

export { PALETTES };
export const PAPER = { white: "#ffffff", cream: "#fdfbf7", dark: "#1b1916" };
export const SERIF = "'CMU Serif', 'New Computer Modern', 'DejaVu Serif', serif";
export const ITALIC = "Lora, 'DejaVu Serif', serif";
const KINDS = ["categorical", "sequential", "diverging", "bivariate"];
const DEFAULTS = { categorical: "convocation", sequential: "varsity", diverging: "senate", bivariate: "sage_mulberry" };

export const style = {};

export function setStyle(o) {
  const paper = o.paper ?? "white";
  const dark = paper === "dark";
  const size = Number(o.size ?? 9);
  if (!(size > 0)) throw new JuneError(`size: ${o.size}: give the text size in points, for example size: 10`);
  const colours = { ...DEFAULTS };
  for (const [kind, id] of Object.entries(o.colours ?? o.colors ?? {})) {
    if (!KINDS.includes(kind)) throw new JuneError(`colours: unknown kind "${kind}"; use ${KINDS.join(", ")}`);
    if (!id) continue;
    findPalette(id, kind);
    colours[kind] = id;
  }
  Object.assign(style, { size, dpi: o.dpi ?? 600, colours, paper: PAPER[paper] ?? paper,
    ink: dark ? "#ece6da" : "#151516", muted: dark ? "#a39c8f" : "#5a6477", rule: dark ? "#3a362f" : "#ddd6ca" });
}

// palettes

const POOL = [...KINDS.flatMap((kind) => PALETTES[kind].map((p) => ({ ...p, kind }))),
  ...PALETTES.themes.flatMap((t) => KINDS.slice(0, 3).flatMap((kind) => t[kind].map((p) => ({ ...p, kind }))))];

export function findPalette(id, kind = null) {
  const p = POOL.find((q) => q.id === id);
  if (!p) throw new JuneError(`no palette "${id}". See june.list("colours")`);
  if (kind && p.kind !== kind) throw new JuneError(`"${id}" is a ${p.kind} palette, not ${kind}. See june.list("colours", "${kind}")`);
  return p;
}

export function paletteRows(kind) {
  if (kind && !KINDS.includes(kind)) throw new JuneError(`unknown kind "${kind}"; use ${KINDS.join(", ")}`);
  return Object.fromEntries(POOL.filter((p) => !kind || p.kind === kind).map((p) => [p.id,
    `${p.kind}: ${p.name}${style.colours[p.kind] === p.id ? "  (default)" : ""}`]));
}

/** Hex colours of any palette: categorical in order, ramps sampled to n classes. */
export function colours(id, n) {
  const p = findPalette(id);
  if (p.kind === "categorical") return p.colors.slice(0, n);
  if (p.kind === "bivariate") return bivGrid(p.corners, n ?? 3).flat();
  const k = p.fixed ?? n ?? 7;
  return p.kind === "diverging" ? divRamp(p.anchors, k) : ramp(p.anchors, k);
}

/** One colour per name: a palette id, an array of colours, or an object pinning names to colours. The default palette
 *  starts after its first `used` colours, and goes round when it runs out. */
export function pick(names, palette, used = 0) {
  if (palette && typeof palette === "object" && !Array.isArray(palette)) {
    const rest = colours(style.colours.categorical).filter((c) => !Object.values(palette).includes(c));
    let i = 0;
    return new Map(names.map((n) => [n, palette[n] ?? rest[i++ % rest.length]]));
  }
  const id = palette ?? style.colours.categorical;
  const cols = Array.isArray(palette) ? palette : colours(id, findPalette(id).kind === "categorical" ? undefined : Math.max(3, names.length));
  if (names.length > cols.length) {
    throw new JuneError(`${names.length} groups but the palette has ${cols.length} colours; `
      + "group fewer categories, or pass palette: with more colours");
  }
  const from = palette == null ? used : 0;
  return new Map(names.map((n, i) => [n, cols[(from + i) % cols.length]]));
}

/** The 3 x 3 colours of two variables, rows from low to high. */
export const bivariate = (id) => bivGrid(findPalette(id, "bivariate").corners, 3);

export function rampId(palette, kind) {
  if (palette == null) return style.colours[kind];
  if (typeof palette !== "string") throw new JuneError(`palette: must be a ${kind} palette id here, for example "${style.colours[kind]}"`);
  return findPalette(palette, kind).id;
}

/** Dark or white text, whichever reads on a colour. */
export const textOn = (colour) => {
  const { r, g, b } = d3.rgb(colour);
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.55 ? "#151516" : "#ffffff";
};

// text

let pen;
export function textWidth(text, size, italic) {
  pen ??= document.createElement("canvas").getContext("2d");
  pen.font = `${italic ? "italic " : ""}100px ${italic ? ITALIC : SERIF}`;
  return (pen.measureText(text).width * size) / 100;
}

// "Chick mass, kg" with the unit in italics
export const parts = (label) => {
  if (!Array.isArray(label)) return label ? [[String(label), false]] : [];
  const [text, unit] = label;
  return [...(text ? [[unit ? `${text}, ` : String(text), false]] : []), ...(unit ? [[String(unit), true]] : [])];
};
export const labelWidth = (label, size, italic) => d3.sum(parts(label), ([t, slant]) => textWidth(t, size, italic || slant));

export function wrapped(text, width, size) {
  const lines = [];
  for (const word of text.split(" ")) {
    if (lines.length && textWidth(`${lines.at(-1)} ${word}`, size) <= width) lines.push(`${lines.pop()} ${word}`);
    else lines.push(word);
  }
  return lines;
}

/** Draw text and note its box for the layout check. label is a string or [text, unit]. */
export function write(sheet, label, x, y, { size = style.size, fill = style.ink, anchor = "middle", turn = 0, kind = "text",
  italic = false } = {}) {
  const bits = parts(label).map(([t, slant]) => [t, italic || slant]);
  const text = bits.map(([t]) => t).join("");
  if (!text) return null;
  const el = sheet.g.append("text").attr("font-size", size).attr("fill", fill).attr("text-anchor", anchor)
    .attr("transform", `translate(${x},${y})${turn ? `rotate(${turn})` : ""}`);
  bits.forEach(([t, slant]) => el.append("tspan").attr("font-family", slant ? ITALIC : null)
    .attr("font-style", slant ? "italic" : null).attr("xml:space", "preserve").text(t));
  const w = d3.sum(bits, ([t, slant]) => textWidth(t, size, slant));
  const x0 = -w * { start: 0, middle: 0.5, end: 1 }[anchor];
  const [cos, sin] = [Math.cos((turn * Math.PI) / 180), Math.sin((turn * Math.PI) / 180)];
  const corners = d3.cross([x0, x0 + w], [-0.7 * size, 0.2 * size], (a, b) => [a * cos - b * sin, a * sin + b * cos]);
  const [[left, right], [top, bottom]] = [0, 1].map((k) => d3.extent(corners, (c) => c[k]));
  sheet.boxes.push({ text, kind, turned: turn % 90 !== 0, x0: x + left, x1: x + right, y0: y + top, y1: y + bottom });
  return el;
}
