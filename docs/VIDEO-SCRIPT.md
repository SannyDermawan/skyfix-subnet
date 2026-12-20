# Naskah video demo Skyfix (≤ 3 menit)

Lu yang merekam suara. Narasi dalam bahasa Inggris karena juri internasional; catatan layar dalam bahasa Indonesia. Bicara santai, ±140 kata per menit. Semua angka di sini dari run asli (`data/attack-sim.json`, `data/runs/`, `data/bench.json`); kalau run testnet sudah ada, ganti angka localnet dengan angka testnet.

## 0:00–0:20 · Masalah (20 dtk)

**Layar:** hero dashboard, berkas cahaya turun ke panel live.

> GPS can be jammed or spoofed. When a drone loses GPS, it can drift, crash, or be pulled somewhere it should not go. But every drone has a camera. If it can match the ground below to an aerial map, it knows where it is. Skyfix is a Bittensor subnet that pays whoever does that best.

## 0:20–1:20 · Dashboard (60 dtk)

**Layar:** panel live. Ganti 2–3 tugas dengan tombol ›. Lalu klik "Try it yourself" dan klik di peta.

> Here is one real task. On the left, a drone-like photo: rotated, tilted, hazy, from a different year than the map. On the right, the reference map. The white pin is the true location, which miners never see. Each colour is a miner's answer, with its confidence radius. The best miner here is 229.8 metres off.
>
> You can try it yourself: find the photo on the map and click. The page tells you how many metres you missed by and how you rank against the miners. That is exactly the score: metres against a hidden key.
>
> Below, the leaderboard shows median error, score and the weight each miner got on chain.

## 1:20–2:10 · Validator, miner, bobot di chain (50 dtk)

**Layar:** terminal. Jalankan `bash scripts/demo_local.sh 3` (localnet) atau log run harian testnet. Tunjukkan baris `round … errors(m)` lalu `set_weights … success=True`. Lalu `btcli query metagraph --netuid N --json`.

> This is the real loop on Bittensor 11. The validator makes fresh tasks from public NAIP imagery, seeded by its secret and the latest block hash. It calls three miners over plain HTTP; every request is signed with btauth/1, so miners reject unsigned requests, replays, expired requests and anyone who is not a validator. Errors come back in metres, become a moving average, and the validator sets weights on chain. On testnet those weights go through commit-reveal, so nobody can copy them.

## 2:10–2:40 · Simulasi penyerang (30 dtk)

**Layar:** seksi Anti-cheat di dashboard: geser tombol "Our first rule" ke "Final rule (v1.1)".

> We attacked our own subnet with five kinds of cheaters on 200 fresh tasks. Lazy and random miners get zero weight. A memoriser that wins 49 percent against a fixed task pool gets 0 percent here. Two Sybil twins drop from 17 percent to 5 percent combined. And a cheater who downloads the public source imagery dropped from 68 percent to 18 percent, after our first rule failed and we fixed it.

## 2:40–3:00 · Bisnis (20 dtk)

**Layar:** seksi Business di dashboard: siapa yang bayar, alur uang tiga langkah, lalu roadmap.

> GPS signal-loss events on airline flights rose 220 percent from 2021 to 2024. Skyfix sells civil drone teams a position they can trust: farm spraying and mapping in Indonesia first, then inspection, delivery and disaster mapping. Customers pay a gateway per photo; half of that revenue buys Skyfix alpha, so miners are paid by real demand, not only emissions. Next: testnet in January, Indonesian pilots, then mainnet. Skyfix: know where you are when GPS lies.

## Catatan rekam

- Resolusi 1920×1080, zoom browser 100%, mode gelap.
- Jangan tampilkan wallet, mnemonic, isi file hotkey, atau token di layar. Tutup terminal lain.
- Kalau NetUID testnet sudah ada, tampilkan badge "Live on Bittensor testnet · NetUID N" di awal.
