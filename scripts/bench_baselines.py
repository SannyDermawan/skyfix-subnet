"""Measure baseline miners on generated tasks (CPU). Usage:
   python scripts/bench_baselines.py --n 40 --methods sift,orb,dino --threads 2 --out data/bench.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from skyfix import geo, scoring  # noqa: E402
from skyfix.naip import NaipCache  # noqa: E402
from skyfix.tasks import load_cached_scenes, make_task  # noqa: E402


def make_localizer(name):
    if name in ("sift", "orb"):
        from miner.baseline_orb import FeatureLocalizer
        return FeatureLocalizer(name)
    if name == "dino":
        from miner.baseline_dino import DinoLocalizer
        return DinoLocalizer()
    raise ValueError(name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--methods", default="sift,orb,dino")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--cache", default=str(ROOT / "data/cache/naip"))
    ap.add_argument("--out", default=str(ROOT / "data/bench.json"))
    a = ap.parse_args()
    import cv2
    cv2.setNumThreads(a.threads)
    try:
        import torch
        torch.set_num_threads(a.threads)
    except ImportError:
        pass
    scenes = load_cached_scenes(NaipCache(a.cache))
    rng = np.random.default_rng(a.seed)
    tasks = []
    for i in range(a.n):
        mode = "A" if i % 2 == 0 else "B"
        tasks.append(make_task(scenes[i % len(scenes)], rng, mode))
    result = {"n_tasks": a.n, "n_scenes": len(scenes), "threads": a.threads, "cpu": os.cpu_count(),
              "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "methods": {}}
    for name in a.methods.split(","):
        loc = make_localizer(name)
        errs, times, rows = [], [], []
        for t in tasks:
            t0 = time.perf_counter()
            lat, lon, r, info = loc.localize(t.query, t.map_img, t.bounds)
            dt = time.perf_counter() - t0
            e = geo.haversine_m(t.key_lat, t.key_lon, lat, lon)
            errs.append(e)
            times.append(dt)
            rows.append({"mode": t.mode, "area": t.meta["area"], "error_m": round(e, 2), "radius_m": r,
                         "secs": round(dt, 3), "score": round(scoring.task_score(e, r), 4)})
        def stats(sel):
            es = [x["error_m"] for x in sel]
            ts = [x["secs"] for x in sel]
            return {"median_error_m": round(statistics.median(es), 2),
                    "within_30m": round(sum(e <= 30 for e in es) / len(es), 3),
                    "mean_score": round(statistics.mean(x["score"] for x in sel), 4),
                    "median_secs": round(statistics.median(ts), 3), "p90_secs": round(sorted(ts)[int(0.9 * (len(ts) - 1))], 3),
                    "max_secs": round(max(ts), 3)}
        result["methods"][name] = {"all": stats(rows), "mode_A": stats([r for r in rows if r["mode"] == "A"]),
                                   "mode_B": stats([r for r in rows if r["mode"] == "B"]), "tasks": rows}
        print(name, json.dumps(result["methods"][name]["all"]), "A:", result["methods"][name]["mode_A"]["median_error_m"],
              "B:", result["methods"][name]["mode_B"]["median_error_m"], flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
