# Skyfix incentive mechanism

Code: `skyfix/scoring.py` (pure functions, unit-tested in `tests/test_scoring.py`), used by
`validator/main.py` and replayed offline by `sim/run_sim.py`.

## 1. What is scored

One task = one drone-like query photo (384–512 px) + one north-up reference map (1.2 km × 1.2 km,
1 m/px, `map_bounds` in lon/lat). The validator knows the key: the ground point under the photo's centre
pixel. A miner answers `lat, lon, radius_m` before the deadline (12 s).

## 2. Per-task score

```
e     = haversine(answer, key)                       # metres
acc   = exp(-e / 30)                                 # 0 m → 1.00, 30 m → 0.37, 100 m → 0.04
hon   = +conf if e ≤ radius else −conf,  conf = max(0, 1 − radius/100)   (0 if radius > 100 m)
s     = clip(0.9·acc + 0.1·hon, 0, 1)
late, HTTP error, wrong task_id, malformed or out-of-range fields → s = 0
```

| Parameter | Value | Why |
|---|---|---|
| Scale 30 m | `ACC_SCALE_M` | A GPS fallback is useful at tens of metres; 30 m keeps a gradient from 0 to ~150 m so weaker but honest models still earn, while 100 m+ is nearly worthless. |
| Honesty 10% | `HONESTY_WEIGHT` | A drone must know when the fix is unreliable (that is how spoofing is detected). Small radius and right → bonus; small radius and wrong → penalty; a wide radius is neutral. Kept small so accuracy dominates. |
| Radius cap 2,000 m | protocol | Larger than the map; anything more means "I don't know". |
| Deadline 12 s | `DEFAULT_DEADLINE_MS` | CPU baselines take ~1–4 s; leaves room for network and cold starts while keeping rounds short. |

## 3. Twins (identical answers)

Answers within **0.5 m** of each other form a group whose members share one score (`s / k`).

- **PRD rule (as first written):** every such group is split.
- **v1.1 (current):** a group is split only if its members are **wrong together** (both errors > 30 m),
  or if that pair has already been caught wrong together **3 times** (`TwinTracker`, persisted in the
  validator state). After that, the pair is split on every task, right or wrong.

Why: two *different* honest models that are both right will often agree within 0.5 m (both refine with
local features), and the PRD rule punished exactly the behaviour we want. A copied model is recognised by
its shared *mistakes*: independent models fail in different ways. Squared credit (below) means a split
pair earns half of what one honest miner with the same model earns.

## 4. Moving averages and the Mode B anchor

Each miner keeps three EMAs (α = 0.1): over all tasks, over Mode A tasks, over Mode B tasks.

```
PRD rule : credit = EMA_all
v1.1     : credit = 0.5·EMA_B + 0.5·min(EMA_A, 1.5·EMA_B)
weight   = credit²  (0 if credit < 0.05), normalised to sum 1
```

| Parameter | Value | Why |
|---|---|---|
| α = 0.1 | `EMA_ALPHA` | ~10-task memory per mode: reacts within one run, but one lucky task cannot buy weight. |
| Cap 1.5× | `MODE_A_CAP` | Mode B is harder by design (heavier augmentation), so honest models score somewhat lower there; 1.5× leaves room for that gap while capping a miner whose public-task score is far above what it proves on secret tasks. |
| Square | — | Rewards the best model strongly (a subnet should pay for being *better*), and makes splitting one model across hotkeys a loss. |
| Floor 0.05 | `MIN_EMA` | Lazy and random miners score ~0.003; the floor sends their weight to exactly zero. |
| Reset on re-registration | `EmaState.update` | A new hotkey on a recycled UID starts from zero and loses old twin evidence. |

## 5. Task freshness and secrecy

- Seeds: `HMAC-SHA256(validator secret, latest block hash | round | index)`. Nobody can precompute tasks;
  every task is a new random point, rotation, scale, tilt and augmentation.
- **Mode A (50%)**: public rule — query year = newest NAIP year ≥ 2 years older than the map year.
- **Mode B (50%)**: query year chosen with the validator secret among the remaining years, heavier
  augmentation. Optional private area list.
- Weights go on chain with commit-reveal (drand timelock, on by default for new testnet subnets), so
  other validators cannot copy them before the reveal.
- btauth/1 on every request: hotkey signature over method, path, body hash, nonce and receiver; 10 s
  freshness; replay store; only validators (permit holders and the subnet owner hotkey) are accepted.

## 6. Simulation

`sim/run_sim.py` runs 8 real HTTP miners (btauth/1, own hotkeys registered on a local subtensor) against
the real validator code, for 200 fresh tasks (seeded 50/50 Mode A / Mode B), then sets the final weights
on the local chain and reads them back. Every answer is recorded in `data/attack-sim.json` (`records`),
so the PRD rule and the other counterfactuals are *replayed on the same answers*, not re-run.

Miners: Honest A (DINOv2-small retrieval + SIFT refinement), Honest B (SIFT + RANSAC), and five attacks:

| Attack | Implementation |
|---|---|
| Lazy | always the map centre, claims 50 m radius |
| Random | uniform random point |
| Sybil twins ×2 | the same ORB + RANSAC model on two hotkeys |
| Source cheater | knows the public Mode A rule, downloads that NAIP year for the given bounds itself, and matches the photo against the very imagery it was cut from |
| Memoriser | reads published past tasks (query hash + key, as a public dashboard would leak them) and replays the nearest key; falls back to the centre |

Control run: a naive validator with a fixed pool of 20 repeating tasks (100 tasks), to show what the
memoriser does when tasks are not fresh.

### Results

Run of 2026-12-20: 200 fresh tasks (105 Mode A / 95 Mode B) over 16 NAIP scenes, fresh phase 11 min on 4 vCPU. The validator ran rule v1.1; the PRD column replays the PRD rule on the **same answers**.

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

Final `set_weights` on the local chain: extrinsic `13695-0002` at block 13699; weights read back from chain storage for the validator (uid 0): `{"1": 0.23711, "2": 0.53418, "6": 0.02262, "7": 0.02262, "8": 0.18348}` (uid → weight).

Accuracy behind the weights:

| Miner | Mode A median error | Mode B median error | Within 30 m (all) | Median s/answer |
|---|---|---|---|---|
| Honest A (DINOv2+SIFT) | 2.8 m | 113.3 m | 46.5% | 3.273 |
| Honest B (SIFT) | 2.5 m | 198.0 m | 38.0% | 0.901 |
| Source cheater | 0.4 m | 198.8 m | 60.5% | 0.996 |
| Sybil twin #1 | 161.4 m | 217.8 m | 29.5% | 1.434 |
| Sybil twin #2 | 161.4 m | 217.8 m | 29.5% | 1.395 |
| Lazy | 283.6 m | 227.7 m | 0.5% | 0.136 |
| Random | 513.8 m | 478.4 m | 0.0% | 0.131 |
| Memoriser | 283.6 m | 227.7 m | 0.5% | 0.092 |

Reading the results:

- **Fresh tasks kill memorisation.** The memoriser never got a hit on fresh tasks (each task is a new point, rotation and augmentation), while the same code took 48.8% of the weight from a validator that reuses 20 tasks.
- **Twins pay for copying.** The two ORB twins were caught wrong together within their first tasks and shared every score afterwards; squared credit halves the pair again.
- **The Mode B anchor is what stops the source cheater.** On public Mode A tasks the cheater is near perfect (median 0.4 m, it matches the exact source imagery). Mixing in 50% secret Mode B alone did not help (PRD rule: 65.0%) because honest models are also weaker on Mode B. Capping Mode A credit by Mode B credit drops it to 18.3%, below both honest miners.
- **Honest miners are no longer split for being right.** Under the PRD rule, the two honest miners shared scores whenever both refined to the same point; under v1.1 Honest A had 0 split tasks. Honest B's split tasks are its fallback answer (the map centre) coinciding with the lazy miner, which scores ~0 anyway.

The earlier run with the PRD rule as the live rule (different validator secret, so different tasks) is kept in `docs/attack-sim-prd-v1.json`: there the source cheater finished first with 48.8%.

## 7. Known limits (stated openly)

- **Mode B is NAIP-only.** It hides the source *year*, not the source. A cheater that downloads all
  ~8 NAIP years for the bounds and tries each can again match the exact source on Mode B. Production fix:
  a private set of real drone flights (never published) for Mode B, with a licence that allows it. The
  candidate datasets checked (UAV-VisLoc: academic use only; AerialVL, University-1652, DenseUAV: no data
  licence) were not usable; OpenAerialMap (CC BY 4.0) is the next candidate.
- **One validator in the demo.** Validator–miner collusion (leaking keys) is out of scope for the demo;
  production relies on several independent validators and Yuma consensus clipping outliers.
- **Baselines are simple.** The honest miners are weak on Mode B (heavier augmentation), which is what
  leaves room for a cheater; better honest models widen the gap in their favour.
- **Simulation scale.** 200 tasks, 16 scenes, one machine (4 vCPU). The cap value 1.5 was chosen before
  the rerun and not tuned on it.
