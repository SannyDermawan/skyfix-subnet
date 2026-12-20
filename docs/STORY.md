# Skyfix — catatan perjalanan

Bahan pitch: keputusan, kegagalan, dan angka asli. Terbaru di bawah.

## 20 Des 2026 — hari pertama

### Keputusan yang diambil tanpa bertanya (pemilik minta jalan terus)

| Keputusan | Pilihan | Alasan |
|---|---|---|
| Mode B | NAIP saja (rencana cadangan PRD 6.1) | UAV-VisLoc lisensinya "Academic Research Use Only"; OpenAerialMap butuh kerja di luar PRD |
| Nama repo | `skyfix-subnet` | akun/organisasi GitHub `SkyFix` sudah dipakai orang lain |
| Lisensi | MIT | sesuai PRD 11 |
| Model DINOv2 | `facebook/dinov2-small` dari Hugging Face (Apache-2.0) | `torch.hub` ke GitHub diblokir jaringan sandbox; bobotnya sama (ViT-S/14) |
| Hero dashboard | Mockup A "Horizon" | paling setia ke key art, kartu live tetap muat di 1366×768 (lihat DESIGN.md) |
| Aturan skor | v1.1 (lihat di bawah) menggantikan aturan PRD apa adanya | simulasi membuktikan aturan PRD kalah oleh pencuri sumber dan menghukum miner jujur |

### Yang jalan

- Localnet Docker (`subtensor-localnet:devnet`) berjalan di sandbox. Subnet 2 terdaftar, `start-call`, 1 validator (hotkey pemilik, UID 0, punya validator permit) + 3 miner + 6 hotkey penyerang.
- SDK `bittensor` 11.3.15: `bt.Subtensor("local")`, intent `bt.ServeAxon` / `bt.SetWeights` / `bt.SetHyperparameter`. `SetWeights` dengan commit-reveal aktif mengirim `TimelockedWeightsCommitted` (terbukti di event), tapi chain lokal tidak bisa menghubungi drand dari sandbox, jadi reveal tidak pernah terjadi. Untuk localnet commit-reveal dimatikan (hyperparameter pemilik; ditolak selama "protected weights window", perlu diulang ±25 kali). Testnet tetap memakai commit-reveal.
- `serve-axon` menolak IP loopback ("An invalid IP address is passed to the serve function"). Di localnet dipakai IP dokumentasi 203.0.113.10 + `--local-endpoints`.
- `burned-register` di image devnet wajib lewat MEV shield dan sering gagal ("NextKey is unset" / "expired"). Skrip mencoba ulang sampai 30 kali.
- NAIP: 16 scene (1,2 km × 1,2 km) dari 16 area AS, tiap scene 3 tahun berbeda, ±30 detik per scene, tanpa akun.
- Tes: 33 lulus (skor, protokol, geometri generator, btauth/1 end-to-end dengan server uvicorn asli: tanpa tanda tangan → 401, pengirim asing → 403, replay → 401, kedaluwarsa 30 dtk → 401, penerima salah → 401, body diubah → 401, path salah → 401).

### Kegagalan dan perbaikan

1. **Baseline SIFT global lemah lintas tahun.** Hanya ±12–20% soal di bawah 30 m; kalau cocok, akurat 1–3 m. Wajar untuk baseline "ringan".
2. **DINOv2 dengan grid tile terlalu lambat** (±500 tile per peta, run uji dihentikan setelah 10 menit). Diganti: satu forward pass per peta (44×44 token), jendela dirata-rata dengan integral image, lalu SIFT di sekitar 6 kandidat. Run uji 24 tugas: median 2,4 dtk per tugas (2 thread, termasuk peta dingin), Mode A median error 10,5 m.
3. **Mode B awal terlalu berat** (awan 1–4, blur sampai 1,8): baseline DINO tidak bisa memperhalus satu pun soal Mode B. Augmentasi B dikurangi sedikit (masih lebih berat dari A).
4. **Miner menolak validator (403)** karena `Balance` stake dalam satuan alpha, bukan TAO. Diperbaiki dengan membaca `rao`.
5. **Simulasi pertama dengan aturan PRD apa adanya (200 tugas):**
   - malas, acak, penghafal → bobot 0% (pertahanan bekerja).
   - penghafal melawan validator naif (20 soal berulang) → 69%; dengan soal segar Skyfix → 0%.
   - kembar Sybil: tanpa pembagian 20,5% gabungan → dengan pembagian 9,1%.
   - **pencuri sumber tetap juara: 48,8%** (hanya Mode A: 63%). Mode B rahasia 50% tidak cukup karena model jujur masih lemah.
   - **miner jujur ikut terbagi**: DINO dan SIFT sama-sama menjawab benar (selisih < 0,5 m, karena keduanya memperhalus dengan SIFT) di 42 tugas, jadi skornya dibelah dua padahal tidak ada kecurangan.
   Hasil ini disimpan di `docs/attack-sim-prd-v1.json`.
6. **Aturan v1.1** (perubahan arah, dilaporkan ke pemilik):
   - Kredit Mode A dibatasi 1,5 × kredit Mode B: `c = 0,5·EMA_B + 0,5·min(EMA_A, 1,5·EMA_B)`. Mode B yang rahasia jadi jangkar kepercayaan.
   - Jawaban kembar dibagi hanya bila salah bareng (> 30 m) atau pasangan itu sudah 3 kali tertangkap salah bareng. Dua model berbeda yang sama-sama benar tidak dihukum; model yang disalin ketahuan dari kesalahan yang sama.
   Hasil simulasi ulang (200 tugas segar baru, rahasia validator baru, jawaban yang sama dinilai ulang dengan aturan PRD sebagai pembanding):
   - jujur DINOv2+SIFT **53,4%**, jujur SIFT **23,7%**, pencuri sumber **18,3%** (aturan PRD pada jawaban yang sama: 65,0%; hanya Mode A: 68,3%).
   - kembar: 16,9% gabungan tanpa pembagian → 4,5%. Malas, acak, penghafal: 0%. Penghafal melawan kolam 20 soal tetap: 48,8%.
   - set_weights terakhir di chain lokal sukses (extrinsic 13695-0002) dan bobot yang dibaca balik dari chain sama.
   - Miner jujur A tidak pernah terbagi lagi (0 tugas).

### Batas yang diakui

- Mode B NAIP-only hanya menyembunyikan **tahun** sumber. Penyerang yang mengunduh semua tahun NAIP (±8) dan mencoba satu per satu bisa lolos lagi. Pertahanan sesungguhnya adalah foto drone nyata yang privat (rencana produksi). Ini ditulis jujur di README dan MECHANISM.
- Demo satu operator: validator dan miner jalan di satu mesin (`--local-endpoints`).
- QA visual awal memakai render WeasyPrint; sejak 20 Des dashboard dicek di Chromium asli lewat Playwright (1440, 1366, 390 px), termasuk tes scroll.

## Tes juri (diisi pemilik)

- 10 detik: _belum_
- 30 detik: _belum_
