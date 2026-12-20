"""Skyfix validator: make tasks -> query miners (btauth/1 over HTTP) -> score in metres -> set_weights.

  python -m validator.main --network local --netuid 2 --wallet owner --hotkey validator \
      --wallet-path ~/.bittensor/wallets --duration-min 60 \
      [--local-endpoints 1:127.0.0.1:8091,2:127.0.0.1:8092]

--local-endpoints (PRD 7.1): one-machine demo mode. Miners still publish ip:port on chain, but the
validator calls them over the local network because cloud machines usually refuse inbound traffic.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import datetime as dt
import io
import json
import logging
import os
import secrets
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bittensor as bt  # noqa: E402
import httpx  # noqa: E402
import numpy as np  # noqa: E402

from skyfix import PROTOCOL_VERSION, scoring  # noqa: E402
from skyfix.auth import SignedAuth  # noqa: E402
from skyfix.naip import NaipCache  # noqa: E402
from skyfix.protocol import DEFAULT_DEADLINE_MS, LOCALIZE_PATH, LocalizeResponse, jpeg_b64  # noqa: E402
from skyfix.tasks import Task, TaskGenerator  # noqa: E402

log = logging.getLogger("skyfix.validator")


@dataclass
class MinerRef:
    uid: int
    hotkey: str
    url: str  # http://host:port


@dataclass
class TaskRecord:
    task: Task
    scored: dict
    answers: dict  # uid -> response dict / error
    latency: dict = field(default_factory=dict)


def parse_local_endpoints(s: Optional[str]) -> dict[int, str]:
    out = {}
    if not s:
        return out
    for part in s.split(","):
        uid, host, port = part.strip().split(":")
        out[int(uid)] = f"http://{host}:{int(port)}"
    return out


def load_secret(path: Optional[str]) -> bytes:
    env = os.environ.get("SKYFIX_VALIDATOR_SECRET")
    if env:
        return bytes.fromhex(env)
    p = Path(path or os.path.expanduser("~/.skyfix/validator_secret"))
    if p.exists():
        return bytes.fromhex(p.read_text().strip())
    p.parent.mkdir(parents=True, exist_ok=True)
    s = secrets.token_bytes(32)
    p.write_text(s.hex())
    os.chmod(p, 0o600)
    return s


def thumb_b64(img, px: int, quality=78) -> str:
    from PIL import Image
    im = Image.fromarray(img)
    im.thumbnail((px, px))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


class Validator:
    def __init__(self, wallet, generator: TaskGenerator, miners: list[MinerRef], *,
                 deadline_ms: int = DEFAULT_DEADLINE_MS, state_path: Optional[Path] = None,
                 rule: str = scoring.DEFAULT_RULE):
        self.wallet = wallet
        self.rule = rule
        self.gen = generator
        self.miners = miners
        self.deadline_ms = deadline_ms
        self.state_path = state_path
        self.state = scoring.EmaState()
        if state_path and state_path.exists():
            self.state = scoring.EmaState.from_dict(json.loads(state_path.read_text()))

    async def _query(self, client: httpx.AsyncClient, m: MinerRef, body: bytes, task_id: str):
        t0 = time.perf_counter()
        try:
            r = await client.post(m.url + LOCALIZE_PATH, content=body,
                                  headers={"Content-Type": "application/json"},
                                  auth=SignedAuth(self.wallet, m.hotkey),
                                  timeout=self.deadline_ms / 1000 + 1.0)
            dt_s = time.perf_counter() - t0
            if r.status_code != 200:
                return {"ok": False, "error": f"http {r.status_code}", "secs": dt_s}
            resp = LocalizeResponse.model_validate(r.json())
            if resp.task_id != task_id:
                return {"ok": False, "error": "task_id mismatch", "secs": dt_s}
            late = dt_s * 1000 > self.deadline_ms
            return {"ok": not late, "error": "late" if late else None, "lat": resp.lat, "lon": resp.lon,
                    "radius_m": resp.radius_m, "model": resp.model, "secs": dt_s}
        except Exception as e:
            return {"ok": False, "error": type(e).__name__, "secs": time.perf_counter() - t0}

    async def run_task(self, client, task: Task) -> TaskRecord:
        body = json.dumps({
            "task_id": task.task_id, "query_jpeg_b64": jpeg_b64(task.query, 88),
            "map_jpeg_b64": jpeg_b64(task.map_img, 90), "map_bounds": list(task.bounds),
            "deadline_ms": self.deadline_ms, "version": PROTOCOL_VERSION,
        }).encode()
        results = await asyncio.gather(*[self._query(client, m, body, task.task_id) for m in self.miners])
        answers = {m.uid: res for m, res in zip(self.miners, results)}
        scored = scoring.score_task(task.key_lat, task.key_lon, [
            scoring.Answer(uid, a.get("lat"), a.get("lon"), a.get("radius_m"), a["ok"]) for uid, a in answers.items()],
            rule=self.rule, tracker=self.state.twins)
        for m in self.miners:
            self.state.update(m.uid, scored[m.uid]["score"], m.hotkey, mode=task.mode)
        return TaskRecord(task, scored, answers)

    async def run_round(self, block_hash: str, round_no: int, n_tasks: int) -> list[TaskRecord]:
        tasks = self.gen.round_tasks(block_hash, round_no, n_tasks)
        out = []
        async with httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(retries=0)) as client:
            for t in tasks:  # all miners get the same task at the same time
                out.append(await self.run_task(client, t))
        self.save_state()
        return out

    def save_state(self):
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state.to_dict()))
            os.replace(tmp, self.state_path)

    def weights(self) -> dict[int, float]:
        return self.state.weights([m.uid for m in self.miners], self.rule)

    def credits(self) -> dict[int, float]:
        return self.state.credits([m.uid for m in self.miners], self.rule)


class RunLog:
    """Accumulates a day's run into data/runs/YYYY-MM-DD.json for the dashboard."""

    def __init__(self, path: Path, meta: dict, max_samples: int = 12):
        self.path = path
        self.max_samples = max_samples
        if path.exists():
            self.d = json.loads(path.read_text())
        else:
            self.d = {"date": path.stem, **meta, "rounds": 0, "tasks": 0, "per_miner": {}, "weights_txs": [],
                      "samples": []}
        self.d.update({k: v for k, v in meta.items() if k not in ("miners",)})
        self.d["miners"] = meta.get("miners", self.d.get("miners", {}))

    def add_round(self, records: list[TaskRecord]):
        self.d["rounds"] += 1
        for rec in records:
            self.d["tasks"] += 1
            for uid, s in rec.scored.items():
                pm = self.d["per_miner"].setdefault(str(uid), {"errors": [], "scores": [], "fail": 0, "twins": 0, "secs": []})
                if s["error_m"] is None:
                    pm["fail"] += 1
                else:
                    pm["errors"].append(round(s["error_m"], 2))
                pm["scores"].append(round(s["score"], 4))
                pm["secs"].append(round(rec.answers[uid].get("secs", 0.0), 3))
                if s["twins"] > 1:
                    pm["twins"] += 1
            if len(self.d["samples"]) < self.max_samples:
                t = rec.task
                self.d["samples"].append({
                    "task_id": t.task_id, "mode": t.mode, "area": t.meta.get("area"), "bounds": list(t.bounds),
                    "key": [t.key_lat, t.key_lon], "meta": t.meta,
                    "query_b64": thumb_b64(t.query, 256), "map_b64": thumb_b64(t.map_img, 720, 80),
                    "answers": {str(u): {"lat": a.get("lat"), "lon": a.get("lon"), "radius_m": a.get("radius_m"),
                                          "error_m": None if rec.scored[u]["error_m"] is None else round(rec.scored[u]["error_m"], 2),
                                          "score": round(rec.scored[u]["score"], 4), "ok": a["ok"], "err": a.get("error")}
                                for u, a in rec.answers.items()}})

    def add_weights(self, block: int, weights: dict, result, ema: dict):
        self.d["weights_txs"].append({
            "block": block, "time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "success": result.success, "message": result.message, "block_hash": result.block_hash,
            "extrinsic_id": result.extrinsic_id, "commit_reveal": result.commit_reveal,
            "reveal_round": result.reveal_round,
            "weights": {str(k): round(v, 5) for k, v in weights.items()}, "ema": {str(k): round(v, 5) for k, v in ema.items()}})

    def save(self):
        out = dict(self.d)
        summary = {}
        for uid, pm in self.d["per_miner"].items():
            e = pm["errors"]
            summary[uid] = {"n": len(pm["scores"]), "fail": pm["fail"], "twins": pm["twins"],
                            "median_error_m": round(statistics.median(e), 2) if e else None,
                            "within_30m": round(sum(x <= 30 for x in e) / len(pm["scores"]), 3) if pm["scores"] else 0,
                            "mean_score": round(statistics.mean(pm["scores"]), 4) if pm["scores"] else 0,
                            "median_secs": round(statistics.median(pm["secs"]), 3) if pm["secs"] else None}
        out["summary"] = summary
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1))
        os.replace(tmp, self.path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", default="local")
    ap.add_argument("--netuid", type=int, required=True)
    ap.add_argument("--wallet", default="default")
    ap.add_argument("--hotkey", default="default")
    ap.add_argument("--wallet-path", default=os.path.expanduser("~/.bittensor/wallets"))
    ap.add_argument("--local-endpoints", default=None, help="uid:host:port,... (one-machine demo mode)")
    ap.add_argument("--tasks-per-round", type=int, default=4)
    ap.add_argument("--round-pause-s", type=float, default=5.0)
    ap.add_argument("--duration-min", type=float, default=60)
    ap.add_argument("--max-rounds", type=int, default=0)
    ap.add_argument("--deadline-ms", type=int, default=DEFAULT_DEADLINE_MS)
    ap.add_argument("--scenes", type=int, default=16, help="NAIP scenes to keep in the local cache")
    ap.add_argument("--cache", default=str(ROOT / "data/cache/naip"))
    ap.add_argument("--state", default=str(ROOT / "data/state.json"))
    ap.add_argument("--runs-dir", default=str(ROOT / "data/runs"))
    ap.add_argument("--secret-file", default=None)
    ap.add_argument("--min-rounds-before-weights", type=int, default=2)
    ap.add_argument("--no-set-weights", action="store_true")
    ap.add_argument("--rule", default=scoring.DEFAULT_RULE, choices=["v1.1", "prd"])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    from skyfix.chain import Chain
    wallet = bt.Wallet(a.wallet, a.hotkey, a.wallet_path)
    me = wallet.hotkey.ss58_address
    chain = Chain(a.network, a.netuid)
    mg = chain.metagraph()
    if mg.by_hotkey(me) is None:
        sys.exit(f"validator hotkey {me} is not registered on netuid {a.netuid}")
    my_uid = mg.by_hotkey(me).uid
    local = parse_local_endpoints(a.local_endpoints)
    miners = []
    for n in mg:
        if n.uid == my_uid:
            continue
        url = local.get(n.uid) or (f"http://{n.axon}" if n.axon else None)
        if url:
            miners.append(MinerRef(n.uid, n.hotkey, url))
    log.info("validator uid %d, %d miners with endpoints: %s", my_uid, len(miners),
             {m.uid: m.url for m in miners})
    if not miners:
        sys.exit("no miners with an endpoint (serve-axon or --local-endpoints)")

    gen = TaskGenerator(load_secret(a.secret_file), NaipCache(a.cache))
    added = gen.ensure_scenes(a.scenes, chain.block_info().hash)
    log.info("scenes: %d (%d new)", len(gen.scenes), added)
    v = Validator(wallet, gen, miners, deadline_ms=a.deadline_ms, state_path=Path(a.state), rule=a.rule)
    rate_limit = chain.weights_rate_limit()
    cr = chain.commit_reveal_enabled()
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    runlog = RunLog(Path(a.runs_dir) / f"{today}.json", {
        "network": a.network, "netuid": a.netuid, "validator_uid": my_uid, "validator_hotkey": me,
        "commit_reveal": cr, "weights_rate_limit": rate_limit, "scoring_rule": a.rule, "demo_mode_local_endpoints": bool(local),
        "miners": {str(m.uid): {"hotkey": m.hotkey, "url": m.url if local else "on-chain axon"} for m in miners}})
    t_end = time.time() + a.duration_min * 60
    last_set_block = -10**9
    rnd = 0
    while time.time() < t_end and (a.max_rounds == 0 or rnd < a.max_rounds):
        bi = chain.block_info()
        records = asyncio.run(v.run_round(bi.hash, bi.number, a.tasks_per_round))
        rnd += 1
        runlog.add_round(records)
        for m in miners:
            model = next((r.answers[m.uid].get("model") for r in records if r.answers[m.uid].get("model")), None)
            if model:
                runlog.d["miners"][str(m.uid)]["model"] = model
        errs = {r.task.task_id: {u: (None if s["error_m"] is None else round(s["error_m"], 1)) for u, s in r.scored.items()}
                for r in records}
        log.info("round %d @%d errors(m): %s", rnd, bi.number, errs)
        block = chain.block_info().number
        if not a.no_set_weights and rnd >= a.min_rounds_before_weights and block - last_set_block > rate_limit:
            w = v.weights()
            res = chain.set_weights(wallet, w)
            log.info("set_weights @%d success=%s %s cr=%s weights=%s", block, res.success, res.message, res.commit_reveal,
                     {k: round(x, 3) for k, x in w.items()})
            runlog.add_weights(block, w, res, v.credits())
            if res.success:
                last_set_block = block
        runlog.save()
        time.sleep(a.round_pause_s)
    runlog.save()
    log.info("done: %d rounds", rnd)


if __name__ == "__main__":
    main()
