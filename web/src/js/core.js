/* Skyfix core: shared helpers (window.SKY), hero live panel, global motion.
   Section modules (nav.js, story.js, sections.js) run after this file and use window.SKY. */
(function () {
  "use strict";
  const D = window.SKYFIX_DATA || {};
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const COLORS = ["var(--m1)", "var(--m2)", "var(--m3)", "var(--m4)", "var(--m5)"];
  const HEX = ["#00e0b8", "#ffc21a", "#3d8bff", "#ff4d5e", "#7cf04a"];
  const fmtM = (m) => (m == null ? "—" : m < 10 ? m.toFixed(1) + " m" : m < 1000 ? Math.round(m) + " m" : (m / 1000).toFixed(2) + " km");
  const pct = (x) => (x == null ? "—" : Math.round(x * 100) + "%");
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.documentElement.dataset.cards = (new URLSearchParams(location.search).get("cards")) || "lg";
  if (location.hash === "#hero-b") document.body.dataset.hero = "b";

  function hav(lat1, lon1, lat2, lon2) {
    const R = 6371008.8, r = Math.PI / 180;
    const dp = (lat2 - lat1) * r, dl = (lon2 - lon1) * r;
    const a = Math.sin(dp / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
  }
  /** Run cb(el) once when el first enters the viewport (immediately under reduced motion). */
  function onView(el, cb, margin = "0px 0px -12% 0px") {
    if (!el) return;
    if (reduce || !("IntersectionObserver" in window)) { cb(el); return; }
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { io.unobserve(e.target); cb(e.target); } }), { rootMargin: margin });
    io.observe(el);
  }
  /** Animate a number into el.textContent; fmt(value) formats it. */
  function countUp(el, to, fmt = (v) => Math.round(v), ms = 1200) {
    if (!el) return;
    if (reduce) { el.textContent = fmt(to); return; }
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
      el.textContent = fmt(to * e);
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // ---------- data shared with section modules ----------
  const cfg = D.config || {};
  const live = D.live || {};
  const miners = live.miners || {};
  const uids = Object.keys(miners).sort((a, b) => (miners[a].rank ?? 99) - (miners[b].rank ?? 99));
  uids.forEach((u, i) => { miners[u].color = COLORS[i % COLORS.length]; miners[u].hex = HEX[i % HEX.length]; });
  const mname = (u) => (miners[u] && miners[u].label) || `UID ${u}`;
  const samples = live.samples || [];
  const bestErr = (s) => Math.min(...Object.values(s.answers).map((a) => (a.error_m == null ? 1e9 : a.error_m)));
  const bestSampleIndex = samples.length ? samples.reduce((b, s, i) => (bestErr(s) < bestErr(samples[b]) ? i : b), 0) : 0;
  const img = (b64) => "data:image/jpeg;base64," + b64;
  window.SKY = { D, cfg, live, miners, uids, mname, samples, bestErr, bestSampleIndex, img, $, $$, fmtM, pct, esc, hav, onView, countUp, reduce, HEX };

  // ---------- network badge / footer links ----------
  const badge = $("#netBadge");
  if (cfg.netuid != null && cfg.network === "test") {
    badge.textContent = `Live on Bittensor testnet · NetUID ${cfg.netuid}`;
    $("#footNet").textContent = `Testnet NetUID ${cfg.netuid}`;
  } else {
    badge.parentElement.classList.add("pending");
    badge.textContent = "Localnet demo · testnet NetUID pending";
  }
  if (cfg.github) {
    $("#ghLink").href = cfg.github;
    const d = $("#docsLink");
    if (d) d.href = cfg.github + "/tree/main/docs";
    $$(".docLink").forEach((a) => { a.href = cfg.github + "/blob/main/" + a.dataset.doc; a.target = "_blank"; a.rel = "noopener"; });
  }
  if (cfg.video) { const v = $("#videoLink"); v.href = cfg.video; v.hidden = false; v.target = "_blank"; v.rel = "noopener"; }
  const tb = $("#testnetBtn");
  if (tb) {
    if (cfg.explorer_url) tb.href = cfg.explorer_url;
    else { tb.setAttribute("aria-disabled", "true"); tb.removeAttribute("target"); tb.title = "Testnet NetUID pending"; tb.addEventListener("click", (e) => e.preventDefault()); }
  }

  // ---------- hero live panel ----------
  let idx = bestSampleIndex, trying = false, you = null, timer = null, paused = false;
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
  const mPerUnit = (s) => hav(s.bounds[1], s.bounds[0], s.bounds[1], s.bounds[2]) / 1000;
  function drawTask() {
    if (!samples.length) { $("#taskMeta").textContent = "No run data yet."; return; }
    const s = samples[idx];
    $("#taskIdx").textContent = `${idx + 1} / ${samples.length}`;
    $("#queryImg").src = img(s.query_b64);
    $("#mapImg").src = img(s.map_b64);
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
    order.forEach((u, i) => {
      const a = s.answers[u];
      const li = document.createElement("li");
      li.style.setProperty("--d", 0.35 + i * 0.12 + "s");
      li.style.setProperty("--c", miners[u].hex);
      li.innerHTML = `<span class="sw" style="background:${miners[u].color}"></span><span>${esc(mname(u))}<small>${a.ok === false ? esc(a.err || "no answer") : "radius " + fmtM(a.radius_m)}</small></span><b>${fmtM(a.error_m)}</b>`;
      list.appendChild(li);
      if (a.lat == null || a.ok === false) return;
      const p = toXY(s, a.lat, a.lon);
      const r = Math.min(600, (a.radius_m || 0) / mpu);
      const g = el("g", { class: "pin", style: `--d:${0.3 + i * 0.15}s` }, svg);
      el("circle", { cx: p[0], cy: p[1], r: Math.max(r, 6), fill: miners[u].hex + "14", stroke: miners[u].hex, "stroke-opacity": .55, "stroke-dasharray": "6 6", "stroke-width": 2 }, g);
      el("line", { class: "pin-line", x1: p[0], y1: p[1], x2: k[0], y2: k[1], stroke: miners[u].hex, "stroke-opacity": .6, "stroke-width": 2 }, g);
      el("circle", { cx: p[0], cy: p[1], r: 9, fill: miners[u].hex, stroke: "#000", "stroke-width": 3 }, g);
    });
    const kg = el("g", { class: "pin key", style: "--d:.1s" }, svg);
    el("circle", { cx: k[0], cy: k[1], r: 22, fill: "#ffffff22" }, kg);
    el("circle", { cx: k[0], cy: k[1], r: 10, fill: "#fff", stroke: "#000", "stroke-width": 3 }, kg);
    const best = order[0] && s.answers[order[0]];
    if (best && best.error_m != null) {
      const t = el("text", { class: "pin", style: "--d:.8s", x: Math.min(900, k[0] + 18), y: Math.max(36, k[1] - 22), fill: "#fff", "font-size": 30, "font-weight": 500, "paint-order": "stroke", stroke: "#000", "stroke-width": 6 }, svg);
      t.textContent = "best: " + fmtM(best.error_m);
    }
    const ping = $("#ping");
    ping.style.left = k[0] / 10 + "%";
    ping.style.top = k[1] / 10 + "%";
    ping.classList.remove("go"); void ping.offsetWidth; ping.classList.add("go");
    const live = $(".live");
    live.classList.remove("swap"); void live.offsetWidth; live.classList.add("swap");
    you = null; if (!trying) $("#tryResult").hidden = true;
  }
  function go(d) { idx = (idx + d + samples.length) % samples.length; drawTask(); restartAuto(); }
  $("#prevTask").onclick = () => go(-1);
  $("#nextTask").onclick = () => go(1);
  // autoplay through real tasks; pauses on hover, focus and while trying
  const bar = $("#autoBar");
  let heroVisible = true;
  function restartAuto() {
    clearInterval(timer);
    if (reduce || paused || trying || !heroVisible || samples.length < 2) { bar && bar.classList.remove("run"); return; }
    if (bar) { bar.classList.remove("run"); void bar.offsetWidth; bar.classList.add("run"); }
    timer = setInterval(() => { idx = (idx + 1) % samples.length; drawTask(); if (bar) { bar.classList.remove("run"); void bar.offsetWidth; bar.classList.add("run"); } }, 7000);
  }
  const liveCard = $(".live");
  liveCard.addEventListener("mouseenter", () => { paused = true; restartAuto(); });
  liveCard.addEventListener("mouseleave", () => { paused = false; restartAuto(); });
  liveCard.addEventListener("focusin", () => { paused = true; restartAuto(); });
  $("#tryBtn").onclick = () => {
    trying = !trying;
    $("#tryBtn").setAttribute("aria-pressed", trying);
    $("#mapWrap").classList.toggle("trying", trying);
    const r = $("#tryResult");
    r.hidden = !trying;
    r.textContent = trying ? "Find the drone photo on the map and click where you think its centre is." : "";
    restartAuto();
  };
  $("#mapWrap").addEventListener("click", (e) => {
    if (!trying || !samples.length) return;
    const s = samples[idx];
    const box = e.currentTarget.getBoundingClientRect();
    const fx = (e.clientX - box.left) / box.width, fy = (e.clientY - box.top) / box.height;
    const [minLon, minLat, maxLon, maxLat] = s.bounds;
    const err = hav(s.key[0], s.key[1], maxLat - fy * (maxLat - minLat), minLon + fx * (maxLon - minLon));
    const svg = $("#mapSvg");
    if (you) you.remove();
    you = el("g", { class: "pin", style: "--d:0s" }, svg);
    el("circle", { cx: fx * 1000, cy: fy * 1000, r: 11, fill: "none", stroke: "#fff", "stroke-width": 4 }, you);
    el("line", { x1: fx * 1000 - 18, y1: fy * 1000, x2: fx * 1000 + 18, y2: fy * 1000, stroke: "#fff", "stroke-width": 3 }, you);
    el("line", { x1: fx * 1000, y1: fy * 1000 - 18, x2: fx * 1000, y2: fy * 1000 + 18, stroke: "#fff", "stroke-width": 3 }, you);
    const errs = Object.values(s.answers).filter((a) => a.error_m != null).map((a) => a.error_m).sort((a, b) => a - b);
    const beat = errs.filter((m) => m > err).length;
    $("#tryResult").textContent = `You are ${fmtM(err)} off (score ${Math.exp(-err / 30).toFixed(2)}). ` +
      (errs.length ? `Best miner: ${fmtM(errs[0])}. You beat ${beat} of ${errs.length} miners on this task.` : "");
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
    node.style.setProperty("--c", m.hex);
    const smp = samples.find((x) => x.answers && x.answers[u]) || samples[0];
    if (smp) node.style.setProperty("--img", `url(${img(smp.map_b64)})`);
    node.innerHTML = `<h3><span class="sw" style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${m.color};margin-right:7px"></span>${esc(mname(u))}</h3>
      <div class="sub2">UID ${u} · ${esc(m.model || "")}</div>
      <div class="big">${pct(st.within_30m)}</div>
      <div class="delta">of tasks found within 30 m · median ${fmtM(st.median_error_m)}</div>${spark(m.errors || [], m.hex)}`;
  }
  sideCard($("#sideLeft"), uids[1]);
  sideCard($("#sideRight"), uids[0]);
  // hero scene: a real aerial map behind the glass, and one warm light under the live panel
  // ---------- liquid glass ----------
  // Each hero glass holds its own copy of the aerial photo, aligned pixel for pixel with the photo behind it,
  // and runs it through an SVG filter: a light blur, a displacement map that bends the image inward along a
  // 32px rim (the lens edge of thick glass), and a saturation lift. The filter runs on a static element, so
  // the browser draws it once and scrolling costs nothing (a live backdrop-filter is redone every frame).
  {
    const glass = $$(".stage .live, .stage .side-card");
    const tex = $(".hs-tex"), scene = $(".hero-scene");
    const photo = tex && (getComputedStyle(tex).backgroundImage.match(/url\([^)]*\)/) || [])[0];
    if (document.documentElement.dataset.cards === "lg" && glass.length && photo) {
      const NS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("width", "0"); svg.setAttribute("height", "0"); svg.setAttribute("aria-hidden", "true");
      svg.style.position = "absolute";
      document.body.appendChild(svg);
      const mapFor = (w, h, r, band) => {
        const c = document.createElement("canvas"); c.width = w; c.height = h;
        const ctx = c.getContext("2d"), im = ctx.createImageData(w, h), d = im.data;
        const hw = w / 2, hh = h / 2;
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
          const px = x + 0.5 - hw, py = y + 0.5 - hh;
          const qx = Math.abs(px) - (hw - r), qy = Math.abs(py) - (hh - r);
          const ox = Math.max(qx, 0), oy = Math.max(qy, 0), out = Math.hypot(ox, oy);
          const e = -(out + Math.min(Math.max(qx, qy), 0) - r);
          let dx = 0, dy = 0;
          if (e > 0 && e < band) {
            let nx, ny;
            if (qx > 0 && qy > 0) { nx = ox / out; ny = oy / out; } else if (qx > qy) { nx = 1; ny = 0; } else { nx = 0; ny = 1; }
            const t = 1 - e / band, m = t * t;
            dx = -Math.sign(px) * nx * m; dy = -Math.sign(py) * ny * m;
          }
          const i = (y * w + x) * 4;
          d[i] = 128 + dx * 127; d[i + 1] = 128 + dy * 127; d[i + 2] = 128; d[i + 3] = 255;
        }
        ctx.putImageData(im, 0, 0);
        return c.toDataURL();
      };
      const filterFor = (i, w, h, r) => {
        const id = `lg-${i}-${w}x${h}`;
        if (document.getElementById(id)) return id;
        const old = svg.querySelector(`[id^="lg-${i}-"]`); if (old) old.remove();
        const f = document.createElementNS(NS, "filter");
        f.setAttribute("id", id); f.setAttribute("x", "0"); f.setAttribute("y", "0");
        f.setAttribute("width", w); f.setAttribute("height", h);
        f.setAttribute("filterUnits", "userSpaceOnUse"); f.setAttribute("primitiveUnits", "userSpaceOnUse");
        f.setAttribute("color-interpolation-filters", "sRGB");
        f.innerHTML = `<feGaussianBlur in="SourceGraphic" stdDeviation="1.6" edgeMode="duplicate" result="b"/>
          <feImage color-interpolation-filters="sRGB" href="${mapFor(w, h, r, 32)}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="m"/>
          <feDisplacementMap color-interpolation-filters="sRGB" in="b" in2="m" scale="96" xChannelSelector="R" yChannelSelector="G" result="d"/>
          <feColorMatrix in="d" type="saturate" values="1.6"/>`;
        svg.appendChild(f);
        return id;
      };
      const IW = 1440, IH = 900; // hero-aerial.jpg
      const sync = () => {
        const bw = tex.offsetWidth, bh = tex.offsetHeight;
        if (!bw || !bh) return;
        const s = Math.max(bw / IW, bh / IH), iw = IW * s, ih = IH * s;
        const px = (bw - iw) * 0.5, py = (bh - ih) * 0.34;
        glass.forEach((el, i) => {
          let bg = el.querySelector(":scope > .lg-bg");
          if (!bg) { bg = document.createElement("i"); bg.className = "lg-bg"; bg.setAttribute("aria-hidden", "true"); el.prepend(bg); }
          const w = el.offsetWidth, h = el.offsetHeight;
          if (w < 40 || h < 40) return;
          const gx = scene.offsetLeft - el.offsetLeft, gy = scene.offsetTop - el.offsetTop;
          bg.style.background = `linear-gradient(#04060d 0, rgba(4,6,13,0) 170px) ${gx}px ${gy}px / ${bw}px ${bh}px no-repeat,
            radial-gradient(75% 70% at 50% 45%, transparent 45%, rgba(4,6,13,.6) 100%) ${gx}px ${gy}px / ${bw}px ${bh}px no-repeat,
            ${photo} ${gx + px}px ${gy + py}px / ${iw}px ${ih}px no-repeat`;
          const r = parseFloat(getComputedStyle(el).borderTopLeftRadius) || 22;
          bg.style.filter = `url(#${filterFor(i, w, h, r)})`;
        });
      };
      sync();
      document.documentElement.classList.add("lg-static");
      let rt; const later = () => { clearTimeout(rt); rt = setTimeout(sync, 120); };
      if ("ResizeObserver" in window) { const ro = new ResizeObserver(later); glass.forEach((el) => ro.observe(el)); ro.observe(tex); }
      addEventListener("resize", later, { passive: true });
    }
  }
  {
    const sc = $(".hero-scene");
    const pick = samples[bestSampleIndex] || samples[0];
    if (sc && pick) sc.style.setProperty("--scene", `url(${img(pick.map_b64)})`);
  }

  // ---------- global motion ----------
  const prog = $("#progress");
  const earth = $(".earth");
  let ticking = false;
  function onScroll() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      const h = document.documentElement.scrollHeight - innerHeight;
      if (prog) prog.style.transform = `scaleX(${h > 0 ? scrollY / h : 0})`;
      ticking = false;
    });
  }
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  if (!reduce && matchMedia("(pointer: fine)").matches) {
    const glow = $("#cursorGlow");
    addEventListener("pointermove", (e) => {
      if (glow) glow.style.transform = `translate(${e.clientX - 300}px, ${e.clientY - 300}px)`;
      const t = e.target.closest && e.target.closest(".glass, .side-card, .faq-item, .live");
      if (t) { const b = t.getBoundingClientRect(); t.style.setProperty("--mx", e.clientX - b.left + "px"); t.style.setProperty("--my", e.clientY - b.top + "px"); }
    }, { passive: true });
    // gentle 3D tilt on .tilt cards
    $$(".tilt").forEach((n) => {
      n.addEventListener("pointermove", (e) => {
        const b = n.getBoundingClientRect(), x = (e.clientX - b.left) / b.width - 0.5, y = (e.clientY - b.top) / b.height - 0.5;
        n.style.transform = `perspective(900px) rotateX(${(-y * 5).toFixed(2)}deg) rotateY(${(x * 7).toFixed(2)}deg) translateY(-2px)`;
      });
      n.addEventListener("pointerleave", () => { n.style.transform = ""; });
    });
    // side cards follow the mouse a little
    const sl = $("#sideLeft"), sr = $("#sideRight");
    $(".hero").addEventListener("pointermove", (e) => {
      const x = e.clientX / innerWidth - 0.5, y = e.clientY / innerHeight - 0.5;
      if (sl) sl.style.translate = `${x * -10}px ${y * -8}px`;
      if (sr) sr.style.translate = `${x * 10}px ${y * -8}px`;
    });
  }

  if (!reduce) {
    [".badge", "h1", ".sub", ".live", ".side-card.left", ".side-card.right"].forEach((sel, i) => {
      const n = $(sel);
      if (n) { n.classList.add(sel.startsWith(".side") ? "fade" : "rise"); n.style.animationDelay = 0.55 + i * 0.08 + "s"; }
    });
  }
  // .reveal elements anywhere: fade up when they enter the viewport (staggered within a parent)
  $$(".reveal").forEach((n) => {
    const sib = n.parentElement ? $$(":scope > .reveal", n.parentElement) : [n];
    n.style.transitionDelay = Math.min(sib.indexOf(n), 6) * 70 + "ms";
    onView(n, () => n.classList.add("in"));
  });

  // pause what nobody can see: hero autoplay off-screen, looping CSS animations in off-screen sections
  if ("IntersectionObserver" in window) {
    new IntersectionObserver((es) => { heroVisible = es[0].isIntersecting; restartAuto(); }).observe(liveCard);
    const off = new IntersectionObserver((es) => es.forEach((e) => e.target.classList.toggle("is-off", !e.isIntersecting)), { rootMargin: "200px 0px" });
    $$("main > section, .band, .hero").forEach((n) => off.observe(n));
  }

  drawTask();
  restartAuto();
  // let every section lay out once (so its real height is remembered), then let the browser skip off-screen ones
  addEventListener("load", () => setTimeout(() => requestAnimationFrame(() => document.documentElement.classList.add("cv-ready")), 300));
})();
