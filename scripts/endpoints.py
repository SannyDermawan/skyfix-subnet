"""Print uid:127.0.0.1:port for named hotkeys, e.g. miner1:8091 -> '2:127.0.0.1:8091'."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bittensor as bt  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--network", default="local")
ap.add_argument("--netuid", type=int, required=True)
ap.add_argument("--wallet", default="owner")
ap.add_argument("--wallet-path", default=os.path.expanduser("~/.bt-localnet"))
ap.add_argument("pairs", nargs="+", help="hotkey_name:port")
a = ap.parse_args()
mg = bt.Subtensor(a.network).subnets.metagraph(netuid=a.netuid)
out = []
for p in a.pairs:
    hk, port = p.split(":")
    n = mg.by_hotkey(bt.Wallet(a.wallet, hk, a.wallet_path).hotkey.ss58_address)
    if n is None:
        sys.exit(f"{hk} is not registered on netuid {a.netuid}")
    out.append(f"{n.uid}:127.0.0.1:{port}")
print(",".join(out))
