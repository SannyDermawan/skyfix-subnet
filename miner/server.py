"""Skyfix miner: FastAPI server for POST /v1/localize, authenticated with btauth/1.

  python -m miner.server --network local --netuid 2 --wallet owner --hotkey miner1 \
      --wallet-path ~/.bittensor/wallets --port 8091 --strategy dino [--serve-axon-ip 1.2.3.4]

Only validators allowed by the subnet policy may call: hotkeys with a validator permit in the
metagraph, plus the subnet owner hotkey (exempt from the permit under Yuma). The list is
refreshed from the chain every --refresh-s seconds. `--allow-hotkey` adds hotkeys manually
(tests, local demo without a chain).
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bittensor as bt  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from skyfix import PROTOCOL_VERSION  # noqa: E402
from skyfix.auth import MinerVerifier, Rejected, allowed_validators_from_metagraph  # noqa: E402
from skyfix.protocol import (LOCALIZE_PATH, MAX_BODY_BYTES, MAX_MAP_PX, MAX_QUERY_PX,  # noqa: E402
                             LocalizeRequest, LocalizeResponse, decode_jpeg_b64)

log = logging.getLogger("skyfix.miner")


def build_app(verifier: MinerVerifier, localizer, model_name: str) -> FastAPI:
    app = FastAPI(title="Skyfix miner", version=str(PROTOCOL_VERSION))
    lock = asyncio.Lock()  # one task at a time per process; models are not re-entrant
    app.state.stats = {"served": 0, "rejected": 0}

    @app.get("/health")
    async def health():
        return {"ok": True, "model": model_name, "version": PROTOCOL_VERSION, **app.state.stats}

    @app.post(LOCALIZE_PATH)
    async def localize(request: Request):
        body = await request.body()  # raw bytes: hash before any parsing
        if len(body) > MAX_BODY_BYTES:
            return JSONResponse({"error": "body too large"}, status_code=413)
        target = request.scope["raw_path"].decode()
        if request.scope.get("query_string"):
            target += "?" + request.scope["query_string"].decode()
        try:
            caller = verifier.verify(request.headers, body, request.method, target)
        except Rejected as e:
            app.state.stats["rejected"] += 1
            return JSONResponse({"error": e.reason}, status_code=e.status)
        try:
            req = LocalizeRequest.model_validate_json(body)
            query = decode_jpeg_b64(req.query_jpeg_b64, MAX_QUERY_PX)
            map_img = decode_jpeg_b64(req.map_jpeg_b64, MAX_MAP_PX)
        except Exception as e:
            return JSONResponse({"error": f"bad request: {type(e).__name__}"}, status_code=400)
        budget = max(0.2, req.deadline_ms / 1000 - 0.3)
        async with lock:
            try:
                lat, lon, radius, info = await asyncio.wait_for(
                    asyncio.to_thread(localizer.localize, query, map_img, tuple(req.map_bounds)), budget)
            except asyncio.TimeoutError:
                return JSONResponse({"error": "timeout"}, status_code=504)
        app.state.stats["served"] += 1
        log.info("task %s from %s -> %.6f,%.6f r=%.0f %s", req.task_id, caller[:8], lat, lon, radius, info)
        return LocalizeResponse(task_id=req.task_id, lat=lat, lon=lon, radius_m=float(min(2000, max(0, radius))),
                                model=model_name).model_dump()

    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", default="local")
    ap.add_argument("--netuid", type=int, required=True)
    ap.add_argument("--wallet", default="default")
    ap.add_argument("--hotkey", default="default")
    ap.add_argument("--wallet-path", default=os.path.expanduser("~/.bittensor/wallets"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--strategy", default="dino")
    ap.add_argument("--model-name", default=None)
    ap.add_argument("--serve-axon-ip", default=None, help="publish ip:port on chain at startup (bt.ServeAxon)")
    ap.add_argument("--allow-hotkey", action="append", default=[])
    ap.add_argument("--no-chain", action="store_true", help="do not read the metagraph (tests)")
    ap.add_argument("--min-validator-stake", type=float, default=0.0)
    ap.add_argument("--refresh-s", type=float, default=300)
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    import cv2
    cv2.setNumThreads(a.threads)
    try:
        import torch
        torch.set_num_threads(a.threads)
    except ImportError:
        pass

    wallet = bt.Wallet(a.wallet, a.hotkey, a.wallet_path)
    me = wallet.hotkey.ss58_address
    manual = {hk: bt.CRYPTO_SR25519 for hk in a.allow_hotkey}
    verifier = MinerVerifier(me, manual)

    if not a.no_chain:
        from skyfix.chain import Chain
        chain = Chain(a.network, a.netuid)
        if a.serve_axon_ip:
            r = chain.serve_axon(wallet, a.serve_axon_ip, a.port)
            log.info("serve_axon %s:%d -> %s %s", a.serve_axon_ip, a.port, r.success, r.message)

        def refresh():
            while True:
                try:
                    allowed = allowed_validators_from_metagraph(chain.metagraph(), a.min_validator_stake)
                    allowed.update(manual)
                    verifier.set_allowed(allowed)
                    log.info("allow-list refreshed: %d validator hotkeys", len(allowed))
                except Exception as e:
                    log.warning("metagraph refresh failed: %s", e)
                time.sleep(a.refresh_s)

        threading.Thread(target=refresh, daemon=True).start()

    from miner.strategies import load_strategy
    localizer = load_strategy(a.strategy)
    name = a.model_name or getattr(localizer, "name", a.strategy)
    log.info("miner %s ready (%s) on %s:%d", me, name, a.host, a.port)
    import uvicorn
    uvicorn.run(build_app(verifier, localizer, name), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
