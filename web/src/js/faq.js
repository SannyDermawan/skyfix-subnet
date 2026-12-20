/* FAQ accordion (smooth height animation, one open at a time) + live numbers, and footer bits. */
(function () {
  "use strict";
  const S = window.SKY;
  if (!S) return;
  const { $, $$, D, cfg, reduce } = S;
  const pct = (x) => (x == null ? "—" : (x < 0.1 ? (x * 100).toFixed(1) : Math.round(x * 100)) + "%");
  const set = (k, v) => $$(`[data-faq="${k}"]`).forEach((n) => { if (v != null) n.textContent = v; });

  // numbers from real runs only
  const sim = D.sim;
  if (sim) {
    const ms = Object.values(sim.miners);
    const att = ms.filter((m) => m.role === "attacker"), hon = ms.filter((m) => m.role === "honest");
    const words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
    set("cheaters", words[att.length] || String(att.length));
    set("tasks", String(sim.tasks));
    set("cheatShare", pct(att.reduce((a, m) => a + (m.weight || 0), 0)));
    set("honestShare", pct(hon.reduce((a, m) => a + (m.weight || 0), 0)));
  }
  const b = D.bench && D.bench.methods;
  if (b) {
    set("threads", String(D.bench.threads));
    if (b.dino) { set("dinoSecs", b.dino.all.median_secs.toFixed(1) + " s"); set("dinoHit", pct(b.dino.all.within_30m)); }
    if (b.sift) set("siftSecs", b.sift.all.median_secs.toFixed(1) + " s");
  }
  if (cfg.netuid != null && cfg.network === "test") {
    set("live", `Yes. Skyfix runs on the Bittensor testnet as NetUID ${cfg.netuid}. The numbers on this page come from real runs: the localnet demo and the attack simulation.`);
  }

  // accordion with animated height
  const items = $$("#faqList .faq-item");
  function animate(d, open) {
    const body = $(".faq-a", d);
    if (reduce) { d.open = open; return; }
    if (d._anim) d._anim.cancel();
    if (open) {
      d.open = true;
      const h = body.scrollHeight;
      d._anim = body.animate([{ height: "0px", opacity: 0 }, { height: h + "px", opacity: 1 }], { duration: 320, easing: "cubic-bezier(.2,.7,.2,1)" });
    } else {
      const h = body.offsetHeight;
      d.classList.add("closing");
      d._anim = body.animate([{ height: h + "px", opacity: 1 }, { height: "0px", opacity: 0 }], { duration: 240, easing: "cubic-bezier(.4,0,.2,1)" });
      d._anim.onfinish = () => { d.open = false; d.classList.remove("closing"); };
    }
    d._anim.oncancel = () => d.classList.remove("closing");
  }
  items.forEach((d) => {
    $("summary", d).addEventListener("click", (e) => {
      e.preventDefault();
      const opening = !d.open || d.classList.contains("closing");
      if (opening) items.forEach((o) => { if (o !== d && o.open && !o.classList.contains("closing")) animate(o, false); });
      animate(d, opening);
    });
  });

  // footer
  const top = $("#toTop");
  if (top) top.addEventListener("click", () => scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" }));
})();
