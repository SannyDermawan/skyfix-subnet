"""Print the simulation and benchmark tables (Markdown) from data/*.json, and fill the ⟨…⟩
placeholders in README.md, docs/VIDEO-SCRIPT.md and docs/SUBMISSION.md with real numbers.

  python scripts/report_numbers.py            # print tables
  python scripts/report_numbers.py --fill     # also fill placeholders in the docs
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sim = json.loads((ROOT / "data/attack-sim.json").read_text())
bench_p = ROOT / "data/bench.json"
bench = json.loads(bench_p.read_text()) if bench_p.exists() else None
M = sim["miners"]
pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
by = lambda s: [m for m in M.values() if m["strategy"] == s]  # noqa: E731
NAME = {"dino": "Honest A — DINOv2-small + SIFT", "sift": "Honest B — SIFT + RANSAC", "lazy": "Lazy (map centre)",
        "random": "Random guess", "twin": "Sybil twin", "cheat": "Source cheater", "memo": "Memoriser"}


def sim_table():
    rows = ["| Miner | Mode A score | Mode B score | Weight, PRD rule | **Weight, v1.1** |", "|---|---|---|---|---|"]
    seen = 0
    for m in sorted(M.values(), key=lambda m: -m["weight"]):
        n = NAME[m["strategy"]]
        if m["strategy"] == "twin":
            seen += 1
            n += f" #{seen}"
        st = m["stats"]
        rows.append(f"| {n} | {st['mode_A']['mean_score']:.3f} | {st['mode_B']['mean_score']:.3f} | {pct(m['weight_prd_rule'])} | **{pct(m['weight'])}** |")
    return "\n".join(rows)


def facts():
    t = by("twin")
    c, mm = by("cheat")[0], by("memo")[0]
    return "\n".join([
        f"- **Memoriser:** {pct(mm['control_fixed_pool']['weight'])} of the weight against a naive validator with a fixed pool of 20 repeating tasks; {pct(mm['weight'])} with Skyfix's fresh tasks.",
        f"- **Sybil twins:** {pct(t[0]['weight_no_twin_split'] + t[1]['weight_no_twin_split'])} combined if identical answers were not split; {pct(t[0]['weight'] + t[1]['weight'])} with the v1.1 twin rule.",
        f"- **Source cheater:** {pct(c['weight_mode_a_only'])} if the validator used public Mode A tasks only; {pct(c['weight_prd_rule'])} with the PRD rule (Mode B mixed in); {pct(c['weight'])} with v1.1.",
        f"- **Lazy / random:** {pct(by('lazy')[0]['weight'])} / {pct(by('random')[0]['weight'])}.",
        f"- Weights were then set on the local chain (`set_weights` success: {sim['set_weights']['success'] if sim.get('set_weights') else 'n/a'}) and read back from chain storage.",
    ])


def bench_rows():
    if not bench:
        return "| (run `make bench`) | | | | | |"
    names = {"dino": "DINOv2-small + SIFT (baseline 2)", "sift": "SIFT + RANSAC (baseline 1)", "orb": "ORB + RANSAC (baseline 1, ORB mode)"}
    out = []
    for k in ("dino", "sift", "orb"):
        if k in bench["methods"]:
            v = bench["methods"][k]
            out.append(f"| {names[k]} | {v['all']['median_secs']} (p90 {v['all']['p90_secs']}) | {v['mode_A']['median_error_m']} m | "
                       f"{v['mode_B']['median_error_m']} m | {pct(v['all']['within_30m'])} |")
    return "\n".join(out)


def best_err():
    for p in sorted((ROOT / "data/runs").glob("*.json"), reverse=True):
        r = json.loads(p.read_text())
        if r.get("samples"):
            errs = [a["error_m"] for a in r["samples"][0]["answers"].values() if a["error_m"] is not None]
            if errs:
                return f"{min(errs):.1f} metres"
    return "a few metres"


def fill():
    t = by("twin")
    c, mm = by("cheat")[0], by("memo")[0]
    p0 = lambda x: f"{round(x * 100)} percent"  # noqa: E731
    repl = {
        "⟨tasks⟩": str(sim["tasks"]), "⟨A⟩": str(sim["mode_counts"]["A"]), "⟨B⟩": str(sim["mode_counts"]["B"]),
        "⟨simtable⟩": sim_table(), "⟨simfacts⟩": facts(), "⟨cheat_prd⟩": pct(c["weight_prd_rule"]),
        "⟨benchrows⟩": bench_rows(), "⟨bench_n⟩": str(bench["n_tasks"]) if bench else "?",
        "⟨bench_threads⟩": str(bench["threads"]) if bench else "?",
        "⟨best_err⟩": best_err(), "⟨lazy_w⟩": "zero weight" if by("lazy")[0]["weight"] == 0 and by("random")[0]["weight"] == 0 else "almost nothing",
        "⟨memo_fixed⟩": p0(mm["control_fixed_pool"]["weight"]), "⟨memo_w⟩": p0(mm["weight"]),
        "⟨twin_nosplit⟩": p0(t[0]["weight_no_twin_split"] + t[1]["weight_no_twin_split"]),
        "⟨twin_w⟩": p0(t[0]["weight"] + t[1]["weight"]), "⟨cheat_aonly⟩": p0(c["weight_mode_a_only"]), "⟨cheat_w⟩": p0(c["weight"]),
        "⟨one-line results⟩": (f"Lazy, random and memorising miners end at {pct(by('lazy')[0]['weight'])}; Sybil twins drop from "
                                f"{pct(t[0]['weight_no_twin_split'] + t[1]['weight_no_twin_split'])} to {pct(t[0]['weight'] + t[1]['weight'])}; "
                                f"the source cheater drops from {pct(c['weight_mode_a_only'])} (public tasks only) to {pct(c['weight'])}"),
    }
    for rel in ("README.md", "docs/VIDEO-SCRIPT.md", "docs/SUBMISSION.md"):
        p = ROOT / rel
        s = p.read_text()
        for k, v in repl.items():
            s = s.replace(k, v)
        p.write_text(s)
        left = [k for k in repl if k in s]
        print("filled", rel, "(left:", left, ")")


print(sim_table())
print()
print(facts())
print()
print(bench_rows())
if "--fill" in sys.argv:
    fill()
