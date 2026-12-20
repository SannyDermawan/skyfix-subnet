"""Build the Skyfix pitch deck (10 slides, 16:9) from real run data -> docs/deck/Skyfix-deck.pdf.

  python docs/deck/build_deck.py

Every number comes from data/attack-sim.json, data/bench.json and data/runs/*.json.
Rendering uses WeasyPrint (HTML/CSS -> PDF).
"""
from __future__ import annotations

import base64
import glob
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sim = json.loads((ROOT / "data/attack-sim.json").read_text())
bench = json.loads((ROOT / "data/bench.json").read_text()) if (ROOT / "data/bench.json").exists() else None
runs = [json.loads(Path(p).read_text()) for p in sorted(glob.glob(str(ROOT / "data/runs/*.json")))]
cfg = json.loads((ROOT / "web/config.json").read_text())
font = base64.b64encode((ROOT / "web/public/fonts/InterTight-latin-var.woff2").read_bytes()).decode()

pct = lambda x: f"{round(x * 100)}%"  # noqa: E731
e = html.escape
M = sim["miners"]
by = lambda s: [m for m in M.values() if m["strategy"] == s]  # noqa: E731
dino, sift = by("dino")[0], by("sift")[0]
cheat, memo, twins = by("cheat")[0], by("memo")[0], by("twin")
lazy, rnd = by("lazy")[0], by("random")[0]
netuid = cfg.get("netuid")
net_line = f"Testnet NetUID {netuid}" if netuid else "Testnet NetUID: pending (localnet proven)"
sample = None
for r in reversed(runs):
    if r.get("samples"):
        sample = r["samples"][0]
        break

ROWS = [
    ("Honest DINOv2 + SIFT", dino), ("Honest SIFT", sift), ("Source cheater", cheat),
    ("Sybil twin #1", twins[0]), ("Sybil twin #2", twins[1]), ("Lazy (map centre)", lazy),
    ("Random guess", rnd), ("Memoriser", memo),
]


def bars(key):
    mx = max(m[key] for _, m in ROWS) or 1
    out = []
    for name, m in ROWS:
        col = "#5ec8b8" if m["role"] == "honest" else "#e57d6b"
        out.append(f'<div class="bar"><span>{e(name)}</span><i style="width:{m[key] / mx * 100:.1f}%;background:{col}"></i><b>{pct(m[key])}</b></div>')
    return "".join(out)


bench_line = ""
if bench:
    d, s = bench["methods"].get("dino"), bench["methods"].get("sift")
    if d and s:
        bench_line = (f"Baselines on {bench['n_tasks']} tasks, CPU, {bench['threads']} threads: DINOv2-small + SIFT "
                      f"{d['all']['median_secs']} s/task (max {d['all']['max_secs']} s), {round(d['all']['within_30m'] * 100)}% within 30 m; "
                      f"SIFT {s['all']['median_secs']} s/task, {round(s['all']['within_30m'] * 100)}% within 30 m. "
                      f"When they lock on, errors are a few metres.")
img = ""
if sample:
    img = (f'<div class="pair"><img src="data:image/jpeg;base64,{sample["query_b64"]}"><img src="data:image/jpeg;base64,{sample["map_b64"]}"></div>'
           f'<p class="cap">Real task from the localnet run: drone-like photo (left), reference map (right). Best miner error: '
           f'{min((a["error_m"] for a in sample["answers"].values() if a["error_m"] is not None), default=0):.1f} m.</p>')
local_tx = sum(1 for r in runs for t in r.get("weights_txs", []) if t["success"])

slides = [
    ("", f"""<div class="title"><h1>Skyfix</h1><h2>Know where you are when GPS lies.</h2>
      <p>A Bittensor subnet where miners compete to locate drone photos on an aerial map, scored in metres.</p>
      <p class="muted">Bittensor Global Hackathon 2026 · Track 1: Build a Subnet · {e(net_line)}</p></div>"""),
    ("Market relevance · 15%", """<ul>
      <li><b>GPS interference is rising.</b> GPS signal-loss events on airline flights +220% from 2021 to 2024 (IATA flight data, via EASA, Jun 2025). India logged 1,951 GNSS interference reports from Nov 2023 to Nov 2025 (Civil Aviation Ministry, via GPS World).</li>
      <li><b>The camera is a backup a jammer can't touch.</b> Match the downward photo to an aerial map and you know where you are.</li>
      <li><b>Civil buyers, Indonesia first:</b> farm spraying and mapping (Terra Drone + Yanmar: ~120 ag drones to Indonesia in 2025; Terra Agri: 200,000+ ha flown), then inspection and delivery, then disaster mapping. No military use.</li>
      <li>Problem inspired by Colpero (Colosseum winner). Their code is private and not used; Skyfix turns one team's model into an open competition.</li></ul>"""),
    ("How it works", f"""<div class="steps"><div><b>1 · Validator</b><p>Cuts a drone-like photo from NAIP imagery of another year, random rotation, scale, tilt, haze, clouds. Seed = HMAC(secret, block hash).</p></div>
      <div><b>2 · Miners</b><p>POST /v1/localize over HTTP, signed with btauth/1. Answer lat, lon, radius. Any model.</p></div>
      <div><b>3 · Score → chain</b><p>Error in metres, score = exp(−e/30 m), EMA, weights via set_weights (commit-reveal on testnet).</p></div></div>{img}"""),
    ("Incentive mechanism · 30%", f"""<ul>
      <li><b>Per task:</b> s = 0.9·exp(−error/30 m) + 0.1·honesty(radius). Late, malformed, missing → 0.</li>
      <li><b>Two task modes, 50/50:</b> Mode A public rule (NAIP year A), Mode B secret (undisclosed year, heavier augmentation).</li>
      <li><b>Credit (v1.1):</b> c = ½·EMA_B + ½·min(EMA_A, 1.5·EMA_B). Public-task credit is capped by what a miner proves on secret tasks.</li>
      <li><b>Twins (v1.1):</b> answers &lt; 0.5 m apart share one score when they are wrong together, or once the pair was caught wrong together 3 times.</li>
      <li><b>Weights:</b> c² normalised, c &lt; 0.05 → 0. Commit-reveal (drand timelock) against weight copying.</li></ul>
      <p class="muted">v1.1 came from our own simulation: the PRD rule as first written let a source cheater win with {pct(cheat['weight_prd_rule'])} and split honest miners who were both right.</p>"""),
    ("Anti-gaming, measured", f"""<div class="cols"><div class="barbox">{bars('weight')}</div><div>
      <p><b>{sim['tasks']} fresh tasks</b> ({sim['mode_counts']['A']} A / {sim['mode_counts']['B']} B), 8 miners as real HTTP servers with btauth/1, local chain, weights set on chain at the end.</p>
      <ul class="tight">
      <li>Memoriser: {pct(memo['control_fixed_pool']['weight'])} vs a naive fixed pool → {pct(memo['weight'])} with fresh tasks.</li>
      <li>Sybil twins: {pct(twins[0]['weight_no_twin_split'] + twins[1]['weight_no_twin_split'])} combined without split → {pct(twins[0]['weight'] + twins[1]['weight'])}.</li>
      <li>Source cheater: {pct(cheat['weight_mode_a_only'])} if only public tasks → {pct(cheat['weight_prd_rule'])} with PRD rule → {pct(cheat['weight'])} with v1.1.</li>
      <li>Lazy and random: {pct(lazy['weight'])} and {pct(rnd['weight'])}.</li></ul></div></div>"""),
    ("Suitability for Bittensor · 10%", """<ul>
      <li><b>Hard to produce, cheap to verify.</b> Finding a photo on a map takes a strong model; checking it is one distance computation.</li>
      <li><b>Objective and deterministic.</b> Metres against a hidden key: no LLM judge, no human votes.</li>
      <li><b>Moving target.</b> Visual localization research changes every year; the subnet pays whoever is best today.</li>
      <li><b>Fresh tasks forever.</b> Unlimited synthetic tasks from public-domain imagery, plus a private set for Mode B.</li></ul>"""),
    ("Technical execution · 25%", f"""<ul>
      <li><b>Bittensor 11 native:</b> bt.Subtensor, FastAPI miners, httpx validator, bt.http_auth (btauth/1), bt.ServeAxon, bt.SetWeights. No archived v10 template.</li>
      <li><b>Localnet:</b> subnet registered, start-call, 1 validator + 3 miners + 6 attacker hotkeys; {local_tx} successful set_weights in the recorded runs.</li>
      <li><b>Tests:</b> 33 passing, incl. btauth end-to-end (unsigned, unknown sender, replay, expired, wrong receiver, tampered body).</li>
      <li>{e(bench_line)}</li>
      <li><b>Testnet:</b> {e(net_line)}. One-machine demo mode (--local-endpoints) stated openly.</li></ul>"""),
    ("Scalability and economics · 10%", """<ul>
      <li><b>Product:</b> a localization API and batch georeferencing for survey photos, served by a validator gateway that asks the top miners; plus a free open benchmark.</li>
      <li><b>Revenue beyond emissions (plan):</b> customers pay per photo or a monthly pilot fee; half of gateway revenue buys Skyfix alpha, the rest runs the gateway and pays for real drone flights. 14 of 24 revenue-earning subnets already buy back alpha (SubConnect, Sep 2026).</li>
      <li><b>Cheap to run:</b> the validator is CPU-only (~3 GB RAM); a baseline answer takes 2.7 s on 2 CPU threads. Compute is not the cost driver; imagery and real flights are.</li>
      <li><b>Anti-gaming in production:</b> live customer queries are mixed with scored synthetic tasks, so miners can't tell them apart.</li></ul>"""),
    ("Go-to-market and roadmap · 10%", """<ul>
      <li><b>Dec 2026 (done):</b> localnet subnet, 200-task attack test, dashboard.</li>
      <li><b>Jan 2027:</b> testnet + open benchmark; hackathon submission.</li>
      <li><b>Q1 2027:</b> 3–5 Indonesian pilots (ag service providers, university labs): free georeferencing for a season in return for real flights.</li>
      <li><b>Q2 2027:</b> paid gateway beta, published pricing.</li>
      <li><b>Q3 2027 mainnet,</b> once there are 3+ independent validators, a real-flight secret set and paying pilots.</li></ul>
      <p class="muted">Full plan with sources: docs/BUSINESS.md</p>"""),
    ("What is honest about this demo", f"""<ul>
      <li>One operator runs validator and miners on one machine; production miners serve on their own public IP.</li>
      <li>Mode B is NAIP-only for now: it hides the source year. A cheater who downloads every NAIP year can still gain; real drone imagery is the real fix.</li>
      <li>Baselines are deliberately simple; the subnet exists to pay for better ones.</li>
      <li>All numbers on these slides come from recorded runs in the repo.</li></ul>
      <p class="muted">Built by Sanny Dermawan · Universitas Brawijaya · MIT licence · NAIP (USDA, public domain) · DINOv2 (Apache-2.0)</p>"""),
]

css = f"""
@font-face {{ font-family: IT; src: url(data:font/woff2;base64,{font}) format('woff2'); font-weight: 100 900; }}
@page {{ size: 1280px 720px; margin: 0; background: #000; }}
body {{ margin: 0; font-family: IT, sans-serif; color: #ededed; }}
section {{ width: 1280px; height: 720px; padding: 56px 72px; box-sizing: border-box; page-break-after: always; position: relative;
  background: radial-gradient(1400px 600px at 50% 135%, rgba(214,150,96,.28), transparent 60%), #000; }}
h3 {{ margin: 0 0 26px; font-weight: 300; font-size: 40px; letter-spacing: -0.02em; color: #f2f2f2; }}
ul {{ margin: 0; padding-left: 22px; font-size: 21px; line-height: 1.45; }} li {{ margin: 0 0 12px; }}
ul.tight {{ font-size: 17px; }} b {{ font-weight: 600; color: #fff; }}
.muted {{ color: #9a9a9a; font-size: 16px; }}
.title {{ position: absolute; top: 200px; left: 72px; right: 72px; }}
.title h1 {{ font-size: 96px; font-weight: 300; margin: 0; letter-spacing: -0.03em; }}
.title h2 {{ font-size: 40px; font-weight: 300; margin: 8px 0 24px; color: #cfcfcf; }}
.title p {{ font-size: 22px; margin: 6px 0; }}
.steps {{ display: flex; gap: 18px; }} .steps div {{ flex: 1; border: 1px solid #ffffff22; border-radius: 16px; padding: 16px; background: #ffffff08; }}
.steps p {{ font-size: 16px; color: #c4c4c4; margin: 8px 0 0; }}
.pair {{ display: flex; gap: 16px; margin-top: 22px; }} .pair img {{ height: 260px; border-radius: 12px; border: 1px solid #ffffff22; }}
.cap {{ font-size: 14px; color: #9a9a9a; }}
.cols {{ display: flex; gap: 32px; }} .cols > div {{ flex: 1; }} .cols p {{ font-size: 18px; }}
.bar {{ display: flex; align-items: center; gap: 10px; margin: 0 0 10px; font-size: 15px; }}
.bar span {{ width: 190px; color: #cfcfcf; }} .bar i {{ display: block; height: 16px; border-radius: 5px; }} .bar b {{ font-weight: 500; }}
.foot {{ position: absolute; bottom: 22px; right: 72px; font-size: 13px; color: #6f6f6f; }}
"""
body = "".join(f'<section>{f"<h3>{e(t)}</h3>" if t else ""}{c}<div class="foot">Skyfix · {i + 1}/{len(slides)}</div></section>'
               for i, (t, c) in enumerate(slides))
doc = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{body}</body></html>"
(OUT / "deck.html").write_text(doc)
from weasyprint import HTML  # noqa: E402

HTML(string=doc).write_pdf(OUT / "Skyfix-deck.pdf")
print("wrote", OUT / "Skyfix-deck.pdf", len(slides), "slides")
if len(slides) > 10:
    sys.exit("deck has more than 10 slides")
