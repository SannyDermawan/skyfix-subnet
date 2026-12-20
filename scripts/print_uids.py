"""Read `btcli query metagraph --json` on stdin and print uid, hotkey, axon."""
import json
import sys

d = json.load(sys.stdin)
print("netuid", d["netuid"], "uids", d["num_uids"], "commit_reveal", d.get("commit_reveal_weights_enabled"))
for i, hk in enumerate(d["hotkeys"]):
    axon = d.get("axons", [None] * len(d["hotkeys"]))[i]
    print(i, hk, axon)
