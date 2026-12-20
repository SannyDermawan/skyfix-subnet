# Skyfix — know where you are when GPS lies

Skyfix is a Bittensor subnet for **visual drone localization**. A validator shows every miner the same
drone-like photo and a north-up aerial map; miners answer *where on the map the photo was taken*
(latitude, longitude, confidence radius). Answers are scored in **metres** against a hidden key and turned
into weights on chain. Whoever runs the most accurate model earns the most.

Built for the 2026 Bittensor Global Hackathon (HackQuest), **Track 1: Build a Subnet**.

| | |
|---|---|
| Testnet NetUID | **pending** — the subnet is proven on localnet; testnet registration needs the owner's coldkey (see docs/OWNER-STEPS.md) |
| Dashboard | ⟨dashboard link after Vercel deploy⟩ |
| Demo video | ⟨video link⟩ |
| Licence | MIT |

## The problem

GPS can be jammed or spoofed. A drone that loses GPS can drift, crash or be steered to the wrong place.
The downward camera is a natural backup: match the photo to an aerial map and you have a position fix.
Buyers are civil: delivery operators, agricultural drones (spraying and field mapping), pipeline and
power-line inspection, disaster mapping. Visual localization models improve every year; a subnet pays
whichever model is best *today*, instead of one company betting on one model.

Problem inspiration: [Colpero](https://colosseum.com/projects/explore/colpero) (Colosseum), which matches
robot camera views to a shared map to detect GPS spoofing. Colpero's code is private and was not used.
Skyfix's difference is the open competition: anyone can mine with a better model.

## How it works

```
 validator                                miners (any model)                       chain
 ─────────                                ──────────────────                       ─────
 NAIP year B map (1.2 km, 1 m/px)   ──►   POST /v1/localize  (btauth/1 signed)
 + photo cut from year A or a            answer {lat, lon, radius_m}        ──►   score in metres
   secret year, rotated, tilted,                                                  EMA → weights
   hazed, clouded                                                                  set_weights
 key = centre of the photo (never sent)                                            (commit-reveal on testnet)
```

1. **Tasks** (`skyfix/tasks.py`): a NAIP scene is read from Microsoft Planetary Computer (no account),
   warped to a north-up lon/lat grid. The query photo is cut from a *different* NAIP year at a random
   point, then rotated 0–360°, scaled 0.7–1.3, tilted, recoloured, blurred, noised, and given synthetic
   clouds and shadows. Seeds are `HMAC(validator secret, latest block hash | round | index)`.
   - **Mode A (50%)**: public rule — the query year is the newest year ≥ 2 years older than the map year.
   - **Mode B (50%)**: the query year is chosen with the validator secret, with heavier augmentation.
2. **Protocol** (`skyfix/protocol.py`, `skyfix/auth.py`): Bittensor 11 has no Axon/Dendrite. Miners run
   FastAPI; the validator calls them with httpx. Every request is signed with `bt.http_auth` (btauth/1):
   hotkey signature over method, path, body hash, nonce and receiver. Miners verify *before* parsing JSON,
   reject requests older than 10 s, replays, requests meant for another miner, and senders that are not
   validators (permit holders, plus the subnet-owner hotkey which Yuma exempts from the permit).
3. **Scoring** (`skyfix/scoring.py`): see the mechanism below.
4. **Chain** (`skyfix/chain.py`): `bt.Subtensor`, `bt.ServeAxon`, `bt.SetWeights`. With commit-reveal on
   (testnet default), `SetWeights` sends a drand-timelocked commit that the chain reveals one tempo later.

## Incentive mechanism and anti-gaming

Full write-up with parameter reasons: [docs/MECHANISM.md](docs/MECHANISM.md).

- Per task: `s = 0.9·exp(−error/30 m) + 0.1·honesty(radius)`; 0 m → 1.0, 30 m → 0.37, 100 m → 0.04.
  `honesty` rewards a small radius that contains the key and punishes a small radius that misses.
  Late, malformed or missing answers score 0.
- Credit per miner (rule **v1.1**): `c = ½·EMA_B + ½·min(EMA_A, 1.5·EMA_B)` — credit from public Mode A
  tasks is capped by what the miner proves on secret Mode B tasks.
- Twins (v1.1): answers within 0.5 m share one score when they are wrong together (> 30 m), or once a
  pair has been caught wrong together 3 times. Independent models that are both right are not punished.
- Weights: `c²`, normalised; `c < 0.05` → 0.

**Simulation** (real run on a local chain, 200 fresh tasks, 105 Mode A / 95 Mode B; 2 honest miners and
5 attacker types as real HTTP miners with btauth/1; `data/attack-sim.json`):

| Miner | Mode A score | Mode B score | Weight, PRD rule | **Weight, v1.1** |
|---|---|---|---|---|
| Honest A — DINOv2-small + SIFT | 0.570 | 0.272 | 21.8% | **53.4%** |
| Honest B — SIFT + RANSAC | 0.452 | 0.155 | 11.4% | **23.7%** |
| Source cheater | 0.899 | 0.191 | 65.0% | **18.3%** |
| Sybil twin #1 | 0.188 | 0.062 | 0.9% | **2.3%** |
| Sybil twin #2 | 0.188 | 0.062 | 0.9% | **2.3%** |
| Lazy (map centre) | 0.002 | 0.001 | 0.0% | **0.0%** |
| Random guess | 0.001 | 0.000 | 0.0% | **0.0%** |
| Memoriser | 0.003 | 0.003 | 0.0% | **0.0%** |

- **Memoriser:** 48.8% of the weight against a naive validator with a fixed pool of 20 repeating tasks; 0.0% with Skyfix's fresh tasks.
- **Sybil twins:** 16.9% combined if identical answers were not split; 4.5% with the v1.1 twin rule.
- **Source cheater:** 68.3% if the validator used public Mode A tasks only; 65.0% with the PRD rule (Mode B mixed in); 18.3% with v1.1.
- **Lazy / random:** 0.0% / 0.0%.
- Weights were then set on the local chain (`set_weights` success: True) and read back from chain storage.

v1.1 replaced the rule as first written in our PRD after this simulation showed that the original rule let
the source cheater finish first (65.0%) and split the score of two honest miners whenever both were
right. Honest limit: Mode B is NAIP-only for now, so it only hides the *year*; a cheater who downloads every
NAIP year can still gain. Private real drone imagery is the production fix.

## Baseline miners (CPU)

| Miner | Median s/task | Mode A median error | Mode B median error | Within 30 m |
|---|---|---|---|---|
| DINOv2-small + SIFT (baseline 2) | 2.74 (p90 3.253) | 122.71 m | 90.96 m | 40.0% |
| SIFT + RANSAC (baseline 1) | 0.829 (p90 1.016) | 235.61 m | 181.88 m | 25.0% |
| ORB + RANSAC (baseline 1, ORB mode) | 0.581 (p90 0.647) | 256.0 m | 271.2 m | 10.0% |

Measured with `make bench` (40 tasks, 2 CPU threads, includes the first, uncached task on
each map). Errors are bimodal: when a baseline locks on, it is within a few metres (Mode A medians of 2.5–2.8 m in the
200-task simulation); when it does not, it falls back to a coarse guess a few hundred metres off. That is why
"within 30 m" says more than the median, and why there is a lot of room for better models — which is the
point of the subnet. DINOv2-small stays under the PRD target of 5 s per task on 2 CPU threads (max 4.4 s).


## Business and go-to-market

Who pays (civil drone teams, Indonesian agriculture first), how gateway revenue buys Skyfix alpha so miners earn beyond emissions, and a dated roadmap to mainnet, with sources: [docs/BUSINESS.md](docs/BUSINESS.md).

## Run it

Ubuntu 22.04+/WSL2, Python 3.11–3.13, Docker.

```bash
make install        # venv + bittensor 11, FastAPI, OpenCV, PyTorch CPU, transformers
make test           # 33 tests (scoring, protocol, task geometry, btauth end to end)
make localnet       # local chain in Docker + dev wallets + subnet + 9 hotkeys
make localnet-demo  # 3 miners + validator on one machine for 10 minutes, weights set on the local chain
make sim            # 5-attacker simulation -> data/attack-sim.json
make web            # dashboard -> web/dist/index.html
```

### Become a miner

```bash
btcli tx burned-register --netuid <N> -w <wallet> -H <hotkey> --network test
python -m miner.server --network test --netuid <N> --wallet <wallet> --hotkey <hotkey> \
    --port 8091 --strategy dino --serve-axon-ip <your public IP>
```

Implement your own model as any class with `localize(query_rgb, map_rgb, bounds) -> (lat, lon, radius_m, info)`
and register it in `miner/strategies.py`.

### Run a validator

```bash
python -m validator.main --network test --netuid <N> --wallet <wallet> --hotkey <hotkey> --duration-min 60
```

**One-machine demo (honest note):** in the demo, one operator runs the validator and the miners on one
machine and the validator calls them with `--local-endpoints uid:127.0.0.1:port`, because cloud machines
refuse inbound connections. In production every miner serves on its own public IP via `serve-axon`.

## Repository

```
skyfix/      protocol, tasks (NAIP + cache), scoring, btauth wrapper, chain wrapper
miner/       FastAPI server, SIFT/ORB baseline, DINOv2-small baseline
validator/   task → query → score → set_weights loop, daily run log
sim/         5 attacker miners, simulation runner
scripts/     localnet.sh, demo_local.sh, daily_run.sh, bench_baselines.py
web/         one-page dashboard (static, Vercel)
docs/        RESEARCH, MECHANISM, RUNBOOK, DESIGN, STORY, OWNER-STEPS, VIDEO-SCRIPT, SUBMISSION, deck
tests/       pytest
```

## Data, models and credits

- Imagery: USDA NAIP, public domain. Credit: USDA Farm Production and Conservation – Business Center,
  Geospatial Enterprise Operations. Served by Microsoft Planetary Computer.
- Model: DINOv2 ViT-S/14 (`facebook/dinov2-small`), Apache-2.0, Meta AI.
- Font: Inter Tight, SIL Open Font License.
- Problem inspiration: Colpero (Colosseum Crypto World's Fair). No Colpero code or data is used.
- Testnet demo, not a financial product.
