# Langkah yang harus lu kerjain sendiri

Semua yang bisa jalan di cloud udah gue kerjain. Yang tersisa di sini butuh coldkey, password, akun lu, atau tanda tangan lu, jadi cuma lu yang boleh. Urutannya sudah diatur. Jangan pernah tempel mnemonic, password, atau isi file kunci ke chat mana pun, termasuk ke gue.

Tanggal penting (WIB): Checkpoint #2 tutup **22 Des 22:59** · target submit **18 Jan** · batas akhir **19 Jan 22:59** · penjurian 23 Jan (subnet harus tetap hidup).

---

## 0. (Opsional) Checkpoint #2 — sebelum 22 Des 22:59 WIB

Halaman hackathon menulis semua checkpoint "must be submitted via Typeform". Kalau mau kirim, isi form Typeform di tab Schedule HackQuest. Jawaban yang bisa lu salin:

- **Project name:** Skyfix
- **Track:** Track 1 — Build a Subnet
- **What works now:** Subnet Skyfix jalan di localnet Bittensor 11: validator membuat soal foto udara NAIP, 3 miner (DINOv2-small + SIFT, SIFT, ORB) menjawab lewat HTTP bertanda tangan btauth/1, skor dalam meter, bobot dikirim dengan set_weights. Simulasi 5 jenis penyerang (≥200 tugas) sudah dijalankan. Testnet NetUID menyusul setelah test TAO.
- **Repository:** (link GitHub setelah langkah 2)

## 1. WSL2 + Ubuntu di laptop Windows

Kalau belum ada, buka PowerShell **sebagai Administrator**:

```powershell
wsl --install -d Ubuntu-24.04
```

Restart laptop, buka "Ubuntu", buat user Linux. Lalu di Ubuntu:

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip git curl
```

## 2. Ambil repo dan bikin repo GitHub `skyfix-subnet`

Repo lengkap (dengan riwayat git) ada di file proyek ini: `skyfix/skyfix-subnet.bundle`. Unduh ke laptop, taruh di folder Ubuntu (mis. `~/`), lalu:

```bash
git clone ~/skyfix-subnet.bundle skyfix-subnet
cd skyfix-subnet
```

Bikin repo **publik** baru bernama `skyfix-subnet` di akun GitHub lu (tanpa README, tanpa lisensi; lisensi MIT sudah ada). Lalu:

```bash
git remote set-url origin https://github.com/<username-lu>/skyfix-subnet.git
git push -u origin main
```

GitHub akan minta login di browser atau token. Ketik sendiri, jangan dikirim ke chat.

## 3. Pasang dependensi dan cek tes

```bash
make install      # ±3 GB (PyTorch CPU + model)
make test         # harus: 29 passed
```

## 4. Bikin wallet (coldkey + 4 hotkey)

```bash
source .venv/bin/activate
btcli wallet create -w skyfix -H validator        # pakai PASSWORD, jangan --no-password
btcli wallet new-hotkey -w skyfix -H miner1
btcli wallet new-hotkey -w skyfix -H miner2
btcli wallet new-hotkey -w skyfix -H miner3
btcli wallet list
```

Tulis mnemonic coldkey di kertas, simpan offline. Setelah itu bersihkan layar terminal (`clear && printf '\e[3J'`). Coldkey tidak pernah keluar dari laptop ini.

## 5. Minta test TAO di Discord

Buka Discord resmi Bittensor (link di PRD bagian 1), cari kanal permintaan test TAO / faucet, lalu kirim teks ini (ganti alamatnya dengan alamat **coldkey** dari `btcli wallet list`):

> Hi! I'm building Skyfix for the 2026 Bittensor Global Hackathon (HackQuest, Track 1: Build a Subnet). It is a subnet for visual drone localization: miners locate aerial photos and are scored in metres. Everything already runs on localnet (validator, 3 miners, btauth/1, set_weights, a 5-attacker simulation). Could I get about 5 test TAO to register the subnet on testnet (cost is currently τ1) plus 3 miner hotkeys and transaction fees? My testnet coldkey address: `<COLDKEY_SS58>`. Thank you!

Tunggu sampai saldo masuk:

```bash
btcli wallet balance -w skyfix --network test
```

## 6. Daftar subnet di testnet

```bash
btcli query subnet-registration-cost --network test
btcli tx register-subnet -w skyfix -H validator --network test --dry-run
btcli tx register-subnet -w skyfix -H validator --network test
```

Catat **NetUID** dan nomor extrinsic dari output ke `docs/RUNBOOK.md` bagian 4 (bukan kunci, cuma angka). Hotkey `validator` otomatis jadi UID 0 milik pemilik subnet; di konsensus Yuma hotkey pemilik tidak butuh stake besar untuk set_weights.

## 7. Aktifkan subnet dan daftarkan 3 miner

```bash
N=<NetUID>
btcli tx start-call --netuid $N -w skyfix --network test
btcli tx burned-register --netuid $N -w skyfix -H miner1 --network test
btcli tx burned-register --netuid $N -w skyfix -H miner2 --network test
btcli tx burned-register --netuid $N -w skyfix -H miner3 --network test
btcli query metagraph --netuid $N --network test --json | python3 scripts/print_uids.py
btcli sudo get --netuid $N --name commit_reveal_weights_enabled --network test   # harus true (default)
```

Kalau `burned-register` gagal soal MEV shield, ulangi beberapa kali (di localnet juga begitu).

## 8. Run pertama di testnet (set_weights pertama)

Run harian dijalankan di mesin yang **tidak** memegang coldkey. Ada dua pilihan:

- **Claude Duet (sesuai PRD 7.2):** bikin tugas terjadwal harian dengan prompt "jalankan `bash scripts/daily_run.sh` di repo skyfix-subnet". Secret yang perlu lu masukkan sendiri di tempat penyimpanan secret Duet: `SKYFIX_NETUID`, `SKYFIX_VALIDATOR_SECRET` (buat dengan `python3 -c "import secrets;print(secrets.token_hex(32))"`), dan isi 4 file hotkey: `SKYFIX_HOTKEY_VALIDATOR`, `SKYFIX_HOTKEY_MINER1`, `..._MINER2`, `..._MINER3` (isi file `~/.bittensor/wallets/skyfix/hotkeys/<nama>`). Tanyakan ke gue di channel ini cara menyimpan secret di Duet sebelum memasukkan apa pun; jangan tempel isinya ke chat.
- **Mesin kedua tanpa coldkey** (laptop/PC lain): salin hanya folder `hotkeys/` ke `~/.bittensor/wallets/skyfix/hotkeys/` di mesin itu, lalu `SKYFIX_NETUID=<N> bash scripts/daily_run.sh` dengan secret di atas sebagai variabel lingkungan.

Run pertama akan mengirim set_weights pertama (commit terenkripsi; terbuka otomatis ±72 menit kemudian). Cek:

```bash
btcli query metagraph --netuid $N --network test --json | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['last_update'])"
```

Push hasil run harian ke GitHub hanya kalau lu set `SKYFIX_AUTOPUSH=1` dan token lu sendiri. Kalau tidak, unggah `data/runs/YYYY-MM-DD.json` manual. Target PRD: bobot tercatat minimal 5 hari berbeda sebelum 18 Jan, dan tetap jalan sampai 23 Jan.

## 9. Deploy dashboard ke Vercel

1. Isi `web/config.json`: `"netuid": <N>`, `"github": "https://github.com/<username-lu>/skyfix-subnet"`, `"video": "<link video>"`. Commit + push.
2. Di vercel.com (akun gratis lu): **Add New → Project → Import** repo `skyfix-subnet`, set **Root Directory = `web`**. Build command dan output sudah diatur di `web/vercel.json` (`node build.mjs` → `dist`). Deploy.
3. Buka hasilnya di browser laptop dan cek: kartu live terlihat tanpa scroll, animasi cahaya jalan, "Try it yourself" bisa diklik.
4. Tes juri: minta satu teman lihat 10 detik lalu jelaskan Skyfix; lalu 30 detik untuk alur validator → miner → skor → chain. Tulis hasilnya ke `docs/STORY.md` bagian "Tes juri".

## 10. Rekam video (≤ 3 menit)

Naskah ada di `docs/VIDEO-SCRIPT.md`. Rekam layar (OBS / Xbox Game Bar) + suara lu sendiri. Unggah ke YouTube (unlisted boleh), lalu isi link di `web/config.json` dan README.

## 11. Submit di HackQuest (target 18 Jan)

Isi form submission HackQuest dengan isi dari `docs/SUBMISSION.md`. Cek dulu semua link bisa dibuka dari jendela incognito. Lampirkan deck `docs/deck/Skyfix-deck.pdf`.
