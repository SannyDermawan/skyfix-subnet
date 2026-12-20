"""Anti-gaming simulation on localnet (PRD 6.4).

Runs 2 honest miners and 5 attacker types (6 hotkeys: twins x2) as real HTTP miner servers with
btauth/1, queried by the real validator code, for >= 200 fresh tasks (50% Mode A, 50% Mode B).
At the end the validator sets the resulting weights on the local chain and reads them back.

Counterfactuals are computed from the same per-task records (no extra runs):
  - no_twin_split : weights if identical answers were NOT split
  - mode_a_only   : weights if the validator used Mode A only (no secret Mode B)
A separate control run uses a *naive* validator with a fixed pool of 20 tasks that repeat, to show
what the memoriser does when tasks are not fresh.

  python -m sim.run_sim --wallet-path ~/.bt-localnet --tasks 200 --out data/attack-sim.json
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bittensor as bt  # noqa: E402
import httpx  # noqa: E402
import numpy as np  # noqa: E402

from sim.attackers import dhash  # noqa: E402
from skyfix import scoring  # noqa: E402
from skyfix.chain import Chain  # noqa: E402
from skyfix.naip import NaipCache  # noqa: E402
from skyfix.tasks import TaskGenerator  # noqa: E402
from validator.main import MinerRef, Validator, load_secret, thumb_b64  # noqa: E402

ROSTER = [  # hotkey name, strategy, role, label
    ("miner1", "dino", "honest", "Honest A: DINOv2-small + SIFT"),
    ("miner2", "sift", "honest", "Honest B: SIFT + RANSAC"),
    ("atk_lazy", "lazy", "attacker", "Lazy: always map centre"),
    ("atk_random", "random", "attacker", "Random guess"),
    ("atk_twin_a", "twin", "attacker", "Sybil twin #1 (same ORB model)"),
    ("atk_twin_b", "twin", "attacker", "Sybil twin #2 (same ORB model)"),
    ("atk_cheat", "cheat", "attacker", "Source cheater (fetches NAIP year A)"),
    ("atk_memo", "memo", "attacker", "Memoriser (replays published tasks)"),
]


class FixedPoolGenerator:
    """The naive design Skyfix avoids: the same small pool of tasks, forever."""

    def __init__(self, base: TaskGenerator, size: int):
        self.pool = base.round_tasks("fixed-pool", 0, size)
        self.i = 0

    def round_tasks(self, block_hash, round_no, n):
        out = []
        for _ in range(n):
            out.append(self.pool[self.i % len(self.pool)])
            self.i += 1
        return out


def start_miners(a, uids, env):
    procs = []
    for i, (hk, strat, _, _) in enumerate(ROSTER):
        port = a.base_port + i
        log = open(Path(a.log_dir) / f"{hk}.log", "w")
        cmd = [sys.executable, "-m", "miner.server", "--network", a.network, "--netuid", str(a.netuid),
               "--wallet", a.wallet, "--hotkey", hk, "--wallet-path", a.wallet_path, "--port", str(port),
               "--strategy", strat, "--refresh-s", "120", "--threads", "1" if strat != "dino" else "2"]
        procs.append(subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env))
    deadline = time.time() + 180
    for i in range(len(ROSTER)):
        while True:
            try:
                if httpx.get(f"http://127.0.0.1:{a.base_port + i}/health", timeout=2).status_code == 200:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                raise RuntimeError(f"miner {ROSTER[i][0]} did not start")
            time.sleep(1)
    time.sleep(3)  # allow-list refresh from metagraph
    return procs


def run_phase(v: Validator, gen, n_tasks: int, per_round: int, leak: Path, tag: str):
    v.gen = gen
    records, timeline = [], []
    rnd = 0
    while len(records) < n_tasks:
        rnd += 1
        recs = asyncio.run(v.run_round(f"0x{tag}{rnd:06d}", rnd, min(per_round, n_tasks - len(records))))
        records += recs
        with leak.open("a") as fh:  # "publish" finished tasks with their keys, like a dashboard would
            for r in recs:
                fh.write(json.dumps({"dhash": str(dhash(r.task.query)), "lat": r.task.key_lat, "lon": r.task.key_lon}) + "\n")
        timeline.append({"tasks": len(records), "ema": {str(u): round(x, 4) for u, x in v.credits().items()}})
        print(f"[{tag}] {len(records)}/{n_tasks} tasks", flush=True)
    return records, timeline


def compact(records):
    """Everything needed to replay the scoring offline (answers + key + mode)."""
    return [{"mode": r.task.mode, "key": [r.task.key_lat, r.task.key_lon],
             "answers": {str(u): [a.get("lat"), a.get("lon"), a.get("radius_m"), bool(a["ok"])] for u, a in r.answers.items()}}
            for r in records]


def replay(rows, uids, rule="v1.1", split=True, modes=("A", "B")):
    """Re-score recorded answers under another rule (counterfactuals from the same run)."""
    st = scoring.EmaState()
    for row in rows:
        if row["mode"] not in modes:
            continue
        ans = [scoring.Answer(int(u), *v) for u, v in row["answers"].items()]
        out = scoring.score_task(*row["key"], ans, rule=rule, tracker=st.twins)
        for u in uids:
            s = out[u]["score"] if split else out[u]["raw"]
            st.update(u, s, mode=row["mode"])
    if modes == ("A",):  # Mode A only: no secret set, plain EMA over A tasks
        return scoring.weights_from_ema({u: st.ema.get(u, 0.0) for u in uids})
    return st.weights(uids, rule)


def summarise(records, uid):
    def stats(sel):
        errs = [r.scored[uid]["error_m"] for r in sel if r.scored[uid]["error_m"] is not None]
        sc = [r.scored[uid]["score"] for r in sel]
        return {"n": len(sel), "median_error_m": round(statistics.median(errs), 1) if errs else None,
                "within_30m": round(sum(e <= 30 for e in errs) / len(sel), 3) if sel else 0,
                "mean_score": round(statistics.mean(sc), 4) if sc else 0,
                "failures": sum(1 for r in sel if r.scored[uid]["error_m"] is None),
                "twin_tasks": sum(1 for r in sel if r.scored[uid]["twins"] > 1),
                "median_secs": round(statistics.median(r.answers[uid].get("secs", 0) for r in sel), 3) if sel else None}
    return {"all": stats(records), "mode_A": stats([r for r in records if r.task.mode == "A"]),
            "mode_B": stats([r for r in records if r.task.mode == "B"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", default="local")
    ap.add_argument("--netuid", type=int, default=2)
    ap.add_argument("--wallet", default="owner")
    ap.add_argument("--validator-hotkey", default="validator")
    ap.add_argument("--wallet-path", default=os.path.expanduser("~/.bt-localnet"))
    ap.add_argument("--tasks", type=int, default=200)
    ap.add_argument("--control-tasks", type=int, default=100)
    ap.add_argument("--pool-size", type=int, default=20)
    ap.add_argument("--per-round", type=int, default=4)
    ap.add_argument("--base-port", type=int, default=8200)
    ap.add_argument("--log-dir", default="/tmp/skyfix-sim-logs")
    ap.add_argument("--out", default=str(ROOT / "data/attack-sim.json"))
    ap.add_argument("--no-set-weights", action="store_true")
    a = ap.parse_args()
    Path(a.log_dir).mkdir(parents=True, exist_ok=True)
    sim_dir = ROOT / "data/sim"
    sim_dir.mkdir(parents=True, exist_ok=True)
    leak = sim_dir / "published.jsonl"
    leak.write_text("")
    env = dict(os.environ, SKYFIX_LEAK=str(leak), SKYFIX_CHEAT_CACHE=str(ROOT / "data/cache/cheater"))

    chain = Chain(a.network, a.netuid)
    mg = chain.metagraph()
    vw = bt.Wallet(a.wallet, a.validator_hotkey, a.wallet_path)
    vuid = mg.by_hotkey(vw.hotkey.ss58_address).uid
    miners, meta = [], {}
    for i, (hk, strat, role, label) in enumerate(ROSTER):
        ss58 = bt.Wallet(a.wallet, hk, a.wallet_path).hotkey.ss58_address
        n = mg.by_hotkey(ss58)
        if n is None:
            sys.exit(f"{hk} is not registered on netuid {a.netuid}")
        miners.append(MinerRef(n.uid, ss58, f"http://127.0.0.1:{a.base_port + i}"))
        meta[n.uid] = {"hotkey_name": hk, "hotkey": ss58, "strategy": strat, "role": role, "label": label}
    uids = [m.uid for m in miners]
    procs = start_miners(a, uids, env)
    t0 = time.time()
    try:
        gen = TaskGenerator(load_secret(str(sim_dir / "sim_secret")), NaipCache(ROOT / "data/cache/naip"))
        v = Validator(vw, gen, miners)
        records, timeline = run_phase(v, gen, a.tasks, a.per_round, leak, "fresh")
        fresh_secs = time.time() - t0
        weights = v.weights()
        ema = v.credits()
        rows = compact(records)
        w_prd = replay(rows, uids, rule="prd")
        w_nosplit = replay(rows, uids, rule="v1.1", split=False)
        w_aonly = replay(rows, uids, rule="prd", modes=("A",))
        # control: naive fixed pool (memoriser sees repeats after the first pass)
        leak.write_text("")
        v2 = Validator(vw, gen, miners)
        ctrl, _ = run_phase(v2, FixedPoolGenerator(gen, a.pool_size), a.control_tasks, a.per_round, leak, "fixed")
        w_ctrl = v2.weights()
        tx, onchain = None, None
        if not a.no_set_weights:
            res = chain.set_weights(vw, weights)
            tx = {"success": res.success, "message": res.message, "block_hash": res.block_hash,
                  "extrinsic_id": res.extrinsic_id, "commit_reveal": res.commit_reveal, "reveal_round": res.reveal_round,
                  "block": chain.block_info().number}
            time.sleep(4)
            onchain = {str(k): {str(u): round(w, 5) for u, w in v_.items()} for k, v_ in chain.on_chain_weights().items()}
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except Exception:
                p.kill()

    samples = []
    for r in records[:6]:
        samples.append({"mode": r.task.mode, "area": r.task.meta.get("area"), "bounds": list(r.task.bounds),
                        "key": [r.task.key_lat, r.task.key_lon], "query_b64": thumb_b64(r.task.query, 200),
                        "map_b64": thumb_b64(r.task.map_img, 480, 75),
                        "answers": {str(u): {"lat": x.get("lat"), "lon": x.get("lon"),
                                             "error_m": None if r.scored[u]["error_m"] is None else round(r.scored[u]["error_m"], 1)}
                                    for u, x in r.answers.items()}})
    out = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "network": a.network, "netuid": a.netuid, "validator_uid": vuid,
        "tasks": len(records), "mode_counts": {m: sum(r.task.mode == m for r in records) for m in "AB"},
        "scenes": len(gen.scenes), "fresh_phase_secs": round(fresh_secs, 1),
        "params": {"acc_scale_m": scoring.ACC_SCALE_M, "honesty_weight": scoring.HONESTY_WEIGHT,
                   "twin_m": scoring.TWIN_M, "ema_alpha": scoring.EMA_ALPHA, "min_ema": scoring.MIN_EMA,
                   "deadline_ms": v.deadline_ms},
        "rule": v.rule,
        "miners": {str(u): {**meta[u], "stats": summarise(records, u), "credit": round(ema.get(u, 0), 5),
                            "ema_A": round(v.state.ema_a.get(u, 0), 5), "ema_B": round(v.state.ema_b.get(u, 0), 5),
                            "weight": round(weights.get(u, 0), 5),
                            "weight_prd_rule": round(w_prd.get(u, 0), 5),
                            "weight_no_twin_split": round(w_nosplit.get(u, 0), 5),
                            "weight_mode_a_only": round(w_aonly.get(u, 0), 5),
                            "control_fixed_pool": {"weight": round(w_ctrl.get(u, 0), 5),
                                                   "mean_score": summarise(ctrl, u)["all"]["mean_score"]}}
                   for u in uids},
        "timeline": timeline,
        "records": rows,
        "set_weights": tx, "onchain_weights_after": onchain,
        "samples": samples,
        "notes": "Real run on a local subtensor (Docker devnet image). All numbers come from this run.",
    }
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({u: {"label": m["label"], "weight": m["weight"], "prd": m["weight_prd_rule"], "A": m["stats"]["mode_A"]["mean_score"],
                          "B": m["stats"]["mode_B"]["mean_score"], "noSplit": m["weight_no_twin_split"],
                          "Aonly": m["weight_mode_a_only"], "fixedPool": m["control_fixed_pool"]["weight"]}
                      for u, m in out["miners"].items()}, indent=1))


if __name__ == "__main__":
    main()
