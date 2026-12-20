# Skyfix dashboard — desain

Catatan desain untuk dashboard satu halaman (PRD bagian 8). Ditulis 20 Des 2026.

## 1. Pengukuran key art

Sumber: `referensi/keyart-referensi.png` (screenshot 736 × 1324 px; area halaman x = 36–700, jadi lebar halaman asli 664 px). Faktor ke layar 1440 px = 2,17×. Diukur dengan skrip piksel (OpenCV) + crop yang diperbesar.

| Elemen | Di screenshot | Setara di 1440 px | Catatan |
|---|---|---|---|
| Navbar | y 47–67, pill di tengah, logo kiri, tombol kanan | tinggi pill ±43 px | pill kaca gelap, teks 11–12 px |
| Badge di atas judul | y 143–157 | tinggi ±30 px | "• New" → di Skyfix jadi status jaringan |
| Judul | 2 baris, tinggi baris ±42 px, weight tipis | ±85–90 px | gradasi abu putih → abu |
| Subjudul | 1 baris, ±9 px | ±16–18 px | abu redup |
| Hero (navbar → bawah kartu) | y 38–548 = 510 px (rasio 0,77 terhadap lebar) | ±1.100 px | terlalu tinggi untuk syarat "kartu live terlihat di 1366×768" |
| Puncak horizon | ±y 250–260 di tengah, turun ke ±y 400 di tepi | — | lengkung bumi, rim cahaya **hangat** |
| Warna rim horizon | RGB ±(90, 70, 55) di busur | — | amber/cokelat, bukan abu |
| Berkas cahaya | x tengah (368), y 40 → ±380 (tepat ke kartu tengah) | — | putih kebiruan, RGB (222, 224, 232) di titik terang |
| Kartu tengah | x 238–498 (39% lebar), mulai y ±385 | ±565 px lebar | kaca, sudut ±20 px |
| Kartu samping | miring ±12°, separuh keluar layar | — | perspektif ke arah tengah |

## 2. Referensi interaksi

- **resend.com** (dibuka 20 Des dengan browser cloud, 1440×900): hero rata kiri dengan judul serif besar bergradasi putih → abu, berkas cahaya diagonal samar di latar hitam, navbar tanpa pill dengan tombol "Get started" kaca di kanan. Yang diambil: kontras teks, gradasi judul, ketenangan latar. Durasi animasi tidak bisa diukur dari screenshot; nilai animasi Skyfix di bawah adalah pilihan kami, bukan hasil ukur.
- **taostats.io dan flightradar24.com**: tidak direkam di sesi ini (snapshot halaman sangat besar dan waktu dipakai untuk build). Pengaruhnya hanya pada gaya tabel leaderboard (baris tipis, angka tabular) dan peta gelap dengan pin berwarna. Belum diverifikasi ulang terhadap situs aslinya.

## 3. Dua mockup hero dan pilihannya

Render: `docs/qa/mockup-A-horizon-1366x768.png` dan `docs/qa/mockup-B-split-1366x768.png`.

- **A — Horizon (terpilih):** judul di tengah, berkas cahaya jatuh tepat ke panel live di tengah, dua kartu miner miring di kiri-kanan, horizon hangat di belakang.
- **B — Split:** judul rata kiri, panel live lebar di kiri, satu kartu miner di kanan, berkas cahaya di sepertiga kiri.

Alasan memilih A: paling setia ke key art (berkas cahaya ke kartu tengah, tiga kartu kaca kiri–tengah–kanan, judul tengah) dan tetap lolos syarat PRD: di 1366×768 seluruh panel live (foto, peta, jawaban miner) terlihat tanpa scroll. B juga lolos syarat itu, tapi terasa seperti dashboard biasa dan kehilangan "ping lokasi" di tengah. Karena pemilik meminta jalan terus tanpa ditanya, pilihan ini dibuat oleh Claude dan dicatat di STORY.md. Pemilik tetap bisa mengganti: tambahkan `#hero-b` di URL untuk melihat B.

## 4. Token

| Token | Nilai |
|---|---|
| Latar | `#000` |
| Kartu kaca | `rgba(255,255,255,.04–.055)`, border `rgba(255,255,255,.09)`, radius 18 px, blur 12 px |
| Teks utama / redup | `#ededed` / `#9a9a9a` |
| Rim horizon | `rgb(214,150,96)` dengan alpha .05–.42 |
| Pin kunci | `#fff` + glow |
| Warna miner | teal `#5ec8b8`, amber `#e8b45a`, sky `#7aa7ff`, coral `#e57d6b`, sage `#a3c779` (tanpa ungu neon) |
| Font | Inter Tight (OFL), angka `tabular-nums` |
| Judul hero | `clamp(40px, 4.6vw, 66px)`, weight 300, letter-spacing −0,025em; 52 px bila tinggi layar ≤ 820 px |

## 5. Gerak

| Gerak | Nilai |
|---|---|
| Berkas cahaya turun | 1,2 dtk, `cubic-bezier(.2,.7,.2,1)`, mulai 0,15 dtk |
| Badge → judul → sub → panel | naik 14 px + fade, 0,7 dtk, stagger 80 ms |
| Kartu samping | fade 0,8 dtk (tetap miring) |
| Ping di titik kunci | cincin 0,4× → 4,2×, 1,1 dtk, setiap ganti tugas |
| Seksi bawah | naik 18 px + fade 0,6 dtk saat masuk layar |
| Hover kartu langkah | naik 3 px, 0,25 dtk |
| `prefers-reduced-motion` | semua animasi dan transisi mati; berkas cahaya langsung tampil |

## 6. Yang sengaja tidak ada

Cream/beige, gradasi ungu, emoji sebagai ikon, badge "New ✨", logo "Trusted by", testimoni, tombol "Start for free". Semua angka di halaman berasal dari file run (`data/runs/*.json`, `data/attack-sim.json`); sampai NetUID testnet ada, badge menulis "Localnet demo · testnet NetUID pending".

## 7. QA visual dan batasnya

Tidak ada browser headless yang bisa dipasang di sandbox ini (unduhan Chromium Playwright diblokir: `PLAYWRIGHT_DOWNLOAD_HOST=http://127.0.0.1:1`). Pengganti yang jujur: skrip dijalankan di jsdom (`web/qa/prerender.cjs`), lalu tata letaknya dirender WeasyPrint (`web/qa/render.py`) di 1366×768, 1440×900 dan 390×844. WeasyPrint menunjukkan kotak, lebar, wrap dan apa yang muat di layar pertama, tapi **tidak** menampilkan blur kaca, teks bergradasi, transform 3D kartu samping, dan animasi. Jadi hasil QA ini mengecek tata letak, bukan efek. Cek efek terakhir di browser sungguhan dilakukan pemilik (lihat OWNER-STEPS.md).

### Hasil QA akhir (20 Des, data run asli)

| Ukuran | File | Hasil |
|---|---|---|
| 1366×768 | `docs/qa/final-1366x768.png` | Navbar, badge, judul, dan seluruh panel live (foto, peta, 3 jawaban miner) muat tanpa scroll; kartu samping terlihat. |
| 1440×900 | `docs/qa/final-1440x900.png` | Sama, dengan ruang lebih. |
| 390×844 | `docs/qa/final-390x844.png` | Navbar pill disembunyikan, kartu samping disembunyikan, foto + peta berdampingan, jawaban miner di bawah; panel live muat di layar pertama. |

Perbaikan dari loop QA: grid panel live diberi lebar tetap 780 px (sebelumnya kolom tengah bisa menyempit), badge dan item navbar `nowrap`, peta tidak lagi bergantung pada `aspect-ratio`, tata letak ponsel pakai flex, label grafik diberi warna langsung, dan panel live dibuka pada tugas contoh terjelas (error terkecil) dari run itu; tugas lain tetap bisa dipilih dengan ‹ ›.
Kontras: teks utama #ededed dan teks redup #9a9a9a di atas hitam (rasio kontras ±17:1 dan ±7:1, di atas batas WCAG AA 4,5:1).

### Render Chromium sungguhan (20 Des, sore)

Setelah jaringan mengizinkan `cdn.playwright.dev`, Chromium headless (Playwright 1.63) bisa dipasang. Render asli di 1440×900 dan 1366×768 (`docs/qa/final-*.png`) menampilkan blur kaca, judul bergradasi, kartu samping miring, dan animasi; tidak ada error JavaScript. Perbaikan dari render ini: horizon tidak lagi terpotong tajam di bawah hero (diberi mask memudar), judul seksi tidak tertutup navbar saat lompat lewat menu, dan tabel simulasi muat tanpa scroll ke samping di 1440 px.

## v2 landing page (20 Dec)

The page now reads as a story a judge can skim in under a minute: hero + live panel → the GPS problem (animated, labelled "Illustration") → how Skyfix answers (a real task animates onto its map) → how the subnet works (4 steps + a score slider) → why it can't be gamed (animated weight bars, first rule vs v1.1, from `data/attack-sim.json`) → a 3-round game on real tasks → who's earning (localnet demo run) → who would pay. Tables, formulas and tx lists sit in collapsed `<details>`.

Source layout: `web/src/index.html` (hero, live panel, footer) with partials in `web/src/partials/`, CSS in `web/src/css/` (base, nav, story, sections) and JS in `web/src/js/` (core exposes `window.SKY`; nav, story and sections build on it). `node build.mjs` stitches them into one file. The navbar follows the agenteco-multichain pattern (transparent bar that condenses into a pill, sliding active indicator, mobile sheet). All motion respects `prefers-reduced-motion`. Checked in Chromium 1440×900, 1366×768 and 390×844 with no JS errors.
