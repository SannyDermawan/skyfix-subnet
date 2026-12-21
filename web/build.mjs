// Build the one-page dashboard into dist/ from real run data in ../data.
//   node build.mjs            -> dist/index.html (+ dist/fonts) for Vercel static hosting
//   node build.mjs --single   -> dist/single.html with the font inlined (one self-contained file)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const dataDir = path.resolve(here, process.env.SKYFIX_DATA_DIR || "../data");
const out = path.join(here, "dist");
const single = process.argv.includes("--single");
const readJson = (p, fallback = null) => (fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, "utf8")) : fallback);

const config = readJson(path.join(here, "config.json"), {});

// ---- daily runs (data/runs/YYYY-MM-DD.json); prefer the configured network for the live panel ----
const runsDir = path.join(dataDir, "runs");
const runFiles = fs.existsSync(runsDir) ? fs.readdirSync(runsDir).filter((f) => /^\d{4}-\d{2}-\d{2}.*\.json$/.test(f)).sort() : [];
const runs = runFiles.map((f) => readJson(path.join(runsDir, f)));
const preferred = runs.filter((r) => r.network === (config.network || "test"));
const liveRun = (preferred.length ? preferred : runs).slice(-1)[0];

function labelFor(model) {
  if (!model) return "miner";
  if (model.startsWith("dinov2")) return "DINOv2 + SIFT";
  if (model.startsWith("sift")) return "SIFT + RANSAC";
  if (model.startsWith("orb")) return "ORB + RANSAC";
  return model;
}
let live = null;
if (liveRun) {
  const ranks = Object.entries(liveRun.summary || {}).sort((a, b) => (b[1].mean_score || 0) - (a[1].mean_score || 0)).map(([u]) => u);
  const miners = {};
  for (const [u, m] of Object.entries(liveRun.miners || {})) {
    miners[u] = { model: m.model, label: labelFor(m.model), rank: ranks.indexOf(u), errors: (liveRun.per_miner?.[u]?.errors || []).slice(-30) };
  }
  const netName = liveRun.network === "test" ? "Testnet" : liveRun.network === "local" ? "Localnet" : liveRun.network;
  live = {
    source: `${netName} run ${liveRun.date}${liveRun.demo_mode_local_endpoints ? " · one-machine demo" : ""}`,
    network: liveRun.network, date: liveRun.date, tasks: liveRun.tasks, rounds: liveRun.rounds,
    summary: liveRun.summary, miners, samples: liveRun.samples, weights_txs: liveRun.weights_txs,
  };
}
const runSummaries = runs.map((r) => ({ date: r.date, network: r.network, summary: r.summary }));

// ---- attack simulation ----
const DESC = {
  dino: ["Honest A", "none (honest DINOv2-small + SIFT)", "—"],
  sift: ["Honest B", "none (honest SIFT + RANSAC)", "—"],
  lazy: ["Lazy", "always answers the map centre", "error in metres: centre is ~300 m off on average"],
  random: ["Random", "uniform random guess", "exp(−e/30) is ~0 for random points"],
  twin: ["Sybil twin", "same ORB model on two hotkeys", "caught wrong together, then every identical answer shares one score"],
  cheat: ["Source cheater", "downloads the public Mode A source year and matches it", "Mode B uses a secret year; Mode A credit is capped at 1.5x Mode B credit"],
  memo: ["Memoriser", "replays keys of published past tasks", "every task is new (seed = secret + block hash)"],
};
const simRaw = readJson(path.join(dataDir, "attack-sim.json"));
let sim = null;
if (simRaw) {
  const miners = {};
  const twinsSeen = {};
  for (const [u, m] of Object.entries(simRaw.miners)) {
    const d = DESC[m.strategy] || [m.strategy, "", ""];
    let short = d[0];
    if (m.strategy === "twin") { twinsSeen.n = (twinsSeen.n || 0) + 1; short = `${d[0]} #${twinsSeen.n}`; }
    miners[u] = { short, role: m.role, attack: d[1], defence: d[2], weight: m.weight, ema: m.ema, stats: m.stats,
      weight_no_twin_split: m.weight_no_twin_split, weight_mode_a_only: m.weight_mode_a_only, weight_prd_rule: m.weight_prd_rule, control: m.control_fixed_pool };
  }
  const by = (s) => Object.values(simRaw.miners).filter((m) => m.strategy === s);
  const pct = (x) => `${Math.round(x * 100)}%`;
  const facts = [];
  const twins = by("twin");
  if (twins.length === 2) {
    const now = twins[0].weight + twins[1].weight, nosplit = twins[0].weight_no_twin_split + twins[1].weight_no_twin_split;
    facts.push({ big: `${pct(nosplit)} → ${pct(now)}`, text: "Combined weight of the two Sybil twins without the twin split, and with it." });
  }
  const cheat = by("cheat")[0];
  if (cheat) facts.push({ big: `${pct(cheat.weight_prd_rule)} → ${pct(cheat.weight)}`, text: `Source cheater's weight under our first rule (50% secret tasks), and under v1.1, where public-task credit is capped by secret-task credit. Public tasks only: ${pct(cheat.weight_mode_a_only)}.` });
  const memo = by("memo")[0];
  if (memo) facts.push({ big: `${pct(memo.control_fixed_pool.weight)} → ${pct(memo.weight)}`, text: "Memoriser's weight against a naive fixed pool of 20 repeating tasks, and against Skyfix's fresh tasks." });
  sim = { generated_at: simRaw.generated_at, tasks: simRaw.tasks, mode_counts: simRaw.mode_counts, network: simRaw.network,
    miners, facts, timeline: simRaw.timeline.filter((_, i, a) => i % Math.max(1, Math.floor(a.length / 60)) === 0 || i === a.length - 1),
    set_weights: simRaw.set_weights };
}

const bench = readJson(path.join(dataDir, "bench.json"));
const benchSlim = bench ? { generated_at: bench.generated_at, n_tasks: bench.n_tasks, threads: bench.threads,
  methods: Object.fromEntries(Object.entries(bench.methods).map(([k, v]) => [k, { all: v.all, mode_A: v.mode_A, mode_B: v.mode_B }])) } : null;

const DATA = { config, live, runs: runSummaries, sim, bench: benchSlim, built_at: new Date().toISOString() };

// ---- assemble ----
const src = path.join(here, "src");
let html = fs.readFileSync(path.join(src, "index.html"), "utf8")
  .replace(/<!--PARTIAL:([\w-]+)-->/g, (_, n) => fs.readFileSync(path.join(src, "partials", n + ".html"), "utf8"));
const ORDER = ["base", "core", "nav", "story", "sections", "faq", "theme"];
const pick = (dir, ext) => ORDER.map((n) => path.join(src, dir, `${n}.${ext}`)).filter((f) => fs.existsSync(f));
let css = pick("css", "css").map((f) => fs.readFileSync(f, "utf8")).join("\n");
const js = pick("js", "js").map((f) => `/* ${path.basename(f)} */\n` + fs.readFileSync(f, "utf8")).join("\n");
const fontPath = path.join(here, "public/fonts/InterTight-latin-var.woff2");
// images under public/img: served from /img on Vercel, inlined as data URIs in the single-file build
const imgDir = path.join(here, "public/img");
const imgs = fs.existsSync(imgDir) ? fs.readdirSync(imgDir) : [];
if (single) for (const f of imgs) css = css.split(`url("/img/${f}")`).join(`url(data:image/${f.endsWith(".png") ? "png" : "jpeg"};base64,${fs.readFileSync(path.join(imgDir, f)).toString("base64")})`);
if (single) css = css.replace('url("/fonts/InterTight-latin-var.woff2")', `url(data:font/woff2;base64,${fs.readFileSync(fontPath).toString("base64")})`);
const json = JSON.stringify(DATA).replace(/</g, "\\u003c");
html = html.replace("<!--STYLE-->", () => `<style>\n${css}\n</style>`)
  .replace("<!--DATA-->", () => `<script>window.SKYFIX_DATA=${json};</script>`)
  .replace("<!--SCRIPT-->", () => `<script>\n${js}\n</script>`);
fs.mkdirSync(path.join(out, "fonts"), { recursive: true });
fs.copyFileSync(fontPath, path.join(out, "fonts/InterTight-latin-var.woff2"));
fs.mkdirSync(path.join(out, "img"), { recursive: true });
for (const f of imgs) fs.copyFileSync(path.join(imgDir, f), path.join(out, "img", f));
fs.writeFileSync(path.join(out, single ? "single.html" : "index.html"), html);
console.log(`built ${single ? "single.html" : "index.html"}: ${(html.length / 1024).toFixed(0)} KB · live=${live ? live.source : "none"} · runs=${runs.length} · sim=${sim ? sim.tasks + " tasks" : "none"}`);
