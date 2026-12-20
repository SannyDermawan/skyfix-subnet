# Isi form submission HackQuest (disiapkan, dikirim oleh pemilik)

Lu yang mengirim form ini sendiri setelah testnet, video, dan dashboard siap. Ganti semua ⟨…⟩ dulu, cek semua link di jendela incognito.

---

**Project name:** Skyfix

**Track:** Track 1 — Build a Subnet

**Tagline:** Know where you are when GPS lies.

**Short summary (≤ 50 words):**
Skyfix is a Bittensor subnet for visual drone localization. Validators send a drone-like photo and an aerial map; miners answer where the photo was taken. Answers are scored in metres against a hidden key, so the most accurate model earns the most. It gives civil drones a camera-based backup when GPS is jammed or spoofed.

**Description:**
GPS jamming and spoofing are a growing problem for civil drones. Skyfix turns camera-based localization into an open competition on Bittensor.

- *Commodity:* the latitude/longitude (plus a confidence radius) of a nadir drone photo inside a given north-up aerial map.
- *Tasks:* generated without limit from public-domain USDA NAIP imagery: the photo is cut from a different year than the map, then rotated, scaled, tilted, recoloured, blurred and clouded. Seeds come from the validator secret and the latest block hash. Half the tasks use a public rule (Mode A), half a secret source year with heavier augmentation (Mode B).
- *Protocol:* Bittensor 11 native: FastAPI miners, httpx validator, every request signed with btauth/1 (bt.http_auth): replay, freshness, receiver binding and validator allow-list.
- *Scoring:* score = 0.9·exp(−error/30 m) + 0.1·calibrated-confidence bonus; per-mode moving averages; public-task credit capped at 1.5× secret-task credit; identical answers share one score when caught wrong together; weights = credit², set with commit-reveal.
- *Evidence:* a 200-task simulation with 2 honest miners and 5 attacker types (lazy, random, Sybil twins, source cheater, memoriser) running as real HTTP miners on a local chain. Lazy, random and memorising miners end at 0.0%; Sybil twins drop from 16.9% to 4.5%; the source cheater drops from 68.3% (public tasks only) to 18.3%. Our first rule failed against the source cheater; we changed it and document both.
- *Honest limits:* one-operator demo (validator and miners on one machine); NAIP-only secret mode hides the year, not the region; production needs a private set of real drone flights.

**GitHub repository:** https://github.com/SannyDermawan/skyfix-subnet

**Demo video:** ⟨YouTube link⟩

**Testnet NetUID:** ⟨N⟩

**Live dashboard:** https://skyfix-six.vercel.app

**Pitch deck:** docs/deck/Skyfix-deck.pdf (≤ 10 slides, in the repo; upload the PDF if the form asks)

**Go-to-market (short):**
GPS interference is rising: GPS signal-loss events on airline flights grew 220% from 2021 to 2024 (IATA flight data, via EASA). Skyfix sells civil drone teams a camera-based position they can trust, starting with agricultural spraying and mapping operators in Indonesia, then inspection, delivery and disaster mapping (no military customers). Products: a localization API and batch georeferencing through a validator gateway that queries the top miners, plus a free open benchmark. Customers pay per photo or a monthly pilot fee; half of gateway revenue buys Skyfix alpha, so miners are paid by real demand beyond emissions. Roadmap: testnet and open benchmark (Jan 2027), 3–5 Indonesian pilots with real flights (Q1), paid gateway beta (Q2), mainnet once there are 3+ independent validators, a real-flight secret set and paying pilots (Q3 2027). Full plan with sources: docs/BUSINESS.md.

**Prior work disclosure:** New project started for this hackathon (Dec 2026). Problem inspired by Colpero (Colosseum Crypto World's Fair); no Colpero code or data used.

**Team:** Sanny Dermawan (solo), Universitas Brawijaya.
