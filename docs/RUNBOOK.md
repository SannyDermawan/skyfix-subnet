# Skyfix runbook

Operational notes for running Skyfix locally and on Bittensor testnet. Commands assume Ubuntu or WSL2,
the repo root as working directory, and `make install` done once.

> Keys: the **coldkey** lives only on the owner's laptop (WSL2). Machines that run miners or the
> validator hold **hotkeys only**. Never paste a mnemonic, password or key file into chat, logs or the repo.

## 1. Localnet (no real value)

```bash
make install                      # venv + deps (CPU torch is fine)
make localnet                     # docker chain, dev wallets in ~/.bt-localnet, subnet, 9 hotkeys
make test                         # 29 tests
PYTHON=.venv/bin/python bash scripts/demo_local.sh 10   # 3 miners + validator for 10 minutes
make sim                          # 5-attacker simulation -> data/attack-sim.json
make bench                        # baseline CPU numbers -> data/bench.json
make web                          # dashboard -> web/dist/index.html
```

Notes from the real runs (20 Dec 2026):
- `burned-register` on the devnet image must go through MEV shield and sometimes fails with
  "MevShield.NextKey is unset" or "expired"; `scripts/localnet.sh` retries up to 30 times.
- The localnet container could not reach drand from the build sandbox, so timelocked
  commit-reveal weights never revealed there. `scripts/localnet.sh` turns commit-reveal **off on
  localnet only** (owner hyperparameter; the chain refuses it during the protected weights window, so
  the script retries). Testnet keeps the default: commit-reveal on.
- `serve-axon` rejects loopback/private IPs. On localnet the miners were published with a
  documentation IP (203.0.113.10) and the validator used `--local-endpoints`.

## 2. Testnet facts (checked 20 Dec 2026, see docs/RESEARCH.md)

| Item | Value |
|---|---|
| Endpoint | `wss://test.finney.opentensor.ai:443` (`--network test`) |
| Subnet registration cost | τ1 test TAO (doubles after each registration, decays over 100,800 blocks) |
| Hotkey registration (burn) | about τ0.0005–0.018 on a new subnet |
| start-call delay | 0 (can run right after registration) |
| Commit-reveal | on by default, period 1 tempo (bt.SetWeights sends a timelocked commit) |
| tempo / weights_rate_limit | 360 / 100 blocks |
| Consensus | Yuma; the subnet owner hotkey is exempt from the validator-permit and stake checks |
| Immunity period of a new subnet | 864,000 blocks (≈120 days) |

## 3. Testnet bring-up (owner, on the laptop, each step with the owner's own yes)

Step-by-step Indonesian instructions with exact commands are in `docs/OWNER-STEPS.md`. Summary:

1. Create the coldkey (with a password) and 4 hotkeys: `validator`, `miner1`, `miner2`, `miner3`.
2. Get 3–5 test TAO (Discord request text in OWNER-STEPS.md).
3. `btcli tx register-subnet` → note the **NetUID** and the extrinsic below.
4. `btcli tx start-call --netuid N`.
5. `btcli tx burned-register` for miner1..3.
6. Copy only the 4 hotkey files to the machine that runs the daily job (never the coldkey).
7. First run: `scripts/daily_run.sh` → the validator's first `set_weights` lands as a timelocked commit,
   revealed by the chain about one tempo (≈72 min) later.

## 4. Records (fill in, never record keys)

| What | Value | Date | Explorer / tx |
|---|---|---|---|
| Testnet NetUID | _pending_ | | |
| register-subnet extrinsic | _pending_ | | |
| start-call extrinsic | _pending_ | | |
| miner1..3 registration | _pending_ | | |
| First testnet set_weights | _pending_ | | |

Localnet reference run (20 Dec 2026): subnet 2 on the devnet image, 1 validator (owner hotkey, uid 0),
3 honest miners and 6 attacker hotkeys. set_weights succeeded several times; see
`data/runs/2026-12-20.json` (`weights_txs`) and `data/attack-sim.json` (`set_weights`, `onchain_weights_after`).

## 5. Daily run

`scripts/daily_run.sh` (PRD 7.2), environment variables documented at the top of the script:
`SKYFIX_NETUID`, `SKYFIX_HOTKEY_VALIDATOR`, `SKYFIX_HOTKEY_MINER1..3`, `SKYFIX_VALIDATOR_SECRET`,
optional `SKYFIX_SERVE_IP`, `SKYFIX_MINUTES` (default 75), `SKYFIX_AUTOPUSH=1` + `GITHUB_TOKEN`.

- It builds a temporary wallet folder holding hotkeys only, starts 3 miners and the validator in
  one-machine mode (`--local-endpoints`), sets weights at least once, writes `data/runs/YYYY-MM-DD.json`,
  then kills everything and deletes the temporary key files.
- Auto-push happens only if the owner sets `SKYFIX_AUTOPUSH=1` and their own token.
- EMA state persists in `data/state.json` (git-ignored); keep it between runs if the runner keeps files.
- Requirements: ≥ 60 min per run, outbound HTTPS to `test.finney.opentensor.ai`,
  `planetarycomputer.microsoft.com`, `*.blob.core.windows.net`, `huggingface.co`, ~3 GB RAM.

## 6. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Miner answers 403 | the validator hotkey is not in the miner allow-list: the miner reads permit holders + the owner hotkey from the metagraph every 5 min (`--refresh-s`); check the validator is the owner hotkey or has a permit |
| Miner answers 401 `stale` | clocks differ by more than 10 s; sync time (`sudo hwclock -s` in WSL2) |
| `set_weights` "no positive weights" | every miner EMA is below 0.05 (e.g. all failing); check miner logs |
| set_weights refused for rate limit | wait 100 blocks between sets |
| Weights not visible after set | commit-reveal: they appear ≈1 tempo later |
| `MevShield.NextKey is unset` on localnet | retry (the script does) |
| NAIP read errors | the SAS token expired (refreshes automatically every 45 min) or Planetary Computer is down; cached scenes in `data/cache/naip` still work |
