<div align="center">
  <img src="docs/readme/icon.svg" alt="Skyfix" width="84">
  <h1>Skyfix</h1>
  <p><strong>Know where you are when GPS lies.</strong></p>
  <p>A Bittensor subnet for visual drone localization. Validators send a drone photo and an aerial map; miners answer where the photo was taken. Every answer is scored in metres against a hidden key, so the most accurate model earns the most.</p>
  <p>
    <a href="https://skyfix-six.vercel.app"><strong>Live dashboard</strong></a>
    &nbsp;|&nbsp;
    <a href="#anti-gaming-measured"><strong>Anti-gaming results</strong></a>
    &nbsp;|&nbsp;
    <a href="docs/MECHANISM.md"><strong>Mechanism</strong></a>
    &nbsp;|&nbsp;
    <a href="docs/BUSINESS.md"><strong>Business plan</strong></a>
    &nbsp;|&nbsp;
    <a href="#run-a-miner"><strong>Run a miner</strong></a>
    &nbsp;|&nbsp;
    <a href="docs/deck/Skyfix-deck.pdf"><strong>Pitch deck</strong></a>
  </p>
  <p>
    <img alt="Bittensor SDK 11" src="https://img.shields.io/badge/Bittensor_SDK-11.3-000000?style=for-the-badge">
    <img alt="Testnet NetUID pending" src="https://img.shields.io/badge/Testnet-NetUID_pending-FFC21A?style=for-the-badge">
    <img alt="Localnet proven" src="https://img.shields.io/badge/Localnet-12_set__weights-00E0B8?style=for-the-badge">
    <img alt="33 tests" src="https://img.shields.io/badge/pytest-33_tests-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white">
    <img alt="Python" src="https://img.shields.io/badge/Python_3.13-3776AB?style=for-the-badge&logo=python&logoColor=white">
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
    <img alt="DINOv2" src="https://img.shields.io/badge/DINOv2-baseline-1E1E1E?style=for-the-badge">
    <img alt="NAIP imagery" src="https://img.shields.io/badge/Imagery-USDA_NAIP-2B7A5F?style=for-the-badge">
    <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge"></a>
  </p>
</div>

<img src="docs/readme/landing.jpg" alt="Skyfix dashboard: a real validator task, the drone photo, the reference map and each miner's answer in metres" width="100%">

<img src="docs/readme/demo.gif" alt="Walkthrough of the dashboard: live tasks from the run, the drone photo flying onto its spot on the map, the anti-cheat rule toggle, a round of the try-it game and the business section" width="100%">

| Runs on a real chain | Attacked and measured | Paid by the metre |
|---|---|---|
| A local Subtensor chain with the subnet registered, 1 validator and 3 miners: 27 rounds, 108 tasks and 12 successful `set_weights`, read back from chain storage | 200 fresh tasks against 2 honest miners and 6 cheating miners (5 kinds of attack), all real HTTP servers: the cheaters end with 23% of the weight between them | `score = 0.9·exp(−error/30 m) + 0.1·honesty`. Checking an answer is one distance computation, so any model can compete |

| Status | |
|---|---|
| Network | Localnet: proven end to end. Bittensor testnet: **NetUID pending** (registration needs the owner's coldkey, see [OWNER-STEPS](docs/OWNER-STEPS.md)) |
| Live dashboard | https://skyfix-six.vercel.app, built from the recorded runs in [`data/`](data/) on every push |
| Last localnet `set_weights` | block `15,424`, extrinsic `15425-0002`, weights 78% / 18% / 4% ([`data/runs/2026-12-20.json`](data/runs/2026-12-20.json)) |
| Attack simulation | 200 tasks (105 public, 95 secret), final `set_weights` extrinsic `13695-0002`, read back from chain ([`data/attack-sim.json`](data/attack-sim.json)) |
| Protocol | Bittensor 11 native: FastAPI miners, httpx validator, every request signed with `bt.http_auth` (btauth/1) |
| Tests | 33 passing (`make test`), including btauth end to end: unsigned, unknown sender, replay, expired, wrong receiver, tampered body |
| Track | Bittensor Global Hackathon 2026, Track 1: Build a Subnet |

## The story

GPS can be jammed or spoofed. A drone that trusts a bad GPS signal drifts, or lands somewhere else. Its downward camera is a backup a jammer can't touch: match the photo to an aerial map and you know where you are.

1. A validator cuts a photo from fresh public aerial imagery, from a different year than the map, and rotates, tilts, hazes and clouds it. Only the validator knows where it came from.
2. Every miner gets the same photo and map and answers with a latitude, a longitude and a confidence radius.
3. The validator measures each answer's error in metres against the hidden key.
4. Errors become a moving average, and the average becomes weight on chain. The most accurate model earns the most TAO.
5. We attacked our own subnet with six cheaters before shipping, found a hole in our first rule, fixed it, and kept both results.

All five steps ran on a real local chain. The full story is in [docs/STORY.md](docs/STORY.md).

---

## The problem

- **GPS interference is rising.** IATA counted a 220% increase in GPS signal-loss events on airline flights between 2021 and 2024 ([EASA and IATA, June 2025](https://www.easa.europa.eu/en/newsroom-and-events/press-releases/easa-and-iata-publish-comprehensive-plan-mitigate-risks-gnss)). India logged 1,951 GNSS interference reports between November 2023 and November 2025 ([GPS World](https://www.gpsworld.com/iata-sounds-alarm-over-rising-gnss-interference/)).
- **Drones depend on it.** Cheap civil drones rarely carry RTK or high-end inertial sensors, so a jammed or spoofed signal goes straight into the position.
- **One company's model is a bet.** Visual localization research moves every year. A buyer who picks one vendor gets that vendor's model, not the best one.

## The solution

| Problem | How Skyfix handles it |
|---|---|
| Where am I without GPS | Miners match the downward photo to a north-up aerial map and return latitude, longitude and an error radius |
| Who has the best model | An open competition: anyone can mine with any model, and the score is plain metres against a hidden key |
| Can it be checked cheaply | Scoring is one haversine distance, so the validator runs on a CPU with about 3 GB of RAM |
| Can miners look the answer up | Photos come from a different year than the map, are heavily augmented, and half the tasks use a secret source year |
| Copying, Sybils, memorising | Public-task credit is capped by secret-task credit, identical wrong answers share one score, every task is fresh, weights use commit-reveal on testnet |
| Who pays beyond emissions | Civil drone teams pay a gateway per photo; half of that revenue buys Skyfix alpha ([plan](#business-model-and-go-to-market)) |

## How it works

1. **Tasks** ([`skyfix/tasks.py`](skyfix/tasks.py)): a NAIP scene is read from Microsoft Planetary Computer (no account) and warped to a north-up lon/lat grid, 1.2 km at 1 m/px. The query photo is cut from a *different* NAIP year at a random point, then rotated 0–360°, scaled, tilted, recoloured, blurred, noised, and given synthetic clouds and shadows. Seeds are `HMAC(validator secret, latest block hash | round | index)`.
   - **Mode A (50%)**: public rule. The photo year is the newest year at least 2 years older than the map.
   - **Mode B (50%)**: the photo year is chosen with the validator secret, with heavier augmentation.
2. **Protocol** ([`skyfix/protocol.py`](skyfix/protocol.py), [`skyfix/auth.py`](skyfix/auth.py)): Bittensor 11 has no Axon or Dendrite. Miners run FastAPI; the validator calls them with httpx. Every request is signed with btauth/1 over method, path, body hash, nonce and receiver. Miners verify *before* parsing JSON and reject requests older than 10 s, replays, requests meant for another miner, and senders that are not validators.
3. **Scoring** ([`skyfix/scoring.py`](skyfix/scoring.py)): see the mechanism below.
4. **Chain** ([`skyfix/chain.py`](skyfix/chain.py)): `bt.Subtensor`, `bt.ServeAxon`, `bt.SetWeights`. With commit-reveal on (testnet default), weights go out as a drand-timelocked commit that the chain reveals one tempo later.

```mermaid
flowchart LR
  N[NAIP map, year B] --> T[Task: photo from year A or a secret year, augmented]
  T -->|btauth/1 signed POST /v1/localize| M1[Miner 1]
  T --> M2[Miner 2]
  T --> M3[Miner n]
  M1 & M2 & M3 -->|lat, lon, radius| S[Score in metres vs hidden key]
  S --> E[Moving average per mode]
  E --> W[set_weights on chain]
```

## Incentive mechanism

Full write-up with the reason for every parameter: [docs/MECHANISM.md](docs/MECHANISM.md).

| | Rule |
|---|---|
| Per task | `s = 0.9·exp(−error/30 m) + 0.1·honesty(radius)`. 0 m → 1.0, 30 m → 0.37, 100 m → 0.04. A small radius that contains the key earns the bonus; a small radius that misses loses it. Late, malformed or missing answers score 0 |
| Credit (v1.1) | `c = ½·EMA_B + ½·min(EMA_A, 1.5·EMA_B)`: credit from public Mode A tasks is capped by what the miner proves on secret Mode B tasks |
| Twins (v1.1) | Answers within 0.5 m share one score when they are wrong together (> 30 m), or once a pair has been caught wrong together 3 times. Two independent models that are both right are not punished |
| Weights | `c²`, normalised; `c < 0.05` → 0. Commit-reveal on testnet so nobody can copy weights |

## Anti-gaming, measured

A real run on a local chain: 200 fresh tasks (105 Mode A, 95 Mode B), 2 honest miners and 6 attackers, all as real HTTP miners with btauth/1. Weights were then set on chain and read back ([`data/attack-sim.json`](data/attack-sim.json), [`sim/`](sim/)).

| Miner | Mode A score | Mode B score | Weight, first rule | **Weight, v1.1** |
|---|---|---|---|---|
| Honest A: DINOv2-small + SIFT | 0.570 | 0.272 | 21.8% | **53.4%** |
| Honest B: SIFT + RANSAC | 0.452 | 0.155 | 11.4% | **23.7%** |
| Source cheater (downloads the public source year) | 0.899 | 0.191 | 65.0% | **18.3%** |
| Sybil twin #1 | 0.188 | 0.062 | 0.9% | **2.3%** |
| Sybil twin #2 | 0.188 | 0.062 | 0.9% | **2.3%** |
| Lazy (always the map centre) | 0.002 | 0.001 | 0.0% | **0.0%** |
| Random guess | 0.001 | 0.000 | 0.0% | **0.0%** |
| Memoriser (replays old answers) | 0.003 | 0.003 | 0.0% | **0.0%** |

| Attack | Without the defence | With Skyfix |
|---|---|---|
| Memorising answers | 48.8% against a naive fixed pool of 20 tasks | 0.0% with fresh tasks |
| Sybil twins (one model, two hotkeys) | 16.9% combined without the twin split | 4.5% combined |
| Copying the public source imagery | 68.3% with public tasks only; 65.0% with our first rule | 18.3% with v1.1 |

| The rule toggle on the dashboard | The real task that started it |
|---|---|
| <img src="docs/readme/anti.jpg" alt="Anti-cheat section: weight per miner under the final rule" width="100%"> | <img src="docs/readme/answer.jpg" alt="A real task: the drone photo placed on its spot on the map, best miner 0.23 m off" width="100%"> |
| Every bar is read from `data/attack-sim.json`; the toggle switches between our first rule and v1.1. | The best miner was 0.23 m off on this Fresno task from the localnet run. |

**Why v1.1 exists.** Our rule as first written in the PRD let the source cheater finish first (65.0%) and split the score of two honest miners whenever both were right. We changed the rule and kept both results. **Honest limit:** Mode B is NAIP-only for now, so it hides the *year*, not the region. A cheater who downloads every NAIP year can still gain; a private set of real drone flights is the production fix.

## Baseline miners (CPU)

| Miner | Median s/task | Mode A median error | Mode B median error | Within 30 m |
|---|---|---|---|---|
| DINOv2-small + SIFT (baseline 2) | 2.74 (p90 3.25) | 122.71 m | 90.96 m | 40.0% |
| SIFT + RANSAC (baseline 1) | 0.83 (p90 1.02) | 235.61 m | 181.88 m | 25.0% |
| ORB + RANSAC (baseline 1, ORB mode) | 0.58 (p90 0.65) | 256.0 m | 271.2 m | 10.0% |

Measured with `make bench` (40 tasks, 2 CPU threads, [`data/bench.json`](data/bench.json)). Errors are bimodal: when a baseline locks on it is within a few metres; when it doesn't, it falls back to a guess a few hundred metres off. "Within 30 m" says more than the median, and the gap is the point of the subnet: it pays for better models. No GPU needed; the validator's deadline is 12 s per task.

## Business model and go-to-market

<img src="docs/readme/business.jpg" alt="Business section: who pays, how the money reaches miners, roadmap" width="100%">

| | |
|---|---|
| Who pays | Civil drone teams only: farm spraying and mapping in Indonesia first, then inspection and delivery, then disaster mapping. No military customers |
| Product | A localization API and batch georeferencing for survey photos, through a validator gateway that asks the top miners; plus a free open benchmark |
| Revenue beyond emissions (plan) | Pay per photo or a monthly pilot fee. Half of gateway revenue buys Skyfix alpha, the rest runs the gateway and pays for real drone flights. 14 of the 24 Bittensor subnets with paying customers already buy back their alpha ([SubConnect, via Crypto Briefing](https://cryptobriefing.com/bittensor-subnets-annualized-revenue/)) |
| Go-to-market | 3–5 pilots with Indonesian agriculture service providers and university labs: free georeferencing for a season in return for real flights |
| Why a subnet wins | Single-company visual positioning startups raise money for one team's model; Skyfix pays whoever is most accurate this week, measured in public |

The full plan, with sources, unit economics, competition and risks: [docs/BUSINESS.md](docs/BUSINESS.md).

## Testing guide for judges

1. Open the [live dashboard](https://skyfix-six.vercel.app). The top panel cycles through real validator tasks from the localnet run: the drone photo, the map and each miner's error in metres.
2. Scroll to **Anti-cheat** and flip between "Our first rule" and "Final rule (v1.1)": the bars are the real simulation weights.
3. Scroll to **Try it**, click where you think the photo was taken, and compare your error with the best miner's.
4. To run it yourself: `make install && make test`, then `make localnet && make localnet-demo` (needs Docker; about 10 minutes).

## Run it

Ubuntu 22.04+ or WSL2, Python 3.11–3.13, Docker.

```bash
make install        # venv + bittensor 11, FastAPI, OpenCV, PyTorch CPU, transformers
make test           # 33 tests (scoring, protocol, task geometry, btauth end to end)
make localnet       # local chain in Docker + dev wallets + subnet + 9 hotkeys
make localnet-demo  # 3 miners + validator on one machine for 10 minutes, weights set on the local chain
make sim            # attacker simulation -> data/attack-sim.json
make web            # dashboard -> web/dist/index.html
```

### Run a miner

```bash
btcli tx burned-register --netuid <N> -w <wallet> -H <hotkey> --network test
python -m miner.server --network test --netuid <N> --wallet <wallet> --hotkey <hotkey> \
    --port 8091 --strategy dino --serve-axon-ip <your public IP>
```

Bring your own model as any class with `localize(query_rgb, map_rgb, bounds) -> (lat, lon, radius_m, info)` and register it in [`miner/strategies.py`](miner/strategies.py). Step-by-step: [docs/RUNBOOK.md](docs/RUNBOOK.md).

### Run a validator

```bash
python -m validator.main --network test --netuid <N> --wallet <wallet> --hotkey <hotkey> --duration-min 60
```

The machine that runs a miner or validator holds only its hotkey; the coldkey stays on the owner's laptop.

## Tests

| Suite | Command | Result |
|---|---|---|
| Scoring, protocol, task geometry, btauth end to end | `make test` | 33 passed |
| Validator loop on a local chain | `make localnet-demo` | 27 rounds, 108 tasks, 12 successful `set_weights` |
| Attack simulation on a local chain | `make sim` | 200 tasks, final `set_weights` read back from chain |
| Baseline speed and accuracy | `make bench` | see [baselines](#baseline-miners-cpu) |
| Dashboard in real Chromium (1440, 1366, 390 px) | Playwright | no JS errors; wheel scroll about 59 fps |

## Repository structure

```
skyfix/      protocol, tasks (NAIP + cache), scoring, btauth wrapper, chain wrapper
miner/       FastAPI server, SIFT/ORB baseline, DINOv2-small baseline
validator/   task -> query -> score -> set_weights loop, daily run log
sim/         attacker miners and the simulation runner
scripts/     localnet.sh, demo_local.sh, daily_run.sh, bench_baselines.py
web/         the dashboard (static, deployed on Vercel)
data/        recorded runs, simulation and benchmark results
docs/        MECHANISM, RUNBOOK, BUSINESS, STORY, DESIGN, RESEARCH, OWNER-STEPS, VIDEO-SCRIPT, SUBMISSION, deck
tests/       pytest
```

## Limitations

- **Testnet NetUID is pending.** Everything above ran on a local Subtensor chain; registering on testnet needs the owner's coldkey and test TAO.
- **One-machine demo.** In the recorded runs one operator ran the validator and the miners on one machine (`--local-endpoints`), because cloud machines refuse inbound connections. In production every miner serves on its own public IP.
- **Commit-reveal was off on localnet,** because the local chain cannot reach drand. It is the default on testnet.
- **Mode B hides the year, not the region.** Real drone flights in a private set are the fix before mainnet.
- **US imagery only.** NAIP covers the US. Indonesian pilots need customer-provided base maps or licensed imagery.
- **Simple baselines.** The best baseline finds 40% of tasks within 30 m; the subnet exists to pay for better ones.

## Roadmap

| When | Milestone |
|---|---|
| Dec 2026 | Localnet subnet, attack simulation, dashboard ✓ |
| Jan 2027 | Testnet NetUID, open benchmark, hackathon submission |
| Q1 2027 | 3–5 Indonesian pilots, first real drone flights in the secret set |
| Q2 2027 | Paid gateway beta and batch georeferencing |
| Q3 2027 | Mainnet, once there are 3+ independent validators, a real-flight secret set and paying pilots |

## Built during the hackathon

Skyfix was built from scratch for the Bittensor Global Hackathon 2026; the first commit is from 20 December 2026 and the full history is in this repository. The problem was inspired by [Colpero](https://colosseum.com/projects/explore/colpero) (Colosseum Crypto World's Fair); Colpero's code is private and none of it is used here.

## License

[MIT](LICENSE) © 2026 Sanny Dermawan.

- Imagery: USDA NAIP, public domain (USDA Farm Production and Conservation, Business Center, Geospatial Enterprise Operations), served by Microsoft Planetary Computer.
- Model: DINOv2 ViT-S/14 (`facebook/dinov2-small`) by Meta AI, Apache-2.0.
- Font: Inter Tight, SIL Open Font License.
- Testnet demo, not a financial product.
