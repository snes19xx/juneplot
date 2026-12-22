// Charts drawn in Chrome. Needs Google Chrome; run `npm run build` first.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { chromium } from "playwright-core";

const demo = new URL("demo.js", import.meta.url);
const shots = process.env.SHOTS;
let browser;
let page;
before(async () => {
  browser = await chromium.launch({ channel: "chrome" });
  page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 760, height: 900 } });
  await page.addScriptTag({ path: new URL("../node_modules/d3/dist/d3.min.js", import.meta.url).pathname });
  await page.addScriptTag({ path: new URL("../dist/june.js", import.meta.url).pathname });
  await page.addScriptTag({ path: demo.pathname });
  if (shots) mkdirSync(shots, { recursive: true });
});
after(() => browser?.close());

const SETUP = `
  const a = () => june.bar(chicks, {x: "colony", y: "mass", error: "sd", title: "By colony", ylabel: "Chick mass", unit: "kg", xlabel: null});
  const b = () => june.histogram(chicks, {x: "mass", title: "All chicks", xlabel: "Chick mass", xunit: "kg", ylabel: "Chicks"});
  const c = () => june.line(orcas, {x: "year", y: "whales", colour: "pod", title: "Orca pods", ylabel: "Whales", xlabel: null});
  const part = (keep, title, more) => june.line(orcas.filter(keep), {x: "year", y: "whales", colour: "pod", title, ylabel: "Whales",
    xlabel: null, ylim: [10, 40], ...more});
  const early = (more) => part((d) => d.year < 2000, "Before 2000", more);
  const late = (more) => part((d) => d.year >= 2000 && d.pod !== "J pod", "Since 2000", more);
`;
const draw = (code, setup = SETUP) => page.evaluate(`(() => { ${setup}
  try { const f = ${code}; document.body.replaceChildren(f); return { problems: june.check(f), w: f.june.w, h: f.june.h,
    text: [...f.querySelectorAll("text")].map((t) => t.textContent), cells: f.june.cells?.map((c) => c.l.m) };
  } catch (e) { return { error: e.name + ": " + e.message }; } })()`);

// the documentation's examples, and layouts they don't show
const show = (code) => {
  const named = code.replace(/^const (\w+) =/gm, "globalThis.$1 =");
  const last = named.lastIndexOf("\njune.");
  return `(() => { ${last < 0 ? `return ${named}` : `${named.slice(0, last)}\nreturn ${named.slice(last + 1)}`} })()`;
};
const snippets = JSON.parse(readFileSync(new URL("snippets.json", import.meta.url)));
const CLEAN = {
  ...Object.fromEntries(Object.entries(snippets).filter(([k]) => !k.startsWith("paper")).map(([k, v]) => [k, show(v)])),
  line_keybox: `june.line(orcas, {x: "year", y: "whales", colour: "pod", legend: "keybox"})`,
  bar_plate: `june.bar(feeders, {x: "season", y: "visits", colour: "time", legend: "plate"})`,
  bar_outside_h: `june.bar(pastimes, {x: "pastime", y: "share", orient: "h", barlabels: "outside"})`,
  scatter_ledger: `june.scatter(dogs, {x: "weight", y: "lifespan", colour: "height", size: "height", fit: "linear", legend: "ledger"})`,
  line_dates: `june.line(orcas.map((d) => ({...d, date: new Date(Date.UTC(d.year, 5))})), {x: "date", y: "whales", colour: "pod"})`,
  multi_ledger: `june.multipanel([june.heatmap(coffee, {x: "hour", y: "day", value: "orders"})], [june.heatmap(coffee, {x: "hour", y: "day", value: "orders"})], {legend: "ledger"})`,
  multi_plate: `june.multipanel(early(), june.histogram(lizards, {x: "temp", colour: "species", mean: true}), {legend: "plate", legend_title: ["All", "left"]})`,
};
for (const size of [9, 13]) {
  test(`every chart is clean at size ${size}`, async (t) => {
    await page.evaluate(`june.use({size: ${size}})`);
    for (const [name, code] of Object.entries(CLEAN)) {
      await t.test(name, async () => {
        const got = await draw(code, name in snippets ? "" : SETUP);
        if (shots && !got.error) await page.locator("svg").screenshot({ path: `${shots}/${name}_${size}.png` });
        assert.deepEqual(got.error ?? got.problems, []);
      });
    }
    await page.evaluate("june.use()");
  });
}

test("measured boxes match what Chrome draws", async () => {
  await draw("a()");
  const off = await page.evaluate(`(() => { const f = document.querySelector("svg"); const k = f.getBoundingClientRect();
    const s = f.june.w / k.width; const boxes = f.june.boxes.map((b) => b.x1 - b.x0 + b.y1 - b.y0);
    return [...f.querySelectorAll("text")].map((t, i) => { const r = t.getBoundingClientRect();
      const turned = /rotate\\(-90\\)/.test(t.getAttribute("transform")); const b = f.june.boxes[i];
      return Math.abs((turned ? r.height : r.width) * s - (turned ? b.y1 - b.y0 : b.x1 - b.x0)); }); })()`);
  assert.ok(Math.max(...off) < 1.5, `off by up to ${Math.max(...off)} pt`);
});

test("plot areas line up and categories keep one colour", async () => {
  const { cells } = await draw("june.multipanel(a(), b(), c())");
  assert.ok(cells.every((m) => Math.abs(m.top - cells[0].top) < 0.5 && Math.abs(m.bottom - cells[0].bottom) < 0.5));
  const cols = await page.evaluate(`(() => { ${SETUP} const m = june.multipanel(early(), late());
    return m.june.cells.map((c) => Object.fromEntries(c.l.spec.key.cmap)); })()`);
  assert.equal(cols[0]["K pod"], cols[1]["K pod"]);
  assert.equal(cols[0]["L pod"], cols[1]["L pod"]);
});

const REFUSED = {
  'june.bar(chicks, {x: "colony", y: "Mass"})': /Did you mean "mass"/,
  'june.bar(chicks, {x: "colony", y: "mass", colur: "colony"})': /Did you mean colour/,
  'june.bar(chicks, {x: "colony", y: "mass", ylim: [8, 14]})': /start at zero/,
  'june.bar(chicks, {x: "colony", y: "mass", barlabels: "left"})': /is for horizontal bars/,
  'june.bar(chicks, {x: "colony", y: "mass", error: "sd", barlabels: true})': /with error bars/,
  'june.bar(feeders, {x: "season", y: "visits", colour: "time", error: "sd"})': /only one of each.*another name/,
  'june.scatter(dogs, {x: "weight", y: "lifespan", fit: "logistic"})': /exactly two values/,
  'june.scatter(dogs, {x: "weight", y: "lifespan", colour: "height", legend: "ruler", breaks: [20, 60, 110]})': /leave breaks: out/,
  'june.heatmap(coffee, {x: "hour", y: "day", value: "orders", legend: "sigma"})': /around a centre/,
  'june.box(chicks, {x: "colony", y: "mass", colour: "mass"})': /by itself/,
  'june.dumbbell(orcas, {x: "pod", start: "year", end: "whales"})': /one row/,
  'june.use({colours: {categorical: "varsity"}})': /is a sequential palette/,
  'june.map("tracts.geojson")': /d3\.json/,
  'june.map(toronto, {colour: "densty"})': /Did you mean "density"/,
  'june.map(toronto, {colour: "density", north: "big"})': /meridian/,
  'june.map(toronto, {colour: "density", breaks: "equal"})': /quantiles/,
  'june.map(toronto, {colour: "density", legend: "sigma"})': /center:/,
  'june.map(toronto, {size: "name"})': /must hold numbers/,
  'june.map({type: "Point", coordinates: [630000, 4830000]})': /longitude and latitude/,
  'june.overlay(june.map(toronto))': /two or more/,
  'june.overlay(june.map(toronto), a())': /takes maps/,
  'june.bar([{a: "x", b: "12"}], {x: "a", y: "b"})': /autoType/,
  'june.line(orcas, {x: "year", y: "whales", colour: "pod", legend: "ledger"})': /doesn't fit this chart/,
  'june.multipanel(a(), 3)': /takes june charts/,
  'june.multipanel(june.multipanel(a()), b())': /inside another/,
  'june.multipanel(a(), b(), {legend: "inline"})': /nothing to name/,
  'june.multipanel([a()], [b()], {height: 2})': /too short/,
};
for (const [code, words] of Object.entries(REFUSED)) {
  test(`refused: ${code.slice(0, 70)}`, async () => assert.match((await draw(code)).error ?? "no error", words));
}

const ANIMATED = {
  bar: `june.bar(chicks, {x: "colony", y: "mass", error: "sd", animate: true})`,
  stacked: `june.bar(otters, {x: "region", y: "share", colour: "prey", stack: true, orient: "h", animate: true})`,
  line: `june.line(orcas, {x: "year", y: "whales", colour: "pod", legend: "direct", animate: true})`,
  histogram: `june.histogram(chicks, {x: "mass", kde: true, mean: true, animate: true})`,
  scatter: `june.scatter(dogs, {x: "weight", y: "lifespan", fit: "linear", animate: true})`,
  raincloud: `june.raincloud(lizards, {x: "species", y: "temp", animate: true})`,
  box: `june.box(chicks, {x: "colony", y: "mass", colour: "colony", animate: true})`,
  dumbbell: `june.dumbbell(arrivals, {x: "species", start: "day_1980", end: "day_2020", animate: true})`,
  heatmap: `june.heatmap(snowpack, {x: "year", y: "range", value: "change", center: 0, labels: true, animate: true})`,
  dot: `june.dot(lizards, {x: "species", y: "temp", error: "ci", animate: true})`,
  barlabels: `june.bar(feeders, {x: "season", y: "visits", colour: "time", barlabels: true, animate: true})`,
  map: `june.map(toronto, {colour: "density", rotate: -18, outline: toronto, animate: true})`,
  overlay: `june.overlay(june.map(south_america), june.map(cities, {size: "population"}), {animate: true})`,
  tracks: `june.map(hurricanes, {colour: "storm", size: "wind", base: [atlantic], animate: true})`,
  panels: `june.multipanel([a(), b()], [c()], {title: "Penguins and orcas", animate: true})`,
};
// the SVG without what only an animated chart carries, and without its serial number
const markup = () => page.evaluate(`(() => { const c = document.querySelector("svg").cloneNode(true);
  c.querySelectorAll(".june-tip").forEach((e) => e.remove());
  c.querySelectorAll("[pathLength]").forEach((e) => e.removeAttribute("pathLength"));
  return c.outerHTML.replace(/june-\\d+-/g, "june-"); })()`);
const shot = () => page.locator("svg").screenshot();
// how many colour values differ visibly (by more than 32 of 255); edge smoothing varies a little from draw to draw
const apart = (one, two) => page.evaluate(async (files) => {
  const [a, b] = await Promise.all(files.map(async (f) => {
    const img = await createImageBitmap(await (await fetch(`data:image/png;base64,${f}`)).blob());
    const pen = new OffscreenCanvas(img.width, img.height).getContext("2d");
    pen.drawImage(img, 0, 0);
    return pen.getImageData(0, 0, img.width, img.height).data;
  }));
  return a.length === b.length ? a.reduce((n, v, i) => n + (Math.abs(v - b[i]) > 32), 0) : Infinity;
}, [one.toString("base64"), two.toString("base64")]);
for (const [name, code] of Object.entries(ANIMATED)) {
  test(`animate: ${name} starts empty, moves, and ends as the still chart`, async () => {
    await draw(code.replace("animate: true", "animate: false"));
    const [stillShot, stillMarkup] = [await shot(), await markup()];
    await draw(code);
    const frames = {};
    const length = await page.evaluate(`new Promise((done) => requestAnimationFrame(() => setTimeout(() => {
      const all = document.getAnimations(); all.forEach((x) => x.pause());
      done(Math.max(...all.map((x) => x.effect.getComputedTiming().endTime))); }, 60)))`);
    assert.ok(length > 600 && length < 3000, `runs for ${length} ms`);
    for (const at of [0, 0.25, 0.5, 0.75]) {
      await page.evaluate(`document.getAnimations().forEach((x) => { x.currentTime = ${at * length}; })`);
      frames[at] = await page.locator("svg").screenshot(shots ? { path: `${shots}/move_${name}_${at * 100}.png` } : {});
    }
    assert.ok(!frames[0].equals(frames[0.5]) && !frames[0.5].equals(stillShot));
    await page.evaluate("document.getAnimations().forEach((x) => x.finish())");
    await page.waitForFunction("document.getAnimations().length === 0");
    assert.equal(await markup(), stillMarkup);
    // after an animation Chrome can take a moment to redraw the last edge pixels
    let seen = Infinity;
    for (let tries = 0; tries < 8 && seen >= 60; tries++) {
      if (tries) await page.waitForTimeout(150);
      seen = await apart(await shot(), stillShot);
    }
    assert.ok(seen < 60, `the last frame differs from the still chart in ${seen} values`);
    assert.ok(await apart(frames[0.25], stillShot) > 500);
  });
}

test("animate waits for the chart to be seen, replays, and honours reduced motion", async () => {
  await page.evaluate(`(() => { ${SETUP} const gap = Object.assign(document.createElement("div"), { style: "height: 3000px" });
    document.body.replaceChildren(gap, june.line(orcas, {x: "year", y: "whales", colour: "pod", animate: true})); })()`);
  await page.waitForTimeout(150);
  const states = () => page.evaluate("[...new Set(document.getAnimations().map((x) => x.playState))].join()");
  const held = await page.evaluate("getComputedStyle(document.querySelector('svg [pathLength]')).strokeDashoffset");
  assert.equal(parseFloat(held), 1);
  await page.evaluate("document.querySelector('svg').scrollIntoView()");
  await page.waitForFunction("document.getAnimations().some((x) => x.playState === 'running')");
  await page.waitForFunction("document.getAnimations().length === 0");
  await page.evaluate("june.replay()");
  assert.match(await states(), /running/);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await draw(ANIMATED.line);
  assert.equal(await states(), "");
  await page.emulateMedia({ reducedMotion: "no-preference" });
});

// longitude and latitude of a square of `side` metres, near Toronto
const SQUARE = `const square = (side, turned) => { const [x, y] = [-79.4, 43.7]; const dy = side / 111195 / 2;
    const dx = dy / Math.cos((y * Math.PI) / 180); const ring = [[x - dx, y - dy], [x - dx, y + dy], [x + dx, y + dy], [x + dx, y - dy], [x - dx, y - dy]];
    return { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [turned ? ring.toReversed() : ring] } }; };`;
const box = (sel) => page.locator(sel).first().boundingBox();

test("a map is true to scale and not stretched, whichever way its rings are wound", async () => {
  for (const turned of [false, true]) {
    await draw(`june.map(square(10000, ${turned}), {legend: null})`, SQUARE);
    const shape = await box('svg path[stroke-linejoin="round"]');
    assert.ok(Math.abs(shape.width / shape.height - 1) < 0.01, `${shape.width} x ${shape.height}`);
    const bar = await page.evaluate(`(() => { const r = [...document.querySelectorAll('svg rect[stroke-width="0.5"]')].map((e) => e.getBoundingClientRect());
      return { long: Math.max(...r.map((q) => q.right)) - Math.min(...r.map((q) => q.left)), label: [...document.querySelectorAll("svg text")].at(-1).textContent }; })()`);
    const metres = parseFloat(bar.label) * (bar.label.endsWith("km") ? 1000 : 1);
    assert.ok(Math.abs(bar.long / shape.width - metres / 10000) < 0.01, `${bar.label} drawn as ${bar.long} beside ${shape.width}`);
  }
});

test("rotate: turns the map anticlockwise, as in Python", async () => {
  // a line pointing east, turned by 30 degrees, points up to the right
  await draw(`june.map({ type: "LineString", coordinates: [[-79.5, 43.7], [-79.3, 43.7]] }, {rotate: 30, scalebar: false, north: false})`);
  const d = await page.evaluate(`document.querySelector('svg path[stroke-linecap="round"]').getAttribute("d")`);
  const [[x0, y0], [x1, y1]] = [d.match(/M([^L]+)/)[1], d.split("L").at(-1)].map((p) => p.split(",").map(Number));
  assert.ok(Math.abs((Math.atan2(y0 - y1, x1 - x0) * 180) / Math.PI - 30) < 1);
});

test("maps in a multipanel share one scale", async () => {
  const same = await page.evaluate(`(() => { const half = (keep) => ({ type: "FeatureCollection", features: toronto.features.filter(keep) });
    const m = june.multipanel(june.map(half((f, i) => i < 80), {colour: "density"}), june.map(half((f, i) => i >= 80), {colour: "density"}));
    const [a, b] = m.june.cells.map((c) => c.l.spec.scale.edges.join()); return a === b && june.check(m).length === 0; })()`);
  assert.equal(same, true);
});

const furniture = (code) => page.evaluate(`(() => { const c = ${code}; const cells = c.june.cells.map((q) => q.l);
  return { arrows: cells.map((l) => l.spots.filter((q) => q.legend.north).length), bars: cells.map((l) => (l.bar ? 1 : 0)), clean: june.check(c).length === 0 }; })()`);

test("panels of one place share a north arrow and a scale bar", async () => {
  const map = (more = "") => `june.map(toronto, {colour: "density", rotate: -18${more}})`;
  assert.deepEqual(await furniture(`june.multipanel(${map()}, ${map()})`), { arrows: [0, 1], bars: [1, 0], clean: true });
  assert.deepEqual(await furniture(`june.multipanel([${map()}], [${map()}])`), { arrows: [1, 0], bars: [0, 1], clean: true });
  assert.deepEqual(await furniture(`june.multipanel(${map(', north: "star"')}, june.map(italy))`), { arrows: [1, 0], bars: [1, 1], clean: true });
});

test("a base the data spread across is shown whole, a larger one is cropped", async () => {
  const [shape, whole, near] = await page.evaluate(`(() => { const of = (m) => m.june.spec.map.shape;
    const some = { type: "FeatureCollection", features: cities.features.filter((f) => f.geometry.coordinates[1] < -30) };
    return [of(june.map(south_america)), of(june.map(cities, {base: [south_america]})), of(june.map(some, {base: [south_america]}))]; })()`);
  assert.ok(Math.abs(whole / shape - 1) < 0.05, `${whole} for ${shape}`);
  assert.ok(near < 0.8 * shape);
});

test("columns named by one legend_title share a legend", async () => {
  const code = (more) => `june.multipanel(june.map(africa, {colour: "life_1990"}), june.map(africa, {colour: "life_2023"}), {legend: "classbar"${more}})`;
  assert.match((await draw(code(""))).error, /legend_title:/);
  assert.equal((await draw(code(', legend_title: "Years"'))).error, undefined);
});

test("the scale bar starts at the map's leftmost point and tucks under it", async () => {
  // two squares: one up at the left, one down at the right
  const got = await page.evaluate(`(() => { const at = (x, y) => ({ type: "Feature", properties: {}, geometry: { type: "Polygon",
      coordinates: [[[x, y], [x, y + 0.2], [x + 0.2, y + 0.2], [x + 0.2, y], [x, y]]] } });
    document.body.replaceChildren(june.map({ type: "FeatureCollection", features: [at(-79.6, 43.7), at(-79.4, 43.5)] }, { height: 4 }));
    const [a, b] = [...document.querySelectorAll('svg path[stroke-linejoin="round"]')].map((e) => e.getBoundingClientRect());
    const bar = document.querySelector('svg rect[stroke-width="0.5"]').getBoundingClientRect();
    return { off: bar.left - a.left, under: bar.top - a.bottom, above: b.bottom - bar.bottom }; })()`);
  assert.ok(Math.abs(got.off) < 2 && got.under > 0 && got.above > 0, JSON.stringify(got));
});

test("a small map gets the plain scale bar", async () => {
  for (const [more, plain] of [["", 0], [', width: "half"', 1], [', width: "half", scalebar: "hairline"', 0], [', scalebar: "plain"', 1]]) {
    assert.deepEqual((await draw(`june.map(italy, {colour: "elevation"${more}})`)).problems, []);
    assert.equal(await page.locator("svg .june-scale").count(), plain, more);
  }
});

test("a colour bar in its own row is centred, with No data to its right", async () => {
  for (const code of [`june.map(africa, {colour: "urban"})`,
    `june.multipanel(june.map(africa, {colour: "urban"}), june.map(africa, {colour: "urban"}))`]) {
    assert.deepEqual((await draw(code)).problems, []);
    const off = await page.evaluate(`(() => { const svg = document.querySelector("svg").getBoundingClientRect();
      const bar = [...document.querySelectorAll('svg rect[height="8"]')].map((e) => e.getBoundingClientRect());
      return (Math.min(...bar.map((b) => b.left)) + Math.max(...bar.map((b) => b.right))) / 2 - (svg.left + svg.right) / 2; })()`);
    assert.ok(Math.abs(off) < 3, `${off} off centre`);
  }
});

test("an inset goes under the scale bar when the corners are full", async () => {
  for (const more of ["", ", height: 6", ", legend: null"]) {
    const map = `june.map(toronto, {colour: "density", extent: [-79.48, 43.63, -79.32, 43.71], inset: toronto${more}})`;
    assert.deepEqual((await draw(map)).problems, []);
    const got = await page.evaluate(`(() => { const box = (e) => e.getBoundingClientRect(); const svg = box(document.querySelector("svg"));
      const bar = box(document.querySelector('svg rect[stroke-width="0.5"]')); const inset = box(document.querySelector('svg path[stroke-width="0.25"]'));
      return { under: inset.top - bar.bottom, left: inset.left - bar.left, inside: svg.bottom - inset.bottom }; })()`);
    assert.ok(got.under > 0 && got.under < 20 && Math.abs(got.left) < 3 && got.inside > 0, `${more} ${JSON.stringify(got)}`);
  }
});

test("a world map has a globe and no scale bar", async () => {
  for (const more of ["", ", crs: d3.geoEqualEarth()"]) {
    const got = await draw(`june.map(countries, {colour: "life"${more}})`);
    assert.deepEqual(got.problems, []);
    assert.equal(await page.locator("svg .june-globe").count(), 1);
    assert.ok(!got.text.some((t) => t.endsWith(" km")));
  }
  await draw(`june.map(africa, {colour: "urban"})`);
  assert.equal(await page.locator("svg .june-globe").count(), 0);
});

test("extent: takes a layer as well as four numbers", async () => {
  const shape = async (extent) => {
    assert.deepEqual((await draw(`june.map(cities, {base: [south_america], extent: ${extent}})`)).problems, []);
    return page.evaluate("document.querySelector('svg').june.spec.map.shape");
  };
  const whole = await shape("south_america");
  assert.ok(await shape("cities") < whole);
  assert.ok(Math.abs(await shape("[-82, -56, -34, 13]") / whole - 1) < 0.2);
});

test("a map's key moves into the corner that needs the least room", async () => {
  const got = await page.evaluate(`(() => { const c = june.map(turkey, {colour: ["elevation", "density"], title: "Turkey", scalebar: false}); document.body.replaceChildren(c);
    const paths = [...c.querySelectorAll('path[stroke-linejoin="round"]')].map((e) => e.getBoundingClientRect());
    const key = [...c.querySelectorAll("rect")].map((e) => e.getBoundingClientRect()).filter((r) => r.width > 10 && r.width < 40);
    return { problems: june.check(c), right: Math.min(...key.map((k) => k.left)) - (Math.min(...paths.map((p) => p.left)) + Math.max(...paths.map((p) => p.right))) / 2,
      strip: Math.min(...paths.map((p) => p.top)) - c.getBoundingClientRect().top }; })()`);
  assert.deepEqual(got.problems, []);
  assert.ok(got.right > 0 && got.strip < 60, JSON.stringify(got));
});
