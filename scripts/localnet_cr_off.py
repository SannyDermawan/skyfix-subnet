"""Localnet only: switch commit-reveal off for the subnet (the chain rejects admin calls during the
protected weights window, so retry). Usage: python scripts/localnet_cr_off.py WALLET_PATH NETUID"""
import sys
import time

import bittensor as bt

wp, netuid = sys.argv[1], int(sys.argv[2])
sub = bt.Subtensor("local")
w = bt.Wallet("owner", "validator", wp)
for _ in range(80):
    r = sub.execute(bt.SetHyperparameter(netuid=netuid, name="commit_reveal_weights_enabled", value=False), w)
    if r.success:
        print("commit-reveal off on localnet subnet", netuid)
        break
    time.sleep(1.5)
else:
    print("could not switch commit-reveal off:", r.message)
