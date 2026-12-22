// What the documentation quotes from the d3 package: catalogues, errors and a refused save. Prints JSON.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const root = new URL("../../js/", import.meta.url);
const { chromium } = createRequire(root)("playwright-core");
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage();
await page.addScriptTag({ path: new URL("dist/june.js", root).pathname });
await page.addScriptTag({ path: new URL("test/demo.js", root).pathname });
const attempts = JSON.parse(readFileSync(0));
console.log(JSON.stringify(await page.evaluate(async (codes) => {
  const said = [];
  console.log = (text) => said.push(text);
  console.warn = () => {};
  const out = {};
  for (const what of ["charts", "legends", "fits", "papers"]) {
    june.list(what);
    out[what] = said.pop();
  }
  out.errors = codes.map((code) => {
    try {
      new Function(code)();
      return "no error";
    } catch (e) {
      return `${e.name}: ${e.message}`;
    }
  });
  june.bar(pastimes, { x: "pastime", y: "share", width: "half", title: "Favourite ways to spend a rainy afternoon" });
  out.layout = await june.save("chart.png").catch((e) => `${e.name}: ${e.message}`);
  return out;
}, attempts)));
await browser.close();
