"""btauth/1 wrapper (bt.http_auth) for Skyfix.

Validator side: `SignedAuth` is an httpx.Auth that signs every request with the
validator hotkey, bound to the receiving miner hotkey.  A fresh nonce is used for
each attempt; never retry at the transport level (a retry would be a replay).

Miner side: `MinerVerifier` verifies the raw body *before* JSON parsing, then
applies the subnet policy: only hotkeys in the allow-list (validators with a
permit, plus the subnet owner hotkey, which Yuma exempts from the permit rule)
may call.
"""
from __future__ import annotations

import threading
from typing import Iterable, Mapping, Optional

import bittensor as bt
import httpx

CRYPTO_SR25519 = bt.CRYPTO_SR25519


class SignedAuth(httpx.Auth):
    requires_request_body = True

    def __init__(self, wallet, receiver_ss58: str):
        self.wallet = wallet
        self.receiver_ss58 = receiver_ss58

    def auth_flow(self, request: httpx.Request):
        target = request.url.raw_path.decode()  # path + query, exactly as sent
        headers = bt.http_auth.sign(
            self.wallet,
            method=request.method,
            path=target,
            body=request.content,
            receiver_ss58=self.receiver_ss58,
        )
        request.headers.update(headers)
        yield request


class Rejected(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status = status
        self.reason = reason


class MinerVerifier:
    """Holds the miner's own hotkey, the allow-list and the replay store."""

    def __init__(self, self_hotkey_ss58: str, allowed: Mapping[str, int] | Iterable[str] = (),
                 max_age: float = bt.http_auth.DEFAULT_MAX_AGE):
        self.self_hotkey = self_hotkey_ss58
        self.max_age = max_age
        self.nonce_store = bt.http_auth.InMemoryNonceStore(retention=60.0)
        self._lock = threading.Lock()
        self.set_allowed(allowed)

    def set_allowed(self, allowed: Mapping[str, int] | Iterable[str]) -> None:
        if not isinstance(allowed, Mapping):
            allowed = {hk: CRYPTO_SR25519 for hk in allowed}
        with self._lock:
            self.allowed = dict(allowed)
            # trusted schemes come from our own config / the metagraph, never from headers
            bt.http_auth.configure_verifier(self.self_hotkey, trusted_sender_schemes=self.allowed)

    def verify(self, headers: Mapping[str, str], body: bytes, method: str, target: str) -> str:
        try:
            caller = bt.http_auth.verify(
                headers, body, method=method, path=target,
                self_hotkey_ss58=self.self_hotkey,
                max_age=self.max_age, nonce_store=self.nonce_store,
            )
        except bt.http_auth.ReplayedRequest as e:
            raise Rejected(401, f"replay: {e}") from None
        except bt.http_auth.StaleRequest as e:
            raise Rejected(401, f"stale: {e}") from None
        except bt.http_auth.WrongReceiver as e:
            raise Rejected(401, f"wrong receiver: {e}") from None
        except bt.http_auth.BadSignature as e:
            # also raised for a sender that is not in the trusted map
            raise Rejected(403 if "no trusted" in str(e) else 401, f"bad signature: {e}") from None
        except bt.http_auth.AuthError as e:
            raise Rejected(401, f"malformed: {e}") from None
        if caller.hotkey_ss58 not in self.allowed:
            raise Rejected(403, "sender is not an allowed validator")
        return caller.hotkey_ss58


def allowed_validators_from_metagraph(mg, min_stake_tao: float = 0.0) -> dict[str, int]:
    """Validators allowed to query: permit holders with enough stake, plus the owner hotkey."""
    allowed = {}
    for n in mg:
        stake = (getattr(n.total_stake, "rao", 0) or 0) / 1e9  # alpha units on dTAO subnets
        if (n.validator_permit and stake >= min_stake_tao) or n.hotkey == mg.owner_hotkey:
            allowed[n.hotkey] = CRYPTO_SR25519
    return allowed
