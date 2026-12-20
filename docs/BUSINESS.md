# Skyfix: business model and go-to-market

Skyfix is a Bittensor subnet where miners compete to find where a drone photo was taken on an aerial map, scored in metres against a hidden key. This document covers who pays for that, how the money flows back into the subnet beyond emissions, and how we get from a hackathon testnet to mainnet.

Rules we hold ourselves to here: every market fact has a source at the bottom; anything that is our own estimate or plan is labelled **estimate** or **plan**; civil customers only.

## In one minute

- **Problem:** GNSS (GPS) interference is rising. IATA counted a 220% increase in GPS signal-loss events between 2021 and 2024 [1]. A drone that trusts a jammed or spoofed GPS drifts or lands in the wrong place.
- **Product:** a localization API (photo + map in, latitude/longitude + error radius out), a batch georeferencing service for survey photos, and a free open benchmark.
- **First customers:** agricultural and mapping drone operators in Indonesia, then inspection and delivery operators, then public-safety and disaster-mapping teams. No military or weapons customers.
- **Money loop:** customers pay the gateway; a fixed share of that revenue buys Skyfix alpha on the subnet's own pool, so miners are paid by real demand and not only by emissions. 14 of the 24 Bittensor subnets with paying customers already run buybacks like this [6].
- **Why a subnet:** single-company visual-positioning startups exist and raise money [7][8], but each sells one team's model. Skyfix pays whoever is most accurate this week, measured in public, in metres.

## 1. The problem

Drones, like aircraft, take their position from GNSS. That signal is weak and easy to jam or fake.

- IATA, from its GADM Flight Data eXchange: GPS signal-loss events rose 220% between 2021 and 2024. EASA and IATA published a joint mitigation plan on 18 June 2025 [1].
- India's Civil Aviation Ministry told Parliament that 1,951 GNSS interference cases were reported between November 2023 and November 2025 [2].
- IATA's Director General, December 2025: "GPS spoofing and jamming incidents are increasing rapidly across the world." [2]
- Finland's National Land Survey (January 2026) runs work on GNSS interference and notes that "with the proliferation of drones, there is a heightened need for better operating procedures." [3]

Most published numbers are about crewed aviation, because airlines report them. Small drones fly lower and rely on cheaper receivers, so we expect them to be at least as exposed. That is our **assumption**, not a measured figure.

A downward camera gives an independent check. Match the photo to an aerial map and you get a position that a radio jammer cannot touch. That is the commodity Skyfix miners produce.

## 2. Who pays, and why

| Segment | Why position matters to them | What they buy first | Where we start |
|---|---|---|---|
| **Agricultural spraying and mapping** | Spraying and field maps are only as good as the position tag. Cheap drones often lack RTK. | Batch georeferencing of survey photos; a position check per flight | Indonesia (below) |
| **Infrastructure inspection** (power lines, pipelines, rail) | Inspection photos must map to the right asset; corridors often run near airports and borders where interference is reported | Batch georeferencing; API for ground-station checks | After first ag pilots |
| **Delivery and long-range (BVLOS) operators** | Need a backup when GNSS is degraded | Real-time API now, on-device model later | When latency and on-device are ready |
| **Public safety and disaster mapping** | After floods or earthquakes, old GPS tags and broken base stations make imagery hard to place | Georeferencing of post-disaster photos against pre-disaster maps | Pilot with a university or NGO |
| **Robotics and research teams** | Need a fair benchmark and a baseline to beat | Free benchmark; paid API for evaluation at scale | From day one (also our miner pipeline) |

**Indonesia first, because the demand is visible and growing:**

- Terra Drone signed a sales partnership with Yanmar Diesel Indonesia in August 2025, with about 120 agricultural drones scheduled for delivery in 2025. Its local service, Terra Agri, reports more than 200,000 hectares flown and over 150 drones deployed [4].
- XAG reports Sang Hyang Seri, the state seed company managing about 5,000 ha of rice, trialling spraying drones in 2025, and cites Ministry of Agriculture research that drone spraying can cut agrochemical use by up to 30% [5].
- The U.S. International Trade Administration notes that most Indonesian farmers rent drones from associations and distributors rather than owning them [9]. That points us at the service providers, not individual farmers.
- The founder studies at Universitas Brawijaya in East Java, which gives us a direct route to agriculture and engineering faculties for pilots.

**What we will not do:** sell to military or weapons programmes, or help target people. This goes into the API terms. Several funded visual-positioning companies focus on defence [7][8]; we stay civil on purpose.

## 3. Product

1. **Localization API** (plan). `POST /v1/localize` with a photo and a north-up map; returns `lat`, `lon`, `radius_m`. It is served by a gateway run by a Skyfix validator, which forwards the query to the top miners by weight and combines their answers (the median of the top-k, weighted by score). The miner protocol behind it is already built and tested.
2. **Batch georeferencing** (plan). Upload a folder of survey photos and a base map; get a position and a confidence radius for each photo. This fits agriculture and inspection today, because it runs after the flight and needs no low latency.
3. **Open benchmark** (exists in early form). The same synthetic tasks, a public leaderboard and the baselines in this repo. It is free, it shows buyers which model is best, and it recruits miners.
4. **On-device model** (later, open question). Real-time in-flight use needs the model on the drone. A path is to license or distil the top miner's model with the miner's consent. We have not solved this yet.

How we keep live customer queries from being gamed: customer queries have no known answer, so they are mixed in with synthetic tasks that look the same. Miners cannot tell which is which, and only the synthetic tasks are scored. **Design**, not yet built.

## 4. Pricing (plan, estimates to test with pilots)

| Tier | For | Price idea (**estimate**) |
|---|---|---|
| Free | researchers, students, miners | benchmark + 1,000 API calls a month |
| Pay as you go | small operators, service providers | per photo, cheaper in batches |
| Pilot / enterprise | ag service providers, inspection firms | monthly fee with a support level and private base maps |

We do not publish per-call prices yet. We will set them from what the first 3–5 pilots are willing to pay and from measured serving cost, and update this file.

## 5. How revenue flows back into the subnet

```
customer pays the gateway  →  a fixed share buys Skyfix alpha  →  alpha demand makes miner rewards worth more
        ↑                                                                                  ↓
better answers to customers  ←  better models win weight  ←  miners compete to be most accurate
```

- **Plan for each dollar of gateway revenue (estimate, to be fixed before mainnet):** 50% buys Skyfix alpha, 30% pays for gateway operation and data (imagery licences, real drone flights for the secret Mode B set), 20% goes to development.
- Buybacks are an established pattern: SubConnect's Bittensor Revenue Index (reported September 2026) estimates $28–35M in annualized revenue across 24 subnets with paying customers, 14 of which buy back their own alpha [6].
- This keeps miners paid by real demand once emissions fall, which is the "beyond emissions" test in Track 1.

## 6. Unit economics, honestly

- **Validator cost** is small: making a task and measuring a distance. It runs on a CPU with about 3 GB of RAM (measured in this repo).
- **Miner cost per query** is measured on 2 CPU threads (`data/bench.json`): the DINOv2 baseline takes 2.7 s median per task, SIFT 0.8 s. As an **estimate**, at an assumed $0.10 per hour for a small VM, 2.7 s of compute costs about $0.00008. Compute is not the expensive part.
- **The expensive parts** are base-map imagery outside the US (see risks), real drone flights for the secret test set, and running a reliable gateway.
- **What we don't know yet:** willingness to pay, the accuracy buyers need (10 m? 30 m?), and how often baselines fail on real drone photos. Today's best baseline finds 40% of synthetic tasks within 30 m (`data/bench.json`), which is why the subnet exists: to pay for better models.

## 7. Go-to-market

**Channels**

- University labs and agriculture faculties in Indonesia (starting with Universitas Brawijaya) for pilots and real flight data.
- Drone service providers and the associations that rent drones to farmers [9].
- The open benchmark and GitHub, to reach robotics and research teams.
- The Bittensor community, to recruit miners and validators.

**Offer for the first pilots (plan):** free batch georeferencing of their survey photos for one season, in return for feedback and, with consent, flights we can use in the private secret-task set.

## 8. Roadmap from testnet to mainnet (plan)

| When | Milestone | Done when |
|---|---|---|
| Dec 2026 | Localnet subnet, 200-task attack simulation, dashboard | ✓ done (this repo) |
| Jan 2027 | Testnet subnet, hackathon submission, open benchmark page | NetUID live, outside miners can register |
| Q1 2027 | 3–5 Indonesian pilots, first real drone flights collected | Signed pilot letters, flights in the private set |
| Q2 2027 | Gateway + batch georeferencing beta, published pricing | First paid invoices |
| Q3 2027 | Mainnet registration | At least 3 independent validators, a real-flight secret set, paying pilots, buyback live |
| After | On-device model path, more regions, thermal and night imagery | Driven by pilot demand |

Mainnet registration costs TAO and is the owner's decision; we only go when the "done when" column holds.

## 9. Competition and why a subnet wins

- **Single-company visual positioning.** Vermeer raised a $10M Series A in October 2025 for a camera-based positioning system aimed at defence and dual use [7]. Lendurai raised €5.57M in June 2025 for autonomy in GPS-denied environments [8]. Colpero (Colosseum) inspired our problem choice; its code is private and not used here.
- **Hardware fixes** (RTK, better inertial sensors, anti-jam antennas) help, but cost more per drone and still fail against strong spoofing or long outages.
- **Why Skyfix:** a buyer gets whoever is most accurate this week, measured publicly in metres, without betting on one vendor. Checking an answer is cheap, so the competition can run on many models at once. And we focus on civil buyers that defence-first companies do not prioritise.

## 10. Risks

| Risk | What we do about it |
|---|---|
| Open 1 m imagery like NAIP exists for the US, not for Indonesia | Customer-provided base maps, licensed imagery paid from gateway revenue, and maps the operator already flew |
| Real-time flight needs on-device inference | Start with post-flight georeferencing, where latency does not matter |
| Miners game the tasks | Measured defences in MECHANISM.md; a private real-flight set before mainnet |
| Dual-use concerns | Civil-only terms, no targeting features, refuse military customers |
| Alpha price swings | Customers pay in fiat or stablecoins; buybacks are a share of revenue, not a promise of price |
| Demand is unproven | Pilots before pricing; this document changes with what they teach us |

## Sources

1. EASA press release on the EASA–IATA GNSS interference plan, 18 June 2025. https://www.easa.europa.eu/en/newsroom-and-events/press-releases/easa-and-iata-publish-comprehensive-plan-mitigate-risks-gnss (also IATA: https://www.iata.org/en/pressroom/2025-releases/2025-06-18-01/)
2. GPS World, "IATA sounds alarm over rising GNSS interference", 15 December 2025. https://www.gpsworld.com/iata-sounds-alarm-over-rising-gnss-interference/
3. National Land Survey of Finland, 12 January 2026. https://www.maanmittauslaitos.fi/en/node/20332
4. sUAS News, Terra Drone and Yanmar Diesel Indonesia sales partnership, 28 August 2025. https://www.suasnews.com/2025/08/terra-drone-signs-sales-partnership-agreement-with-yanmar-diesel-indonesia-for-its-in-house-developed-agricultural-drones/
5. XAG, "XAG Drones Drive a Technological Leap for Indonesia's Rice Farming", 30 September 2025. https://www.xa.com/en/news/application/Indonesia-Drone
6. Crypto Briefing, Bittensor subnets' annualized revenue and buybacks (citing SubConnect's Bittensor Revenue Index), 21 September 2026. https://cryptobriefing.com/bittensor-subnets-annualized-revenue/
7. DroneLife, "Vermeer secures $10 million Series A…", 23 October 2025. https://dronelife.com/2025/10/23/vermeer-secures-10-million-series-a-to-advance-gps-free-drone-navigation-for-defense-and-dual-use-applications/
8. Tech.eu, "Lendurai secures €5.57M for autonomous UAV solutions in GPS-denied environments", 5 June 2025. https://tech.eu/2025/06/05/lendurai-secures-eur557m-for-autonomous-uav-solutions-in-gps-denied-environments/
9. U.S. International Trade Administration, "Indonesia Agricultural Tech Boom", May 2024. https://www.trade.gov/market-intelligence/indonesia-agricultural-tech-boom

Measured numbers (baseline speed and accuracy, validator RAM) come from this repo: `data/bench.json` and `docs/RUNBOOK.md`.
