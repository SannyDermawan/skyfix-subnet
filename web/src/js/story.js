/* Skyfix story sections: #problem (GPS jam illustration), #answer (real photo-to-map match), #how (flow + score demo).
   Runs after core.js and uses window.SKY. Every number shown comes from SKYFIX_DATA; the #problem scene is labelled "Illustration". */
(function () {
  "use strict";
  const S = window.SKY;
  if (!S) return;
  const { $, samples, miners, uids, mname, img, onView, countUp, reduce, HEX } = S;
  const live = S.live || {};
  const qa = (sel, r = document) => Array.from(r.querySelectorAll(sel));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const fmtE = (m) => (m == null ? "—" : m < 1 ? m.toFixed(2) + " m" : m < 10 ? m.toFixed(1) + " m" : m < 1000 ? Math.round(m) + " m" : (m / 1000).toFixed(2) + " km");
  const areaName = (a) => (a || "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()).replace(/ (\w\w)$/, (_, s) => ", " + s.toUpperCase());
  const hex = (u, i = 0) => (miners[u] && miners[u].hex) || HEX[i % HEX.length];
  const MAP_M = 1200; // reference maps are 1.2 km square, north up
  function mulberry32(a) {
    return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  /** cb(true/false) whenever el enters/leaves the (expanded) viewport. */
  function watch(el, cb, margin = "80px") {
    if (!("IntersectionObserver" in window)) { cb(true); return; }
    new IntersectionObserver((es) => es.forEach((e) => cb(e.isIntersecting)), { rootMargin: margin }).observe(el);
  }
  const frac = (s, lat, lon) => { const [a, b, c, d] = s.bounds; return [(lon - a) / (c - a), (d - lat) / (d - b)]; };
  function bestUid(s) {
    let bu = null;
    for (const u of Object.keys(s.answers || {})) {
      const a = s.answers[u];
      if (a.error_m == null || a.ok === false || a.lat == null) continue;
      if (bu == null || a.error_m < s.answers[bu].error_m) bu = u;
    }
    return bu;
  }
  const normRot = (d) => { d = ((d % 360) + 360) % 360; return d > 180 ? d - 360 : d; };

  /* =====================================================================
     1. #problem — illustration: GPS drifts when jammed, camera fix stays on the path
     ===================================================================== */
  function problem() {
    const scene = $("#sceneProblem"), btn = $("#jamBtn"), path = $("#stTruePath");
    if (!scene || !btn || !path || !path.getTotalLength) return;
    const drone = $("#stDrone"), body = $(".st-drone-body", scene), foot = $("#stFoot"), gpsDot = $("#stGpsDot"), link = $("#stGpsLink");
    const gTrail = $("#stGpsTrail"), cTrail = $("#stCamTrail"), gTxt = $("#stGpsTxt"), hint = $("#jamHint");
    const bg = samples.find((s) => s.area === "phoenix_az") || samples[samples.length - 1];
    if (bg) $("#stProbMap").setAttribute("href", img(bg.map_b64));

    const L = path.getTotalLength(), PERIOD = 12;
    let rng = mulberry32(11), t = 0.12, jam = false, auto = !reduce, autoClock = 0, visible = false, raf = 0, last = 0;
    let off = { x: 0, y: 0 }, jit = { x: 0, y: 0 }, dir = 0, jumpClock = 0;
    let gHist = [], cHist = [];
    let P = { x: 0, y: 0 }, G = { x: 0, y: 0 }, head = 0;

    function step(dt) {
      t += dt / PERIOD;
      if (t >= 1) { t -= 1; gHist = []; cHist = []; }
      const p = path.getPointAtLength(t * L), q = path.getPointAtLength(Math.min(L, t * L + 3));
      P = { x: p.x, y: p.y };
      head = Math.atan2(q.y - p.y, q.x - p.x);
      let amp;
      if (jam) {
        dir += (rng() - 0.5) * 5 * dt;
        const r = Math.hypot(off.x, off.y);
        if (r > 140) { const back = Math.atan2(-off.y, -off.x); let d = back - dir; d = Math.atan2(Math.sin(d), Math.cos(d)); dir += d * 3 * dt; }
        off.x += Math.cos(dir) * 95 * dt;
        off.y += Math.sin(dir) * 95 * dt;
        jumpClock -= dt;
        if (jumpClock <= 0) { jumpClock = 0.7 + rng() * 1.3; off.x += (rng() - 0.5) * 80; off.y += (rng() - 0.5) * 80; }
        amp = 8;
      } else {
        const k = Math.exp(-dt * 2.4);
        off.x *= k; off.y *= k;
        amp = 1.4;
      }
      jit.x += ((rng() - 0.5) * 2 * amp - jit.x) * 0.35;
      jit.y += ((rng() - 0.5) * 2 * amp - jit.y) * 0.35;
      G = { x: clamp(P.x + off.x + jit.x, 10, 630), y: clamp(P.y + off.y + jit.y, 10, 410) };
      cHist.push(P.x.toFixed(1) + "," + P.y.toFixed(1));
      gHist.push(G.x.toFixed(1) + "," + G.y.toFixed(1));
      if (cHist.length > 170) cHist.shift();
      if (gHist.length > 230) gHist.shift();
    }
    function render() {
      const deg = (head * 180) / Math.PI;
      drone.setAttribute("transform", `translate(${P.x.toFixed(1)} ${P.y.toFixed(1)})`);
      body.setAttribute("transform", `rotate(${deg.toFixed(1)})`);
      foot.setAttribute("transform", `translate(${P.x.toFixed(1)} ${P.y.toFixed(1)}) rotate(${deg.toFixed(1)})`);
      gpsDot.setAttribute("transform", `translate(${G.x.toFixed(1)} ${G.y.toFixed(1)})`);
      const dist = Math.hypot(G.x - P.x, G.y - P.y);
      link.setAttribute("x1", P.x.toFixed(1)); link.setAttribute("y1", P.y.toFixed(1));
      link.setAttribute("x2", G.x.toFixed(1)); link.setAttribute("y2", G.y.toFixed(1));
      link.setAttribute("stroke-opacity", clamp((dist - 12) / 60, 0, 0.6).toFixed(2));
      cTrail.setAttribute("points", cHist.join(" "));
      gTrail.setAttribute("points", gHist.join(" "));
      gTrail.setAttribute("stroke-opacity", jam || dist > 20 ? "0.9" : "0.35");
    }
    function frame(now) {
      raf = 0;
      if (!visible) return;
      const dt = Math.min(0.05, (now - last) / 1000 || 0.016);
      last = now;
      if (auto) {
        autoClock += dt;
        if (!jam && autoClock > 2.4) setJam(true, false);
        else if (jam && autoClock > 6.8) setJam(false, false);
      }
      step(dt);
      render();
      raf = requestAnimationFrame(frame);
    }
    function staticFrame() {
      // reduced motion: simulate a few seconds off-screen, draw one frame
      rng = mulberry32(11); t = 0.42; off = { x: 0, y: 0 }; jit = { x: 0, y: 0 }; gHist = []; cHist = []; dir = 0.6; jumpClock = 0.5;
      for (let i = 0; i < 200; i++) step(1 / 60);
      render();
    }
    function setJam(on, byUser) {
      jam = on;
      autoClock = 0;
      scene.classList.toggle("jam", on);
      btn.setAttribute("aria-pressed", String(on));
      $("#jamLabel").textContent = on ? "Restore GPS" : "Jam GPS";
      $("#stGpsState").textContent = on ? "Jammed" : "Locked";
      gTxt.textContent = on ? "GPS (wrong)" : "GPS";
      if (on) { dir = rng() * Math.PI * 2; jumpClock = 0.35; }
      if (byUser) {
        auto = false;
        if (hint) hint.style.opacity = "0";
        $("#jamLive").textContent = on ? "GPS jammed. The GPS position wanders off; the camera fix stays on the true path." : "GPS restored.";
      }
      if (reduce) staticFrame();
    }
    btn.addEventListener("click", () => setJam(!jam, true));
    if (reduce) { setJam(true, false); return; }
    step(0); render();
    watch(scene, (v) => {
      visible = v;
      if (v && !raf) { last = performance.now(); raf = requestAnimationFrame(frame); }
    });
  }

  /* =====================================================================
     2. #answer — a real task: the drone photo flies onto the map at the true spot
     ===================================================================== */
  function answer() {
    const box = $("#matchBox");
    if (!box) return;
    if (!samples.length) { box.hidden = true; $("#ansErr").textContent = "—"; $("#ansErrNote").textContent = "No run data yet."; return; }
    const photo = $("#matchPhoto"), frameEl = $("#matchPhotoFrame"), fig = $(".st-photo", box), map = $("#matchMap"), wrap = $("#matchMapWrap");
    const fly = $("#matchFly"), svg = $("#matchSvg"), ret = $("#matchReticle"), lab = $("#matchLabel"), phases = qa("#matchPhases li");
    const errEl = $("#ansErr"), note = $("#ansErrNote"), cap = $("#matchCap"), picker = $("#matchPicker");
    const NS = "http://www.w3.org/2000/svg";
    let idx = S.bestSampleIndex, run = 0, landed = false;

    function geom(s) {
      const wr = wrap.getBoundingClientRect(), fr = fig.getBoundingClientRect();
      const W = wr.width, [fx, fy] = frac(s, s.key[0], s.key[1]);
      const size = (W * (s.meta && s.meta.footprint_m ? s.meta.footprint_m : 250)) / MAP_M;
      return {
        W,
        end: { cx: fx * W, cy: fy * wr.height, size },
        start: { cx: fr.left + fr.width / 2 - wr.left, cy: fr.top + fr.width / 2 - wr.top, size: fr.width },
        rot: normRot((s.meta && s.meta.rot_deg) || 0),
      };
    }
    function placeFinal(s) {
      const g = geom(s);
      fly.style.width = fly.style.height = g.end.size + "px";
      fly.style.left = g.end.cx - g.end.size / 2 + "px";
      fly.style.top = g.end.cy - g.end.size / 2 + "px";
      fly.style.transform = `rotate(${g.rot}deg)`;
      return g;
    }
    function pins(s) {
      svg.innerHTML = "";
      const W = wrap.getBoundingClientRect().width || 400, u = 1000 / W;
      const [kx, ky] = frac(s, s.key[0], s.key[1]);
      const order = Object.keys(s.answers).filter((k) => s.answers[k].lat != null && s.answers[k].ok !== false).sort((a, b) => s.answers[b].error_m - s.answers[a].error_m);
      order.forEach((k, i) => {
        const a = s.answers[k], [x, y] = frac(s, a.lat, a.lon), c = hex(k, i);
        const g = document.createElementNS(NS, "g");
        const d = (0.25 + i * 0.12).toFixed(2) + "s";
        g.innerHTML = `<line class="st-pin-line" style="--d:${d}" x1="${x * 1000}" y1="${y * 1000}" x2="${kx * 1000}" y2="${ky * 1000}" stroke="${c}" stroke-width="${2 * u}" stroke-opacity=".8"/>` +
          `<circle class="st-pin" style="--d:${d}" cx="${x * 1000}" cy="${y * 1000}" r="${7 * u}" fill="${c}" stroke="#000" stroke-width="${2.5 * u}"/>`;
        svg.appendChild(g);
      });
      const kg = document.createElementNS(NS, "g");
      kg.innerHTML = `<circle class="st-key-ping" cx="${kx * 1000}" cy="${ky * 1000}" r="${12 * u}" fill="none" stroke="#fff" stroke-width="${2 * u}"/>` +
        `<circle class="st-pin" style="--d:.05s" cx="${kx * 1000}" cy="${ky * 1000}" r="${11 * u}" fill="none" stroke="#fff" stroke-width="${3 * u}"/>` +
        `<circle class="st-pin" style="--d:.05s" cx="${kx * 1000}" cy="${ky * 1000}" r="${3.5 * u}" fill="#fff"/>`;
      svg.appendChild(kg);
    }
    function labelFor(s) {
      const bu = bestUid(s);
      if (!bu) { lab.textContent = ""; return null; }
      const a = s.answers[bu], [x, y] = frac(s, a.lat, a.lon);
      lab.style.left = clamp(x, 0.14, 0.86) * 100 + "%";
      lab.style.top = y * 100 + "%";
      lab.classList.toggle("below", y < 0.2);
      lab.innerHTML = `<i style="background:${hex(bu)}"></i>${S.esc(fmtE(a.error_m))} off`;
      return bu;
    }
    function setPhase(n) { phases.forEach((li, i) => { li.classList.toggle("on", i <= n); li.classList.toggle("done", i < n || n >= 2); }); }
    function prep(i) {
      run++;
      idx = i;
      const s = samples[i];
      landed = false;
      fly.getAnimations().forEach((a) => a.cancel());
      ret.getAnimations().forEach((a) => a.cancel());
      fly.classList.remove("show", "landed");
      ret.style.opacity = "0";
      frameEl.classList.remove("out", "scan");
      svg.classList.remove("show");
      lab.classList.remove("show");
      setPhase(-1);
      photo.src = img(s.query_b64);
      map.src = img(s.map_b64);
      fly.src = photo.src;
      const area = areaName(s.area), m = s.meta || {};
      cap.textContent = `Reference map · 1.2 km · north up · ${area} · map ${m.year_map ?? ""}, photo ${s.mode === "A" ? m.year_query ?? "" : "year kept secret"}`;
      const bu = bestUid(s), n = Object.keys(s.answers).length;
      errEl.textContent = "—";
      note.textContent = bu ? `Best of ${n} miners (${mname(bu)}) on this real task · ${area}` : "No valid answer on this task";
      qa(".st-pick", picker).forEach((b) => {
        const on = +b.dataset.i === i;
        b.setAttribute("aria-pressed", String(on));
        if (on) picker.scrollTo({ left: b.offsetLeft - picker.clientWidth / 2 + b.offsetWidth / 2, behavior: reduce ? "auto" : "smooth" });
      });
      return s;
    }
    function finish(s) {
      landed = true;
      placeFinal(s);
      fly.classList.add("show", "landed");
      frameEl.classList.add("out");
      pins(s);
      svg.classList.add("show");
      const bu = labelFor(s);
      lab.classList.add("show");
      setPhase(2);
      return bu;
    }
    function play(i, animate) {
      const s = prep(i), r = run;
      if (!animate || reduce) {
        const bu = finish(s);
        if (bu) errEl.textContent = fmtE(s.answers[bu].error_m);
        return;
      }
      const T = (ms, fn) => setTimeout(() => { if (r === run) fn(); }, ms);
      const ready = Promise.all([photo, map].map((im) => (im.decode ? im.decode().catch(() => {}) : Promise.resolve())));
      ready.then(() => {
        if (r !== run) return;
        setPhase(0);
        void frameEl.offsetWidth;
        frameEl.classList.add("scan");
        T(950, () => {
          setPhase(1);
          // search: the reticle hops over the map, then settles on the true spot
          const g = geom(s), rr = mulberry32(i * 97 + 5), W = g.W;
          const hop = () => ({ x: (0.15 + rr() * 0.7) * W, y: (0.15 + rr() * 0.7) * W });
          const a = hop(), b = hop(), c = hop();
          ret.style.opacity = "1";
          ret.animate([
            { transform: `translate(${W / 2}px, ${W / 2}px) scale(1.6)`, opacity: 0 },
            { transform: `translate(${a.x}px, ${a.y}px) scale(1)`, opacity: 1, offset: 0.25 },
            { transform: `translate(${b.x}px, ${b.y}px) scale(1)`, opacity: 1, offset: 0.5 },
            { transform: `translate(${c.x}px, ${c.y}px) scale(1)`, opacity: 1, offset: 0.72 },
            { transform: `translate(${g.end.cx}px, ${g.end.cy}px) scale(.8)`, opacity: 1 },
          ], { duration: 1250, easing: "cubic-bezier(.45,0,.25,1)", fill: "forwards" });
        });
        T(2150, () => {
          const g = placeFinal(s);
          const dx = g.start.cx - g.end.cx, dy = g.start.cy - g.end.cy, k = g.start.size / g.end.size;
          fly.classList.add("show");
          frameEl.classList.add("out");
          const anim = fly.animate([
            { transform: `translate(${dx}px, ${dy}px) scale(${k}) rotate(0deg)` },
            { transform: `translate(${dx * 0.45}px, ${dy * 0.45 - 36}px) scale(${1 + (k - 1) * 0.55}) rotate(${g.rot * 0.35}deg)`, offset: 0.45 },
            { transform: `translate(0px, 0px) scale(1) rotate(${g.rot}deg)` },
          ], { duration: 1350, easing: "cubic-bezier(.6,0,.2,1)" });
          anim.onfinish = () => {
            if (r !== run) return;
            const bu = finish(s);
            ret.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 500, fill: "forwards" });
            if (bu) countUp(errEl, s.answers[bu].error_m, fmtE, 1100);
          };
        });
      });
    }
    // picker: every real sample, with its best miner error
    samples.forEach((s, i) => {
      const bu = bestUid(s);
      const b = document.createElement("button");
      b.type = "button";
      b.className = "st-pick";
      b.dataset.i = i;
      b.setAttribute("aria-pressed", "false");
      b.setAttribute("aria-label", `Task ${i + 1}, ${areaName(s.area)}, best miner ${bu ? fmtE(s.answers[bu].error_m) : "no answer"} off`);
      b.innerHTML = `<img alt="" src="${img(s.query_b64)}" loading="lazy">${bu ? S.esc(fmtE(s.answers[bu].error_m)) : "—"}`;
      b.addEventListener("click", () => play(i, true));
      picker.appendChild(b);
    });
    $("#replayMatch").addEventListener("click", () => play(idx, true));
    const peek = $("#peekBtn");
    peek.addEventListener("click", () => {
      const on = peek.getAttribute("aria-pressed") !== "true";
      peek.setAttribute("aria-pressed", String(on));
      wrap.classList.toggle("peek", on);
    });
    if ("ResizeObserver" in window) {
      new ResizeObserver(() => { if (landed) { const s = samples[idx]; placeFinal(s); pins(s); svg.classList.add("show"); } }).observe(wrap);
    }
    prep(idx);
    onView(box, () => play(idx, true), "0px 0px -22% 0px");
  }

  /* =====================================================================
     3. #how — four steps light up as you scroll; a packet runs along the rail
     ===================================================================== */
  function how() {
    const flow = $("#stFlow");
    if (!flow) return;
    const steps = qa(".st-step", flow), nodes = steps.map((s) => $(".st-node", s));
    const rail = $("#stRail"), fill = $("#stRailFill"), pk = $("#stPacket"), pk2 = $("#stPacket2");
    buildMinis();

    let pts = [], vertical = false, visible = false, raf = 0, loopT = 0, last = 0, lit = -2, pingAt = -1;
    function measure() {
      const fr = flow.getBoundingClientRect();
      pts = nodes.map((n) => { const r = n.getBoundingClientRect(); return { x: r.left + r.width / 2 - fr.left, y: r.top + r.height / 2 - fr.top }; });
      const a = pts[0], b = pts[pts.length - 1];
      vertical = Math.abs(b.y - a.y) > Math.abs(b.x - a.x) * 1.5;
      if (vertical) Object.assign(rail.style, { left: a.x - 1 + "px", top: a.y + "px", width: "2px", height: b.y - a.y + "px" });
      else Object.assign(rail.style, { left: a.x + "px", top: a.y - 1 + "px", width: b.x - a.x + "px", height: "2px" });
    }
    const at = (p) => {
      const i = clamp(Math.floor(p), 0, pts.length - 2), f = clamp(p - i, 0, 1), a = pts[i], b = pts[i + 1];
      return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f };
    };
    function progress(top) {
      const vh = innerHeight;
      if (!vertical && Math.abs(pts[0].y - pts[pts.length - 1].y) < 2) {
        const y = top + pts[0].y;
        return ((vh * 0.82 - y) / (vh * 0.36)) * 3;
      }
      const yt = vh * 0.62;
      const ys = pts.map((p) => top + p.y);
      if (yt < ys[0]) return (yt - ys[0]) / 200;
      for (let i = 0; i < ys.length - 1; i++) {
        if (yt < ys[i + 1]) return i + (ys[i + 1] - ys[i] > 1 ? (yt - ys[i]) / (ys[i + 1] - ys[i]) : 1);
      }
      return ys.length - 1 + 0.01;
    }
    function setLit(n) {
      if (n === lit) return;
      lit = n;
      steps.forEach((s, i) => s.classList.toggle("on", i <= n));
    }
    function frame(now) {
      raf = 0;
      if (!visible) return;
      const dt = Math.min(0.05, (now - last) / 1000 || 0.016);
      last = now;
      const top = flow.getBoundingClientRect().top;
      const p = progress(top), pc = clamp(p, 0, 3);
      setLit(p < -0.02 ? -1 : Math.floor(pc + 0.04));
      const pos = at(pc);
      pk.style.transform = `translate3d(${pos.x.toFixed(1)}px, ${pos.y.toFixed(1)}px, 0)`;
      pk.classList.toggle("show", p >= -0.02);
      fill.style.transform = vertical ? `scaleY(${(pc / 3).toFixed(4)})` : `scaleX(${(pc / 3).toFixed(4)})`;
      // once every step is lit, a second packet keeps cycling through the steps
      if (p >= 2.98) {
        loopT = (loopT + dt / 3.6) % 1;
        const q = loopT * 3.4;
        const pos2 = at(Math.min(3, q));
        pk2.style.transform = `translate3d(${pos2.x.toFixed(1)}px, ${pos2.y.toFixed(1)}px, 0)`;
        pk2.classList.toggle("show", q <= 3);
        const near = Math.round(q);
        if (Math.abs(q - near) < 0.05 && near <= 3 && near !== pingAt) {
          pingAt = near;
          const st = steps[near];
          st.classList.add("st-ping");
          setTimeout(() => st.classList.remove("st-ping"), 320);
        }
        if (q > 3.2) pingAt = -1;
      } else { pk2.classList.remove("show"); loopT = 0; pingAt = -1; }
      raf = requestAnimationFrame(frame);
    }
    if (reduce) {
      setLit(3);
      const fin = () => { measure(); fill.style.transform = vertical ? "scaleY(1)" : "scaleX(1)"; };
      fin();
      addEventListener("resize", fin);
      return;
    }
    measure();
    addEventListener("resize", () => { measure(); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(measure);
    watch(flow, (v) => {
      visible = v;
      if (v) { measure(); if (!raf) { last = performance.now(); raf = requestAnimationFrame(frame); } }
    }, "120px");
  }

  function buildMinis() {
    const minis = qa(".st-mini");
    if (!samples.length) { minis.forEach((m) => (m.style.display = "none")); return; }
    // a real task where miners disagree a little (best error 10–100 m) reads best; else the showcase task
    let si = S.bestSampleIndex, bestD = Infinity;
    samples.forEach((s, i) => { const bu = bestUid(s); if (!bu) return; const e = s.answers[bu].error_m; if (e >= 10 && e <= 100 && Math.abs(e - 35) < bestD) { bestD = Math.abs(e - 35); si = i; } });
    const s = samples[si], m = s.meta || {}, [kx, ky] = frac(s, s.key[0], s.key[1]);
    const ans = Object.keys(s.answers).filter((u) => s.answers[u].lat != null && s.answers[u].ok !== false);
    const order = uids.filter((u) => ans.includes(u)).concat(ans.filter((u) => !uids.includes(u)));
    const mapSrc = img(s.map_b64);
    function zoomed(cx, cy, spanM) {
      const z = MAP_M / spanM;
      return `<div class="stm-mz" style="width:${(z * 100).toFixed(1)}%;transform:translate(${(-cx * 100).toFixed(2)}%,${(-cy * 100).toFixed(2)}%)"><img alt="" src="${mapSrc}">`;
    }
    // step 1: the photo's footprint (secret) on fresh imagery
    const fpM = m.footprint_m || 250;
    minis[0].innerHTML = zoomed(kx, ky, Math.min(MAP_M, fpM * 3.1)) +
      `<span class="stm-fp" style="left:${kx * 100}%;top:${ky * 100}%;width:${(fpM / MAP_M) * 100}%;--r:${normRot(m.rot_deg || 0)}deg"></span></div>` +
      `<span class="stm-lock"><svg viewBox="0 0 12 12"><rect x="2" y="5.2" width="8" height="5.6" rx="1.3" fill="currentColor"/><path d="M3.8 5.2V3.8a2.2 2.2 0 0 1 4.4 0v1.4" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>secret spot</span>`;
    // steps 2 and 3: one view framing the key and all answers
    const ptsF = [[kx, ky]].concat(order.map((u) => frac(s, s.answers[u].lat, s.answers[u].lon)));
    const xs = ptsF.map((p) => p[0]), ys = ptsF.map((p) => p[1]);
    const bx0 = Math.min(...xs), bx1 = Math.max(...xs), by0 = Math.min(...ys), by1 = Math.max(...ys);
    const span = clamp(Math.max((bx1 - bx0) * MAP_M * 1.45, (by1 - by0) * MAP_M * 2 * 1.6, 300), 300, MAP_M);
    const cx = (bx0 + bx1) / 2, cy = (by0 + by1) / 2;
    const pinHtml = order.map((u, i) => { const [x, y] = frac(s, s.answers[u].lat, s.answers[u].lon); return `<span class="stm-pin" style="left:${x * 100}%;top:${y * 100}%;background:${hex(u, i)};--d:${(0.15 + i * 0.16).toFixed(2)}s"></span>`; }).join("");
    minis[1].innerHTML = zoomed(cx, cy, span) + pinHtml + "</div>";
    const bu = bestUid(s);
    const lines = order.map((u, i) => { const [x, y] = frac(s, s.answers[u].lat, s.answers[u].lon); return `<line x1="${x * 1000}" y1="${y * 1000}" x2="${kx * 1000}" y2="${ky * 1000}" stroke="${hex(u, i)}" vector-effect="non-scaling-stroke"/>`; }).join("");
    minis[2].innerHTML = zoomed(cx, cy, span) + `<svg class="stm-ln" viewBox="0 0 1000 1000" preserveAspectRatio="none">${lines}</svg>` + pinHtml.replace(/--d:[\d.]+s/g, "--d:0s") +
      `<span class="stm-key" style="left:${kx * 100}%;top:${ky * 100}%"></span>` +
      (bu ? `<span class="stm-tag" style="left:${kx * 100}%;top:${ky * 100}%;color:${hex(bu)}">${S.esc(fmtE(s.answers[bu].error_m))}</span>` : "") + "</div>";
    // step 4: the last weights this validator set on chain
    const txs = (live.weights_txs || []).filter((t) => t.success && t.weights);
    const tx = txs[txs.length - 1];
    if (tx) {
      const ws = uids.filter((u) => tx.weights[u] != null).map((u, i) => ({ u, w: tx.weights[u], i }));
      const max = Math.max(...ws.map((x) => x.w), 1e-9);
      minis[3].classList.add("stm-bars");
      minis[3].innerHTML = `<span class="stm-tao">τ</span>` + ws.map((x, j) =>
        `<div class="stm-bar" title="${S.esc(mname(x.u))}" style="--d:${(0.1 + j * 0.15).toFixed(2)}s"><b>${Math.round(x.w * 100)}%</b><i style="height:${Math.max(4, (x.w / max) * 62).toFixed(1)}%;background:linear-gradient(180deg, ${hex(x.u, x.i)}, ${hex(x.u, x.i)}55)"></i><span>${S.esc(mname(x.u).split(" ")[0])}</span></div>`).join("");
    } else minis[3].style.display = "none";
    const foot = $("#howFoot");
    if (foot) {
      const net = live.network === "local" ? "localnet" : live.network === "test" ? "testnet" : live.network || "";
      foot.textContent = `Maps: a real task from our ${net} run (${areaName(s.area)}).` + (tx ? ` Bars: the last weights our validator set on chain (block ${tx.block.toLocaleString("en-US")}).` : "");
    }
  }

  /* ---------- score demo: score = exp(−m/30) ---------- */
  function score() {
    const sl = $("#missSlider"), svg = $("#stCurve");
    if (!sl || !svg) return;
    const sEl = $("#missS"), mEl = $("#missM"), box = $("#stScore");
    const X = (m) => 46 + (m / 300) * 456, Y = (v) => 212 - v * 184;
    const f = (m) => Math.exp(-m / 30);
    let d = "";
    for (let m = 0; m <= 300; m += 2) d += (m ? "L" : "M") + X(m).toFixed(1) + " " + Y(f(m)).toFixed(1);
    const grid = [0, 0.37, 1].map((v) => `<line x1="46" x2="502" y1="${Y(v)}" y2="${Y(v)}" stroke="#fff" stroke-opacity="${v ? 0.06 : 0.16}"/><text x="38" y="${Y(v) + 4}" text-anchor="end">${v ? v.toFixed(2) : "0"}</text>`).join("");
    const xt = [0, 30, 100, 200, 300].map((m) => `<text x="${X(m)}" y="232" text-anchor="middle">${m}${m === 300 ? " m" : ""}</text>`).join("");
    const sum = live.summary || {};
    const med = uids.filter((u) => sum[u] && sum[u].median_error_m != null).map((u, i) => ({ u, m: sum[u].median_error_m, i }));
    const medDots = med.map((x) => `<circle cx="${X(Math.min(300, x.m))}" cy="${Y(f(x.m))}" r="5" fill="${hex(x.u, x.i)}" stroke="#000" stroke-width="2"><title>${S.esc(mname(x.u))}: median ${fmtE(x.m)}</title></circle>`).join("");
    svg.innerHTML = `<defs><linearGradient id="stCurveFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#00e0b8" stop-opacity=".28"/><stop offset="1" stop-color="#00e0b8" stop-opacity="0"/></linearGradient>
      <linearGradient id="stCurveLine" x1="0" x2="1"><stop offset="0" stop-color="#3df5d2"/><stop offset=".5" stop-color="#3d8bff"/><stop offset="1" stop-color="#ff4d5e"/></linearGradient></defs>
      ${grid}${xt}<text x="502" y="16" text-anchor="end">score</text>
      <path d="${d}L${X(300)} ${Y(0)}L${X(0)} ${Y(0)}Z" fill="url(#stCurveFill)"/>
      <path class="st-curve-line" d="${d}" fill="none" stroke="url(#stCurveLine)" stroke-width="2.5" stroke-linecap="round"/>
      ${medDots}
      <g id="stMark"><line id="stMv" stroke="#fff" stroke-opacity=".45" stroke-dasharray="3 4"/><line id="stMh" stroke="#fff" stroke-opacity=".45" stroke-dasharray="3 4"/>
      <circle id="stMc" r="13" fill="#fff" fill-opacity=".12"/><circle id="stMd" r="6.5" fill="#fff" stroke="#000" stroke-width="2"/><text id="stMt" class="lab"></text></g>`;
    const mv = $("#stMv"), mh = $("#stMh"), mc = $("#stMc"), md = $("#stMd"), mt = $("#stMt");
    function upd(m) {
      const v = f(m), x = X(m), y = Y(v);
      sEl.textContent = v.toFixed(2);
      mEl.textContent = Math.round(m) + " m";
      sl.style.setProperty("--p", (m / 300) * 100 + "%");
      sl.setAttribute("aria-valuetext", `${Math.round(m)} metres off, score ${v.toFixed(2)}`);
      mv.setAttribute("x1", x); mv.setAttribute("x2", x); mv.setAttribute("y1", Y(0)); mv.setAttribute("y2", y);
      mh.setAttribute("x1", X(0)); mh.setAttribute("x2", x); mh.setAttribute("y1", y); mh.setAttribute("y2", y);
      mc.setAttribute("cx", x); mc.setAttribute("cy", y); md.setAttribute("cx", x); md.setAttribute("cy", y);
      mt.setAttribute("x", x + (m > 240 ? -12 : 12)); mt.setAttribute("y", y - 12); mt.setAttribute("text-anchor", m > 240 ? "end" : "start");
      mt.textContent = v.toFixed(2);
    }
    sl.addEventListener("input", () => upd(+sl.value));
    let tw = 0;
    function tweenTo(to) {
      cancelAnimationFrame(tw);
      const from = +sl.value;
      if (reduce) { sl.value = Math.round(to); upd(to); return; }
      const t0 = performance.now();
      const stepT = (t) => {
        const k = Math.min(1, (t - t0) / 700), e = 1 - Math.pow(1 - k, 3), v = from + (to - from) * e;
        sl.value = Math.round(v); upd(v);
        if (k < 1) tw = requestAnimationFrame(stepT);
      };
      tw = requestAnimationFrame(stepT);
    }
    const medBox = $("#stMedians");
    if (med.length && medBox) {
      const net = live.network === "local" ? "localnet" : live.network === "test" ? "testnet" : "";
      medBox.innerHTML = `<span>Median error per miner, our ${net} run:</span>`;
      med.forEach((x) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "st-chip";
        b.innerHTML = `<i style="background:${hex(x.u, x.i)}"></i>${S.esc(mname(x.u))} · ${S.esc(fmtE(x.m))}`;
        b.addEventListener("click", () => tweenTo(Math.min(300, x.m)));
        medBox.appendChild(b);
      });
    }
    upd(+sl.value);
    // intro: sweep the slider once so the curve reads as interactive
    if (!reduce && box) onView(box, () => { sl.value = 0; upd(0); setTimeout(() => tweenTo(30), 350); }, "0px 0px -25% 0px");
  }

  problem();
  answer();
  how();
  score();
})();
