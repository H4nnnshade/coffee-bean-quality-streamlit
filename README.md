# Coffee Bean Quality Classification Web App ☕

Aplikasi web interaktif berbasis **Streamlit**, **PyTorch**, dan **Scikit-Learn** untuk klasifikasi mutu biji kopi 4 kelas (*Defect*, *Longberry*, *Peaberry*, *Premium*) menggunakan arsitektur hybrid **CNN Penultimate Layer Feature Extraction + Support Vector Machine (SVM RBF)** skenario 60:20:20.

---

## 🔬 Arsitektur & Model

Aplikasi mendukung inferensi tunggal maupun perbandingan multi-model (*side-by-side*) dari 3 arsitektur CNN Backbone:
1. **MobileNetV3-Small** (1024-dim penultimate feature vector)
2. **ShuffleNetV2** (1024-dim penultimate feature vector)
3. **EfficientNet-B0** (1280-dim penultimate feature vector)

Klasifikasi akhir diproses melalui **SVM One-vs-Rest (RBF kernel)** dengan normalisasi margin Softmax numerik stabil.

---

## 🚀 Fitur Utama

- **Drag-and-Drop Image Uploader**: Validasi format citra (JPG, PNG, WEBP), pembatas ukuran file (<= 10 MB), dan perlindungan Decompression Bomb DoS (maksimal 16 Megapiksel).
- **Multi-Model Side-by-Side Comparison**: Perbandingan metrik prediksi mutu utama, tingkat keyakinan (*confidence*), dan latensi inferensi (ms) secara instan.
- **Horizontal Probability Chart**: Visualisasi distribusi probabilitas 4 kelas mutu kopi menggunakan Altair chart interaktif.
- **Defensive UI State Management**: Penanganan komprehensif 4 status state (*Idle*, *Loading*, *Empty*, *Error*) tanpa eksposur stack trace internal.

---

## 🛠️ Instalasi & Menjalankan Aplikasi

### 1. Prasyarat
- **Python 3.12** (target verifikasi; `torch==2.15.0` menuntut `>=3.11`). 3.9 sudah EOL Oktober 2025.
- **Apple Silicon, macOS 14+** untuk development di Mac. Wheel `torch 2.15.0` macOS hanya ada 7 buah, semuanya `macosx_14_0_arm64` — **nol wheel `x86_64`**, jadi Intel Mac tidak bisa `pip install` pin ini (marker tidak bisa menutupi ketiadaan wheel; turunkan pin kalau Intel harus didukung). Linux (x86_64/aarch64) memakai wheel `+cpu` dari index PyTorch.
- Bobot model berada di `models/` dalam repo (default `MODEL_DIR`). Override lewat env `MODEL_DIR=/path/ke/models` — jangan menaruh path absolut host di source.

### 1a. Deploy Streamlit Community Cloud
Python **tidak bisa dipin lewat berkas repo**: `runtime.txt`/`.python-version` tidak dibaca, versi dipilih sekali di dialog **Advanced settings** saat deploy dan *"Python itself can't be changed after deployment"* — ubah = hapus app lalu deploy ulang.

- Cloud saat ini **default ke Python 3.12**, jadi yang perlu dilakukan adalah **verifikasi**, bukan memilih: buka *Advanced settings* (atau log deploy) dan pastikan `sys.version` = 3.12. Kalau dashboard menampilkan versi lain, ubah di sana sebelum deploy pertama — sesudahnya tidak bisa.
- App yang interpreter-nya jadi tidak didukung akan **dipaksa naik** ke versi tertua yang masih didukung, berulang. Pin di repo dipilih agar tetap resolve di interpreter lebih baru, tapi batasnya nyata: `torch 2.15.0+cpu` punya wheel Linux `cp311`–`cp315` dan `torchvision 0.29.2` bertag `py3-none` (`Requires-Python >=3.10,!=3.14.1`), **sedangkan `scikit-learn 1.6.1` berhenti di `cp313` — tidak ada wheel `cp314`** (hanya sdist yang perlu compiler). Jadi pin ini selamat dari forced bump ke **3.13**, tidak ke 3.14: kalau Cloud menaikkan default ke 3.14, `scikit-learn` harus dinaikkan pinnya dan golden SVM direkam ulang — jangan diamkan sampai deploy merah.
- **Gate keamanan otoritatif = uji lokal** terhadap `.streamlit/config.toml` yang di-commit, bukan probe Cloud: `RUN_HANDSHAKE_TEST=1 .venv/bin/python -m pytest tests/test_handshake_config.py -q` (mutan `enableCORS=false` → merah). Probe Cloud di bawah ini **smoke deploy**, dan hasilnya `inconclusive` untuk app privat — jangan dibaca sebagai lulus keamanan.
- **Smoke deploy, dua tahap** (Cloud dapat menyetel `STREAMLIT_SERVER_*` lewat Secrets; guard repo buta terhadap itu). Tahap 0 menentukan visibilitas app, dan tahap 1 **hanya sah** kalau app publik:
```bash
APP=https://<app>.streamlit.app
# Tahap 0 — klasifikasi. JANGAN lanjut tanpa membaca ini dulu.
curl -s -o /dev/null -D - "$APP/_stcore/health" | head -3
#   200            -> app publik, lanjut tahap 1
#   303 + location ke share.streamlit.io/-/auth/app -> app PRIVAT: probe di bawah
#                     tidak pernah menyentuh app, hasilnya inconclusive (butuh sesi)
```
```bash
# Tahap 1 — hanya untuk app publik (tahap 0 = 200).
curl -s -o /dev/null -w '%{http_code}\n' -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Origin: https://evil.example' "$APP/_stcore/stream"    # harapan: 403
curl -s -o /dev/null -w '%{http_code}\n' -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H "Origin: $APP" "$APP/_stcore/stream"                    # harapan: 101
```
**Cara membaca hasilnya — jangan disederhanakan:**
| hasil | arti |
|---|---|
| `_stcore/health` = **303** + `location: …/-/auth/app` | app privat. Semua probe `_stcore/*` memantul ke auth sebelum menyentuh app → **inconclusive**, bukan lulus. Varian tanpa `Origin` pun 303, jadi status ini **nol daya beda** untuk membuktikan config berlaku di runtime. |
| `_stcore/stream` = **101** | **eskalasi Kritis, apa pun visibilitas app** — satu-satunya angka yang tetap bermakna tanpa sesi. Origin asing diterima. |
| `_stcore/stream` = **403** dengan `Origin: evil`, **101** dengan origin app | baru sah sebagai bukti config, dan hanya setelah `_stcore/health` = `200`. |
| `_stcore/stream` = **303** | sama seperti di atas: butuh sesi terautentikasi. Catat **untested**, jangan catat "aman". |

Kalimat lama "wajib 403" **dihapus**: untuk app privat ia false-pass (`303` dibaca "bukan 101, berarti aman") dan untuk app publik yang jujur ia false-fail. Uji dengan cookie sesi terautentikasi tidak dilakukan di repo ini — dinyatakan **tidak diuji**, bukan diasumsikan aman.

### 2. Setup Virtual Environment & Dependensi
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt        # runtime
pip install -r requirements-dev.txt    # + pytest 8.4.2 (reporter yang sama dengan baseline)
```

### 3. Menjalankan Server Streamlit
```bash
streamlit run app.py
```
Akses aplikasi melalui peramban web di `http://localhost:8501`.

### 4. Menjalankan Test Suite
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```
Lima test inferensi end-to-end butuh citra biji nyata. Set
`COFFEE_SAMPLE_DIR=/path/ke/USK-Coffee-Datasets` (default relatif `data/samples`,
berisi `peaberry/0.jpg`). Tanpa dataset itu, kelima test tersebut **di-skip**
lewat `unittest.SkipTest`, bukan lulus memakai noise sintetis: suite hijau
dengan cakupan nol harus terbaca sebagai hijau-cakupan-nol. Jumlah skip muncul
di ringkasan (`OK (skipped=5)`). Bila env diset tetapi berkasnya tidak ada,
kelima test akurasi **gagal keras** (empat test struktural tetap jalan), bukan
diam.

Dua env itu **objek berbeda**, jangan tertukar: `COFFEE_SAMPLE_DIR` menunjuk
*folder* dataset (dipakai test suite, dicari `peaberry/0.jpg` di dalamnya),
sedangkan `COFFEE_SAMPLE_IMAGE` menunjuk *satu berkas* citra (dipakai skrip
benchmark). Dataset USK-Coffee berlapis: `USK-Coffee/USK-Coffee-Datasets/` —
arahkan env ke folder `USK-Coffee-Datasets`, bukan ke induknya, atau lima test
akurasi gagal dengan pesan path yang tidak ditemukan.

### 5. Benchmark Fan-out (S4)
```bash
export COFFEE_SAMPLE_IMAGE=/path/ke/USK-Coffee-Datasets/peaberry/0.jpg
python scripts/bench_fanout.py --mode latency  --out bench/fanout_bench_60-20-20.json
python scripts/bench_fanout.py --mode rss3     --out bench/rss3_seq_run1.json
python scripts/bench_fanout.py --mode rss3 --parallel --out bench/rss3_par_run1.json
python scripts/bench_fanout.py --mode drift --split 80-10-10 --drift-iters 50 --out bench/drift_seq_80-10-10.json
```
Sampel diambil dari `COFFEE_SAMPLE_IMAGE` (atau `--sample PATH`). Tanpa keduanya
skrip **berhenti dengan error**, bukan diam-diam mengukur noise: angka benchmark
di bawah hanya sah bila diukur pada citra biji nyata. `--synthetic` ada untuk
mengukur noise secara sengaja dan artefaknya akan berlabel `synthetic`.

Setiap mode berjalan di interpreter baru; angka di bawah dari host 8 core,
arm64, `TORCH_NUM_THREADS=2`, split `60-20-20`, 20 iterasi, satu citra sampel.

| Metrik | Sequential | Parallel (3 worker) | Gate PRD | Status |
|---|---|---|---|---|
| Latency p50 | 228.92 ms | 175.11 ms | ≥20% lebih cepat | **+23.51% PASS** |
| Latency p90 | 240.19 ms | 195.22 ms | info | — |
| Parity probabilitas | — | max Δ 0.0 | identik | PASS |
| Urutan `MODEL_KEYS` | terjaga | terjaga | invarian | PASS |
| Worker sweep p50 | 1: 242.7 / 3: 178.49 / 8: 248.41 ms | efektif 3 | 3 worker terbaik | PASS |
| RSS puncak cold-load 3 split | 846.1–974.6 MB | 770.6–951.4 MB | protokol bench (bukan gate runtime) | informasi — 3-split resident bukan protokol aplikasi |
| RSS puncak runtime Streamlit | 957.1–1022.6 MB | 1007.6–1068.0 MB | protokol bench (AppTest runtime, bukan gate) | informasi — objek ukur beda dari load-only |
| Drift 50 req/split | −71.1 … −105.3 MB | −284.5 … −322.1 MB | ≤+5 MB | tidak ada pertumbuhan |

Catatan cache loader: `st.cache_resource` di `services/model_loader.py` sekarang
dipasang `max_entries=LOADER_CACHE_MAX_ENTRIES` (= `len(MODEL_KEYS)` = 3). Tanpa
batas itu, kunci cache memuat `split` sehingga setiap split yang pernah dibuka
tetap tinggal di memori: RSS saat ini `261.8 -> 528.1 -> 600.4 -> 769.0` MB
untuk `60-20-20 -> 70-15-15 -> 80-10-10` dalam satu proses. Dengan batas:
ganti split **me-reload** artefak (terukur warm `1.0` ms vs reload `538.6` ms),
jadi RSS tidak menumpuk; satu split resident `629.1` MB (`60-20-20`) dan
`497.7` MB (`80-10-10`) di proses bersih.

Catatan gate memori: gate yang berlaku ada di `PRD.md:184` — **satu split aktif
resident ≤ 650 MB** (protokol aplikasi, proses fresh per pengukuran). Terukur:
517–621 MB (psutil) / 497.7–629.1 MB (`ps`) — **PASS**. Baris "RSS puncak
cold-load 3 split" di atas adalah **protokol bench** (tiga set bobot sekaligus di
satu proses), bukan syarat runtime; aplikasi memuat satu split per sesi
(`app.py:146`). Angka runtime Streamlit yang lebih tinggi berasal dari overhead
AppTest + dekode citra, objek ukur berbeda — jangan dicampur dengan load-only.
Tanpa batas cache dulu RSS menumpuk `261.8 -> 528.1 -> 600.4 -> 769.0` MB; dengan
`LOADER_CACHE_MAX_ENTRIES = 3` eviction terbukti lewat waktu reload. Angka drift
negatif berarti RSS akhir lebih rendah dari baseline pasca-warm (arena/reclaim),
bukan kebocoran. `ENABLE_PARALLEL` tetap default `OFF` (keputusan D2).

---

## 📂 Struktur Direktori Proyek

```text
proyek-web/
├── app.py                     # Entry point & orkestrator Streamlit
├── config.py                  # Konfigurasi path model & runtime
├── requirements.txt           # Daftar pustaka & dependensi
├── ARCHITECTURE.md            # Dokumentasi arsitektur sistem
├── core/
│   ├── constants.py           # Pemetaan kelas, palet warna, & batas dimensi
│   └── schemas.py             # Domain dataclass inferensi
├── services/
│   ├── model_loader.py        # Singleton model loader ter-cache (@st.cache_resource)
│   ├── feature_extractor.py   # Ekstraktor representasi penultimate layer PyTorch
│   └── predictor.py           # Pipeline inferensi CNN-SVM & Softmax numerik
├── ui/
│   ├── components.py          # Komponen UI: uploader, badge, chart, card
│   └── layout.py              # Header, sidebar mode selector, kamus visual
└── tests/
    ├── test_model_loader.py   # Verifikasi integritas bobot & layer
    ├── test_pipeline.py       # Integration test inferensi end-to-end
    ├── test_ui_components.py  # Unit test rendering komponen Streamlit
    └── test_negative.py       # Negative testing & boundary value analysis
```
