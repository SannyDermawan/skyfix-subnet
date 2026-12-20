/* Skyfix lower sections: #anti (attack race), #play (mini game), #board (live miners), #docs (business).
   Every number shown is read from window.SKYFIX_DATA (via window.SKY). */
(function () {
  "use strict";
  const S = window.SKY;
  if (!S) return;
  const { D, $, fmtM, esc, hav, onView, reduce } = S;
  const qa = (s, r = document) => Array.from(r.querySelectorAll(s));
  const NS = "http://www.w3.org/2000/svg";
  const fine = matchMedia("(pointer: fine)").matches;

  // ---------- helpers ----------
  const ease = (k) => 1 - Math.pow(1 - k, 3);
  /** Tween a number shown in el from -> to. */
  function tween(el, from, to, fmt, ms = 900) {
    if (!el) return;
    if (el._raf) cancelAnimationFrame(el._raf);
    if (reduce || ms <= 0) { el.textContent = fmt(to); el._v = to; return; }
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / ms), v = from + (to - from) * ease(k);
      el.textContent = fmt(v); el._v = v;
      if (k < 1) el._raf = requestAnimationFrame(step);
    };
    el._raf = requestAnimationFrame(step);
  }
  const pctW = (v) => (v >= 9.95 || v <= 0.05 ? Math.round(v) : v.toFixed(1)) + "%"; // v in 0..100
  function svg(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  /** Fade-up for elements created at runtime (core.js wires .reveal only for elements present at load). */
  function reveal(nodes, step = 90) {
    nodes.forEach((n, i) => {
      n.classList.add("reveal");
      n.style.transitionDelay = Math.min(i, 6) * step + "ms";
      onView(n, () => n.classList.add("in"));
    });
  }
  function tilt(n) {
    if (reduce || !fine) return;
    n.classList.add("tilt");
    n.addEventListener("pointermove", (e) => {
      const b = n.getBoundingClientRect(), x = (e.clientX - b.left) / b.width - 0.5, y = (e.clientY - b.top) / b.height - 0.5;
      n.style.transitionDelay = "0ms";
      n.style.transform = `perspective(900px) rotateX(${(-y * 5).toFixed(2)}deg) rotateY(${(x * 7).toFixed(2)}deg) translateY(-2px)`;
    });
    n.addEventListener("pointerleave", () => { n.style.transform = ""; });
  }
  const areaName = (a) => String(a || "").split("_").map((w, i, arr) => (i === arr.length - 1 && w.length === 2 ? w.toUpperCase() : w[0].toUpperCase() + w.slice(1))).join(" ").replace(/ ([A-Z]{2})$/, ", $1");

  const ICON = {
    honest: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5"/><path d="M12 1v4M12 19v4M1 12h4M19 12h4"/></svg>',
    cheat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><rect x="3" y="7" width="12" height="13" rx="2"/><path d="M8 4h10a2 2 0 012 2v11"/><path d="M6 15l3-3 2 2 2-2" stroke-linecap="round"/></svg>',
    twin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="8" cy="9" r="3"/><circle cx="16" cy="9" r="3"/><path d="M3 19c.6-3 2.6-5 5-5s4.4 2 5 5M11 19c.6-3 2.6-5 5-5s4.4 2 5 5"/></svg>',
    random: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="9" cy="9" r="1.2" fill="currentColor"/><circle cx="15" cy="15" r="1.2" fill="currentColor"/><circle cx="15" cy="9" r="1.2" fill="currentColor"/><circle cx="9" cy="15" r="1.2" fill="currentColor"/></svg>',
    memo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M5 4h11l3 3v13H5z"/><path d="M8 10h8M8 14h8M8 18h5" stroke-linecap="round"/></svg>',
    lazy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 6h6l-6 7h6M14 12h5l-5 6h5"/></svg>',
  };
  /** Plain-words label for a simulated miner, from its data `short` name. */
  function kindOf(m) {
    const s = (m.short || "").toLowerCase();
    if (s.startsWith("honest a")) return { k: "honest", name: "Honest miner A", sub: "Real AI model · DINOv2 + SIFT", c: "var(--m1)" };
    if (s.startsWith("honest b")) return { k: "honest", name: "Honest miner B", sub: "Real AI model · SIFT", c: "var(--m3)" };
    if (s.startsWith("source")) return { k: "cheat", name: "Copies a public map", sub: "Cheater: matches the public source photos", c: "var(--m4)" };
    if (s.startsWith("sybil")) return { k: "twin", name: "Sybil twin " + (s.match(/#\d+/) || [""])[0], sub: "Cheater: one model on two accounts", c: "var(--m2)" };
    if (s.startsWith("random")) return { k: "random", name: "Guesses randomly", sub: "Cheater: random point on the map", c: "#8c8c8c" };
    if (s.startsWith("memo")) return { k: "memo", name: "Memorises answers", sub: "Cheater: replays old answer keys", c: "#8c8c8c" };
    if (s.startsWith("lazy")) return { k: "lazy", name: "Does nothing", sub: "Cheater: always answers the map centre", c: "#8c8c8c" };
    return { k: m.role === "honest" ? "honest" : "random", name: m.short, sub: m.attack || "", c: "#8c8c8c" };
  }

  // =====================================================================
  // 1. #anti — race bars
  // =====================================================================
  (function anti() {
    const sim = D.sim;
    const race = $("#race");
    if (!race) return;
    if (!sim || !sim.miners) { race.innerHTML = '<p class="muted">No simulation data in this build.</p>'; return; }
    const list = Object.entries(sim.miners).map(([uid, m]) => ({ uid, m, ...kindOf(m), honest: m.role === "honest" }));
    const attackers = list.filter((x) => !x.honest);
    const kinds = new Set(attackers.map((x) => x.k)).size;
    $("#antiLead").textContent = `We attacked our own subnet with ${attackers.length} cheating miners (${kinds} kinds of attack), on ${sim.tasks} real tasks. Here's who got paid.`;

    const RULE = { old: "weight_prd_rule", new: "weight" };
    const maxW = Math.max(...list.flatMap((x) => [x.m.weight || 0, x.m.weight_prd_rule || 0]));
    const scaleMax = Math.min(1, maxW * 1.06);

    race.innerHTML = "";
    list.forEach((x) => {
      const r = document.createElement("div");
      r.className = "rrow " + (x.honest ? "honest" : "attacker");
      r.setAttribute("role", "listitem");
      r.style.setProperty("--c", x.c);
      r.innerHTML = `<div class="rname"><span class="rico">${ICON[x.k] || ""}</span><span><b>${esc(x.name)}</b><small>${esc(x.sub)}</small></span></div>
        <div class="rtrack"><i class="rfill"></i></div><div class="rpct">0%</div>`;
      race.appendChild(r);
      x.row = r; x.fill = r.querySelector(".rfill"); x.pct = r.querySelector(".rpct");
      x.pct._v = 0;
    });

    const sum = (key, f) => list.filter(f).reduce((a, x) => a + (x.m[key] || 0), 0);
    const cheat = list.find((x) => x.k === "cheat");
    const twins = list.filter((x) => x.k === "twin");
    const hon = list.filter((x) => x.honest).sort((a, b) => b.m.weight - a.m.weight);
    const P = (v) => Math.round(v * 100) + "%";
    function takeaway(rule) {
      const key = RULE[rule];
      const h = sum(key, (x) => x.honest), a = sum(key, (x) => !x.honest);
      if (rule === "old") {
        if (cheat && cheat.m[key] > h) return `Our first rule had a hole: the map copier took <b>${P(cheat.m[key])}</b> of the rewards, more than both honest miners combined (${P(h)}).`;
        return `Under our first rule, cheaters still took <b>${P(a)}</b> of the rewards.`;
      }
      const top = hon[0];
      return `With v1.1 the honest miners earn <b>${P(h)}</b>${top ? ` (the best model alone ${P(top.m.weight)})` : ""}. All ${attackers.length} cheaters together: <b>${P(a)}</b>.`;
    }

    let rule = "new", rowH = 50;
    const seg = $("#raceCard .seg");
    const take = $("#raceTake");
    function layout(animate) {
      rowH = innerWidth <= 760 ? 62 : 50;
      race.style.height = list.length * rowH + "px";
      const key = RULE[rule];
      const order = list.slice().sort((a, b) => (b.m[key] || 0) - (a.m[key] || 0) || (b.honest - a.honest) || ((b.m.weight || 0) - (a.m.weight || 0)));
      order.forEach((x, i) => {
        const v = x.m[key] || 0;
        x.row.style.transform = `translateY(${i * rowH}px)`;
        x.row.classList.toggle("zero", v < 0.0005);
        if (!grown) return;
        x.fill.style.transitionDelay = animate === "grow" ? i * 70 + "ms" : "0ms";
        x.fill.style.transform = `scaleX(${v / scaleMax})`;
        if (animate) tween(x.pct, x.pct._v || 0, v * 100, pctW, animate === "grow" ? 1100 + i * 70 : 800);
        else x.pct.textContent = pctW(v * 100);
      });
      if (!grown) return;
      const h = sum(key, (x) => x.honest), a = sum(key, (x) => !x.honest);
      $(".split-h").style.flexGrow = h; $(".split-a").style.flexGrow = a;
      const sh = $("#splitH"), sa = $("#splitA");
      if (animate) { tween(sh, sh._v || 0, h * 100, (v) => Math.round(v) + "%"); tween(sa, sa._v || 0, a * 100, (v) => Math.round(v) + "%"); }
      else { sh.textContent = P(h); sa.textContent = P(a); }
    }
    let grown = false;
    function setRule(r, animate = true) {
      rule = r;
      seg.dataset.rule = r;
      qa("button", seg).forEach((b) => { const on = b.dataset.rule === r; b.setAttribute("aria-checked", on); b.tabIndex = on ? 0 : -1; });
      if (take) {
        if (reduce || !animate) take.innerHTML = takeaway(r);
        else { take.classList.add("swap"); setTimeout(() => { take.innerHTML = takeaway(r); take.classList.remove("swap"); }, 220); }
      }
      layout(animate);
    }
    qa("button", seg).forEach((b) => {
      b.addEventListener("click", () => { if (b.dataset.rule !== rule) setRule(b.dataset.rule); });
      b.addEventListener("keydown", (e) => {
        if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
        e.preventDefault();
        const nr = rule === "new" ? "old" : "new";
        setRule(nr);
        seg.querySelector(`[data-rule="${nr}"]`).focus();
      });
    });
    setRule("new", false);
    onView(race, () => { grown = true; race.classList.add("grown"); layout(reduce ? false : "grow"); }, "0px 0px -18% 0px");
    let rt;
    addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => layout(false), 120); });
    $("#raceFoot").textContent = `Share of the on-chain weight each miner got after ${sim.tasks} tasks (${sim.mode_counts?.A ?? "?"} public, ${sim.mode_counts?.B ?? "?"} secret). Weight decides each miner's share of TAO.`;

    // ---- fact cards (before → after, from D.sim.facts) ----
    const fx = $("#antiFacts");
    (sim.facts || []).slice(0, 3).forEach((f) => {
      const m = String(f.big).match(/([\d.]+)\s*%\s*→\s*([\d.]+)\s*%/);
      const t = f.text.toLowerCase();
      const meta = t.includes("sybil") ? { k: "twin", title: "Sybil twins", c: "var(--m2)" }
        : t.includes("source") ? { k: "cheat", title: "Copies a public map", c: "var(--m4)" }
        : t.includes("memoris") ? { k: "memo", title: "Memorises answers", c: "#9a9a9a" }
        : { k: "random", title: "Attack", c: "#9a9a9a" };
      const c = document.createElement("article");
      c.className = "glass sfact";
      c.style.setProperty("--c", meta.c);
      const before = m ? +m[1] : null, after = m ? +m[2] : null;
      c.innerHTML = `<h3><span class="rico" style="--c:${meta.c}">${ICON[meta.k]}</span>${esc(meta.title)}</h3>
        ${m ? `<div class="sf-nums"><span class="sf-before">${before}%</span><span class="sf-arrow">→</span><span class="sf-after">${before}%</span></div>
        <div class="sf-bar"><i style="background:${meta.c}"></i></div>` : `<div class="sf-nums"><span class="sf-after">${esc(f.big)}</span></div>`}
        <p>${esc(f.text)}</p>`;
      fx.appendChild(c);
      tilt(c);
      if (!m) return;
      const bar = c.querySelector(".sf-bar i"), big = c.querySelector(".sf-after");
      const top = Math.max(before, after, 1);
      onView(c, () => {
        c.classList.add("go");
        if (reduce) { bar.style.transform = `scaleX(${after / top})`; big.textContent = after + "%"; return; }
        bar.style.transition = "none"; bar.style.transform = "scaleX(0)";
        requestAnimationFrame(() => requestAnimationFrame(() => {
          bar.style.transition = ""; bar.style.transform = `scaleX(${before / top})`;
          setTimeout(() => { bar.style.transform = `scaleX(${after / top})`; tween(big, before, after, (v) => Math.round(v) + "%", 1300); }, 1000);
        }));
      });
    });
    reveal(qa(".sfact", fx), 110);

    // ---- full table ----
    const body = $("#simBody");
    const f3 = (v) => (v == null ? "—" : v.toFixed(3));
    const w = (v) => (v == null ? "—" : pctW(v * 100));
    body.innerHTML = list.slice().sort((a, b) => b.m.weight - a.m.weight).map((x) => `<tr>
      <td><span class="sw" style="background:${x.c}"></span>${esc(x.m.short)} <span class="tag ${x.honest ? "honest" : "attacker"}">${x.honest ? "honest" : "attacker"}</span></td>
      <td>${esc(x.m.attack)}</td><td>${esc(x.m.defence)}</td>
      <td class="num">${f3(x.m.stats?.mode_A?.mean_score)}</td><td class="num">${f3(x.m.stats?.mode_B?.mean_score)}</td>
      <td class="num">${w(x.m.weight_prd_rule)}</td><td class="num">${w(x.m.weight_no_twin_split)}</td><td class="num">${w(x.m.weight_mode_a_only)}</td><td class="num"><b>${w(x.m.weight)}</b></td></tr>`).join("");
    const sw = sim.set_weights;
    $("#simSource").textContent = `Simulation run ${String(sim.generated_at || "").slice(0, 10)} on a ${sim.network === "local" ? "local" : sim.network} chain: ${sim.tasks} fresh tasks against real HTTP miners. ` +
      (sw && sw.success ? `Final v1.1 weights were set on chain at block ${sw.block} (extrinsic ${sw.extrinsic_id}). ` : "") +
      "Other weight columns replay the same answers under other rules.";

    // ---- EMA chart (drawn when the <details> first opens) ----
    const chart = $("#emaChart");
    const tl = sim.timeline || [];
    function drawEma() {
      if (!tl.length || chart.dataset.done) return;
      chart.dataset.done = 1;
      const W = 900, H = 280, L = 44, R = 14, T = 14, B = 30;
      const maxX = Math.max(...tl.map((p) => p.tasks)), maxY = Math.max(0.05, ...tl.flatMap((p) => Object.values(p.ema))) * 1.08;
      const X = (v) => L + (v / maxX) * (W - L - R), Y = (v) => T + (1 - v / maxY) * (H - T - B);
      const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Moving average score of each miner over the simulation" });
      const step = maxY > 0.4 ? 0.1 : maxY > 0.2 ? 0.05 : 0.02;
      for (let v = 0; v <= maxY + 1e-9; v += step) {
        svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "#ffffff14" }, s);
        svg("text", { x: L - 8, y: Y(v) + 4, "text-anchor": "end" }, s).textContent = v.toFixed(2);
      }
      [0, 0.25, 0.5, 0.75, 1].forEach((k) => { svg("text", { x: X(maxX * k), y: H - 8, "text-anchor": k === 1 ? "end" : k === 0 ? "start" : "middle" }, s).textContent = Math.round(maxX * k) + (k === 1 ? " tasks" : ""); });
      list.forEach((x, i) => {
        const d = tl.map((p, j) => `${j ? "L" : "M"}${X(p.tasks).toFixed(1)},${Y(p.ema[x.uid] || 0).toFixed(1)}`).join("");
        const pth = svg("path", { d, class: "ln", stroke: x.c.startsWith("var") ? getComputedStyle(document.documentElement).getPropertyValue(x.c.slice(4, -1)).trim() : x.c, pathLength: 1, "stroke-dasharray": x.k === "twin" && /2/.test(x.name) ? "0.01 0.01" : "1 0", opacity: x.k === "random" || x.k === "memo" || x.k === "lazy" ? 0.6 : 1 }, s);
        if (!reduce) pth.animate([{ strokeDashoffset: 1, strokeDasharray: "1 1" }, { strokeDashoffset: 0, strokeDasharray: "1 1" }], { duration: 1400, delay: i * 80, easing: "cubic-bezier(.2,.7,.2,1)", fill: "backwards" });
      });
      chart.innerHTML = "";
      chart.appendChild(s);
      const lg = document.createElement("div");
      lg.className = "ema-legend";
      lg.innerHTML = list.map((x) => `<span><i style="background:${x.c}"></i>${esc(x.m.short)}</span>`).join("");
      chart.appendChild(lg);
      const note = document.createElement("p");
      note.className = "small muted";
      note.textContent = "This is the plain average over all tasks. The source cheater's stays high because it aces the public tasks; v1.1 caps that public-task credit by what a miner proves on secret tasks, which is why its weight drops.";
      chart.appendChild(note);
    }
    const det = chart.closest("details");
    det.addEventListener("toggle", () => { if (det.open) drawEma(); });
  })();

  // =====================================================================
  // 2. #play — "Can you beat the miners?"
  // =====================================================================
  (function play() {
    const game = $("#game");
    if (!game) return;
    const valid = S.samples.filter((s) => s.key && s.map_b64 && s.query_b64 && Object.values(s.answers || {}).some((a) => a.ok !== false && a.error_m != null && a.lat != null));
    if (valid.length < 3) { game.innerHTML = '<p class="muted" style="padding:20px">Not enough tasks in this build to play.</p>'; return; }
    const best = (s) => Object.entries(s.answers).filter(([, a]) => a.ok !== false && a.error_m != null && a.lat != null).sort((a, b) => a[1].error_m - b[1].error_m)[0];

    /** First game: an easy, a medium and a hard task from different areas. Replays: random, still varied. */
    function pickSet(first) {
      const used = new Set(), out = [];
      const take = (cands) => { const s = cands.find((x) => !used.has(x.area) && !out.includes(x)) || cands.find((x) => !out.includes(x)); if (s) { out.push(s); used.add(s.area); } };
      if (first) {
        const byErr = valid.slice().sort((a, b) => best(a)[1].error_m - best(b)[1].error_m);
        take(byErr.filter((s) => s.mode === "A").concat(byErr)); // easy
        const mid = byErr.filter((s) => best(s)[1].error_m >= 10).concat(byErr);
        take(mid); // medium
        take(byErr.slice().reverse()); // hard
      } else {
        const sh = valid.slice().sort(() => Math.random() - 0.5);
        while (out.length < 3) take(sh);
      }
      return out;
    }

    const photo = $("#gPhoto"), mapImg = $("#gMapImg"), gsvg = $("#gSvg"), map = $("#gMap"), zoom = $("#gZoom");
    const cursor = $("#gCursor"), loupe = $("#gLoupe"), msg = $("#gMsg"), next = $("#gNext"), end = $("#gEnd");
    const youEl = $("#gYou"), botEl = $("#gBot"), youBar = $("#gYouBar"), botBar = $("#gBotBar");
    let set = [], round = 0, totals = { you: 0, bot: 0 }, log = [], locked = false, kx = 0.5, ky = 0.5, started = false;
    const pts = (m) => 100 * Math.exp(-m / 30);

    function newGame(first) {
      set = pickSet(first); round = 0; totals = { you: 0, bot: 0 }; log = [];
      youEl.textContent = "0"; botEl.textContent = "0"; youEl._v = botEl._v = 0;
      youBar.style.transform = botBar.style.transform = "scaleX(0)";
      end.hidden = true;
      loadRound();
    }
    function loadRound() {
      const s = set[round];
      locked = false;
      map.classList.remove("locked");
      zoom.style.transform = "";
      gsvg.innerHTML = "";
      photo.src = S.img(s.query_b64);
      mapImg.src = S.img(s.map_b64);
      loupe.style.backgroundImage = `url("${mapImg.src}")`;
      const m = s.meta || {};
      $("#gPhotoCap").textContent = `${areaName(s.area)} · ${s.mode === "A" ? `photo ${m.year_query ?? ""}, map ${m.year_map ?? ""}` : `photo from a secret year, map ${m.year_map ?? ""}`}${m.rot_deg != null ? ` · rotated ${Math.round(m.rot_deg)}°` : ""}`;
      $("#gRound").textContent = round + 1;
      qa("#gRounds i").forEach((d, i) => { d.className = i < round ? "done" : i === round ? "on" : ""; });
      msg.innerHTML = round === 0 ? "Find this photo on the map and click its centre. Tip: it's rotated, and the white ring marks its centre." : "New task. Click where you think the photo's centre is.";
      next.hidden = true;
      if (!reduce) { [$(".g-photo"), map].forEach((n) => { n.classList.remove("swap"); void n.offsetWidth; n.classList.add("swap"); }); }
    }

    function toXY(s, lat, lon) {
      const [minLon, minLat, maxLon, maxLat] = s.bounds;
      return [(lon - minLon) / (maxLon - minLon), (maxLat - lat) / (maxLat - minLat)];
    }
    function guess(fx, fy) {
      if (locked) return;
      locked = true;
      map.classList.add("locked");
      map.classList.remove("hover", "kbd");
      const s = set[round];
      const [minLon, minLat, maxLon, maxLat] = s.bounds;
      const err = hav(s.key[0], s.key[1], maxLat - fy * (maxLat - minLat), minLon + fx * (maxLon - minLon));
      const [bu, ba] = best(s);
      const k = toXY(s, s.key[0], s.key[1]), b = toXY(s, ba.lat, ba.lon), y = [fx, fy];
      const youPts = pts(err), botPts = pts(ba.error_m);
      totals.you += youPts; totals.bot += botPts;
      log.push({ s, err, bot: ba.error_m, youPts, botPts });

      // zoom to fit the three points
      const xs = [k[0], b[0], y[0]].map((v) => Math.min(1, Math.max(0, v))), ys = [k[1], b[1], y[1]].map((v) => Math.min(1, Math.max(0, v)));
      const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) + 0.22;
      const z = Math.max(1, Math.min(2.4, 1 / span));
      const cx = (Math.max(...xs) + Math.min(...xs)) / 2, cy = (Math.max(...ys) + Math.min(...ys)) / 2;
      const tx = Math.min(0, Math.max(1 - z, 0.5 - cx * z)), ty = Math.min(0, Math.max(1 - z, 0.5 - cy * z));
      const U = Math.max(1, 520 / (map.clientWidth || 520)) / z; // same on-screen size after zoom, larger on small maps
      const P = (p) => [p[0] * 1000, p[1] * 1000];
      const [kX, kY] = P(k), [bX, bY] = P(b), [yX, yY] = P(y);
      const minerHex = (S.miners[bu] && S.miners[bu].hex) || S.HEX[0];
      gsvg.innerHTML = "";
      const delay = (n) => (reduce ? "0s" : n + "s");
      // best miner
      const gb = svg("g", { class: "pop", style: `animation-delay:${delay(1.0)}` }, gsvg);
      const lb = svg("line", { x1: bX, y1: bY, x2: kX, y2: kY, stroke: minerHex, "stroke-width": 2.5 * U, "stroke-opacity": 0.8 }, gb);
      svg("circle", { cx: bX, cy: bY, r: 10 * U, fill: minerHex, stroke: "#000", "stroke-width": 3 * U }, gb);
      // your guess + line to key
      const len = Math.hypot(kX - yX, kY - yY);
      svg("line", { class: "trace", x1: yX, y1: yY, x2: kX, y2: kY, stroke: "#fff", "stroke-width": 3 * U, "stroke-dasharray": `${len}`, style: `--len:${len};animation-delay:${delay(0.5)}` }, gsvg);
      const gy = svg("g", { class: "drop" }, gsvg);
      svg("path", { d: `M${yX} ${yY} l${-11 * U} ${-22 * U} a${12.5 * U} ${12.5 * U} 0 1 1 ${22 * U} 0 z`, fill: "#fff", stroke: "#000", "stroke-width": 2.5 * U }, gy);
      svg("circle", { cx: yX, cy: yY - 26 * U, r: 4.5 * U, fill: "#000" }, gy);
      // key
      [0, 0.5].forEach((d) => svg("circle", { class: "ring", cx: kX, cy: kY, r: 16 * U, fill: "none", stroke: "#fff", "stroke-width": 2.5 * U, style: `animation-delay:${delay(0.9 + d)}` }, gsvg));
      const gk = svg("g", { class: "pop", style: `animation-delay:${delay(0.8)}` }, gsvg);
      svg("circle", { cx: kX, cy: kY, r: 22 * U, fill: "#ffffff30" }, gk);
      svg("circle", { cx: kX, cy: kY, r: 10 * U, fill: "#fff", stroke: "#000", "stroke-width": 3 * U }, gk);
      // labels
      const fs = 24 * U;
      const lab = (x, yy, text, fill, d) => {
        const t = svg("text", { class: "lbl", x: Math.min(1000 - 10 * U, x + 18 * U), y: yy, fill, "font-size": fs, "font-weight": 600, style: `animation-delay:${delay(d)};stroke-width:${5 * U}px`, "text-anchor": x > 760 ? "end" : "start" }, gsvg);
        if (x > 760) t.setAttribute("x", x - 18 * U);
        t.textContent = text; return t;
      };
      const yLab = lab(yX, yY - 40 * U, "you: 0 m", "#fff", 0.6);
      lab(bX, bY + 34 * U, "best miner: " + fmtM(ba.error_m), minerHex, 1.1);
      lab(kX, kY - 28 * U, "real spot", "#fff", 0.9);
      tween({ set textContent(v) { yLab.textContent = v; } }, 0, err, (v) => "you: " + fmtM(v), 1100);
      void lb;
      if (!reduce) setTimeout(() => { if (locked) zoom.style.transform = `translate(${tx * 100}%, ${ty * 100}%) scale(${z})`; }, 650);
      else zoom.style.transform = `translate(${tx * 100}%, ${ty * 100}%) scale(${z})`;

      // score
      const wait = reduce ? 0 : 900;
      setTimeout(() => {
        tween(youEl, youEl._v || 0, totals.you, (v) => Math.round(v), 900);
        tween(botEl, botEl._v || 0, totals.bot, (v) => Math.round(v), 900);
        youBar.style.transform = `scaleX(${totals.you / 300})`; botBar.style.transform = `scaleX(${totals.bot / 300})`;
        const beat = err < ba.error_m;
        msg.innerHTML = `You were <b>${fmtM(err)}</b> off: <b>${Math.round(youPts)}</b> points. Best miner (${esc(S.mname(bu))}): <b>${fmtM(ba.error_m)}</b>, ${Math.round(botPts)} points. ` +
          (beat ? '<span class="good">You beat the miners on this one!</span>' : Math.abs(youPts - botPts) < 1 ? "A tie." : '<span class="bad">The miners win this round.</span>');
        qa("#gRounds i")[round].className = "done";
        next.textContent = round < 2 ? "Next round →" : "See final score →";
        next.hidden = false;
        if (document.activeElement === map) next.focus({ preventScroll: true });
      }, wait);
    }
    function finish() {
      const y = Math.round(totals.you), b = Math.round(totals.bot);
      $("#gEndTitle").textContent = y > b ? "You beat the miners!" : y === b ? "Dead heat." : "The miners win this time.";
      $("#gEndYou").textContent = "0"; $("#gEndBot").textContent = "0";
      $("#gEndList").innerHTML = log.map((r, i) => `<li style="animation-delay:${reduce ? 0 : 0.5 + i * 0.12}s">${esc(areaName(r.s.area))}: you ${fmtM(r.err)} (${Math.round(r.youPts)}) · best miner ${fmtM(r.bot)} (${Math.round(r.botPts)})</li>`).join("");
      end.hidden = false;
      tween($("#gEndYou"), 0, totals.you, (v) => Math.round(v), 1200);
      tween($("#gEndBot"), 0, totals.bot, (v) => Math.round(v), 1200);
      msg.textContent = `Final: you ${y}, best miner ${b} (out of 300).`;
      next.hidden = true;
      $("#gAgain").focus({ preventScroll: true });
    }
    next.addEventListener("click", () => { if (round < 2) { round++; loadRound(); map.focus({ preventScroll: true }); } else finish(); });
    $("#gAgain").addEventListener("click", () => { newGame(false); map.focus({ preventScroll: true }); });

    // pointer: loupe + click
    const LZ = 2.6;
    function moveAids(fx, fy) {
      const r = map.getBoundingClientRect(), x = fx * r.width, y = fy * r.height;
      cursor.style.transform = loupe.style.transform = "";
      cursor.style.left = x + "px"; cursor.style.top = y + "px";
      const L = loupe.offsetWidth || 150;
      loupe.style.left = x - L / 2 + "px"; loupe.style.top = y - L / 2 + "px";
      loupe.style.backgroundSize = `${r.width * LZ}px ${r.height * LZ}px`;
      loupe.style.backgroundPosition = `${-(x * LZ - L / 2)}px ${-(y * LZ - L / 2)}px`;
    }
    const frac = (e) => { const r = map.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))]; };
    map.addEventListener("pointermove", (e) => {
      if (locked || e.pointerType !== "mouse") return;
      map.classList.add("hover"); map.classList.remove("kbd");
      const [fx, fy] = frac(e); kx = fx; ky = fy; moveAids(fx, fy);
    });
    map.addEventListener("pointerleave", () => map.classList.remove("hover"));
    map.addEventListener("click", (e) => { if (!end.hidden || e.target.closest(".g-end")) return; const [fx, fy] = frac(e); guess(fx, fy); });
    // keyboard
    map.addEventListener("keydown", (e) => {
      if (locked || !end.hidden) return;
      const d = e.shiftKey ? 0.06 : 0.015;
      const mv = { ArrowLeft: [-d, 0], ArrowRight: [d, 0], ArrowUp: [0, -d], ArrowDown: [0, d] }[e.key];
      if (mv) { e.preventDefault(); kx = Math.min(1, Math.max(0, kx + mv[0])); ky = Math.min(1, Math.max(0, ky + mv[1])); map.classList.add("kbd"); moveAids(kx, ky); }
      else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); guess(kx, ky); }
    });
    map.addEventListener("focus", () => { if (!locked && map.matches(":focus-visible")) { map.classList.add("kbd"); moveAids(kx, ky); } });
    map.addEventListener("blur", () => map.classList.remove("kbd"));

    newGame(true);
    // a gentle pulse on the map when the game scrolls into view
    onView(game, () => { if (!started && !reduce) { started = true; map.animate([{ boxShadow: "0 0 0 0 rgba(255,255,255,.5)" }, { boxShadow: "0 0 0 18px rgba(255,255,255,0)" }], { duration: 1200, delay: 500, iterations: 2 }); } });
  })();

  // =====================================================================
  // 3. #board — live miners
  // =====================================================================
  (function board() {
    const wrap = $("#minerCards");
    const live = D.live;
    if (!wrap) return;
    if (!live || !S.uids.length) { wrap.innerHTML = '<p class="muted">No live run data in this build.</p>'; return; }
    const txs = (live.weights_txs || []).filter((t) => t.success !== false && t.weights);
    const lastW = txs.length ? txs[txs.length - 1].weights : {};
    $("#boardKicker").textContent = live.source || "Localnet demo run";
    $("#boardStats").innerHTML = [
      [S.uids.length, "miners"], [live.tasks, "tasks scored"], [live.rounds, "rounds"], [txs.length, "set_weights txs"],
    ].filter((x) => x[0] != null).map(([n, t]) => `<span><b>${n}</b> ${t}</span>`).join("");

    S.uids.forEach((u, i) => {
      const m = S.miners[u], st = (live.summary || {})[u] || {};
      const card = document.createElement("article");
      card.className = "glass mcard";
      card.style.setProperty("--c", m.hex);
      const sc = (m.errors || []).map((e) => Math.exp(-e / 30));
      const W = 300, H = 56;
      let spark = "";
      if (sc.length > 1) {
        const p = sc.map((v, j) => [(j / (sc.length - 1)) * W, H - 3 - v * (H - 6)]);
        const d = p.map((q, j) => `${j ? "L" : "M"}${q[0].toFixed(1)},${q[1].toFixed(1)}`).join("");
        spark = `<svg class="mc-spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="sg${u}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${m.hex}" stop-opacity=".28"/><stop offset="1" stop-color="${m.hex}" stop-opacity="0"/></linearGradient></defs>
          <path class="sa" d="${d}L${W},${H}L0,${H}Z" style="fill:url(#sg${u})"/><path class="sl" d="${d}" pathLength="1"/></svg>
          <div class="mc-cap"><span>Score on the last ${sc.length} tasks</span><span>0 → 1</span></div>`;
      }
      const wv = lastW[u];
      card.innerHTML = `<div class="mc-top"><div><h3>${esc(m.label || "UID " + u)}</h3><small>UID ${esc(u)} · ${esc(m.model || "")}</small></div><span class="mc-rank${i === 0 ? " r1" : ""}" aria-label="Rank ${i + 1}">#${i + 1}</span></div>
        <div class="mc-nums"><div><b class="n30">0%</b><span>tasks found within 30 m</span></div><div><b class="nmed">0 m</b><span>median error</span></div></div>
        ${spark}
        ${wv != null ? `<div class="mc-w"><span>Weight on chain</span><div class="bar"><i></i></div><b>${pctW(wv * 100)}</b></div>` : ""}`;
      wrap.appendChild(card);
      tilt(card);
      onView(card, () => {
        setTimeout(() => {
          card.classList.add("go");
          S.countUp($(".n30", card), (st.within_30m || 0) * 100, (v) => Math.round(v) + "%", 1300);
          if (st.median_error_m != null) S.countUp($(".nmed", card), st.median_error_m, (v) => fmtM(v), 1300);
          else $(".nmed", card).textContent = "—";
          const bi = $(".mc-w .bar i", card); if (bi) bi.style.transform = `scaleX(${wv})`;
        }, reduce ? 0 : i * 120 + 200);
      });
    });
    reveal(qa(".mcard", wrap), 120);

    // table
    $("#lbBody").innerHTML = S.uids.map((u, i) => {
      const m = S.miners[u], st = (live.summary || {})[u] || {};
      return `<tr><td>#${i + 1}</td><td><span class="sw" style="background:${m.hex}"></span>${esc(u)}</td><td>${esc(m.label)} <span class="muted small">${esc(m.model || "")}</span></td>
        <td class="num">${st.n ?? "—"}</td><td class="num">${fmtM(st.median_error_m)}</td><td class="num">${S.pct(st.within_30m)}</td>
        <td class="num">${st.mean_score != null ? st.mean_score.toFixed(3) : "—"}</td><td class="num">${st.median_secs != null ? st.median_secs.toFixed(2) + " s" : "—"}</td>
        <td class="num">${lastW[u] != null ? pctW(lastW[u] * 100) : "—"}</td></tr>`;
    }).join("");
    const tl = $("#txList");
    tl.innerHTML = (live.weights_txs || []).slice().reverse().map((t) => {
      const ws = t.weights || {};
      const segs = S.uids.map((u) => (ws[u] > 0 ? `<i style="width:${(ws[u] * 100).toFixed(1)}%;background:${S.miners[u].hex}" title="UID ${esc(u)} ${pctW(ws[u] * 100)}"></i>` : "")).join("");
      const time = t.time ? new Date(t.time).toISOString().slice(11, 19) + " UTC" : "";
      return `<li><span>Block <b>${esc(t.block)}</b></span><span class="muted">${esc(time)}</span><code title="${esc(t.block_hash || "")}">extrinsic ${esc(t.extrinsic_id || "")} · ${esc((t.block_hash || "").slice(0, 18))}…</code>
        <span style="display:flex;gap:10px;align-items:center"><span class="wts" style="width:90px">${segs}</span><span class="${t.success ? "ok" : "muted"}">${t.success ? "✓ ok" : esc(t.message || "failed")}</span></span></li>`;
    }).join("") || '<li class="muted">No transactions recorded.</li>';
  })();

  // =====================================================================
  // 4. #docs — business
  // =====================================================================
  (function biz() {
    const money = $("#money");
    if (money && !reduce) onView(money, () => money.classList.add("in"));
  })();
})();
