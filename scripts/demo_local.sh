#!/usr/bin/env bash
# One-machine demo (PRD 7.1): 3 miners + validator on one box. The validator calls the miners over
# the local network (--local-endpoints) because cloud machines usually refuse inbound connections.
# Miners still publish ip:port on chain when SERVE_IP is set.   Usage: bash scripts/demo_local.sh [minutes]
set -euo pipefail
cd "$(dirname "$0")/.."
NET="${SKYFIX_NETWORK:-local}"
NETUID="${SKYFIX_NETUID:-$(cat .localnet-netuid 2> /dev/null || echo 2)}"
WP="${SKYFIX_WALLET_PATH:-$HOME/.bt-localnet}"
COLD="${SKYFIX_WALLET:-owner}"
VHOT="${SKYFIX_VALIDATOR_HOTKEY:-validator}"
MIN="${1:-10}"
PY="${PYTHON:-python}"
mkdir -p logs
SERVE_ARGS=""
if [ -n "${SERVE_IP:-}" ]; then SERVE_ARGS="--serve-axon-ip $SERVE_IP"; fi

$PY -m miner.server --network "$NET" --netuid "$NETUID" --wallet "$COLD" --hotkey miner1 --wallet-path "$WP" --port 8091 --strategy dino $SERVE_ARGS > logs/miner1.log 2>&1 &
P1=$!
$PY -m miner.server --network "$NET" --netuid "$NETUID" --wallet "$COLD" --hotkey miner2 --wallet-path "$WP" --port 8092 --strategy sift $SERVE_ARGS > logs/miner2.log 2>&1 &
P2=$!
$PY -m miner.server --network "$NET" --netuid "$NETUID" --wallet "$COLD" --hotkey miner3 --wallet-path "$WP" --port 8093 --strategy orb $SERVE_ARGS > logs/miner3.log 2>&1 &
P3=$!
trap 'kill $P1 $P2 $P3 2> /dev/null || true' EXIT

for port in 8091 8092 8093; do
  for i in $(seq 1 120); do
    if curl -sf "localhost:$port/health" > /dev/null; then break; fi
    sleep 1
  done
done
sleep 5
EP="$($PY scripts/endpoints.py --network "$NET" --netuid "$NETUID" --wallet "$COLD" --wallet-path "$WP" miner1:8091 miner2:8092 miner3:8093)"
echo "local endpoints: $EP"
$PY -m validator.main --network "$NET" --netuid "$NETUID" --wallet "$COLD" --hotkey "$VHOT" --wallet-path "$WP" \
    --local-endpoints "$EP" --duration-min "$MIN" 2>&1 | tee logs/validator.log
