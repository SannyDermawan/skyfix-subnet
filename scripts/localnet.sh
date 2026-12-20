#!/usr/bin/env bash
# Skyfix localnet from zero (Ubuntu / WSL2). Dev keys only, no real value.
#   bash scripts/localnet.sh     # chain + wallets + subnet + 3 miners + 6 simulation attackers
# Needs: docker and the venv from `make install` on PATH.
set -euo pipefail
WP="${SKYFIX_LOCAL_WALLETS:-$HOME/.bt-localnet}"   # localnet dev wallets, outside the repo
export BT_NETWORK=local COLUMNS=200
mkdir -p "$WP"
HOTKEYS="miner1 miner2 miner3 atk_lazy atk_random atk_twin_a atk_twin_b atk_cheat atk_memo"

if ! docker ps --format '{{.Names}}' | grep -q '^local_chain$'; then
  docker run -d --rm --name local_chain -p 9944:9944 -p 9945:9945 ghcr.io/raofoundation/subtensor-localnet:devnet
  sleep 15
fi

# //Alice is the public, well-known dev account of every Substrate devnet (prefunded on localnet only).
if [ ! -f "$WP/alice/coldkeypub.txt" ]; then
  btcli wallet regen-coldkey -w alice --seed 0xe5be9a5092b81bca64be81d212e7f2f9eba183bb7a90954f7b76361f6edb5c0a \
        --no-password --wallet-path "$WP" -q > /dev/null
fi
if [ ! -f "$WP/owner/coldkeypub.txt" ]; then
  btcli wallet create -w owner -H validator --no-password --wallet-path "$WP" -q > /dev/null
fi
for h in $HOTKEYS; do
  [ -f "$WP/owner/hotkeys/$h" ] || btcli wallet new-hotkey -w owner -H "$h" --wallet-path "$WP" -q > /dev/null
done
OWNER="$(python3 scripts/ss58.py "$WP/owner/coldkeypub.txt")"
btcli tx transfer --dest "$OWNER" --amount-tao 5000 -w alice --wallet-path "$WP" -y > /dev/null

NETUID="$(btcli tx register-subnet -w owner -H validator --wallet-path "$WP" -y 2>&1 | awk '/netuid/ {print $2; exit}')"
echo "subnet: $NETUID"
btcli tx start-call --netuid "$NETUID" -w owner --wallet-path "$WP" -y > /dev/null

register_hotkey() {  # MEV-shielded registration on localnet can need a few tries
  local h="$1" i
  for i in $(seq 1 30); do
    if btcli tx burned-register --netuid "$NETUID" -w owner -H "$h" --wallet-path "$WP" -y 2>&1 | grep -q '^error'; then
      sleep 4
    else
      echo "registered $h"; return 0
    fi
  done
  echo "failed to register $h"; return 1
}
for h in $HOTKEYS; do register_hotkey "$h"; done

# The localnet container cannot reach drand from every sandbox; commit-reveal weights then never reveal.
# For the local demo we switch commit-reveal off (owner hyperparameter). Testnet keeps the default (on).
python3 scripts/localnet_cr_off.py "$WP" "$NETUID"
btcli query metagraph --netuid "$NETUID" --json | python3 scripts/print_uids.py
echo "$NETUID" > .localnet-netuid
