#!/usr/bin/env bash
# Skyfix daily run (PRD 7.2) for a cloud runner such as a Claude Duet scheduled task.
#
# What it does:
#   1. updates the repo and installs dependencies (pip cache reused when present)
#   2. builds a throw-away wallet folder from secrets in the environment (HOTKEYS ONLY, never a coldkey)
#   3. starts 3 miners (DINOv2, SIFT, ORB) and the validator for $SKYFIX_MINUTES (default 75)
#   4. the validator sets weights on testnet at least once and writes data/runs/YYYY-MM-DD.json
#   5. optionally commits + pushes data/runs (only when SKYFIX_AUTOPUSH=1 and GITHUB_TOKEN is set by the owner)
#   6. stops every process and deletes the temporary wallet folder
#
# Environment (set by the owner as secrets, never in the repo):
#   SKYFIX_NETUID              testnet netuid (required)
#   SKYFIX_HOTKEY_VALIDATOR    contents of ~/.bittensor/wallets/<wallet>/hotkeys/<validator hotkey file>
#   SKYFIX_HOTKEY_MINER1..3    same, for the three miner hotkeys
#   SKYFIX_VALIDATOR_SECRET    64 hex chars, keeps task seeds unpredictable (python -c "import secrets;print(secrets.token_hex(32))")
#   SKYFIX_SERVE_IP            optional: public IP to publish with serve-axon (one-machine demo works without it)
#   SKYFIX_MINUTES             optional, default 75
#   SKYFIX_AUTOPUSH, GITHUB_TOKEN  optional, see step 5
set -euo pipefail
cd "$(dirname "$0")/.."
NETUID="${SKYFIX_NETUID:?set SKYFIX_NETUID}"
MINUTES="${SKYFIX_MINUTES:-75}"
NETWORK="${SKYFIX_NETWORK:-test}"   # 'test' = wss://test.finney.opentensor.ai:443
PY="${PYTHON:-.venv/bin/python}"

git pull --ff-only || echo "git pull skipped"
if [ ! -x "$PY" ]; then python3 -m venv .venv; fi
.venv/bin/pip install -q -r requirements.txt -r requirements-dino.txt

WALLET_DIR="$(mktemp -d)"
cleanup() {
  kill "${PIDS[@]}" 2> /dev/null || true
  if [ -n "${WALLET_DIR:-}" ] && [ -d "$WALLET_DIR" ]; then
    find "$WALLET_DIR" -type f -exec shred -u {} \; 2> /dev/null || find "$WALLET_DIR" -type f -delete
    find "$WALLET_DIR" -depth -type d -empty -delete
  fi
}
PIDS=()
trap cleanup EXIT
umask 077
mkdir -p "$WALLET_DIR/skyfix/hotkeys"
printf '%s' "${SKYFIX_HOTKEY_VALIDATOR:?}" > "$WALLET_DIR/skyfix/hotkeys/validator"
printf '%s' "${SKYFIX_HOTKEY_MINER1:?}" > "$WALLET_DIR/skyfix/hotkeys/miner1"
printf '%s' "${SKYFIX_HOTKEY_MINER2:?}" > "$WALLET_DIR/skyfix/hotkeys/miner2"
printf '%s' "${SKYFIX_HOTKEY_MINER3:?}" > "$WALLET_DIR/skyfix/hotkeys/miner3"

mkdir -p logs
SERVE_ARGS=""
if [ -n "${SKYFIX_SERVE_IP:-}" ]; then SERVE_ARGS="--serve-axon-ip $SKYFIX_SERVE_IP"; fi
COMMON="--network $NETWORK --netuid $NETUID --wallet skyfix --wallet-path $WALLET_DIR"
"$PY" -m miner.server $COMMON --hotkey miner1 --port 8091 --strategy dino $SERVE_ARGS > logs/miner1.log 2>&1 &
PIDS+=($!)
"$PY" -m miner.server $COMMON --hotkey miner2 --port 8092 --strategy sift $SERVE_ARGS > logs/miner2.log 2>&1 &
PIDS+=($!)
"$PY" -m miner.server $COMMON --hotkey miner3 --port 8093 --strategy orb $SERVE_ARGS > logs/miner3.log 2>&1 &
PIDS+=($!)
for port in 8091 8092 8093; do
  for i in $(seq 1 180); do
    if curl -sf "localhost:$port/health" > /dev/null; then break; fi
    sleep 1
  done
done
sleep 5
EP="$("$PY" scripts/endpoints.py --network "$NETWORK" --netuid "$NETUID" --wallet skyfix --wallet-path "$WALLET_DIR" miner1:8091 miner2:8092 miner3:8093)"
"$PY" -m validator.main $COMMON --hotkey validator --local-endpoints "$EP" --duration-min "$MINUTES" \
      --state data/state.json 2>&1 | tee logs/validator.log

if [ "${SKYFIX_AUTOPUSH:-0}" = "1" ] && [ -n "${GITHUB_TOKEN:-}" ]; then
  git add data/runs/*.json
  git -c user.name="skyfix-daily" -c user.email="skyfix-daily@users.noreply.github.com" commit -m "daily run $(date -u +%F)" || true
  REMOTE="$(git remote get-url origin | sed -E 's#https://#https://x-access-token:'"$GITHUB_TOKEN"'@#')"
  git push "$REMOTE" HEAD:main
else
  echo "autopush off: upload data/runs/$(date -u +%F).json yourself"
fi
