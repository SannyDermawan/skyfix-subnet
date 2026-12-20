/* Skyfix dashboard. No framework; data is inlined at build time from data/*.json (real runs only). */
(function () {
  "use strict";
  const D = window.SKYFIX_DATA || {};
  const $ = (s) => document.querySelector(s);
  const COLORS = ["var(--m1)", "var(--m2)", "var(--m3)", "var(--m4)", "var(--m5)", "#c7a6e8", "#d9d9d9", "#8fd0ff"];
  const HEX = ["#5ec8b8", "#e8b45a", "#7aa7ff", "#e57d6b", "#a3c779", "#c7a6e8", "#d9d9d9", "#8fd0ff"];
  const fmtM = (m) => (m == null ? "—" : m < 10 ? m.toFixed(1) + " m" : m < 1000 ? Math.round(m) + " m" : (m / 1000).toFixed(2) + " km");
  const pct = (x) => (x == null ? "—" : Math.round(x * 100) + "%");
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const params = new URLSearchParams(location.search);
  if (params.get("hero")) document.body.dataset.hero = params.get("hero");
  if (location.hash === "#hero-b") document.body.dataset.hero = "b";
  if (location.hash === "#hero-a") document.body.dataset.hero = "a";

  // ---------- haversine ----------
  function hav(lat1, lon1, lat2, lon2) {
    const R = 6371008.8, r = Math.PI / 180;
    const dp = (lat2 - lat1) * r, dl = (lon2 - lon1) * r;
    const a = Math.sin(dp / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  // ---------- network badge / links ----------
  const cfg = D.config || {};
  const live = D.live || {};
  const badge = $("#netBadge");
  if (cfg.netuid != null && cfg.network === "test") {
    badge.textContent = `Live on Bittensor testnet · NetUID ${cfg.netuid}`;
    $("#footNet").textContent = `Testnet NetUID ${cfg.netuid}`;
    $("#testnetBtn").href = cfg.explorer_url || `https://taostats.io/subnets/${cfg.netuid}?network=testnet`;
  } else {
    badge.parentElement.classList.add("pending");
    badge.textContent = `Localnet demo · testnet NetUID pending`;
    const b = $("#testnetBtn");
    b.setAttribute("aria-disabled", "true");
    b.removeAttribute("href");
    b.textContent = "Testnet: pending";
  }
  if (cfg.github) $("#ghLink").href = cfg.github;
  if (cfg.video) $("#videoLink").href = cfg.video;

  // ---------- miners ----------
  const miners = live.miners || {};
  const uids = Object.keys(miners).sort((a, b) => (miners[a].rank ?? 99) - (miners[b].rank ?? 99));
  uids.forEach((u, i) => { miners[u].color = COLORS[i % COLORS.length]; miners[u].hex = HEX[i % HEX.length]; });
  const mname = (u) => (miners[u] && miners[u].label) || `UID ${u}`;

  // ---------- live panel ----------
  const samples = live.samples || [];
  // open on the clearest real example (smallest best error); every other task stays one click away
  const bestErr = (s) => Math.min(...Object.values(s.answers).map((a) => (a.error_m == null ? 1e9 : a.error_m)));
  let idx = samples.length ? samples.reduce((b, s, i) => (bestErr(s) < bestErr(samples[b]) ? i : b), 0) : 0;
  let trying = false, you = null;
  const svgNS = "http://www.w3.org/2000/svg";
  function el(tag, attrs, parent) {
    const e = document.createElementNS(svgNS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function toXY(s, lat, lon) {
    const [minLon, minLat, maxLon, maxLat] = s.bounds;
    return [((lon - minLon) / (maxLon - minLon)) * 1000, ((maxLat - lat) / (maxLat - minLat)) * 1000];
  }
  function mPerUnit(s) { // metres per svg unit (map is ~square in metres)
    const [minLon, minLat, maxLon, maxLat] = s.bounds;
    return hav(minLat, minLon, minLat, maxLon) / 1000;
  }
  function drawTask() {
    if (!samples.length) { $("#taskMeta").textContent = "No run data yet."; return; }
    const s = samples[idx];
    $("#taskIdx").textContent = `${idx + 1} / ${samples.length}`;
    $("#queryImg").src = "data:image/jpeg;base64," + s.query_b64;
    $("#mapImg").src = "data:image/jpeg;base64," + s.map_b64;
    const area = (s.area || "").replace(/_/g, " ").replace(/\b([a-z]{2})$/, (m) => m.toUpperCase());
    $("#taskMeta").textContent = `Mode ${s.mode} · ${area} · map ${s.meta?.year_map ?? ""}, photo ${s.mode === "A" ? s.meta?.year_query ?? "" : "hidden year"}`;
    $("#queryNote").textContent = s.meta ? `· rotated ${Math.round(s.meta.rot_deg)}°` : "";
    const svg = $("#mapSvg");
    svg.setAttribute("viewBox", "0 0 1000 1000");
    svg.innerHTML = "";
    const k = toXY(s, s.key[0], s.key[1]);
    const mpu = mPerUnit(s);
    const list = $("#answers");
    list.innerHTML = "";
    const order = uids.filter((u) => s.answers[u]).sort((a, b) => (s.answers[a].error_m ?? 1e9) - (s.answers[b].error_m ?? 1e9));
    order.forEach((u) => {
      const a = s.answers[u];
      const li = document.createElement("li");
      li.innerHTML = `<span class="sw" style="background:${miners[u].color}"></span><span>${esc(mname(u))}<small>${a.ok === false ? esc(a.err || "no answer") : "radius " + fmtM(a.radius_m)}</small></span><b>${fmtM(a.error_m)}</b>`;
      list.appendChild(li);
      if (a.lat == null || a.ok === false) return;
      const p = toXY(s, a.lat, a.lon);
      const r = Math.min(600, (a.radius_m || 0) / mpu);
      el("circle", { cx: p[0], cy: p[1], r: Math.max(r, 6), fill: miners[u].hex + "14", stroke: miners[u].hex, "stroke-opacity": .55, "stroke-dasharray": "6 6", "stroke-width": 2 }, svg);
      el("line", { x1: p[0], y1: p[1], x2: k[0], y2: k[1], stroke: miners[u].hex, "stroke-opacity": .5, "stroke-width": 2 }, svg);
      el("circle", { cx: p[0], cy: p[1], r: 9, fill: miners[u].hex, stroke: "#000", "stroke-width": 3 }, svg);
    });
    el("circle", { cx: k[0], cy: k[1], r: 22, fill: "#ffffff22" }, svg);
    el("circle", { cx: k[0], cy: k[1], r: 10, fill: "#fff", stroke: "#000", "stroke-width": 3 }, svg);
    const best = order[0] && s.answers[order[0]];
    if (best && best.error_m != null) {
      const t = el("text", { x: Math.min(940, k[0] + 18), y: Math.max(30, k[1] - 18), fill: "#fff", "font-size": 30, "font-weight": 500, "paint-order": "stroke", stroke: "#000", "stroke-width": 6 }, svg);
      t.textContent = "best: " + fmtM(best.error_m);
    }
    const ping = $("#ping");
    ping.style.left = k[0] / 10 + "%";
    ping.style.top = k[1] / 10 + "%";
    ping.classList.remove("go"); void ping.offsetWidth; ping.classList.add("go");
    you = null; $("#tryResult").hidden = true;
  }
  $("#prevTask").onclick = () => { idx = (idx - 1 + samples.length) % samples.length; drawTask(); };
  $("#nextTask").onclick = () => { idx = (idx + 1) % samples.length; drawTask(); };
  $("#tryBtn").onclick = () => {
    trying = !trying;
    $("#tryBtn").setAttribute("aria-pressed", trying);
    $("#mapWrap").classList.toggle("trying", trying);
    const r = $("#tryResult");
    r.hidden = !trying;
    r.textContent = trying ? "Find the drone photo on the map and click where you think its centre is." : "";
  };
  $("#mapWrap").addEventListener("click", (e) => {
    if (!trying || !samples.length) return;
    const s = samples[idx];
    const box = e.currentTarget.getBoundingClientRect();
    const fx = (e.clientX - box.left) / box.width, fy = (e.clientY - box.top) / box.height;
    const [minLon, minLat, maxLon, maxLat] = s.bounds;
    const lon = minLon + fx * (maxLon - minLon), lat = maxLat - fy * (maxLat - minLat);
    const err = hav(s.key[0], s.key[1], lat, lon);
    const svg = $("#mapSvg");
    if (you) you.remove();
    you = el("g", {}, svg);
    el("circle", { cx: fx * 1000, cy: fy * 1000, r: 11, fill: "none", stroke: "#fff", "stroke-width": 4 }, you);
    el("line", { x1: fx * 1000 - 18, y1: fy * 1000, x2: fx * 1000 + 18, y2: fy * 1000, stroke: "#fff", "stroke-width": 3 }, you);
    el("line", { x1: fx * 1000, y1: fy * 1000 - 18, x2: fx * 1000, y2: fy * 1000 + 18, stroke: "#fff", "stroke-width": 3 }, you);
    const errs = Object.entries(s.answers).filter(([, a]) => a.error_m != null).map(([u, a]) => [u, a.error_m]).sort((a, b) => a[1] - b[1]);
    const beat = errs.filter(([, m]) => m > err).length;
    const score = Math.exp(-err / 30);
    $("#tryResult").textContent = `You are ${fmtM(err)} off (score ${score.toFixed(2)}). ` +
      (errs.length ? `Best miner: ${fmtM(errs[0][1])}. You beat ${beat} of ${errs.length} miners on this task.` : "");
  });

  // ---------- side cards ----------
  function spark(errors, hex) {
    const v = errors.slice(-30).map((e) => Math.exp(-e / 30));
    if (v.length < 2) return "";
    const w = 200, h = 46;
    const pts = v.map((y, i) => `${(i / (v.length - 1)) * w},${h - 4 - y * (h - 8)}`).join(" ");
    return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="${hex}" stroke-width="2" stroke-linejoin="round"/></svg>`;
  }
  function sideCard(node, u) {
    if (!node || !u) return;
    const m = miners[u], st = (live.summary || {})[u] || {};
    node.innerHTML = `<h3><span class="sw" style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${m.color};margin-right:7px"></span>${esc(mname(u))}</h3>
      <div class="sub2">UID ${u} · ${esc(m.model || "")}</div>
      <div class="big">${fmtM(st.median_error_m)}</div>
      <div class="delta">median error · ${pct(st.within_30m)} of tasks within 30 m</div>${spark(m.errors || [], m.hex)}`;
  }
  sideCard($("#sideLeft"), uids[1]);
  sideCard($("#sideRight"), uids[0]);

  // ---------- leaderboard ----------
  const lastTx = (live.weights_txs || []).filter((t) => t.success).slice(-1)[0];
  $("#boardNote").textContent = live.source ? `${live.source} · ${live.tasks || 0} tasks · ${live.rounds || 0} rounds` : "";
  $("#lbBody").innerHTML = uids.map((u) => {
    const st = (live.summary || {})[u] || {}, m = miners[u];
    const w = lastTx ? lastTx.weights[u] : null;
    const ema = lastTx ? lastTx.ema[u] : null;
    return `<tr><td><span class="sw" style="background:${m.color}"></span>${u}</td><td>${esc(m.model || "—")}</td>
      <td class="num">${fmtM(st.median_error_m)}</td><td class="num">${pct(st.within_30m)}</td>
      <td class="num">${ema == null ? "—" : ema.toFixed(3)}</td><td class="num">${w == null ? "—" : pct(w)}</td></tr>`;
  }).join("");
  $("#txList").innerHTML = (live.weights_txs || []).slice(-5).reverse().map((t) =>
    `<li><span>block ${t.block}${t.commit_reveal ? " · commit-reveal" : ""}</span><code>${t.success ? "ok · " + esc(t.extrinsic_id || "") : "failed: " + esc(t.message)}</code></li>`).join("") ||
    "<li><span>No weights set yet.</span></li>";

  // ---------- charts (tiny SVG helpers) ----------
  function barChart(node, rows, opts = {}) {
    const W = 560, rowH = 26, pad = 150, H = rows.length * rowH + 10;
    const max = opts.max || Math.max(...rows.map((r) => r.v), 1e-9);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.label || "bar chart")}">`;
    rows.forEach((r, i) => {
      const y = i * rowH + 6, w = Math.max(1, (r.v / max) * (W - pad - 70));
      s += `<text x="0" y="${y + 13}" fill="#b0b0b0">${esc(r.name)}</text><rect x="${pad}" y="${y}" width="${w}" height="16" rx="5" fill="${r.color}" opacity=".9"/>` +
        `<text x="${pad + w + 8}" y="${y + 13}" style="fill:#ddd">${esc(r.label)}</text>`;
    });
    node.innerHTML = s + "</svg>";
  }
  function lineChart(node, series, xs, opts = {}) {
    const W = 560, H = 220, L = 34, B = 22, T = 8, R = 8;
    const maxY = opts.maxY || Math.max(...series.flatMap((s) => s.v), 1e-9);
    const maxX = Math.max(...xs);
    const X = (x) => L + (x / maxX) * (W - L - R), Y = (y) => T + (1 - y / maxY) * (H - T - B);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.label || "line chart")}">`;
    [0, .5, 1].forEach((f) => { s += `<line x1="${L}" x2="${W - R}" y1="${Y(maxY * f)}" y2="${Y(maxY * f)}" stroke="#ffffff14"/><text x="0" y="${Y(maxY * f) + 4}" fill="#8a8a8a">${(maxY * f).toFixed(2)}</text>`; });
    s += `<text x="${W - R}" y="${H - 4}" text-anchor="end" fill="#8a8a8a">${esc(opts.xlabel || "")}</text>`;
    series.forEach((se) => {
      s += `<polyline fill="none" stroke="${se.color}" stroke-width="${se.width || 2}" stroke-dasharray="${se.dash || ""}" points="${se.v.map((y, i) => X(xs[i]) + "," + Y(y)).join(" ")}"/>`;
    });
    node.innerHTML = s + "</svg>";
  }

  // daily chart
  const runs = D.runs || [];
  if (runs.length) {
    const rows = [];
    runs.slice(-7).forEach((r) => uids.forEach((u) => {
      const st = (r.summary || {})[u];
      if (st && st.median_error_m != null) rows.push({ name: `${r.date.slice(5)} · ${mname(u)}`.slice(0, 26), v: st.median_error_m, color: miners[u].hex, label: fmtM(st.median_error_m) });
    }));
    barChart($("#dailyChart"), rows, { label: "median error per miner per day" });
    if (runs.length < 2) $("#dailyChart").insertAdjacentHTML("beforeend", `<p class="small muted">${runs.length} day of data so far (${esc(runs[0].network)}). One bar group per daily run.</p>`);
  }

  // ---------- simulation ----------
  const sim = D.sim;
  if (sim) {
    const sm = sim.miners;
    const su = Object.keys(sm).sort((a, b) => sm[b].weight - sm[a].weight);
    const col = (u) => (sm[u].role === "honest" ? "#5ec8b8" : "#e57d6b");
    $("#simNote").textContent = `${sim.tasks} fresh tasks (${sim.mode_counts.A} Mode A, ${sim.mode_counts.B} Mode B) on a local chain, ${sim.generated_at.slice(0, 10)}. Real run.`;
    barChart($("#simBars"), su.map((u) => ({ name: sm[u].short, v: sm[u].weight, color: col(u), label: pct(sm[u].weight) })), { label: "final weight per miner", max: 1 });
    const xs = sim.timeline.map((t) => t.tasks);
    lineChart($("#simLines"), su.map((u) => ({ color: col(u), width: sm[u].role === "honest" ? 2.5 : 1.5, dash: sm[u].role === "honest" ? "" : "5 4", v: sim.timeline.map((t) => t.ema[u] || 0) })), xs, { xlabel: "tasks", label: "score EMA over time" });
    $("#simBody").innerHTML = su.map((u) => {
      const m = sm[u];
      return `<tr><td><span class="tag ${m.role}">${m.role}</span> ${esc(m.short)}</td><td>${esc(m.attack)}</td><td>${esc(m.defence)}</td>
        <td class="num">${m.stats.mode_A.mean_score.toFixed(3)}</td><td class="num">${m.stats.mode_B.mean_score.toFixed(3)}</td><td class="num">${pct(m.weight_prd_rule)}</td><td class="num"><b>${pct(m.weight)}</b></td></tr>`;
    }).join("");
    $("#cfFacts").innerHTML = (sim.facts || []).map((f) => `<div class="glass fact"><div class="big">${esc(f.big)}</div><p>${esc(f.text)}</p></div>`).join("");
  }

  // ---------- how-it-works minis use real imagery ----------
  if (samples[0]) {
    document.querySelector(".mini-photo").style.backgroundImage = `url(data:image/jpeg;base64,${samples[0].query_b64})`;
    document.querySelector(".mini-map").style.backgroundImage = `url(data:image/jpeg;base64,${samples[0].map_b64})`;
    const tex = samples[Math.min(1, samples.length - 1)].map_b64;
    document.querySelector(".earth-tex").style.backgroundImage = `url(data:image/jpeg;base64,${tex})`;
  }

  // ---------- motion ----------
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!reduce) {
    [".badge", "h1", ".sub", ".live", ".side-card.left", ".side-card.right"].forEach((sel, i) => {
      const n = document.querySelector(sel);
      if (n) { n.classList.add(sel.startsWith(".side") ? "fade" : "rise"); n.style.animationDelay = 0.25 + i * 0.08 + "s"; }
    });
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".band .glass, .band .sec-head").forEach((n) => { n.classList.add("reveal"); io.observe(n); });
  }
  drawTask();
})();
