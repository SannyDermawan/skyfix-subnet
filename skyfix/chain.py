"""Thin wrapper over bt.Subtensor for what Skyfix needs (Bittensor 11 SDK)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import bittensor as bt

log = logging.getLogger("skyfix.chain")


def network_name(network: str) -> str:
    # 'test' resolves to wss://test.finney.opentensor.ai:443 inside the SDK
    return network


@dataclass
class WeightsResult:
    success: bool
    message: str
    block_hash: Optional[str]
    extrinsic_id: Optional[str]
    commit_reveal: bool
    reveal_round: Optional[int]


class Chain:
    def __init__(self, network: str, netuid: int):
        self.network = network
        self.netuid = netuid
        self.sub = bt.Subtensor(network_name(network))

    def block_info(self):
        return self.sub.block_info()

    def metagraph(self):
        return self.sub.subnets.metagraph(netuid=self.netuid)

    def commit_reveal_enabled(self) -> bool:
        try:
            return bool(self.sub.subnets.commit_reveal_enabled(self.netuid))
        except Exception as e:  # pragma: no cover - network dependent
            log.warning("could not read commit_reveal_enabled: %s", e)
            return False

    def weights_rate_limit(self) -> int:
        try:
            return int(self.sub.hyperparameters.weights_rate_limit(self.netuid))
        except Exception:
            return 100

    def on_chain_weights(self) -> dict:
        try:
            return self.sub.weights.weights(netuid=self.netuid)
        except Exception as e:  # pragma: no cover
            log.warning("could not read weights: %s", e)
            return {}

    def serve_axon(self, wallet, ip: str, port: int):
        return self.sub.execute(bt.ServeAxon(netuid=self.netuid, ip=ip, port=port), wallet)

    def set_weights(self, wallet, weights: dict[int, float]) -> WeightsResult:
        cr = self.commit_reveal_enabled()
        uids = [u for u, w in weights.items() if w > 0]
        if not uids:
            return WeightsResult(False, "no positive weights", None, None, cr, None)
        r = self.sub.execute(bt.SetWeights(netuid=self.netuid, weights={u: weights[u] for u in uids}), wallet)
        return WeightsResult(bool(r.success), str(r.message), r.block_hash, r.extrinsic_id, cr,
                             (r.data or {}).get("reveal_round"))
