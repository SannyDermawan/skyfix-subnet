"""btauth/1 end to end: a real miner HTTP server (uvicorn) and a real signed httpx client.

The miner must accept the allowed validator and reject: unsigned requests, unknown senders,
replays, expired requests, requests signed for another miner, and tampered bodies.
"""
import json
import socket
import threading
import time

import bittensor as bt
import httpx
import numpy as np
import pytest
import uvicorn

from miner.server import build_app
from skyfix.auth import MinerVerifier, SignedAuth
from skyfix.protocol import LOCALIZE_PATH, jpeg_b64


class DummyLocalizer:
    name = "dummy"

    def localize(self, q, m, b):
        return (b[1] + b[3]) / 2, (b[0] + b[2]) / 2, 100.0, {}


def make_wallet(tmp_path, name):
    w = bt.Wallet(name, "default", str(tmp_path))
    w.create_new_hotkey(n_words=12, suppress=True, overwrite=True, on_mnemonic=lambda m: None)
    return w


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def setup(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("wallets")
    validator = make_wallet(tmp, "validator")
    stranger = make_wallet(tmp, "stranger")
    miner = make_wallet(tmp, "miner")
    other_miner = make_wallet(tmp, "miner2")
    verifier = MinerVerifier(miner.hotkey.ss58_address, [validator.hotkey.ss58_address])
    app = build_app(verifier, DummyLocalizer(), "dummy")
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    body = json.dumps({"task_id": "task-000001", "query_jpeg_b64": jpeg_b64(np.zeros((64, 64, 3), np.uint8)),
                       "map_jpeg_b64": jpeg_b64(np.zeros((128, 128, 3), np.uint8)),
                       "map_bounds": [-105.01, 39.99, -104.99, 40.01], "deadline_ms": 5000}).encode()
    yield dict(url=f"http://127.0.0.1:{port}{LOCALIZE_PATH}", validator=validator, stranger=stranger,
               miner=miner, other_miner=other_miner, body=body, app=app)
    server.should_exit = True


def post(url, body, headers=None, auth=None):
    return httpx.post(url, content=body, headers={"Content-Type": "application/json", **(headers or {})},
                      auth=auth, timeout=10)


def test_allowed_validator_gets_answer(setup):
    s = setup
    r = post(s["url"], s["body"], auth=SignedAuth(s["validator"], s["miner"].hotkey.ss58_address))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["task_id"] == "task-000001" and d["lat"] == pytest.approx(40.0)


def test_unsigned_request_rejected(setup):
    r = post(setup["url"], setup["body"])
    assert r.status_code == 401 and "malformed" in r.json()["error"]


def test_unknown_sender_rejected(setup):
    s = setup
    r = post(s["url"], s["body"], auth=SignedAuth(s["stranger"], s["miner"].hotkey.ss58_address))
    assert r.status_code == 403


def test_replay_rejected(setup):
    s = setup
    h = bt.http_auth.sign(s["validator"], method="POST", path="/v1/localize", body=s["body"],
                          receiver_ss58=s["miner"].hotkey.ss58_address)
    assert post(s["url"], s["body"], headers=h).status_code == 200
    r = post(s["url"], s["body"], headers=h)
    assert r.status_code == 401 and "replay" in r.json()["error"]


def test_expired_request_rejected(setup):
    s = setup
    old = time.time_ns() - 30 * 10**9  # 30 s old, window is 10 s
    h = bt.http_auth.sign(s["validator"], method="POST", path="/v1/localize", body=s["body"],
                          receiver_ss58=s["miner"].hotkey.ss58_address, nonce_ns=old)
    r = post(s["url"], s["body"], headers=h)
    assert r.status_code == 401 and "stale" in r.json()["error"]


def test_request_for_other_miner_rejected(setup):
    s = setup
    r = post(s["url"], s["body"], auth=SignedAuth(s["validator"], s["other_miner"].hotkey.ss58_address))
    assert r.status_code == 401 and "receiver" in r.json()["error"]


def test_tampered_body_rejected(setup):
    s = setup
    h = bt.http_auth.sign(s["validator"], method="POST", path="/v1/localize", body=s["body"],
                          receiver_ss58=s["miner"].hotkey.ss58_address)
    r = post(s["url"], s["body"].replace(b"task-000001", b"task-000002"), headers=h)
    assert r.status_code == 401 and "signature" in r.json()["error"]


def test_wrong_path_rejected(setup):
    s = setup
    h = bt.http_auth.sign(s["validator"], method="POST", path="/v1/other", body=s["body"],
                          receiver_ss58=s["miner"].hotkey.ss58_address)
    r = post(s["url"], s["body"], headers=h)
    assert r.status_code == 401
