# Skyfix — Riset hari pertama (Langkah 1)

Dikerjakan 20 Des 2026 (WIB). Setiap poin punya sumber. Tanda:
- **[uji]** = dijalankan langsung dari mesin cloud sesi ini (SDK `bittensor` 11.3.15 di venv sementara, RPC testnet, API Planetary Computer).
- **[dok]** = dibaca dari halaman resmi.
- **[galat]** = PRD perlu dikoreksi.
- **[belum]** = tidak bisa dipastikan dari sini; perlu pemilik.

Telegram dan Discord tidak dibuka (urusan pemilik).

---

## 0. Ringkasan perubahan terhadap PRD

| # | Bagian PRD | Temuan | Usulan |
|---|---|---|---|
| 1 | 7.2 | Endpoint testnet yang benar `wss://test.finney.opentensor.ai:443` (nama jaringan `test`), bukan `test.chain.opentensor.ai`. | Ganti di PRD 7.2 dan script. |
| 2 | 6.2, 13.4 | Pakai `bt.Subtensor` (blocking, atau async lewat `async with`). `bt.Client` memang ada, tapi itu kelas async internal yang dikembalikan saat `bt.Subtensor` di-await. | Tulis `bt.Subtensor` di kode. |
| 3 | 6.3, 6.4 | Commit-reveal **sudah aktif secara default** di subnet testnet baru (`commit_reveal_weights_enabled=True`, periode 1 tempo). `bt.SetWeights` otomatis mengirim commit terenkripsi timelock; chain membuka sendiri. | Tidak perlu langkah "aktifkan". Dashboard menampilkan status dari hyperparameter. Bobot baru terlihat ±1 tempo (~72 mnt) setelah dikirim. |
| 4 | 13.3 | Di konsensus Yuma, UID pemilik subnet **dikecualikan** dari syarat validator permit dan stake threshold. Subnet baru di testnet memakai Yuma (`epoch_consensus=0`). | Jalankan validator dengan hotkey pemilik subnet. Tidak perlu stake besar. Tetap diuji di localnet. |
| 5 | 2, 13.2 | Biaya daftar subnet di testnet saat ini **1 test TAO**; `start_call_delay` = 0 (bisa langsung `start-call`); burn registrasi hotkey di subnet baru ~0,0005–0,018 τ. | Minta test TAO secukupnya (perkiraan 2–5 τ termasuk cadangan). |
| 6 | (baru) | Testnet: `SubnetLimit` 1024, terpakai 748; `NetworkImmunityPeriod` 864.000 blok (~120 hari). | Subnet tidak akan terpangkas sebelum penjurian 23 Jan. |
| 7 | 6.1 Mode B | UAV-VisLoc kini punya lisensi tertulis: **"Academic Research Use Only"**, tanpa redistribusi/komersial tanpa izin tertulis. | Jangan dipakai. Pakai rencana cadangan PRD 6.1. Opsi tambahan (butuh persetujuan): OpenAerialMap (CC BY 4.0). |
| 8 | 7.3 / Mode A | NAIP beda tahun punya resolusi berbeda (0,3 m vs 0,6 m vs 1 m). | Generator wajib menyamakan meter/piksel sebelum memotong soal. |
| 9 | Header PRD, 13.9 | Ada repo GitHub kecil bertema drone bernama sama: `danghoangnhan/skyfix` ("UAV localization & triangulation", Mei 2026) dan `Neptun123/-Skyfix` ("дроны Skyfix", Feb 2026). Akun GitHub `SkyFix` juga sudah ada. | Nama masih bisa dipakai, tapi klaim "tidak ada yang bernama sama di bidang drone" harus dihapus. Nama repo usulan: `skyfix-subnet`. |
| 10 | 3 | Halaman Global Subnet Hackathon menyebut Proven sebagai **contoh proposal kuat** (3 validator + 10 miner di testnet), bukan pemenang. Halaman Ideathon tidak mencantumkan pemenang. | Ubah kalimat "Proven, Top 7" menjadi "dikutip penyelenggara sebagai contoh kuat". |
| 11 | 2 | Checkpoint: halaman menulis "All hackathon checkpoints **must** be submitted via Typeform before their respective deadlines". Checkpoint #1 sudah tutup 9 Des. | Status wajib/opsional tetap ditanyakan pemilik di Telegram. Checkpoint #2 tutup **22 Des 22:59 WIB**. |

Hal yang PRD sudah benar dan terkonfirmasi: Axon/Dendrite/Synapse dihapus; btauth/1 (`bt.http_auth`); `bt.ServeAxon`; deadline 19 Jan 2027 22:59 WIB; kriteria dan bobot juri; daftar juri; syarat submission (NetUID testnet wajib untuk Track 1); localnet `ghcr.io/raofoundation/subtensor-localnet:devnet`; NAIP bisa diakses tanpa akun; DINOv2 Apache-2.0.

---

## 1. Hackathon (HackQuest)

Sumber: https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon (tab Overview, Schedule, Project Gallery; dibuka dengan browser karena halaman dirender JavaScript).

- **Jam:** halaman menulis "All schedules and deadlines are in UTC+8", tapi tab Schedule menampilkan jam dalam zona browser pembaca. Browser sesi ini UTC, jadi tampil "Jan 19, 2027 15:59" = **19 Jan 23:59 UTC+8 = 22:59 WIB**. Countdown registrasi (30 h 12 j 15 m pada 20 Des 11:44 UTC+8) berakhir di jam yang sama. Aturan tim juga menulis "Rosters lock at the submission deadline Jan 19, 2027, 11:59PM (UTC+8)". PRD benar. [dok]
- **Jadwal (dikonversi ke WIB):** Checkpoint #1 Proposal 30 Nov – 9 Des 22:59; Fase 3 sampai 18 Des; **Checkpoint #2 Working Prototype 13 – 22 Des 22:59**; Libur 22 Des – 3 Jan; Fase 4 3 – 18 Jan; Submission sampai 19 Jan 22:59; Pengumuman 23 Jan 22:59. [dok]
- **Checkpoint #2:** "Demonstrate a functional prototype/PoC, initial Bittensor integration, core functionality, repository, and documentation." Catatan: "All hackathon checkpoints must be submitted via Typeform before their respective deadlines." Link Typeform ada di halaman (tidak dibuka; pengisian form = aksi pemilik). [dok]
- **Track 1:** $7.000 / $2.000 / $1.000 + fast track inkubasi Bitstarter ("subject to Bitstarter's assessment and mutual agreement"), plus 10 hadiah komunitas $100. [dok]
- **Submission:** ringkasan + track; repo open-source + setup + dokumentasi + prototype; video demo (panjang tidak ditentukan); **"Deploy a live subnet on Bittensor Testnet and provide your Testnet NetUID"** (khusus Track 1); pitch deck singkat atau ringkasan tertulis soal go-to-market. [dok]
- **Kriteria Track 1:** Market 15%, Incentive mechanism 30%, Suitability 10%, Technical execution 25% ("consistency between the proposed mechanism and the deployed prototype"), Scalability/economics 10% ("beyond reliance on emissions alone"), GTM 10% ("roadmap towards mainnet deployment"). Sama dengan PRD. [dok]
- **Aturan:** 18+, tim 1–5, satu proyek per orang; proyek lama boleh dengan pengungkapan dan hanya kerja baru yang dinilai; hadiah USDC on-chain dalam 30 hari dengan KYC. Tidak ada aturan soal alat AI (halaman malah mempromosikan Codex/Cursor/Claude Code). [dok]
- **Faucet:** halaman Faucet HackQuest tidak punya faucet TAO. Test TAO tetap lewat Discord. Sumber: https://www.hackquest.io/faucets [dok]
- Peserta terdaftar: 618+. [dok]

### 1.1 Pesaing Track 1 (galeri, filter "Build a Subnet", 20 Des)

Total **26 proyek** (3 halaman: 12 + 12 + 2), sama dengan hitungan PRD tanggal 18–20 Des. Galeri tidak menampilkan tanggal, jadi "baru sejak 20 Des" tidak bisa dipastikan; jumlahnya tidak bertambah.

TWAPcast, TaoTell, Tickmark, ProofCraft, GateGolf (testnet 738), Witness (testnet 701), Reproof, RTLForge, Ledgerline, Xavo ("Bittensor v11 subnet", testnet 735), GasGolf, GhostNet, BrierNet (testnet 711), Tripwire, Vantage, Ribosome, TRACEWARDEN, ZeroTensor, GridBand, CycleTithe, herdcast, Mona, Tensile, Specwright, VeriSignal, Sabi.

- Pola: forecasting/prediksi (TWAPcast, TaoTell, BrierNet, GridBand, herdcast, VeriSignal, Tripwire), sirkuit/optimisasi (GateGolf, RTLForge, ProofCraft, CycleTithe, GasGolf), kode/keamanan (Reproof, Specwright, Mona, Xavo, TRACEWARDEN), dokumen (Ledgerline, Tickmark), hukum (Sabi), privasi (GhostNet), inferensi terverifikasi (ZeroTensor), lain-lain (Witness, Vantage, Ribosome, Tensile).
- **Tidak ada proyek lokalisasi visual, drone, GPS, atau citra udara.** [dok]
- Banyak pesaing sudah menulis NetUID testnet di judulnya; Xavo menulis eksplisit "Bittensor v11". Bukti bahwa v11 di testnet bisa dikerjakan.
- Track 2 penuh alat simulasi/deteksi gaming (TauSim, TaoScope, SubnetLab, TaoAudit, YumaWatch). Juri akan sering melihat simulasi penyerang, jadi simulasi Skyfix harus spesifik ke domain (curang sumber, jawaban kembar dalam meter), bukan generik.
- Pencarian web "Bittensor subnet drone visual localization" tidak menemukan subnet serupa (hanya paper akademik). Ini hasil pencarian, bukan bukti mutlak. Sumber: pencarian web 20 Des.

### 1.2 Link referensi lain di PRD bagian 1

- **Global Subnet Hackathon**: Proven disebut sebagai contoh proyek kuat ("decentralized software verification ... mutation testing", 3 validator + 10 miner di testnet). Halaman tidak mencantumkan pemenang. https://www.hackquest.io/hackathons/Bittensor-Global-Subnet-Hackathon [dok]
- **Subnet Ideathon**: semua hadiah tertulis "TBD", tidak menyebut Proven. Kriteria juara: desain insentif, peran miner/validator jelas, kredibilitas use case, konsistensi desain dengan perilaku testnet. https://www.hackquest.io/hackathons/Bittensor-Subnet-Ideathon [dok]
- **Colpero**: pemenang Crypto World's Fair (Colosseum), DePIN, Solana. Klaim tim: 24× lebih akurat dari GPS di penerbangan kedua, lompatan GPS 10 m terdeteksi < 2 detik (klaim, tanpa metodologi). Halaman menautkan `github.com/lucatrevisanii/colpero`, tapi pencarian GitHub API untuk "colpero" mengembalikan 0 repo publik → masih privat/tidak publik. https://colosseum.com/projects/explore/colpero [dok][uji]
- **Video YouTube Colpero** (pitch dan demo): tidak terbaca, layanan fetch kena batas kuota situs. Tidak memengaruhi build. [belum]
- **Grup Telegram / Discord**: tidak dibuka (urusan pemilik).

---

## 2. Bittensor 11

Versi terbaru di PyPI: **bittensor 11.3.15** (rilis 18 Des 2026), Python `>=3.10,<3.15`, lisensi Apache-2.0. Satu paket berisi SDK + `btcli` + wallet. Saat upgrade, uninstall dulu `bittensor-cli` dan `bittensor-wallet`. Sumber: https://pypi.org/pypi/bittensor/json [uji], https://bittensor.com/docs/migration [dok]

### 2.1 Apa yang dihapus dan penggantinya

Sumber: https://bittensor.com/docs/migration [dok], dicek dengan `dir(bittensor)` [uji]

- **Dihapus:** Axon, Dendrite, Synapse, StreamingSynapse, SubnetsAPI, `bt.Config`/argparse, `bt.logging` (pakai `logging` standar), `weight_utils`, `AsyncSubtensor`, metagraph berbasis NumPy dengan `sync()/save()/load()`, `MockSubtensor`. [uji: `Axon`/`Dendrite` tidak ada di modul]
- **Klien:** `bt.Subtensor("test")` — blocking jika dipakai langsung, async jika `async with bt.Subtensor("test") as client:`. `bt.Client` ada sebagai kelas async inti; `bt.SyncClient` sebagai basis blocking. Docstring paket memakai `bt.Subtensor`. [uji]
- **Transaksi = intent:** `sub.plan(intent, wallet)` (pratinjau biaya, tanpa kirim) lalu `sub.execute(intent, wallet)` → `ExtrinsicResult` dengan `error.code` dan `error.remediation`. [dok]
- **Metagraph:** `mg = await client.subnets.metagraph(netuid=N)`; iterasi `for n in mg`, `mg.neuron(uid)`, `mg.by_hotkey(ss58)`. `n.axon` berisi `"ip:port"` atau `None`. Bobot dan bond: `client.weights.weights(netuid)`, `client.weights.bonds(netuid)`. [dok][uji: `metagraph.py` baris 135, 603]

### 2.2 Signature yang diverifikasi dari SDK terpasang [uji]

```
bt.http_auth.sign(wallet, *, method, path, body=b'', receiver_ss58=None, nonce_ns=None) -> dict[str,str]
bt.http_auth.verify(headers, body, *, method, path, self_hotkey_ss58, expected_crypto_type=None,
                    max_age=10.0, allowed_skew=2.0, require_receiver=True, nonce_store=None, now_ns=None) -> Caller
bt.http_auth.configure_verifier(self_hotkey_ss58, *, trusted_sender_schemes: Mapping[str,int]) -> None
bt.http_auth.prepare_signer(wallet, *, client)      # hanya untuk hotkey "hashed"
bt.SetWeights(netuid, uids=None, weights=None, mechid=0, version_key=0, for_hotkey=None, raw_u16=False)
bt.ServeAxon(netuid, ip, port, protocol=4, version=1)
bt.RegisterSubnet(hotkey_ss58=None)
bt.BurnedRegister(netuid, hotkey_ss58=None, max_burn_tao=None, rate_tolerance=0.05)
bt.StartCall(netuid)
bt.SetHyperparameter(netuid, name, value)
```
Konstanta `http_auth`: `DEFAULT_MAX_AGE`, `DEFAULT_ALLOWED_SKEW`, `InMemoryNonceStore`, `NonceStore`, error `MalformedAuth`, `WrongReceiver`, `StaleRequest`, `ReplayedRequest`, `BadSignature`.

### 2.3 btauth/1 (pengganti Axon/Dendrite)

Sumber: https://bittensor.com/docs/guides/signed-requests [dok]

- Header: `X-Bittensor-Version: 1`, `-Hotkey`, `-Receiver`, `-Nonce` (Unix nanodetik), `-Crypto` (dihilangkan untuk sr25519), `-Signature`.
- Payload yang ditandatangani: 8 baris `btauth/1`, skema, METHOD, path+query mentah, SHA-256 body, nonce, pengirim, penerima. Jadi tanda tangan mengikat route, body, dan penerima (miner tidak bisa meneruskan request validator ke miner lain).
- Urutan verifikasi: bentuk → penerima → kesegaran (maks 10 dtk lalu, 2 dtk ke depan) → tanda tangan → replay `(hotkey, nonce)`.
- Aturan keamanan: `trusted_sender_schemes` dari konfigurasi tepercaya, **jangan** dari header `X-Bittensor-Crypto`; hash body mentah sebelum parsing; verifikasi sebelum parsing JSON; target dibangun dari `request.scope["raw_path"]` + `query_string`.
- Otorisasi = kebijakan subnet: cek `mg.by_hotkey(caller)`, `validator_permit`, stake minimum; tolak 403.
- Klien httpx: `httpx.Auth` dengan `requires_request_body=True`; **jangan** retry di level transport (dianggap replay); nonce baru tiap percobaan.
- Multi-proses butuh `NonceStore` bersama (mis. Redis). Demo satu proses cukup `InMemoryNonceStore`.
- Implikasi Skyfix: PRD 6.2 dan 6.4 (replay, umur 10 dtk) sudah sesuai. Kebijakan miner harus **mengizinkan hotkey pemilik subnet secara eksplisit**, karena pemilik dikecualikan dari permit dan flag `validator_permit`-nya belum tentu `True` (dicek di localnet).

### 2.4 Subnet, start-call, hyperparameter

Sumber: https://bittensor.com/docs/guides/subnets, https://bittensor.com/docs/tx/register-subnet, https://www.bittensor.com/docs/hyperparameters [dok]; nilai testnet dibaca read-only dengan `btcli query ... --network test` [uji]

- Daftar: `btcli query subnet-registration-cost --json` → `btcli tx register-subnet --dry-run -w <coldkey>` → `btcli tx register-subnet -w <coldkey>`. Biaya terkunci (tidak kembali) menjadi cadangan TAO awal subnet. Biaya naik 2× per registrasi lalu turun linear dalam 100.800 blok.
- Jika chain penuh, registrasi masuk antrean dan SDK menunggu event `NetworkAdded`; hasil memuat `registration_mode` dan `netuid` sebenarnya.
- **Testnet sekarang [uji]:** biaya registrasi = `τ1.000000000`; total jaringan 748 dari `SubnetLimit` 1024; `NetworkImmunityPeriod` 864.000 blok.
- **start-call wajib:** subnet baru tidak aktif sampai `btcli tx start-call --netuid N -w <coldkey>`. Contoh subnet 747 di testnet: `start_call_delay: 0`, jadi bisa langsung. Cek dengan `btcli sudo get --netuid N --name subnet_is_active`. [dok][uji]
- **Hyperparameter subnet baru di testnet (contoh netuid 746) [uji]:** `epoch_consensus=0` (Yuma), `yuma_version=3`, `commit_reveal_weights_enabled=True`, `commit_reveal_period=1`, `tempo=360`, `weights_rate_limit=100`, `max_validators=64`, `immunity_period=5000`, `min_burn=500000` rao.
- `epoch_consensus`: 0 = Yuma, 1 = Null; pemilik boleh mengubah. Di Null, permit hanya untuk satu UID stake tertinggi dan pemilik **tidak** dikecualikan. **Tetap Yuma.** [uji: docstring `hyperparams.py`, `intents/weights.py`]
- Yang bisa diubah pemilik: `commit_reveal_weights_enabled`, `commit_reveal_period`, `tempo` (360–50.400), `immunity_period`, `min_burn`/`max_burn`, `yuma3_enabled`. Yang hanya root: `weights_rate_limit`, `max_validators`. Setiap parameter hanya bisa diubah ±sekali per dua tempo, dan ditolak di ~10 blok terakhir tiap tempo. [dok]

### 2.5 set_weights

Sumber: https://bittensor.com/docs/tx/set-weights, https://www.bittensor.com/docs/guides/validating [dok]

- `bt.SetWeights(netuid=N, weights={uid: w})` + `sub.execute(intent, wallet)`; atau helper `bt.set_weights(netuid, {uid: w}, wallet=..., hotkey=...)`. Normalisasi, clip max-weight, kuantisasi u16 dilakukan SDK. CLI: `btcli tx set-weights --netuid N --dry-run`.
- Ditandatangani **hotkey** yang terdaftar di subnet. Preflight: registrasi + rate limit (100 blok). Chain juga menuntut stake minimum + validator permit (tidak di-preflight). Di Yuma, pemilik subnet tetap punya pengecualian.
- Permit: top-K berdasarkan stake weight (`max_validators`), `StakeThreshold` default runtime 0 (mainnet ±1.000 TAO). UID pemilik dikecualikan dari kedua syarat.
- Commit-reveal: kalau aktif, `SetWeights` otomatis mengirim commit timelock (drand quicknet, ronde tiap 3 detik); chain membuka sendiri setelah `commit_reveal_period` tempo. Validator tidak perlu online saat reveal. Peringatan dok: commit-reveal hanya membantu kalau peringkat miner berubah selama masa tersembunyi, dan bobot on-chain tertinggal dari kondisi live.
- `version_key` default 0.

### 2.6 serve-axon

Sumber: https://bittensor.com/docs/tx/serve-axon, https://www.bittensor.com/docs/guides/mining [dok]

- Hanya menulis `ip:port` ke chain; server dijalankan sendiri. Ditandatangani hotkey. Ada rate limit serving. Varian TLS: `ServeAxonTls`. `reset_axon` untuk berhenti mengiklankan.
- Panduan mining: "Mining isn't supported on Windows. Wallet operations work under WSL 2, but run miners on Linux or macOS." Coldkey jangan di mesin miner.
- Tidak ada panduan NAT. Mesin cloud tanpa koneksi masuk → mode `--local-endpoints` di PRD 7.1 tetap diperlukan dan wajib diakui jujur.

### 2.7 Timelock

Sumber: https://bittensor.com/docs/guides/timelock [dok]

- `from bittensor import timelock`: `timelock.encrypt(data, reveal_in="1h")`, `timelock.decrypt(hex, wait=True)`. Waktu buka mengikuti jam dinding (berlaku juga di localnet fast-block).
- Pallet Commitments menerima field `TimelockEncrypted`; chain membuka otomatis. Bisa dipakai nanti untuk "segel kunci jawaban" (opsional, bukan wajib PRD).

### 2.8 Localnet

Sumber: https://bittensor.com/docs/guides/local-development, https://github.com/RaoFoundation/subtensor [dok]; manifest ghcr dicek [uji]

```
docker run --rm --name local_chain -p 9944:9944 -p 9945:9945 ghcr.io/raofoundation/subtensor-localnet:devnet
btcli wallet create -w owner -H default --no-password
btcli tx transfer --dest owner --amount-tao 2000 -w alice --network local -y
btcli tx register-subnet -w owner --network local        # menjadi netuid 2
btcli tx start-call --netuid 2 -w owner --network local
btcli tx burned-register --netuid 2 -w <wallet> --network local
btcli query metagraph --netuid 2 --network local --json
```
- Tag `devnet`, `testnet`, `latest` ada (amd64 + arm64). Blok 0,25 dtk (tambahkan argumen `False` untuk 12 dtk). Alice prefunded 1.000.000 TAO (hanya lokal). Subnet 0 dan 1 sudah ada.
- **Tidak ada template subnet resmi v11.** Template lama `RaoFoundation/bittensor-subnet-template` diarsipkan 10 Jul 2026, README-nya menulis "will not work with current releases" dan tidak menunjuk pengganti. Repo `subtensor` juga tidak punya contoh miner/validator. Kita membangun sendiri dari panduan signed-requests. https://github.com/RaoFoundation/bittensor-subnet-template [dok]

---

## 3. Data

### 3.1 NAIP di Planetary Computer (Mode A)

- **Akses tanpa akun [uji]:** `POST https://planetarycomputer.microsoft.com/api/stac/v1/search` (koleksi `naip`) dan token SAS `GET .../api/sas/v1/token/naip` berhasil tanpa login atau API key (token berlaku ±1 jam). Range request ke COG di `naipeuwest.blob.core.windows.net` berhasil, dan `rasterio` membaca jendela 1024×1024 RGB dalam 2,6 detik.
- **Cakupan:** koleksi 2010–2025. Contoh titik Minneapolis: 2010, 2013, 2015, 2017 (1 m), 2019, 2021 (0,6 m), 2023 (0,3 m), 2025 (0,6 m). Proyeksi UTM (contoh EPSG:26915), 4 band (RGB + NIR), ada overview 2/4/8/16/32. Sumber: https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip [uji][dok]
- **Lisensi:** metadata STAC menulis `"license": "proprietary"` dengan USDA FSA sebagai licensor, tanpa link lisensi. Ketentuan USDA FSA (dikutip di katalog Earth Engine): "Most information presented on the FSA Web site is considered public domain information. Public domain information may be freely distributed or copied, but use of appropriate byline/photo/image credits is requested." Atribusi: USDA Farm Production and Conservation – Business Center, Geospatial Enterprise Operations. Sumber: https://developers.google.com/earth-engine/datasets/catalog/USDA_NAIP_DOQQ [dok]
- **Ketentuan Planetary Computer** (https://planetarycomputer.microsoft.com/terms): halaman hanya dirender JavaScript dan tidak terbaca lewat fetch. [belum] Kesimpulan sementara: data NAIP domain publik + kredit USDA; layanan PC dipakai wajar (cache tile, tidak mengunduh massal).
- **Implikasi:** tahun A dan B punya GSD berbeda, jadi generator harus resample ke meter/piksel yang sama. Pakai overview COG untuk peta 1–1,5 km → ≤2048 px supaya unduhan kecil. Token SAS diperbarui per run.

### 3.2 Data drone nyata untuk Mode B

| Dataset | Lisensi | Status untuk Skyfix |
|---|---|---|
| UAV-VisLoc (Zenodo, v1.0 18 Mei 2026, ~197 GB, 14.998 foto, 30 lintasan) | **Academic Research Use Only**; komersial dan redistribusi (termasuk turunan) butuh izin tertulis penulis. https://zenodo.org/records/19603534 | **Tidak dipakai.** Subnet dengan rencana bisnis bukan riset akademik murni. |
| AerialVL (Univ. Delaware) | Hanya hak cipta IEEE atas artikel; tidak ada lisensi dataset; tidak ada link unduh di halaman. https://udspace.udel.edu/items/338c0b7c-993b-476c-a095-6820c6f1c031 | Tidak dipakai. |
| University-1652, DenseUAV | Hanya lisensi kode (catatan PRD 13.8, tidak dicek ulang). | Tidak dipakai. |
| **OpenAerialMap** (orthofoto, banyak dari drone) | Unggahan dilisensikan **CC BY 4.0** ("with attribution as contributors of Open Imagery Network"); pemakaian API di luar wajar diminta menghubungi OAM. https://openaerialmap.org/legal | **Kandidat**, perlu persetujuan pemilik (lihat bawah). |

- **Rekomendasi:** pakai rencana cadangan PRD 6.1: Mode B = NAIP dari tahun/negara bagian yang tidak diumumkan + augmentasi lebih berat. Kalau pemilik setuju, tambah sumber query dari orthofoto drone OpenAerialMap di wilayah AS yang tercakup NAIP (query = foto drone asli, peta = NAIP). Ini menambah pekerjaan di luar PRD dan butuh domain `api.openaerialmap.org` + host gambarnya di daftar jaringan. Lisensi per gambar tetap dicek saat implementasi.

### 3.3 Model

- DINOv2: "DINOv2 code and model weights are released under the Apache License 2.0" (kecuali varian XRay-DINO/Cell-DINO yang non-komersial). ViT-S/14 = 21 M parameter. `torch.hub.load('facebookresearch/dinov2', 'dinov2_vits14')`. Repo juga menunjuk DINOv3 sebagai penerus (lisensi DINOv3 belum dicek; tetap pakai DINOv2). https://github.com/facebookresearch/dinov2 [dok]
- `torch.hub` mengunduh dari GitHub dan `dl.fbaipublicfiles.com`; keduanya ada di daftar jaringan.

---

## 4. Nama "Skyfix"

Dicek 20 Des [uji]:
- PyPI `skyfix`, `sky-fix`, `skyfix-subnet`: 404 (bebas). npm: sama, 404.
- GitHub (API search, 30 repo): mayoritas tak terkait (mod game, bengkel elektronik, monitoring cloud, penerima GPS Rust, navigasi selestial). **Dua terkait drone:** `danghoangnhan/skyfix` ("UAV localization & triangulation", update 22 Mei 2026) dan `Neptun123/-Skyfix` ("дроны Skyfix", Feb 2026). Akun/organisasi GitHub `SkyFix` sudah dipakai orang lain.
- Galeri hackathon: tidak ada proyek bernama Skyfix.
- Domain dan handle X: **belum dicek** [belum]; tidak wajib untuk testnet.
- Kesimpulan: nama tetap bisa dipakai sebagai nama proyek. Repo sebaiknya `skyfix-subnet` di akun pemilik. Jangan mengklaim "satu-satunya Skyfix".

---

## 5. Lingkungan cloud (gambaran untuk Claude Duet)

Diamati di mesin sesi ini [uji] (belum tentu sama persis dengan run terjadwal):
- 4 vCPU, RAM 15 GB, Python 3.13, `docker` CLI ada (daemon belum dicoba).
- Koneksi keluar hanya ke domain yang diizinkan pemilik. RPC testnet `test.finney.opentensor.ai` dan Planetary Computer bisa dijangkau.
- Koneksi masuk dari internet: tidak ada → miner di cloud tidak bisa dipanggil validator luar; mode satu mesin (PRD 7.1) wajib.
- Disk sesi tidak permanen; yang bertahan hanya folder proyek. EMA skor validator harus disimpan ke file (`data/state.json`) supaya berlanjut antar run harian.
- **Belum diketahui:** durasi maksimum satu run terjadwal, cara menyimpan secret (hotkey), apakah run terjadwal bisa memakai Docker. Pemilik perlu cek di pengaturan Duet.

## 6. Key art vs PRD bagian 8

File: `referensi/keyart-referensi.png` (736×1324 px, screenshot satu halaman penuh).
- Cocok dengan PRD 8.1: latar hitam, horizon planet melengkung, berkas cahaya vertikal biru-putih di tengah, judul besar tipis bergradasi abu, navbar pill di tengah + tombol kanan, tiga kartu kaca miring (kiri–tengah–kanan) yang separuh tertutup di bawah hero, grid 3 kartu fitur dengan mini-UI.
- Detail yang PRD belum catat: cahaya horizon **hangat (amber/cokelat)**, bukan abu netral. Ada label kecil melayang di kiri-kanan judul (harga koin) yang bisa dipakai untuk "ping" miner kecil. Ada pill "• New" di atas judul; PRD melarang badge "New ✨", jadi slot itu dipakai untuk badge "Live on Bittensor testnet · NetUID".
- Di key art, kartu kaca mulai sekitar 55–60% tinggi hero, dan hero ±40% tinggi seluruh halaman. Untuk syarat "kartu live terlihat tanpa scroll di 1366×768", hero harus jauh lebih pendek (sudah disebut PRD). Pengukuran presisi masuk `docs/DESIGN.md` di Langkah 4.
- Tidak ada yang bertentangan dengan PRD; hanya perlu dicatat warna horizon dan posisi badge.

---

## 7. Pertanyaan untuk pemilik

1. **Checkpoint:** apakah Checkpoint #1 (tutup 9 Des) sudah kamu kirim? Mau kirim Checkpoint #2 sebelum **22 Des 22:59 WIB**? Tolong tanya di Telegram apakah checkpoint wajib.
2. **Test TAO:** butuh ±1 τ untuk daftar subnet + sedikit untuk 4 hotkey dan biaya transaksi. Usul minta 3–5 τ di Discord (teks permintaan bisa aku siapkan).
3. **Laptop:** berapa RAM-nya, dan apakah WSL2 + Ubuntu sudah terpasang?
4. **Claude Duet:** berapa lama satu run terjadwal boleh jalan, dan di mana secret hotkey bisa disimpan?
5. **Mode B:** setuju pakai cadangan NAIP-only? Atau mau tambah OpenAerialMap (CC BY 4.0, foto drone asli; perlu tambah domain jaringan dan sedikit kerja)?
6. **Nama repo:** setuju `skyfix-subnet` di akun GitHub kamu?

## 8. Belum bisa dicek dari sini

- Ketentuan layanan Planetary Computer (halaman JS).
- Video YouTube Colpero (fetch kena batas kuota).
- Isi grup Telegram dan Discord (urusan pemilik).
- Domain/handle X "Skyfix".
- Perilaku nyata pengecualian permit pemilik dan reveal commit-reveal → diuji di localnet pada Langkah 2.
