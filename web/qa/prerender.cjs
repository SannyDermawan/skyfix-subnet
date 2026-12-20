// QA helper: run the dashboard script in jsdom and write the resulting static DOM.
// Usage: node qa/prerender.cjs dist/single.html out.html [hero=a|b]
// jsdom has no layout engine; the static HTML is then laid out by WeasyPrint (qa/render.py).
const fs = require("fs");
const { JSDOM } = require(process.env.JSDOM_PATH || "jsdom");
const [src, out, hero = "a"] = process.argv.slice(2);
const html = fs.readFileSync(src, "utf8");
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "https://skyfix.local/" + (hero === "b" ? "#hero-b" : "#hero-a"),
  beforeParse(w) {
    w.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} }); // reduced motion: static frame
    w.IntersectionObserver = class { observe() {} unobserve() {} disconnect() {} };
  },
});
setTimeout(() => {
  const d = dom.window.document;
  d.querySelectorAll("script").forEach((s) => s.remove());
  fs.writeFileSync(out, "<!doctype html>\n" + d.documentElement.outerHTML);
  console.log("prerendered", out, "hero", d.body.dataset.hero);
}, 300);
