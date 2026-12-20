/* Skyfix navbar: scrolled pill, active-section indicator, mobile sheet.
   Behaviour adapted from agenteco-multichain's landing Navbar (MIT). Runs after core.js (window.SKY). */
(function () {
  "use strict";
  const SKY = window.SKY || {};
  const $ = SKY.$ || ((s, r = document) => r.querySelector(s));
  const qsa = (s, r = document) => Array.from(r.querySelectorAll(s));
  const reduce = SKY.reduce != null ? SKY.reduce : matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cfg = SKY.cfg || {};

  const nb = $("#nb");
  if (!nb) return;
  const ind = $(".nb-ind", nb);
  const burger = $("#nbBurger");
  const panel = $("#nbPanel");
  const plist = $("#nbPlist");
  const links = qsa(".nb-link", nb);
  const OFFSET = 140; // a section counts as current once its top passes this line (agenteco uses 140 too)
  const desktop = matchMedia("(min-width: 1081px)");

  // ---------- GitHub + testnet mirrors ----------
  ["#navGithub", "#navGithubM"].forEach((s) => {
    const a = $(s);
    if (!a) return;
    if (cfg.github) a.href = cfg.github;
    else a.hidden = true;
  });
  const tb = $("#testnetBtn"), tbm = $("#nbTestnetM");
  if (tb && tbm) { // core.js has already decided the real button's state; copy it to the sheet's copy
    if (tb.getAttribute("aria-disabled") === "true") {
      tbm.setAttribute("aria-disabled", "true");
      tbm.removeAttribute("target");
      tbm.title = tb.title || "Testnet NetUID pending";
      tbm.addEventListener("click", (e) => e.preventDefault());
    } else tbm.href = tb.href;
  }

  // ---------- mobile sheet list, built from the desktop links ----------
  const plinks = links.map((a, i) => {
    const li = document.createElement("li");
    li.style.setProperty("--i", i);
    const m = document.createElement("a");
    m.className = "nb-plink";
    m.href = a.getAttribute("href");
    m.dataset.sec = a.dataset.sec;
    m.innerHTML = a.innerHTML;
    li.appendChild(m);
    plist.appendChild(li);
    return m;
  });

  // ---------- scrolled state ----------
  let scrolled = null, activeId = null, indShown = false;
  function setScrolled(v) {
    if (v === scrolled) return;
    scrolled = v;
    nb.dataset.scrolled = v ? "true" : "false";
    paintIndicator();
  }
  let ticking = false;
  addEventListener("scroll", () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => { ticking = false; setScrolled(scrollY > 10); });
  }, { passive: true });

  // ---------- active section (IntersectionObserver drives it) ----------
  const linked = links.map((a) => document.getElementById(a.dataset.sec)).filter(Boolean);
  function computeActive() {
    let cur = null;
    for (const el of linked) if (el.getBoundingClientRect().top - OFFSET <= 0) cur = el.id;
    // at the very bottom the last section may never reach the line
    if (linked.length && innerHeight + scrollY >= document.documentElement.scrollHeight - 2) {
      const last = linked[linked.length - 1];
      if (last.getBoundingClientRect().top < innerHeight) cur = last.id;
    }
    setActive(cur);
  }
  function setActive(id) {
    if (id === activeId) return;
    activeId = id;
    links.concat(plinks).forEach((a) => {
      if (a.dataset.sec === id) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
    });
    paintIndicator();
  }
  if ("IntersectionObserver" in window && linked.length) {
    // Observe every section (also the unlinked ones in between) so a callback fires at each boundary
    // crossing the line; the active link is then the last linked section above the line.
    const watch = ["live", "problem", "answer", "how", "anti", "play", "board", "docs"].map((id) => document.getElementById(id)).filter(Boolean);
    // The root is a 1px line at OFFSET, so a callback fires exactly when a section edge crosses it.
    let io = null;
    const observe = () => {
      if (io) io.disconnect();
      io = new IntersectionObserver(computeActive, { rootMargin: `-${OFFSET}px 0px -${Math.max(0, innerHeight - OFFSET - 1)}px 0px`, threshold: 0 });
      watch.forEach((el) => io.observe(el));
    };
    observe();
    let rt = 0;
    addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(observe, 150); });
    const foot = $("footer");
    if (foot) new IntersectionObserver(computeActive, { threshold: [0, 1] }).observe(foot);
  } else {
    addEventListener("scroll", computeActive, { passive: true });
  }

  // ---------- sliding indicator ----------
  // One pill for all links: slides between links, grows in when a section becomes active (and the bar
  // is a pill), shrinks out in place when none is. Appearing: jump into place while invisible, then grow.
  function paintIndicator() {
    if (!ind) return;
    const link = activeId && links.find((a) => a.dataset.sec === activeId);
    const show = !!(scrolled && link && desktop.matches);
    if (link) {
      const place = () => { ind.style.setProperty("--x", link.offsetLeft + "px"); ind.style.setProperty("--w", link.offsetWidth + "px"); };
      if (indShown && show) place();
      else { ind.classList.add("jump"); place(); void ind.offsetWidth; ind.classList.remove("jump"); }
    }
    ind.classList.toggle("on", show);
    indShown = show;
  }
  addEventListener("resize", () => { indShown = false; paintIndicator(); if (desktop.matches && isOpen()) close(false); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { indShown = false; paintIndicator(); });

  // ---------- mobile menu ----------
  const isOpen = () => nb.dataset.open === "true";
  let hideTimer = 0;
  const focusables = () => [burger].concat(qsa("a[href], button:not([disabled])", panel).filter((n) => !n.hidden));
  function open(viaKeyboard) {
    clearTimeout(hideTimer);
    panel.hidden = false;
    void panel.offsetWidth; // start the transition from the closed state
    nb.dataset.open = "true";
    burger.setAttribute("aria-expanded", "true");
    burger.setAttribute("aria-label", "Close menu");
    // keyboard users land on the first link; pointer users get focus on the list itself (no ring)
    const target = viaKeyboard ? plinks[0] : $("#nbPnav");
    if (target) target.focus({ preventScroll: true });
  }
  function close(returnFocus) {
    if (!isOpen()) return;
    nb.dataset.open = "false";
    burger.setAttribute("aria-expanded", "false");
    burger.setAttribute("aria-label", "Open menu");
    if (returnFocus) burger.focus({ preventScroll: true });
    clearTimeout(hideTimer);
    if (reduce) panel.hidden = true;
    else hideTimer = setTimeout(() => { if (!isOpen()) panel.hidden = true; }, 340);
  }
  burger.addEventListener("click", (e) => (isOpen() ? close(true) : open(e.detail === 0)));
  panel.addEventListener("click", (e) => { if (e.target.closest("a.nb-plink, a.nb-gh")) close(false); });
  document.addEventListener("pointerdown", (e) => { if (isOpen() && !e.target.closest("#nbShell")) close(false); });
  document.addEventListener("keydown", (e) => {
    if (!isOpen()) return;
    if (e.key === "Escape") { e.preventDefault(); close(true); return; }
    if (e.key !== "Tab") return;
    // keep focus inside the burger + sheet while it is open
    const f = focusables(), i = f.indexOf(document.activeElement);
    if (i === -1) { e.preventDefault(); (e.shiftKey ? f[f.length - 1] : f[1] || f[0]).focus(); return; }
    if (e.shiftKey && i === 0) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
  });
  // focus leaving the sheet some other way (e.g. a link activated by the keyboard) closes it
  nb.addEventListener("focusout", (e) => { if (isOpen() && e.relatedTarget && !nb.contains(e.relatedTarget)) close(false); });

  // ---------- brand hello (once) ----------
  const mark = $(".nb-mark", nb);
  if (mark && !reduce) mark.classList.add("hello");

  // ---------- initial state, without transitions ----------
  nb.style.transition = "none";
  const bar = $(".nb-bar", nb), shell = $(".nb-shell", nb);
  [bar, shell].forEach((n) => n && (n.style.transition = "none"));
  setScrolled(scrollY > 10);
  computeActive();
  requestAnimationFrame(() => requestAnimationFrame(() => {
    nb.style.transition = "";
    [bar, shell].forEach((n) => n && (n.style.transition = ""));
  }));
})();
