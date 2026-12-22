const root = document.documentElement;
const reach = (selector) => [...document.querySelectorAll(selector)];

// live d3 figures: each snippet runs as written, with animate added
const kept = {};
const ranges = { range: (a, b) => Array.from({ length: b - a }, (_, i) => a + i) };

function draw(name, animate = true) {
  if (AFTER[name] && !kept[AFTER[name]]) draw(AFTER[name], false);
  const code = SNIPPETS[name].replace(/^const (\w+) =/gm, "kept.$1 =");
  const cut = code.lastIndexOf("\njune.");
  const [before, last] = cut < 0 ? ["", code] : [code.slice(0, cut), code.slice(cut + 1)];
  const lit = animate ? last.replace(/\n?\}\);\s*$/, "\n  animate: true,\n});") : last;
  june.use();
  const chart = new Function("june", "d3", "kept", `with (kept) { ${before}\nreturn ${lit} }`)(june, ranges, kept);
  june.use();
  kept[name] = true;
  return chart;
}

const near = new IntersectionObserver((entries) => entries.forEach(({ isIntersecting, target }) => {
  if (!isIntersecting) return;
  near.unobserve(target);
  target.replaceChildren(draw(target.dataset.name));
  target.style.aspectRatio = "";
}), { rootMargin: "300px" });

const ready = Promise.all(["16px 'CMU Serif'", "italic 16px Lora"].map((f) => document.fonts.load(f)));

function speak(lang, keep = true) {
  // hold the reader's place while the other language's text changes the page's length
  const anchor = !keep ? null : reach("main h2, main h3, main h4, main figure").find((e) => e.offsetParent && e.getBoundingClientRect().bottom > 0);
  const before = anchor?.getBoundingClientRect().top;
  root.dataset.lang = lang;
  reach(".switch button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.lang === lang));
  try { localStorage.setItem("juneplot-lang", lang); } catch { /* private window */ }
  if (anchor?.offsetParent) scrollBy(0, anchor.getBoundingClientRect().top - before);
  if (lang === "js") ready.then(() => reach(".live:empty").forEach((e) => near.observe(e)));
}
reach(".switch button").forEach((b) => b.addEventListener("click", () => speak(b.dataset.lang)));
speak(root.dataset.lang, false);

reach(".replay").forEach((b) => b.addEventListener("click", () => {
  const chart = b.closest("figure").querySelector("svg");
  if (chart?.june.replay) june.replay(chart);
}));

reach(".copy").forEach((b) => b.addEventListener("click", async () => {
  await navigator.clipboard.writeText(b.nextElementSibling.innerText.replace(/^(\$|>>>) /gm, ""));
  b.classList.add("done");
  setTimeout(() => b.classList.remove("done"), 1400);
}));

// contents
const nav = document.querySelector("nav");
const menu = document.querySelector(".menu");
const open = (on) => { nav.classList.toggle("open", on); menu.setAttribute("aria-expanded", on); };
menu.addEventListener("click", () => open(!nav.classList.contains("open")));
const items = reach("nav li");
items.forEach((li) => li.addEventListener("click", () => open(false)));
document.getElementById("filter").addEventListener("input", (e) => {
  const q = e.target.value.trim().toLowerCase();
  items.forEach((li) => { li.hidden = q !== "" && !li.textContent.toLowerCase().includes(q); });
});
const links = new Map(items.map((li) => [li.firstElementChild.hash.slice(1), li.firstElementChild]));
const heads = reach("main h2, main h3").filter((e) => links.has(e.id));
let here = null;
function track() {
  const now = heads.filter((e) => e.offsetParent && e.getBoundingClientRect().top < 140).at(-1);
  if (now === here) return;
  links.get(here?.id)?.classList.remove("on");
  here = now;
  const link = links.get(here?.id);
  if (!link) return;
  link.classList.add("on");
  const list = link.closest("ul");
  const [a, b] = [link.getBoundingClientRect(), list.getBoundingClientRect()];
  if (a.top < b.top || a.bottom > b.bottom - 20) list.scrollTop += a.top - b.top - b.height / 3;
}
addEventListener("scroll", () => requestAnimationFrame(track), { passive: true });
track();
