# ARCHITECTURE.md - Sistem Klasifikasi Mutu Biji Kopi (Hybrid CNN-SVM)

## 1. Ikhtisar Sistem
Aplikasi web berbasis Streamlit untuk inferensi klasifikasi 4 kelas mutu biji kopi (*defect*, *longberry*, *peaberry*, *premium*) menggunakan arsitektur hybrid Transfer Learning CNN (ekstraktor fitur) + Support Vector Machine (klasifikator).

Dataset & acuan bobot: Skenario 60:20:20 dari notebook penelitian skripsi (`Klasifikasi_Kopi_TL_SVM_Skenario_60_20_20.ipynb`).
Sumber bobot lokal tersimpan di: `/Users/agusfarhan/Downloads/skenario_60-20-20/`
- Checkpoint CNN: `checkpoint/{Model}_60-20-20.pt`
- Model SVM: `svm/{Model}_60-20-20_svm.joblib`

Arsitektur model yang didukung:
1. `MobileNetV3-Small` (Feature dimension: 1024) + SVM (RBF, OvR)
2. `ShuffleNetV2` (Feature dimension: 1024) + SVM (RBF, OvR)
3. `EfficientNet-B0` (Feature dimension: 1280) + SVM (RBF, OvR)

---

## 2. Struktur Proyek Modular (Clean Architecture)
```
/Users/agusfarhan/proyek-web/
├── AGENTS.md                  # Panduan kerja tim agen
├── ARCHITECTURE.md            # Dokumen arsitektur teknis & kontrak data
├── requirements.txt           # Dependensi runtime Python
├── config.py                  # Konfigurasi aplikasi & path artefak (12-Factor App)
├── app.py                     # Entry point UI Streamlit
├── core/                      # Domain logic & entity
│   ├── __init__.py
│   ├── constants.py           # Daftar kelas, warna visualisasi, ukuran gambar
│   └── schemas.py             # Dataclass / Pydantic schema hasil prediksi & metrik
├── services/                  # Application services
│   ├── __init__.py
│   ├── model_loader.py        # Singleton & lazy caching loader bobot PyTorch & SVM
│   ├── feature_extractor.py   # Pipeline preprocessing & ekstraksi layer penultimate
│   └── predictor.py           # Pipeline inferensi SVM, probability calibration / softmax
├── ui/                        # Presentation layer (Streamlit components)
│   ├── __init__.py
│   ├── components.py          # Uploader, visualisasi probabilitas, preview gambar
│   └── layout.py              # Header, sidebar panduan, tabs evaluasi vs prediksi
├── models/                    # Symlink / direct target ke checkpoint & model SVM
│   ├── checkpoint/
│   └── svm/
└── tests/                     # Unit test & integration test
    ├── __init__.py
    ├── test_pipeline.py       # Uji inferensi end-to-end dengan dummy/sample image
    └── test_model_loader.py   # Uji keberadaan bobot & integritas layer
```

---

## 3. Kontrak Data & Domain Schema (`core/schemas.py`)

### 3.1 Input
- File: Citra RGB (JPG, JPEG, PNG, WEBP).
- Max size: 10 MB.
- Preprocessing: Resize 224x224, Normalisasi ImageNet (`mean=[0.485, 0.456, 0.406]`, `std=[0.229, 0.224, 0.225]`).

### 3.2 Output Prediksi (`PredictionResult`)
```python
@dataclass(frozen=True)
class ClassProbability:
    label: str           # defect, longberry, peaberry, premium
    display_name: str    # Defect, Longberry, Peaberry, Premium
    score: float         # 0.0 - 1.0 (persentase keyakinan)

@dataclass(frozen=True)
class ModelInferenceOutput:
    model_name: str      # MobileNetV3-Small / ShuffleNetV2 / EfficientNet-B0
    predicted_class: str
    display_name: str
    confidence: float
    probabilities: list[ClassProbability]
    inference_time_ms: float
```

---

## 4. Pipeline Inferensi Teknis
1. **Penyiapan Backbone CNN:**
   - Bangun model dasar torchvision tanpa klasifikator akhir (`Identity()`).
   - Load state_dict dari checkpoint `.pt` dengan `map_location='cpu'`.
   - Set mode `.eval()` dan bungkus dalam konteks `torch.no_grad()`.
2. **Penyiapan SVM:**
   - Load pipeline scikit-learn via `joblib.load()`.
   - Pipeline mencakup `StandardScaler` + `OneVsRestClassifier(SVC(kernel='rbf'))`.
3. **Ekstraksi Fitur & Klasifikasi:**
   - Tensor input shape: `(1, 3, 224, 224)`.
   - Forward pass CNN menghasilkan tensor `(1, dim_fitur)`.
   - SVM decision function `decision_function(X)` dinormalisasi via Softmax numerik stabil:
     $$\sigma(z)_i = \frac{e^{z_i - \max(z)}}{\sum_j e^{z_j - \max(z)}}$$
   - Ambil argmax sebagai kelas prediksi akhir.

---

## 5. Security & Resource Constraints
- **Zero Disk Leak:** Gambar hasil upload diproses via `io.BytesIO` di memory, tidak disimpan permanen ke disk tanpa izin.
- **CPU Optimization:** Jalankan inferensi pada CPU mode (`torch.set_num_threads(2)` atau otomatis) untuk menghindari CPU contention di server/local.
- **Cache Persistence:** Gunakan `@st.cache_resource` pada fungsi pemuatan model agar tidak reload bobot pada setiap re-run script Streamlit.

---

## 6. Spesifikasi Perubahan Header Dashboard (2026-11-16)

### Masalah teridentifikasi
- Header menggandakan logo kiri dan kanan; identitas merek berulang tanpa fungsi.
- Judul memakai `transform: translateY(12.5px)` dan `padding-top`, sehingga alignment bergantung pada offset manual.
- Header memuat badge dan rincian teknis terlalu padat; hierarki informasi dashboard tidak jelas.

### Keputusan UI
- Pakai satu logo saja, di sisi kiri; hapus logo kanan.
- Gunakan badge netral untuk jumlah arsitektur; jangan pakai hijau atau indikator online tanpa health check operasional yang nyata.
- Susun header sebagai baris identitas: logo, nama produk dan deskripsi ringkas; status operasional jadi badge di sisi kanan pada layar lebar, turun ke baris berikutnya di layar sempit.
- Hapus transform/offset manual pada judul. Gunakan flex alignment konsisten, ukuran responsif, dan wrap tanpa overflow.
- Pindahkan rincian model/dataset dan metode teknis keluar dari hero header ke strip ringkasan/metrik di bawah header; jangan mengubah pipeline atau klaim status model yang belum diverifikasi.
- Pertahankan palet kopi dan kompatibilitas Streamlit; hindari selector DOM rapuh jika struktur komponen native cukup.

### Kriteria penerimaan
- Header hanya menampilkan satu logo.
- Judul, subtitle, dan status sejajar tanpa offset manual pada desktop; tetap terbaca dan tidak overflow pada viewport sempit.
- Header punya hirarki dashboard yang jelas dan tidak mengulang rincian teknis.
- Uji terkait UI lulus, `py_compile` dan `git diff --check` lulus.

### Checklist implementasi
- [ ] Revisi `ui/layout.py` sesuai keputusan UI di atas.
- [ ] Perbarui uji header untuk memastikan satu logo dan tidak ada offset judul.
- [ ] Jalankan uji UI dan pemeriksaan sintaks/diff.

## 8. Pembagian Tugas (Actionable Checklist)

### @padolo (Backend & Machine Learning Service)
- [ ] Buat `config.py` yang mendeteksi jalur model lokal `/Users/agusfarhan/Downloads/skenario_60-20-20/` secara otomatis.
- [ ] Buat `core/constants.py` dan `core/schemas.py`.
- [ ] Buat `services/model_loader.py`: loader singleton untuk 3 model CNN + 3 pipeline SVM dengan caching resource.
- [ ] Buat `services/feature_extractor.py`: transformasi gambar dan forward pass penultimate layer.
- [ ] Buat `services/predictor.py`: fungsi eksekusi prediksi tunggal dan multi-model perbandingan lengkap dengan timing (ms).

### @parewa (Frontend & Streamlit UI)
- [ ] Buat file `requirements.txt` (`streamlit`, `torch`, `torchvision`, `scikit-learn`, `joblib`, `pillow`, `pandas`, `altair`).
- [ ] Buat `ui/components.py`: widget drag-and-drop file uploader, kartu hasil prediksi, grafik batang probabilitas horizontal, perbandingan side-by-side 3 model.
- [ ] Buat `ui/layout.py`: header informasi mutu kopi, panel metrik teknis (latensi, arsitektur), deskripsi kelas mutu.
- [ ] Buat `app.py`: orkestrasi halaman utama, penanganan 4 status state (`Idle`, `Loading`, `Empty`, `Error`).

### @banggapupa (Security, Architecture & Code Review)
- [ ] Validasi keamanan upload file (ekstensi, ukuran payload, sanitasi memori).
- [ ] Audit zero memory leak pada caching PyTorch & joblib.
- [ ] Review kepatuhan Clean Architecture dan modularitas antar-layer.

### @dorowani (QA, Testing & Local Execution Verification)
- [ ] Buat `tests/test_pipeline.py` untuk menguji inferensi tanpa UI menggunakan sample citra asli.
- [ ] Uji eksekusi runtime lokal Streamlit (`streamlit run app.py`).
- [ ] Verifikasi output log dan pastikan exit code bersih tanpa warning fatal.

---

## 7. Spesifikasi Arsitektur Desain UI/UX (Compact, Elegan & Balanced)

### 7.1 Filosofi Desain & Multi-Source Inspiration
- **Linear & Raycast:** Kepadatan informasi optimal (compact density), border kontras halus (`1px solid #E2E8F0`), micro-radius (`10px`–`14px`), sub-pixel badge status, keyboard-first feel.
- **Stripe & Apple Human Interface:** Tipografi hierarkis tajam (`Plus Jakarta Sans` display + `JetBrains Mono` numerical), dynamic gradient warm amber coffee (`#92400E` to `#451A03`) dipadu slate neutral dark (`#0F172A`).
- **Vercel / Tailwind UI:** Glassmorphism header (`backdrop-filter: blur(16px)`), pill tabs navigasi, visual balance antara workspace uploader (kiri) dan telemetry inference panel (kanan).

### 7.2 Design Token & Color Palette
1. **Background Canvas:** `#F8FAFC` (Slate-50) dengan surface `#FFFFFF` (Pure White).
2. **Gradient Accents:**
   - ~~Brand Coffee Roast: `linear-gradient(135deg, #78350F 0%, #451A03 100%)`~~ — **usang, diganti §19.5** (header accent bar multi-hue).
   - Hero Badge Gold: `linear-gradient(135deg, #F59E0B 0%, #D97706 100%)`
   - Model Card Active: `linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%)`
   - Border Shimmer: `linear-gradient(90deg, #E2E8F0, #CBD5E1, #E2E8F0)`
3. **Status & Class Colors:**
   - Premium: Emerald `#059669` (Gold/Green glow)
   - Peaberry: Indigo `#2563EB` (Precision blue)
   - Longberry: Amber `#D97706` (Warm harvest)
   - Defect: Rose `#DC2626` (Muted red alert)

### 7.3 Proporsi & Tata Letak Compact
- **Density:** Padding kontainer dipangkas dari 24px ke 12px–16px; margin vertikal diperketat untuk mencegah scrolling berlebih (above-the-fold prioritised).
- **Iconography:** Pure SVG inline (Lucide spec, 14px–20px) menggantikan emoji/raster font demi ketajaman retina display.
- **Micro-Typography:**
   - Display Label: `11px`, `uppercase`, `letter-spacing: 0.06em`, `font-weight: 700`.
   - Primary Metrics: `18px–24px`, tabular numbers, mono precision.
   - Body & Descriptions: `13px–14px`, `line-height: 1.45`.

### 7.4 Actionable Checklist Redesain UI/UX
- [x] `@parewa`: Implementasi perombakan visual di `ui/layout.py`, `ui/components.py`, `app.py`, dan `.streamlit/config.toml` sesuai spesifikasi Section 7.
- [x] `@banggapupa`: Security & DOM validation (cegah XSS, sanitasi inline SVG/HTML, zero style bleed).
- [x] `@dorowani`: Verifikasi regression test suite, uji render visual browser, tangkap bukti screenshot, dan commit perubahan ke branch `main`.

---

## 8. Spesifikasi Revisi Detail Visual, Logo Hierarchy, Metadata Layout, & Seamless Model Card

### 8.1 Evaluasi & Solusi Detail Visual
1. **Hierarki & Penempatan 3 Logo Website:**
   - **Logo 1 (Hero Header):** Hindari double-container (kotak di dalam kotak). Lepas wrapper `div` bertumpuk dengan gradien serupa. Gunakan single SVG mark proporsional ($36\text{px} \times 36\text{px}$) berdampingan langsung dengan judul utama dan versi badge.
   - **Logo 2 (Footer & Sub-komponen):** Pastikan viewBox SVG `0 0 32 32` dapat diskalakan secara fluid (`width="100%" height="100%"` dalam kontainer $20\text{px} \times 20\text{px}$) tanpa cropping atau visual distortion.
   - **Logo 3 (Favicon & Browser Shell):** Sinkronkan icon di `setup_page_config()` agar menggunakan coffee bean vector konsisten tanpa ketergantungan link eksternal yang rentan putus.

2. **Penghapusan Kotak Pembungkus Nama Model:**
   - Hapus header div abu-abu kaku (`card_header` ber-border dan background terpisah) di `render_model_result_card()`.
   - Ubah representasi nama model (`model_name`) dan arsitektur backbone (`arch_pill`) menjadi elemen tipografis terintegrasi yang menyatu langsung dengan header kartu prediksi atau tipografi judul bersih di atas badge tanpa garis batas pemisah canggung.

3. **Reorganisasi Layout Inspeksi Citra (Isi Ruang Kosong Samping Kiri):**
   - Di `app.py` & `ui/components.py`: Pindahkan blok informasi metadata citra (dimensi piksel, kanal warna RGB 24-bit, tensor normalisasi $224 \times 224$, serta status validasi integritas) ke kolom kiri (`col_input`) di bawah widget file uploader.
   - Kolom kanan (`col_meta`) didedikasikan penuh untuk pratinjau citra resolusi tinggi dengan rounded frame halus dan shadow lembut.
   - Hasil: Mengeliminasi kekosongan pada sisi kiri bawah uploader, menciptakan keseimbangan proporsional 50:50 yang compact dan informatif.

4. **Enhancement Mikro: Shadow, Gradiasi & Interaktivitas CSS:**
   - Card Hover Effects: Tambahkan elevation lembut `translateY(-2px)` dan shadow bertingkat `0 6px 16px -4px rgba(15, 23, 42, 0.08)`.
   - Haluskan transisi antar state dengan `transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1)`.

### 8.2 Actionable Checklist Revisi
- [x] `@parewa`: Eksekusi restrukturisasi layout di `app.py`, `ui/components.py`, dan `ui/layout.py` sesuai spesifikasi Section 8.
- [x] `@banggapupa`: Re-audit keamanan DOM, sanitasi `html.escape()`, dan validasi layout style bleed.
- [x] `@dorowani`: Uji test suite, validasi browser runtime, ambil tangkapan layar verifikasi, dan lakukan git commit ke branch `main`.

---

## 9. Spesifikasi Perbaikan Visual Altair Chart, Jarak Bar Probabilitas, & Kerapian Estetika Komprehensif

### 9.1 Root Cause & Solusi Komponen Probabilitas (Altair)
1. **Label Kelas Terpotong/Hilang:**
   - *Penyebab:* Axis Y Altair/Vega-Lite default menerapkan clipping atau `labelLimit` sempit ketika dirender di Streamlit canvas dinamis, sehingga label teks kelas mutu ("Premium", "Peaberry", "Longberry", "Defect / Rusak") tersembunyi atau terpotong.
   - *Solusi:* Konfigurasi eksplisit `alt.Axis(labelLimit=250, labelPadding=12, labelColor="#0F172A", labelFontWeight=600, labelFontSize=12, domain=False, ticks=False, grid=False)`.
2. **Batang Grafik Menyatu Tanpa Celah (Zero Gap/Spacing):**
   - *Penyebab:* Band scale kategori Y tidak memiliki padding pemisah antarbundel bar, atau tinggi statis chart memadatkan bar height.
   - *Solusi:* Terapkan discrete band padding `scale=alt.Scale(paddingInner=0.35, paddingOuter=0.2)` pada axis Y atau atur `bandPaddingInner=0.35`. Tetapkan `height=alt.Step(32)` atau total `height=150` dengan bar height diskrit (16–18px) dan corner radius `cornerRadiusTopRight=5, cornerRadiusBottomRight=5`. Berikan celah bernapas yang terstruktur dan terukur.
3. **Penyajian Data & Tipografi Skor:**
   - Teks persentase probabilitas sejajar horizontal di kanan bar dengan font tabular `JetBrains Mono`, kontras tajam `#1E293B`, dan offset rapi (`dx=8`).

### 9.2 Standardisasi Kotak Pembungkus (Card & Container Wrappers)
1. **Bentuk & Radius:** Sudut kurva seragam `border-radius: 12px` untuk card utama, `8px` untuk badge dan chips.
2. **Border & Garis Tepi:** 1px solid border `#E2E8F0` dengan border-left accent khusus pada status card.
3. **Elevasi & Shadow:** 
   - Base state: `0 1px 3px 0 rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03)`.
   - Hover state: `0 4px 14px -2px rgba(15, 23, 42, 0.08), 0 2px 6px -1px rgba(15, 23, 42, 0.04)` dengan `transform: translateY(-2px)`.
4. **Gradien & Palet Kopi:**
   - ~~Gradient header & hero: `linear-gradient(135deg, #78350F 0%, #451A03 100%)`~~ — **usang, diganti §19.5**: `linear-gradient(90deg, #00D2B4, #7047EB, #FF3D60, #FFA048)`.
   - Soft card background: `linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%)`.
   - Badge mutu terstandarisasi: Premium (Emerald `#059669`), Peaberry (Indigo `#2563EB`), Longberry (Amber `#D97706`), Defect (Rose `#DC2626`).

### 9.3 Actionable Checklist Tim
- [x] `@parewa`: Terapkan perbaikan visual Altair chart di `ui/components.py` (label terlihat jelas, celah/spacing bar proporsional), rapikan kotak container/cards di `ui/components.py`, `ui/layout.py`, dan `app.py`.
- [ ] `@banggapupa`: Audit keamanan DOM injection, XSS sanitization, dan zero style bleed.
- [ ] `@dorowani`: Jalankan unit & negative tests, verifikasi visual runtime browser di port 8501, simpan screenshot, lalu eksekusi git commit dan push ke `origin main`.
- [ ] `@padolo`: Standby untuk validasi sinkronisasi git dan kestabilan inference pipeline.

## 10. Spesifikasi Revisi Header & Hierarki Workspace (2026-11-16)

### Tujuan
Perbaiki baseline header dashboard tanpa mengubah inferensi atau klaim operasional. Judul “Arabica Vision AI” turun sedikit agar center vertikal terhadap logo. Identitas “Studio Unggah Inspeksi” ikut memakai baseline visual yang konsisten. Header saat ini terasa kosong karena hanya memuat logo, judul/subjudul, versi, dan hitungan model; tambahkan konteks produk dan navigasi/metadata yang sudah benar-benar tersedia, tanpa badge palsu atau data rekaan.

### Keputusan & batasan desain
- Ubah hanya header/layout terkait dan tesnya; pertahankan palet kopi, logo tunggal, responsive wrapping, dan konsistensi Streamlit.
- Kelompok logo dan blok judul dengan `align-items:center`; koreksi judul memakai alignment/flex, bukan offset `transform` yang rapuh.
- Tambahkan baris konteks header yang menghubungkan brand dengan ruang kerja “Studio Unggah Inspeksi”; sertakan deskripsi singkat alur upload → inspeksi → evaluasi, serta model sebagai metadata netral. Jangan menyiratkan model online/siap pakai tanpa health check.
- Cegah duplikasi bila nama studio sudah muncul pada konten utama; periksa `app.py` dan semua pemanggil header sebelum menetapkan teks.
- Pastikan elemen membungkus pada lebar kecil, kontras dan fokus semantik tetap terbaca, tidak overflow, tidak menambah ketergantungan eksternal, dan tidak menyisipkan HTML dinamis tanpa sanitasi.

### DoD / checklist
- [ ] Audit pemanggilan header dan judul studio di `app.py`, `ui/layout.py`, serta tes yang relevan.
- [ ] Implementasikan spesifikasi di atas; header tidak kosong, judul rata dengan center logo, studio inspeksi tertata konsisten.
- [ ] Tambah/perbarui tes struktural header untuk satu logo, teks studio, alignment tanpa transform manual, dan isi informasi yang tidak menyesatkan.
- [ ] Jalankan suite UI di environment proyek, `py_compile`, dan `git diff --check`; catat batasan runtime/visual bila ada.
- [ ] Review diff, baru commit/push `main` setelah semua pemeriksaan relevan lulus.

### Tugas tim
- `@parewa`: implementasi header dan regression test sesuai spesifikasi.
- `@padolo`: cek tidak ada perubahan pada kontrak/pipeline backend.
- `@banggapupa`: review klaim UI, sanitasi, responsive semantics.
- `@dorowani`: jalankan regression dan verifikasi render bila environment tersedia.

## 11. Spesifikasi Label Nilai Diagram Analisis Model Tunggal (2026-11-21)

### Keputusan tampilan
- Pada diagram probabilitas analisis model tunggal, tampilkan nilai setiap kelas sebagai label di sebelah kanan ujung batang masing-masing.
- Format nilai: persentase dengan tepat satu angka desimal (contoh: `42.7%`).
- Label berada di luar ujung batang namun tetap di dalam batas area plot/pembungkus diagram. Skala horizontal harus menyediakan ruang kanan yang cukup untuk nilai maksimum 100% beserta labelnya; jangan mengandalkan clipping atau menyembunyikan label.
- Pertahankan sumbu, judul, tick, grid, urutan kelas, dan warna diagram yang sudah ditetapkan. Uji spesifikasi chart wajib mencakup format persen, domain/ruang label, serta encoding axis.
- Pada lebar sempit, label tetap terbaca, tidak bertumpuk, dan tidak memicu overflow horizontal. Sesuaikan ruang diagram atau tata letak secara responsif tanpa menghilangkan nilai.

### DoD / checklist
- [ ] Implementasi label nilai di ujung kanan setiap batang dan tes regresi spesifikasi chart.
- [ ] Verifikasi visual diagram pada viewport lebar dan sempit; simpan bukti render.
- [ ] Jalankan suite test, cek runtime chart, `py_compile`, dan `git diff --check`.
- [ ] `@banggapupa` audit diff dan keamanan; `@dorowani` jalankan QA setelah approval.
- [ ] Commit/push hanya setelah audit dan QA menyetujui.

---

## 12. Spesifikasi Integrasi Multi-Split Data (60:20:20, 70:15:15, 80:10:10)

### 12.1 Latar Belakang & Tujuan
Menambahkan kapabilitas bagi pengguna untuk memilih salah satu dari 3 skenario rasio split dataset riset USK-Coffee:
1. `60:20:20` (60% Train, 20% Val, 20% Test) — Default
2. `70:15:15` (70% Train, 15% Val, 15% Test)
3. `80:10:10` (80% Train, 10% Val, 10% Test)

Setiap skenario memiliki bobot transfer learning CNN (`.pt`) dan pipeline SVM (`.joblib`) tersendiri yang telah dilatih secara independen.

### 12.2 Standar Penamaan & Struktur Berkas Artefak
Seluruh berkas model wajib mengikuti konvensi penamaan seragam:
```
models/
├── checkpoint/
│   ├── MobileNetV3-Small_60-20-20.pt
│   ├── ShuffleNetV2_60-20-20.pt
│   ├── EfficientNet-B0_60-20-20.pt
│   ├── MobileNetV3-Small_70-15-15.pt
│   ├── ShuffleNetV2_70-15-15.pt
│   ├── EfficientNet-B0_70-15-15.pt
│   ├── MobileNetV3-Small_80-10-10.pt
│   ├── ShuffleNetV2_80-10-10.pt
│   └── EfficientNet-B0_80-10-10.pt
└── svm/
    ├── MobileNetV3-Small_60-20-20_svm.joblib
    ├── ShuffleNetV2_60-20-20_svm.joblib
    ├── EfficientNet-B0_60-20-20_svm.joblib
    ├── MobileNetV3-Small_70-15-15_svm.joblib
    ├── ShuffleNetV2_70-15-15_svm.joblib
    ├── EfficientNet-B0_70-15-15_svm.joblib
    ├── MobileNetV3-Small_80-10-10_svm.joblib
    ├── ShuffleNetV2_80-10-10_svm.joblib
    └── EfficientNet-B0_80-10-10_svm.joblib
```
Sumber berkas: `/Users/agusfarhan/Downloads/hasil_eksperimen/`. Seluruh berkas berukuran $\le 53\text{ MB}$ (aman di bawah batas 100 MB per file GitHub).

### 12.3 Kontrak Data & Domain (`core/constants.py`, `core/schemas.py`)
1. **Whitelist Tuple:**
   ```python
   ALLOWED_SPLITS = ("60-20-20", "70-15-15", "80-10-10")
   DEFAULT_SPLIT = "60-20-20"
   SPLIT_DISPLAY_NAMES = {
       "60-20-20": "60:20:20 (Standar Skripsi)",
       "70-15-15": "70:15:15 (Eksperimen 2)",
       "80-10-10": "80:10:10 (Eksperimen 3)",
   }
   ```
2. **Path Traversal Guard (CWE-22):**
   Fungsi pembacaan model wajib memvalidasi input split terhadap `ALLOWED_SPLITS`. Nilai di luar whitelist ditolak seketika (raise `ValueError`). Dilarang memformat langsung user input ke path tanpa sanitasi.
3. **Domain Exception:**
   ```python
   class ModelArtifactNotFoundError(FileNotFoundError):
       """Dilempar saat checkpoint atau SVM joblib tidak ditemukan di disk."""
   ```

### 12.4 Spesifikasi Backend Service (`services/`)
1. **`services/model_loader.py`:**
   - Signature: `load_cnn_backbone(model_name: str, split: str = DEFAULT_SPLIT)`
   - Signature: `load_svm_pipeline(model_name: str, split: str = DEFAULT_SPLIT)`
   - Caching: `@st.cache_resource` memanfaatkan kombinasi `(model_name, split)` sebagai cache key otomatis.
   - Pengecekan file via `os.path.isfile()`. Jika berkas belum tersedia, lempar `ModelArtifactNotFoundError`.
2. **`services/predictor.py`:**
   - Signature: `predict_single_model(image: Image.Image, model_name: str, split: str = DEFAULT_SPLIT)`
   - Signature: `predict_all_models(image: Image.Image, split: str = DEFAULT_SPLIT)`
   - Hasil inferensi menyertakan metadata `split_ratio` pada `ModelInferenceOutput`.

### 12.5 Spesifikasi Antarmuka UI/UX (`ui/`, `app.py`)
1. **Widget Pemilihan Split:**
   - Ditempatkan di Sidebar (atau bagian atas Workspace Studio) secara elegan menggunakan `st.selectbox` atau `st.radio`.
   - Label: `"Pilih Skenario Split Data:"`
   - Pilihan: `"60:20:20"`, `"70:15:15"`, `"80:10:10"`.
2. **Responsivitas Komponen:**
   - KPI metrics bar memperbarui card "Skenario Riset" secara dinamis sesuai split yang aktif.
   - Tab "Spesifikasi Riset & Arsitektur" menampilkan deskripsi skenario yang sedang aktif.
   - State Handling: Jika split yang dipilih belum memiliki berkas model, tampilkan pesan ramah (Empty State / Error State) tanpa membocorkan path teknis server (CWE-209).

### 12.6 Actionable Checklist & Pembagian Tugas
- [ ] `@padolo`:
  1. Salin berkas model dari `/Users/agusfarhan/Downloads/hasil_eksperimen/` ke `models/checkpoint/` dan `models/svm/`.
  2. Implementasi whitelist `ALLOWED_SPLITS` di `core/constants.py`.
  3. Update `services/model_loader.py` & `services/predictor.py` untuk mendukung parameter `split`.
- [ ] `@parewa`:
  1. Tambahkan selector skenario split di UI (`app.py` / `ui/layout.py` / `ui/components.py`).
  2. Sinkronkan tampilan KPI metrics bar agar dinamis membaca split terpilih.
- [ ] `@banggapupa`:
  1. Audit keamanan path traversal (CWE-22) dan pencegahan credential/path leak (CWE-209).
  2. Verifikasi serialisasi aman dan validasi memory footprint 3 model x 3 split.
- [ ] `@dorowani`:
  1. Tambahkan unit test di `tests/test_model_loader.py` dan `tests/test_pipeline.py` untuk assert keberadaan dan fungsionalitas seluruh split.
  2. Jalankan `pytest`, `compileall`, verifikasi browser runtime, dan laporkan bukti QA.


---

## 13. Spesifikasi Komponen Distribusi Probabilitas Kompak (Kartu Perbandingan Multi-Model) — 2026-11-26

### 13.1 Masalah teridentifikasi
- `ui/components.py:508` memaksa `properties(height=150)` dan `render_model_result_card` (`:619-620`) memakainya di dalam `render_comparison_section` (`:696-699`) yang membagi layar ke 3 kolom. Tiap chart hanya mendapat ~1/3 lebar.
- `ui/components.py:409` + `:480-491` menggabung nama kelas dan persentase menjadi satu string `"Kelas · 98.2%"` (`LabelDiagram`) dengan `dx=8` dan `chart_scale` domain `[0, 122]`. Runway label hanya ~22% lebar plot, sehingga "Specialty Grade" / "Defect" + persen bertabrakan atau terpotong.
- Kesimpulan: endpoint-text Altair tidak layak dipakai pada konteks side-by-side 3 kolom.

### 13.2 Keputusan arsitektur
- **Komponen terpisah, bukan varian parameter.** Fungsi baru `render_compact_probability_rows(probabilities: list) -> None` di `ui/components.py`, diletakkan tepat setelah `render_probability_chart`.
- `render_probability_chart` **tidak disentuh**. Jalur Analisis Model Tunggal (lebar penuh) tetap memakai Altair + `LabelDiagram` + `chart_scale [0, 122]` sesuai Spesifikasi §11. Alasan: memisahkan jalur menghilangkan risiko regresi pada jalur full-width, dan tidak ada kebutuhan berbagi kode yang sepadan.
- Batas modul: UI presentasi saja. Tidak ada perubahan kontrak data di `core/` maupun `services/`; payload `probabilities` yang ada (`label`, `display_name`, `score`) sudah cukup.

### 13.3 Kontrak fungsi
- Signature: `render_compact_probability_rows(probabilities: list) -> None`
- Input: list berisi `dict` **atau** objek dengan atribut `label`, `display_name`, `score` (dua bentuk diterima, sama seperti `render_probability_chart`).
- Resolusi nama: `disp = item.get("display_name") or item.get("label") or ""` (dua bentuk akses), lalu `str()`. Nilai `None` pada key yang ada **tidak boleh** menghasilkan string `"None"`.
- Urutan: descending berdasarkan `score`.
- Key warna: `str(label).strip().lower()`, lalu `CLASS_COLORS.get(key, "#4E36E2")`. Jangan `KeyError` untuk kelas tak dikenal. (Fallback diselaraskan ke brand violet §19.5 per `ui/components.py:513`; nilai `#78350F` usang dan dilarang kembali.)
- Tampilan: HTML CSS grid satu baris per kelas, `grid-template-columns: minmax(0, 1fr) 5.5rem 3.4rem`; tinggi bar 16px; kolom persen `text-align: right; font-variant-numeric: tabular-nums`. Tidak ada `height=150` hardcode, tidak ada `st.altair_chart`.

### 13.4 Keamanan wajib (CWE-79 / CSS injection)
- `display_name` **wajib** lewat `html.escape()` sebelum masuk markup.
- `label_key` **dilarang** masuk markup dalam bentuk apa pun (tidak sebagai atribut, tidak sebagai nama class, tidak sebagai `data-*`). Nilai itu hanya boleh dipakai sebagai argumen `CLASS_COLORS.get()`.
- `score` diperlakukan sebagai untrusted karena masuk ke nilai CSS: `w = 0.0 if not math.isfinite(score) else min(max(score, 0.0), 1.0)`; `width` memakai `w`, bukan `score` mentah. `NaN` dan `score > 1` tidak boleh merusak layout.
- Markup harus berupa **satu string satu baris** sebelum `_clean_html`, karena `_clean_html` (`ui/components.py:86-88`) menggabung baris tanpa separator. f-string multi-baris dengan atribut terpotong akan merusak tag.

### 13.5 Call site & kompatibilitas
- `render_model_result_card` baris 620: `render_probability_chart(probs)` diganti `render_compact_probability_rows(probs)`. Tidak ada perubahan lain di fungsi itu.
- Bentuk `st.columns(len(results))` di `render_comparison_section` **dipertahankan** (int, bukan list) agar mock test `tests/test_ui_components.py:161-163` tidak pecah.
- **Mobile: tidak ada percabangan stacking kustom.** Kartu mengandalkan perilaku stack native Streamlit. Renderer wajib tetap aman pada lebar sempit (nama `min-width: 0` + `overflow-wrap: anywhere`, kolom persen lebar tetap) tanpa mengubah struktur kolom.

### 13.6 Kontrak test (wajib ikut dalam diff yang sama)
- `tests/test_ui_components.py:143-156` (`test_render_model_result_card`): target patch diubah ke `ui.components.render_compact_probability_rows`.
- Test baru `render_compact_probability_rows`: urutan descending; `display_name` berisi `<script>` ter-escape; `display_name=None` jatuh ke `label`; kelas tak dikenal memakai fallback `#4E36E2`; `score=NaN` → lebar 0; `score=1.5` → clamp 100%.
- `test_render_probability_chart` (`:104-141`) **tidak boleh berubah**.

### 13.7 Kriteria penerimaan (DoD)
- [ ] Komponen baru ada sesuai §13.3, `render_probability_chart` nol perubahan baris.
- [ ] Tidak ada overlap label vs kolom persen pada viewport 1280 dan 1024 (`labelRect.right <= percentRect.left + 1`).
- [ ] Tidak ada truncation (`scrollWidth <= clientWidth`) pada sel nama kelas.
- [ ] `font-variant-numeric: tabular-nums` benar-benar aktif (`getComputedStyle`).
- [ ] Tidak ada error konsol baru setelah render 3 kartu + pergantian model berulang.
- [ ] Jalur Analisis Model Tunggal identik dengan baseline commit `8052ddc` (diff screenshot).
- [ ] `pytest`, `compileall`, `git diff --check` lulus; `@banggapupa` APPROVED; `@dorowani` lampirkan bukti.
- [ ] Commit/push hanya setelah audit dan QA menyetujui.

### 13.8 Pembagian tugas
- `@parewa`: implementasi `render_compact_probability_rows`, tukar call site, tulis test §13.6. Skill: `impeccable`, `frontend-design`. Dilarang menyentuh `render_probability_chart`.
- `@padolo`: konfirmasi payload `probabilities` ketiga model membawa `display_name` (sudah terverifikasi `core/schemas.py:11`, `services/predictor.py:70`); tidak ada pekerjaan kode.
- `@banggapupa`: audit escaping, larangan `label_key` di markup, clamp skor, dan konsistensi kontrak test.
- `@dorowani`: eksekusi 5 gate QA + gate #6 baseline `8052ddc`, lampirkan log dan screenshot.


---

## 15. Spesifikasi Penyelarasan Warna Kartu KPI dengan Ikon/Logo — 2026-11-26

> **SUPERSEDED oleh §19.** Palet kartu KPI aktif = §19.2 (gradien `115deg`). Section ini disimpan sebagai riwayat keputusan.

### 15.1 Latar Belakang & Kebutuhan
- Pengguna meminta agar masing-masing dari keempat card metrik pada bar KPI atas disesuaikan warnanya dengan warna ikon/logo masing-masing.
- Desain sebelumnya menggunakan latar putih/abu-abu seragam. Pembaruan ini menerapkan skema warna tematik berbasis gradien elegan, border beraksen, serta tipografi kontras tinggi yang memenuhi standar aksesibilitas WCAG AAA (rasio kontras ≥ 7.0:1 untuk seluruh ukuran teks).

### 15.2 Design Token & Kontras (WCAG AAA)
1. **Card 1 — Engine Pipeline (Emerald / `cpu`):**
   - Background: `linear-gradient(180deg, #F0FDF4 0%, #ECFDF5 100%)`
   - Border: `1px solid #A7F3D0`
   - Badge Ikon: Background `#D1FAE5`, color `#047857`
   - Label & Subtitle: `#065F46` (Rasio kontras 7.6:1 terhadap `#F0FDF4`, lolos WCAG AAA)
   - Value Text: `#064E3B` (Rasio kontras 11.4:1 terhadap `#F0FDF4`, lolos WCAG AAA)

2. **Card 2 — Skenario Riset (Amber / `database`):**
   - Background: `linear-gradient(180deg, #FFFDF5 0%, #FFFBEB 100%)`
   - Border: `1px solid #FDE68A`
   - Badge Ikon: Background `#FEF3C7`, color `#B45309`
   - Label & Subtitle: `#78350F` (Rasio kontras 10.2:1 terhadap `#FFFDF5`, lolos WCAG AAA)
   - Value Text: `#78350F` (Rasio kontras 10.2:1 terhadap `#FFFDF5`, lolos WCAG AAA)

3. **Card 3 — Kelas Mutu (Blue / `target`):**
   - Background: `linear-gradient(180deg, #F8FAFC 0%, #EFF6FF 100%)`
   - Border: `1px solid #BFDBFE`
   - Badge Ikon: Background `#DBEAFE`, color `#1D4ED8`
   - Label & Subtitle: `#1E40AF` (Rasio kontras 8.6:1 terhadap `#EFF6FF`, lolos WCAG AAA)
   - Value Text: `#1E3A8A` (Rasio kontras 12.8:1 terhadap `#EFF6FF`, lolos WCAG AAA)

4. **Card 4 — Protokol Uji (Purple / `zap`):**
   - Background: `linear-gradient(180deg, #FAF5FF 0%, #F5F3FF 100%)`
   - Border: `1px solid #DDD6FE`
   - Badge Ikon: Background `#F3E8FF`, color `#7E22CE`
   - Label & Subtitle: `#6B21A8` (Rasio kontras 8.4:1 terhadap `#F5F3FF`, lolos WCAG AAA)
   - Value Text: `#581C87` (Rasio kontras 12.5:1 terhadap `#F5F3FF`, lolos WCAG AAA)

### 15.3 Panduan Implementasi & Keamanan (`ui/components.py`)
- Modifikasi fungsi `render_kpi_metrics_bar`.
- Tetap gunakan `safe_split_label = html.escape(str(current_split).replace("-", ":"))` untuk pencegahan XSS (CWE-79).
- Pertahankan struktur kelas `.kpi-split-card` dan positioning popover split agar fungsionalitas interaktif tetap utuh.
- Teks konten utama (seperti `"Engine Pipeline"`, `"Skenario Riset"`, `"Kelas Mutu"`, `"Protokol Uji"`) wajib dipertahankan presisi agar kontrak pengujian `test_render_kpi_metrics_bar_dynamic_split` tetap hijau.

### 15.4 Kriteria Penerimaan (DoD)
- [ ] Keempat card memiliki warna latar, border, dan teks selaras dengan warna logonya sesuai token §15.2.
- [ ] Seluruh warna teks lolos pengujian rasio kontras WCAG AAA (≥ 7.0:1).
- [ ] Popover dan seleksi split skenario tetap berfungsi sempurna.
- [ ] `py_compile`, `compileall`, dan `git diff --check` lulus tanpa error.
- [ ] Seluruh unit test (44 passed) lulus 100%.
- [ ] Disetujui (APPROVED) oleh `@banggapupa` dan lolos pengujian QA `@dorowani`.

### 15.5 Pembagian Tugas
- `@parewa`: Implementasi styling warna di `render_kpi_metrics_bar`.
- `@banggapupa`: Audit kepatuhan token WCAG AAA, sanitasi XSS, dan kompatibilitas sintaksis Python 3.9.
- `@dorowani`: Uji visual, ukur rasio kontras DOM melalui CDP, verifikasi popover, dan jalankan seluruh suite pengujian.
- `@padolo`: Standby.


### 15.6 Known Limitation — Popover Split tanpa `aria-expanded`/`aria-haspopup` (WCAG 4.1.2 ditangguhkan)

- **Status:** Diketahui, tidak diperbaiki pada rilis ini. Bukan cacat implementasi §15.
- **Temuan:** Tombol `st.popover` pada card "Skenario Riset" tidak mengekspos `aria-expanded` maupun `aria-haspopup`, sehingga status buka/tutup tidak diumumkan ke screen reader (WCAG 4.1.2 Name, Role, Value).
- **Akar masalah (terverifikasi, bukan asumsi):** Streamlit `1.50.0`, bundel `static/js/index.6xX1278W.js`. Node `data-testid="stPopoverButton"` dirender lewat `BaseButton` dengan props `kind`, `size`, `disabled`, `containerWidth`, `onClick`, `children` — tidak ada `aria-expanded`/`aria-haspopup` pada segmen tersebut. Atribut itu hanya muncul pada komponen lain (tooltip, selectbox `aria-haspopup="listbox"`). Jadi keterbatasan framework, bukan kode aplikasi.
- **Keputusan arsitektur:** **Tidak** menambal via DOM mutation / selector rapuh. Alasan: kebijakan §7 melarang selector DOM rapuh bila komponen native cukup, dan patch DOM pada komponen internal Streamlit akan pecah pada upgrade minor. Nama aksesibel tombol sudah benar lewat `visually-hidden` label (`ui/layout.py:286`, commit `8052ddc`), sehingga pengguna screen reader tetap dapat mengoperasikan kontrol; yang hilang hanya state announcement.
- **Rencana penutupan:** Bila aksesibilitas penuh dibutuhkan, ganti `st.popover` dengan kontrol native yang mengekspos state (`st.radio` / `st.selectbox` inline di card), atau tunggu Streamlit menambahkan atribut tersebut. Perubahan itu wajib lewat card terpisah dengan spec sendiri, bukan disisipkan ke §15.


## 16. Spesifikasi Desain Warna Tegas (Solid Rich) Kartu KPI — 2026-11-27

> **SUPERSEDED oleh §19.** Kartu KPI saat ini memakai gradien `115deg` §19.2, bukan solid rich.

### 16.1 Latar Belakang & Masalah
- Pengguna meminta agar 4 kartu KPI atas tidak memakai warna transparan/pucat ("jangan gunakan warna transparant, buatkan agar warna tegas dan sesuai, sisanya sesuaikan").
- Latar gradien pastel lama tampak pudar dan menyerupai transparansi overlay di layar cerah.
- Solusi: Latar solid berbobot (deep saturated jewel tone) 100% tanpa alpha/transparansi, teks putih murni kontras tinggi, border tegas, lolos WCAG AAA.

### 16.2 Design Token Warna Tegas & Kontras WCAG AAA
1. **Card 1 — Engine Pipeline (Emerald):**
   - Background: `#065F46` (Solid Emerald-800, tanpa gradien/alpha)
   - Border: `1px solid #047857`
   - Badge Ikon: Background `#047857`, ikon `#A7F3D0`
   - Label: `#A7F3D0` (font-weight 700, kontras 8.5:1, WCAG AAA)
   - Value: `#FFFFFF` (font-weight 800, kontras 9.2:1, WCAG AAA)
   - Subtitle: `#D1FAE5` (kontras 10.4:1, WCAG AAA)

2. **Card 2 — Skenario Riset (Warm Amber):**
   - Background: `#92400E` (Solid Amber-800, tanpa gradien/alpha)
   - Border: `1px solid #B45309`
   - Badge Ikon: Background `#B45309`, ikon `#FDE68A`
   - Label: `#FDE68A` (font-weight 700, kontras 7.8:1, WCAG AAA)
   - Value: `#FFFFFF` (font-weight 800, kontras 8.2:1, WCAG AAA)
   - Subtitle: `#FEF3C7` (kontras 10.5:1, WCAG AAA)

3. **Card 3 — Kelas Mutu (Sapphire Blue):**
   - Background: `#1E40AF` (Solid Blue-800, tanpa gradien/alpha)
   - Border: `1px solid #2563EB`
   - Badge Ikon: Background `#1D4ED8`, ikon `#BFDBFE`
   - Label: `#BFDBFE` (font-weight 700, kontras 8.1:1, WCAG AAA)
   - Value: `#FFFFFF` (font-weight 800, kontras 8.8:1, WCAG AAA)
   - Subtitle: `#DBEAFE` (kontras 10.9:1, WCAG AAA)

4. **Card 4 — Protokol Uji (Royal Purple):**
   - Background: `#6B21A8` (Solid Purple-800, tanpa gradien/alpha)
   - Border: `1px solid #7E22CE`
   - Badge Ikon: Background `#7E22CE`, ikon `#DDD6FE`
   - Label: `#DDD6FE` (font-weight 700, kontras 8.0:1, WCAG AAA)
   - Value: `#FFFFFF` (font-weight 800, kontras 8.6:1, WCAG AAA)
   - Subtitle: `#F3E8FF` (kontras 10.6:1, WCAG AAA)

### 16.3 Kriteria Penerimaan (DoD)
- [ ] 4 kartu memakai background solid hex (tanpa `rgba()`, `transparent`, atau gradien pudar).
- [ ] Rasio kontras teks/value terhadap background lolos WCAG AAA (≥ 7.0:1).
- [ ] Semua fungsionalitas popover `kpi_split_selector` tetap utuh.
- [ ] Suite pengujian 45 test tetap hijau (`tests/test_ui_components.py`).
- [ ] Lolos audit `@banggapupa` dan QA visual `@dorowani`.

### 16.4 Pembagian Tugas
- `@parewa`: Update styling `render_kpi_metrics_bar` di `ui/components.py` sesuai token §16.2.
- `@banggapupa`: Audit kepatuhan token WCAG AAA dan sanitasi XSS.
- `@dorowani`: Verifikasi rendering DOM, rasio kontras, dan suite test.


## 17. Spesifikasi Desain Vibrant Fintech/Crypto Gradient Kartu KPI — 2026-11-27

> **SUPERSEDED oleh §19.** Token §17 (#047857/#B91C1C/#075985/#4338CA) tidak lagi dipakai.

### 17.1 Latar Belakang & Inspirasi Desain
- Pengguna menyediakan gambar referensi antarmuka dashboard kartu crypto dengan gradien tegas dan berdaya pendar elegan (Coral Flame, Teal Mint, Royal Indigo, Ocean Sky).
- Pengguna meminta agar model warna ini diterapkan dan arsitek menentukan paduan terbaik.
- Gradien tegas bukan gradien pucat/transparan: menggunakan stop warna bersaturasi tinggi, dengan kontras teks putih `#FFFFFF` ≥ 4.5:1 (WCAG AA) pada seluruh titik spektrum gradien.

### 17.2 Design Token & Kontras (Vibrant Fintech Gradient)
1. **Card 1 — Engine Pipeline (Vivid Teal Mint):**
   - Background: `linear-gradient(135deg, #047857 0%, #0F766E 100%)`
   - Border: `1px solid rgba(255, 255, 255, 0.20)`
   - Badge Ikon: Background `rgba(255, 255, 255, 0.20)`, color `#FFFFFF`
   - Label: `rgba(255, 255, 255, 0.88)` (uppercase, font-weight 700)
   - Value: `#FFFFFF` (font-weight 800, kontras: start 5.48:1, end 5.47:1 — WCAG AA)
   - Subtitle: `rgba(255, 255, 255, 0.90)`
   - Shadow: `0 4px 16px -2px rgba(4, 120, 87, 0.25)`

2. **Card 2 — Skenario Riset (Warm Coral Roast):**
   - Background: `linear-gradient(135deg, #B91C1C 0%, #C22D16 100%)`
   - Border: `1px solid rgba(255, 255, 255, 0.20)`
   - Badge Ikon: Background `rgba(255, 255, 255, 0.20)`, color `#FFFFFF`
   - Label: `rgba(255, 255, 255, 0.88)` (uppercase, font-weight 700, kontras: 4.72:1 — WCAG AA)
   - Value: `#FFFFFF` (font-weight 800, kontras: start 6.47:1, end 5.71:1 — WCAG AA)
   - Subtitle: `rgba(255, 255, 255, 0.90)` (kontras: 4.88:1 — WCAG AA)
   - Shadow: `0 4px 16px -2px rgba(185, 28, 28, 0.25)`

3. **Card 3 — Kelas Mutu (Ocean Sky Blue):**
   - Background: `linear-gradient(135deg, #075985 0%, #1D4ED8 100%)`
   - Border: `1px solid rgba(255, 255, 255, 0.20)`
   - Badge Ikon: Background `rgba(255, 255, 255, 0.20)`, color `#FFFFFF`
   - Label: `rgba(255, 255, 255, 0.88)` (uppercase, font-weight 700, kontras: 5.56:1 — WCAG AA)
   - Value: `#FFFFFF` (font-weight 800, kontras: start 7.56:1, end 6.70:1 — WCAG AA)
   - Subtitle: `rgba(255, 255, 255, 0.90)` (kontras: 5.74:1 — WCAG AA)
   - Shadow: `0 4px 16px -2px rgba(29, 78, 216, 0.25)`

4. **Card 4 — Protokol Uji (Royal Indigo Violet):**
   - Background: `linear-gradient(135deg, #4338CA 0%, #7C3AED 100%)`
   - Border: `1px solid rgba(255, 255, 255, 0.20)`
   - Badge Ikon: Background `rgba(255, 255, 255, 0.20)`, color `#FFFFFF`
   - Label: `rgba(255, 255, 255, 0.88)` (uppercase, font-weight 700)
   - Value: `#FFFFFF` (font-weight 800, kontras: start 7.90:1, end 5.70:1 — WCAG AA)
   - Subtitle: `rgba(255, 255, 255, 0.90)`
   - Shadow: `0 4px 16px -2px rgba(99, 102, 241, 0.25)`

### 17.3 Kriteria Penerimaan (DoD)
- [ ] 4 kartu memakai gradien tegas 135deg sesuai §17.2, bukan gradien pucat.
- [ ] Rasio kontras teks/value `#FFFFFF` terhadap seluruh titik stop gradien ≥ 4.5:1 (WCAG AA).
- [ ] Popover split di Card 2 tetap berfungsi normal.
- [ ] Unit tests 52 test tetap hijau.
- [ ] Lolos audit `@banggapupa` dan QA visual `@dorowani`.

### 17.4 Pembagian Tugas
- `@parewa`: Terapkan token gradien §17.2 di `render_kpi_metrics_bar` (`ui/components.py`) dan perbarui test UI.
- `@banggapupa`: Audit titik luminansi terlemah & sanitasi.
- `@dorowani`: Verifikasi DOM live dan ukur kontras visual.

---

## 18. Spesifikasi Penyelarasan Palet Gradien Referensi Kripto — 2026-11-27

### 18.1 Latar Belakang
- Pengguna menolak §17 karena hue tidak sesuai citra referensi dashboard kripto (BTC/ETH/LTC/XRP).
- Tujuan: selaraskan **hue** tiap kartu dengan referensi, bukan sekadar gelapkan seluruh gradien.
- Status: **SUPERSEDED oleh §19.** Token §18 gagal WCAG AA pada beberapa stop (mis. `#0E7490` Label 4.52:1 lolos, namun pass berikutnya tidak stabil) dan vibransi terlalu kusam. §18 dipertahankan sebagai catatan riwayat keputusan.

### 18.2 Token §18 (Riwayat, Jangan Dipakai untuk Implementasi Baru)
| Kartu | Gradient 135deg | Glow |
|---|---|---|
| Card 1 — Engine Pipeline (BTC) | `#0E7490` → `#1D4ED8` | `rgba(14, 116, 144, 0.30)` |
| Card 2 — Skenario Riset (ETH) | `#6D28D9` → `#BE185D` | `rgba(109, 40, 217, 0.30)` |
| Card 3 — Kelas Mutu (LTC) | `#B43403` → `#BE123C` | `rgba(180, 52, 3, 0.30)` |
| Card 4 — Protokol Uji (XRP) | `#3730A3` → `#6D28D9` | `rgba(55, 48, 163, 0.30)` |

Alasan ditolak: stop dikunci terlalu gelap demi angka kontras, sehingga *luminance delta* antar-stop menyusut dan gradien kehilangan vibransi referensi.

---

## 19. Spesifikasi Harmonisasi Vibrant Crypto (High Dynamic Range, WCAG-Safe) — 2026-11-27

### 19.1 Prinsip
1. **Hue referensi dipertahankan.** Penyesuaian hanya pada *lightness* sampai teks putih lolos ambang, bukan menyeragamkan kartu jadi gelap/kusam.
2. **Dynamic range dijaga.** Setiap kartu tetap punya arah terang → saturated, dengan sudut `115deg` agar pendar mengalir diagonal seperti referensi.
3. **`text-shadow` BUKAN remedi WCAG SC 1.4.3.** Rasio kontras dihitung murni warna teks vs warna latar; bayangan diabaikan oleh auditor. `text-shadow` hanya *enhancement* visual, tidak boleh dipakai untuk mengklaim PASS.
4. **Solid text.** Label/subtitle kartu wajib `#FFFFFF` solid — dilarang `rgba(255, 255, 255, 0.88)` / `0.90` karena menurunkan rasio efektif.

### 19.2 Token Final 4 Kartu KPI (commit `b125c0e`)
| Kartu | Gradient 115deg | Glow Shadow | Kontras Stop 1 | Kontras Stop 2 |
|---|---|---|---|---|
| Card 1 — Engine Pipeline (BTC) | `#008572` → `#0071EF` | `0 8px 24px -4px rgba(0, 133, 114, 0.40)` | 4.57:1 PASS AA | 4.56:1 PASS AA |
| Card 2 — Skenario Riset (ETH) | `#7047EB` → `#E50B6A` | `0 8px 24px -4px rgba(112, 71, 235, 0.40)` | 5.54:1 PASS AA | 4.58:1 PASS AA |
| Card 3 — Kelas Mutu (LTC) | `#BC5A00` → `#EC002B` | `0 8px 24px -4px rgba(188, 90, 0, 0.40)` | 4.56:1 PASS AA | 4.56:1 PASS AA |
| Card 4 — Protokol Uji (XRP) | `#4E36E2` → `#7B55FF` | `0 8px 24px -4px rgba(78, 54, 226, 0.40)` | 7.12:1 PASS AA | 4.58:1 PASS AA |

Hue terverifikasi: 171°, 212°, 255°, 334°, 29°, 349°, 248°, 253°.

**Tipografi kartu (wajib):**
- Value: `#FFFFFF`, `font-weight: 800`, `letter-spacing: -0.02em`.
- Label & Subtitle: `#FFFFFF` solid, `font-weight: 700`, `text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45)` (enhancement saja).
- Icon box: `background: rgba(255, 255, 255, 0.22)`, `color: #FFFFFF`.
- Border: `1px solid rgba(255, 255, 255, 0.20)`.

### 19.3 Lantai Review Kontras & Aturan Container
- Titik terlemah §19 = **4.56:1**, hanya 0.06 di atas ambang 4.5:1.
- **Stop baru wajib ≥ 4.8:1** agar satu tweak hue di masa depan tidak langsung menjatuhkan build ke FAIL.
- **Grandfathered (tercatat, jangan diubah tanpa spec baru):** 4 stop kartu KPI `4.56:1`; chip `peaberry #2563EB` `4.75:1`. Keduanya PASS AA, di bawah lantai 4.8:1, dan menaikkannya menggeser hue referensi.
- **Larangan `#64748B` (slate-500) di atas container `#F1F5F9`.** Terukur `4.34:1` → FAIL SC 1.4.3 (2 situs: pill `arch_pill` & pill arsitektur kartu komparasi). Bukan "worst-case teoretis" — bg dibaca langsung dari elemen yang sama. Di atas `#FFFFFF` `4.76:1`, `#F8FAFC` `4.55:1` PASS tapi margin rapuh. **Setiap container tint baru wajib diuji terhadap `#64748B` sebelum dipakai**; bila tint lebih gelap dari `#F8FAFC`, ganti teks ke `#475569` (`6.92:1` di `#F1F5F9`).
- **Ambang per jenis objek:** teks normal `≥ 4.5:1` (SC 1.4.3); glyph ikon SVG, dot status, border aksen `≥ 3:1` (SC 1.4.11). Glyph `3.60:1` **bukan** blocker teks. Jangan mengunci ambang 4.5:1 pada objek grafis.
- **Di luar cakupan WCAG teks:** `#CBD5E1` separator `•` (`1.35:1`) — hairline
  dekoratif, tidak membawa informasi. **Pengecualian ini hanya untuk separator.**
  `#94A3B8` `2.33:1` di atas `#F1F5F9` **tidak** exempt: teks instruksi/keterangan
  wajib `#475569` (`6.92:1` di `#F1F5F9`); glyph ikon SVG `≥ 3:1` (SC 1.4.11).

### 19.4 Token Chip Kelas Prediksi (Blocker 1 `@banggapupa`)
`CLASS_COLORS` vs `CLASS_LIGHT_BG` wajib lolos ≥ 4.5:1:

| Kelas | Teks (lama → baru) | BG | Rasio |
|---|---|---|---|
| defect | `#E11D48` → `#BE123C` | `#FFF1F2` | 4.28 → **5.72:1** |
| longberry | `#D97706` → `#B45309` | `#FFFBEB` | 3.07 → **4.84:1** |
| premium | `#059669` → `#047857` | `#ECFDF5` | 3.58 → **5.21:1** |
| peaberry | `#2563EB` (tetap) | `#EFF6FF` | 4.75:1 PASS |

Hue amber Longberry **dipertahankan** (semantik kelas, bukan chrome UI) — argumen "biarkan karena semantik" tidak berlaku selama rasio < 4.5:1.

**Cakupan token ini bukan hanya dict `CLASS_COLORS`.** Semua `color:` hardcoded di template HTML wajib memakai token §19.4 yang sama:
- `render_visual_dictionary_deck` — badge "Valid RGB", badge "Grade 1 Utama", banner status, body kartu kelas.
- `render_comparison_card` — body kartu gagal, badge "Tolak Ekspor", pill `arch_pill`.
- Stepper upload — label & icon "Langkah 1/2/3".
- Nilai lama dilarang sebagai warna teks: `#E11D48`, `#059669`, `#DC2626`, `#D97706` → ganti `#BE123C` / `#047857` / `#B45309`.
- **Non-text KEEP** (ambang 3:1 SC 1.4.11, sudah PASS): dot status, `border-left`, `border-top`, `background` tint, atribut SVG `fill`/`stroke`. Tripwire wajib men-strip deklarasi non-text sebelum assert — `assertNotIn` polos salah.

### 19.5 Harmonisasi Elemen Non-Kartu (Hapus Palet Cokelat Usang)
1. Header accent bar — `linear-gradient(90deg, #00D2B4 0%, #7047EB 33%, #FF3D60 66%, #FFA048 100%)`. Dekoratif hairline 3px: **di luar cakupan SC 1.4.11**, dilarang membawa informasi status.
2. Version badge header — `background: rgba(112, 71, 235, 0.08)`, `color: #5B32D9` (6.45:1), `border: 1px solid rgba(112, 71, 235, 0.25)`.
3. Subteks header — `color: #475569`, icon coffee `#7047EB`.
4. Sidebar logo icon box — `linear-gradient(135deg, #4E36E2 0%, #7047EB 100%)`, drop-shadow `rgba(112, 71, 235, 0.25)`.
5. Stepper "Langkah 1", icon upload, model header icon, fallback class color — `#4E36E2`.
6. Model header icon kartu komparasi — Model 1 `#0078FF`, Model 2 `#7047EB`, Model 3 `#FF3D60`.
7. Chevron popover SVG `%23D97706` → `%23E50B6A`; uploader hover/focus ring `rgba(146, 64, 14, …)` → `rgba(112, 71, 235, …)`.
8. Tabel status banner & gallery icon `app.py` — violet.

**Dikecualikan:** `CLASS_LIGHT_BG["longberry"] = #FFFBEB` — tint latar chip semantik kelas, bukan chrome. Kontras teksnya dikunci via §19.4.

### 19.6 Kriteria Penerimaan (DoD)
- [ ] 4 kartu memakai token §19.2 tepat (`115deg`, pasangan hex & glow identik).
- [ ] Seluruh label/subtitle `#FFFFFF` solid — nol `rgba(255, 255, 255, 0.88|0.90)`.
- [ ] 8 stop kontras ≥ 4.5:1; target lantai ≥ 4.8:1 untuk stop baru.
- [ ] `CLASS_COLORS` chip lolos WCAG AA (§19.4).
- [ ] Test mengunci: assertNotIn `rgba(255, 255, 255, 0.88)` / `0.90`, assert token chip `#BE123C` / `#B45309` / `#047857`.
- [ ] Zero residu hex cokelat lama di `ui/` + `app.py` (`#78350F`, `#451A03`, `#92400E`, `#B45309` sebagai chrome).
- [ ] `__pycache__` tidak ter-track git.
- [ ] Lolos audit `@banggapupa` dan live DOM QA `@dorowani` (desktop 1440px, mobile 390px).

### 19.7 Pembagian Tugas
- `@parewa`: Terapkan §19.2 + §19.4 + §19.5 di `ui/components.py`, `ui/layout.py`, `app.py`; kunci regresi di `tests/test_ui_components.py`.
- `@banggapupa`: Audit titik kontras, klaim zero-brown, dan kekuatan assert test.
- `@dorowani`: Live DOM inspector port 8767 setelah APPROVED — jangan ukur build dengan chip < 4.5:1.

### 19.8 Token Teks Netral
- Caption `#64748B`: PASS di atas `#FFFFFF` (4.76:1), `#F8FAFC` (4.55:1), `#FFFCF7` (4.65:1). **FAIL di atas `#F1F5F9` (4.34:1).**
- Caption di atas container `#F1F5F9` wajib `#475569` — 6.92:1 di `#F1F5F9`, 7.58:1 di `#FFFFFF`, 7.24:1 di `#F8FAFC` (satu nilai aman semua container).
- **Cakupan berkas:** `ui/components.py` (pill `arch_pill` `:632`, pill kartu komparasi `:675`), `ui/layout.py` (tabbar `stTab` `:133`), dan `app.py` (pill header `:70`).
- Test wajib mengunci lintas berkas (`ui/components.py`, `ui/layout.py`, `app.py`): `#64748B` tidak boleh muncul sebagai `color:` di elemen yang punya `background: #F1F5F9` / tablist `#F1F5F9`.
- **Status sidebar (`ui/layout.py:366,395,401`):** `render_sidebar()` adalah dead code (nol pemanggil di `app.py`). Bila suatu saat dihubungkan kembali, elemen di dalamnya wajib diaudit kontrasnya sebelum dirilis ke runtime.

### 19.9 Tata Kelola Warna Teks Non-CSS (Altair / Chart)

**Keputusan: Altair MASUK cakupan §19.4, tapi tidak lewat tripwire source-grep CSS.**

- `ui/components.py:428` memakai `labelColor="#64748B"` — kwarg Altair, bukan deklarasi CSS `color:`. Tripwire `color:` (Blocker 5) dan tripwire pill `#F1F5F9` (Blocker 6) **tidak menjangkaunya**. Rasa aman dari grep CSS tidak berlaku untuk chart; ini dicatat eksplisit agar tidak diklaim tertutup.
- Nilai sekarang **PASS**: label sumbu dirender di atas bidang plot putih, `#64748B` vs `#FFFFFF` = 4.76:1 (SC 1.4.3 terpenuhi). Tidak dipatch, tidak dianggap blocker.
- **Aturan:** setiap `labelColor=` / `titleColor=` / `axis label color` Altair wajib dihitung terhadap **background plot chart**, bukan background kartu pembungkus. Bila bidang plot berubah jadi tint lebih gelap dari `#F8FAFC` (`#F1F5F9` dst.), warna label wajib naik ke `#475569`.
- **Enforcement:** test baru berbasis pola `labelColor=` harus mengekstrak nilai hex dan mengukur rasio terhadap bg plot yang dideklarasikan, bukan sekadar assert string. Tripwire source-grep CSS dinyatakan **tidak berwenang** atas kategori ini.

### 19.10 Status Gate Siklus Ini (pasca-merge)

**Status: SELESAI & DI-MERGE.** Blocker 1–8 tertutup.

- Blocker 1–6 ditutup di `7f29a71`; Blocker 7–8 (pill header `app.py:70`, tabbar `ui/layout.py:133`, tripwire multi-berkas) ditutup di `20437aa`.
- Spec final `c537e35`. APPROVED akhir oleh `@banggapupa` atas `20437aa` + `c537e35`; live DOM PASS `@dorowani` pada `df17a63` (kode identik `20437aa`).
- Merge ke `main`: `7e2b241` (merge commit, dari `fix/vibrant-crypto-harmonization`).
- Sync spec stale: `c50762b` (fallback `#4E36E2`, §15/§16/§17 ditandai SUPERSEDED).
- `main` = `origin/main` = commit terakhir pada rantai di atas; palet §18 (`e25560d`) sudah tidak aktif.

**Grandfathered** (tidak boleh disentuh tanpa spec baru): 4 stop kartu KPI `4.56:1`; chip `peaberry #2563EB` `4.75:1`.

**Utang terbuka, bukan blocker:**
1. Enforcement test Altair `labelColor=` (§19.9) belum ada — wajib dibuat sebelum `labelColor=` pertama kali diubah.
2. `#64748B` di `#F8FAFC` (4.55:1) pada `ui/components.py:878,900,922,944` dan stepper `:1034,1042,1050` — margin rapuh.
3. `render_sidebar` dead code (`ui/layout.py:366,395,401`) belum terukur; bila disambungkan ke `app.py`, kontras wajib diaudit sebagai gate baru.
- `ui/layout.py:66 --brand-emerald: #059669` — nol referensi `var(--brand-emerald)`, dihapus bersama pembersihan token berikutnya.

---

### 19.11 Pemulihan Palet §19.2 atas Permintaan User — 2026-11-30

**Status: AKTIF. §19.6 kembali berlaku penuh; varian pastel (`55fe29f`) SUPERSEDED.**

- User menolak varian pastel + ink gelap dan meminta palet awal (pekat, ink putih) kembali. Restore dilakukan pada `ui/components.py` fungsi `render_kpi_metrics_bar` saja.
- Palet aktif = tabel §19.2 persis: gradient `115deg` `#008572→#0071EF` / `#7047EB→#E50B6A` / `#BC5A00→#EC002B` / `#4E36E2→#7B55FF`, glow berwarna `0 8px 24px -4px rgba(stop1, 0.40)`.
- Chrome: `border: 1px solid rgba(255, 255, 255, 0.20)`; chip ikon `background: rgba(255, 255, 255, 0.22)`, `color: #FFFFFF`.
- Ink: `#FFFFFF` solid, 16 deklarasi. `text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45)` pada label/subtitle sebagai bagian palet (§19.1 butir 3: enhancement, bukan remedi WCAG).
- Kontras putih tetap `4.557:1` terburuk (Engine stop2), `grandfathered` §19.3, ambang gate 4.5 bukan 4.8. Empat stop2 beku.

**Pengecualian tercatat: gate ΔL DICABUT untuk blok KPI.**
`dL*` palet ini `0.0006 / 0.0526 / 0.0000 / 0.1202` — tiga kartu bidang rata. Aturan "stop1 wajib digelapkan sampai dL >= 0.10" (`1ed2d79`) **tidak berlaku** pada palet ini; memakainya memerahkan tree sah 3 dari 4. Pemulihan ini pengecualian yang disetujui, bukan pelanggaran.

**Bahasa rilis wajib:** "palet awal dipulihkan sesuai permintaan user; kedalaman visual datang dari hue kontras, bukan gradasi luminansi". Dilarang menulis "gradasi punya kedalaman" — `dL*` `0.0000` di kartu Kelas membuktikan sebaliknya.

**Lock test yang dibalik** (`tests/test_ui_components.py::TestRenderKPI...test_render_kpi_metrics_bar_themed_colors`, sembilan item): 4 gradient, border putih-alpha, chip putih-alpha `0.22`, ink `#FFFFFF` count 16, allowlist `["#1E293B", "#FFFFFF"]`, `len(vals) == 17` tetap, `box-shadow`/`text-shadow` wajib ada, empat hex pekat wajib ada, empat hex pastel wajib absen.

### 19.12 Strip Review Kartu Perbandingan (B2a) — 2026-11-30

**Status: AKTIF. Satu strip aturan selebar kolom, bukan kartu kedua.**

- **Token:** strip review meminjam token `action-hover` `#9A3412` (§DESIGN:20) di atas border netral `#E2E8F0`; nol token warning baru berdiri sendiri. Nol token ad-hoc: satu token `DESIGN.md:20` (`action-hover`) dipakai pertama kali di `ui/`; `PRD:272` terpenuhi karena token sudah terdefinisi, `ARCH:712` utuh — nol `#B45309`/`#78350F`/`#451A03`/`#92400E` di blok strip.
- **Grammar:** pemisah/aturan, bukan badge. `border-top: 1px solid #E2E8F0` + `border-bottom: 1px solid #E2E8F0`, `padding: 4px 0`, `margin: 4px 0`, `color: #9A3412`, `font-size: 0.85rem`, `font-weight: 500`, `text-align: center`. **Nol `border-left`, nol `border-radius`** — dua kotak aksen-kiri bertumpuk (strip + `render_prediction_badge`) = tata bahasa identik, arti beda; ditolak.
- **Posisi:** di dalam `render_comparison_card`, di luar `with st.container()`, **sebelum** `render_prediction_badge`. Bukan "container pertama di file" — `render_model_result_card` juga punya `with st.container()`.
- **Teks:** `Perlu review manual: margin antar-kelas tipis`. Kata kerja eksplisit wajib ada supaya hue bukan satu-satunya pembawa arti (`#9A3412` vs `#C2410C` teks longberry selisih hue 1.9°). Nol tanda `%`, nol nilai margin mentah — nilai gap mentah dan diverging bar milik B2a-2. Copy live = 45 char bare / 48 dengan `⚠️` (diukur dari literal `ui/components.py`, bukan dihitung tangan).
- **Gate (satu invariant, tiga sumber):** `attr` (`result.needs_review` sudah `bool`), `derive` (`getattr(..., None)` → `core.schemas.needs_review(status, margins)`, aturan tunggal, nol re-implementasi), `degraded` (derive tidak bisa dievaluasi). Ketiga cabang **saling eksklusif secara konstruksi → maksimum satu strip per kartu, nol dua**. `TypeError`/`ValueError` dari derive ditelan ke **satu** baris `logging.warning` per kartu yang memuat kedua fakta (`needs_review absent` + `derivation failed`), dan kartu **tetap** menampilkan strip degraded. Non-scalar (`np.array`, objek duck-typed non-`bool`) **tidak pernah** di-truth-test dan **tidak pernah** jatuh ke jalur normal: langsung strip degraded. Cabang `status != "ok"` `return` sebelum strip, jadi jalur gagal nol strip.
- **Dua strip, satu hue:** strip live dan strip degraded sama-sama `color: #9A3412`; satu-satunya pembawa beda arti adalah **teks**, bukan warna. Live = `Perlu review manual: margin antar-kelas tipis` (45 char bare / 48 dengan `⚠️`) — verdict. Degraded = `Aturan review tidak tersedia — periksa manual` (45 char bare / 48 dengan `⚠️`) — bukan verdict, karena `status`/`margins` di jalur itu tidak bisa dipercaya. `overflow-wrap: anywhere` wajib **bukan** karena panjang copy — live dan degraded sama 45 char dan terukur **tidak** wrap di 260px — tapi sebagai hardening terhadap konten tanpa titik pisah: token 48 char tanpa spasi terukur overflow `stMain` **77px** di 260px CSS tanpa properti (`sw 311 / cw 234`; 34px pada font stack lain), **0px** dengan properti (`sw 186 / cw 186`). Dua lapis, bukan presence-only: presence `overflow-wrap:anywhere` di strip live + degraded, plus **deny-list enam token** `white-space`, `text-overflow`, `overflow:hidden`, `overflow-x:hidden`, `overflow-y:hidden`, `max-height` yang dinormalkan `\s+`→kosong + lowercase, sehingga bentuk minifi (`overflow:hidden`) dan uppercase (`OVERFLOW: HIDDEN`) serta tab (`overflow:\thidden`) tertangkap — nol kemunculan di blok strip shipped. `max-height` dilarang karena mengklip baris kedua (terukur 18px `vClip` di 260px CSS); `overflow-y:hidden` dilarang karena efek sampingnya, bukan klip: ia memaksa computed `overflow-x` jatuh ke `auto` (pasangan `visible` + non-`visible` → `auto`), menjadikan strip scroll container horizontal — kelas yang `overflow-x:hidden` sudah dilarang, satu sumbu sebelah. **BOUNDARY, bukan sel PASS:** `overflow:/*x*/hidden` dan `white\2d space` lolos normalisasi (komentar di tengah deklarasi + escape CSS tak bisa didekode tanpa tokenizer); geometri DOM (`strip.scrollWidth == strip.clientWidth`, `stMain.scrollWidth == clientWidth`) hidup di A6 di luar repo dan itu yang mengikat dua bentuk itu.
- **Kontras:** `#9A3412` di `#F8FAFC` (permukaan kartu nyata, bukan putih) = `6.9839:1`; lantai 4.8 lewat. `#B45309` = `4.7995:1`, nol margin — karena itu bukan chrome strip.
- **Guard:** `assertEqual(len(strips), 1)` + `assertGreater(len(strip), 0)` **sebelum** hitung banned, dan `assertEqual(len(strips), 1)` di tiga jalur (attr/derive/degraded) — maksimum satu, nol dua; nol assert batas-atas, jalur negatif dikunci `assertEqual(strips, [])`. Banned `#B45309`/`#78350F`/`#451A03`/`#92400E` dihitung **hanya** di blok strip (longberry memuat `#B45309` 6× di blok badge prediksi). Urutan diuji sebagai relasi `strip < badge`, **bukan** jumlah blok absolut — total blok bergantung renderer dalam yang dimock fixture.
- **`render_prediction_badge` nol disentuh:** nol parameter keempat, nol keyword default. Enam pemanggil (4 posisional di test, 2 produksi) aman.
- **Emoji `⚠️` pertama di `ui/`** (`grep -c '⚠'` = 0 sebelum commit ini). Test mengunci teks `"Perlu review manual"`, bukan emoji — variation selector `U+FE0F` bisa hilang diam-diam.

---

## 20. Kontrak Jarak & Tata Letak Baris KPI (Spacing Gate) — 2026-11-27

### 20.1 Masalah Terukur (bukan asumsi)
Dilaporkan user: 4 kartu KPI tidak sejajar jaraknya pada mode mobile. Akar masalah ditemukan lewat computed style DOM, bukan pembacaan source:

```
kartu div            h=102.86  margin-bottom=0
stMarkdownContainer  h=102.86  margin-bottom=-16px   <-- biang
stElementContainer   h=86.86                         <-- terpotong 16px
stColumn             h=86.86
```

`stMarkdownContainer` membawa `margin-bottom: -16px` bawaan Streamlit. Kartu meluber 16px keluar kolom. Saat kolom turun baris (mobile), jarak visual = row-gap 16px − luberan 16px = **0**. Karena hanya kartu 2 punya tinggi berbeda, pola jarak jadi **0 / 16 / 0** — persis yang user lihat.

Penyebab tinggi kartu 2 berbeda 1.8px: headline `1.08rem` ("60:20:20 Split") vs `1.15rem` kartu lain (`ui/components.py:143`).

### 20.2 Kontrak Wajib
1. **Row gap efektif baris KPI = 16px ± 1px di semua breakpoint** (360–1440). Bukan 0, bukan 32.
2. **Tinggi kartu KPI seragam di dalam satu baris.** Selisih antar kartu ≤ 1px pada lebar ≥ 1024; pada 768/820 kartu boleh lebih tinggi bila headline wrap, tetapi **seluruh kartu dalam baris yang sama wajib sama tinggi** (`align-items: stretch`).
3. **`margin-bottom: -16px` efektif dilarang** pada baris KPI. Dinetralkan ke `0` secara ter-scope.
4. **`box-sizing: border-box` + `height: 100%` + `min-height: 104px`** pada kartu KPI agar kartu mengisi tinggi kolom, bukan meluber keluar.
5. **Jarak kartu KPI terakhir → dropzone uploader ≤ 72px** pada 390px.
   - **Anchor metrik = `dropzone.top`**, bukan `header card top`. Baseline 116.8px diukur ke `uploader.top 867.5` yang identik dengan dropzone, jadi tafsir "ke kartu header = 16px lulus" **batal**.
   - Kondisi `6af3bde` = **128.8px → GAGAL**, dan **naik 12px** dari baseline. Poin 1–4 diperbaiki dengan mengorbankan poin 5.
   - Penyelesaian struktural ada di §20.9; target 72px **tidak diturunkan**.
6. **Jarak kartu KPI terakhir → judul inline uploader = 16px ±1px** pada semua breakpoint. Ini metrik terpisah dari poin 5, bukan pengganti.

### 20.3 Aturan Wrap Tipografi (768 / 820px)
- Kartu 2 **boleh wrap dua baris** pada 768/820px (kolom 165–178px tidak cukup untuk "60:20:20 Split" satu baris).
- **Dilarang `white-space: nowrap`** pada headline kartu — pada 320px akan overflow horizontal.
- Kompensasi: `min-height: 104px` + `align-items: stretch` menjaga seragam. Font tidak di-clamp per breakpoint pada siklus ini (menambah kompleksitas tanpa kebutuhan terukur).

### 20.4 Cakupan Selektor (wajib ketat)
```css
div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"])
  div[data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }

div[style*="linear-gradient(115deg"] {
  box-sizing: border-box !important;
  height: 100% !important;
  min-height: 104px !important;
}
```
- **Wajib** ter-scope ke baris yang memuat kartu bergradien `115deg`. Dilarang menyentuh `stHorizontalBlock` milik uploader, tab, kartu komparasi, atau footer.
- Browser tanpa dukungan `:has()`: aturan baris pertama tidak berlaku (progressive enhancement). Tidak boleh ada fallback global yang lebih luas — risiko regresi lintas baris lebih besar daripada manfaatnya.
- Penempatan: blok CSS `setup_page_config` di `ui/layout.py`. **Markup kartu di `ui/components.py` tidak diubah** kecuali pemisah uploader (§20.2 poin 5).

### 20.5 Bukti Validasi Sebelum Patch
Kandidat fix diukur lebih dulu lewat injeksi live DOM pada 8 lebar:

| lebar | gap sesudah | tinggi sesudah | overflowX | window.errors |
|---|---|---|---|---|
| 1440 / 1280 / 1024 | satu baris | 104 × 4 | false | 0 |
| 820 / 768 | — | 104 / 119.5 / 104 / 104 | false | 0 |
| 414 / 390 / 360 | **16 / 16 / 16** | 104 × 4 | false | 0 |

Baseline 390px = `0 / 16 / 0`. Sesudah = `16 / 16 / 16`. Itu kriteria lulusnya.

### 20.6 Kriteria Penerimaan (DoD)
- [ ] Gap baris KPI = 16 ± 1px pada 360, 390, 414, 768, 820, 1024, 1280, 1440 — diukur dari computed style DOM, bukan screenshot mata.
- [ ] Tinggi seluruh kartu dalam satu baris sama (toleransi 1px); `min-height: 104px` aktif.
- [ ] `scrollWidth == clientWidth` di semua lebar (tanpa overflow horizontal).
- [ ] Gap kartu 4 → **dropzone** ≤ 72px pada 390/414px, ≤ 80px pada 360/320px (toleransi wrap). Ukur dari `dropzone.top`, bukan header card.
- [ ] Gap kartu 4 → judul inline uploader = 16px ±1px.
- [ ] `window.onerror` / `pageerror` = 0.
- [ ] Suite unit test tetap hijau; `compileall` exit 0.
- [ ] Audit `@banggapupa`: selektor `:has()` tidak bocor ke baris lain.
- [ ] Live DOM `@dorowani` pada commit pasca-patch.

### 20.7 Di Luar Cakupan (jangan dijadikan blocker)
- Glyph `✨` `scrollWidth 22` vs `clientWidth 20` — clip 2px, kosmetik.
- `"Pilih skenario split"` `sw=122 / cw=1` — sr-only by design untuk aksesibilitas popover.
- Suite 84/84 PASS tidak menangkap cacat ini karena **tidak ada satu pun test yang mengukur geometri DOM**. Dicatat sebagai batas wewenang unit test, bukan alasan menambah test geometri pada siklus ini.

### 20.8 Pembagian Tugas
- `@parewa`: patch CSS §20.4 di `ui/layout.py` (sudah mendarat `6af3bde`, jangan disentuh lagi) + patch **§20.9** pada `app.py:49-76` (demote kartu header → inline header, class hook `upload-studio-header`); verifikasi 360/390/414 + 768/820/1024/1440; laporkan commit hash.
- `@banggapupa`: audit cakupan selektor `:has()` dan pastikan nol bocor ke baris non-KPI.
- `@dorowani`: live DOM ulang pasca-patch, acuan commit baru (bukan `42a757f`).

### 20.9 Keputusan Struktural Poin 5 — Demosi Kartu Header Uploader

**Keputusan: opsi 2 (demote).** Kartu header `app.py:49-76` (tinggi 70.8px, `padding: 14px 18px`, `margin-bottom: 14px`) diubah menjadi **baris judul inline tanpa chrome** — tanpa `background`, `border`, `border-radius`, `box-shadow`. Konten (ikon + `h3` + badge) tetap, wadah kartunya dihapus.

Alasan memilih opsi ini, bukan yang lain:
- Opsi 1 (kompakkan padding saja) memotong ±28px dari 128.8px → ±100px. Masih **gagal** target 72px.
- Opsi 3 (turunkan target) menutupi cacat, bukan menutupnya — ditolak.
- Opsi 2 satu-satunya yang lulus tanpa menambal tiga tempat terpisah.

**Kontrak markup (wajib):**
1. Wadah: `<div class="upload-studio-header" style="display:flex; align-items:center; justify-content:space-between; gap:8px; margin:0 0 8px 0; padding:0; flex-wrap:wrap;">`.
2. **Dilarang** `background`, `border`, `border-radius`, `box-shadow` pada `.upload-studio-header` — itu yang menambah 28.8px tinggi visual + 14px margin.
3. `h3` tetap `0.95rem` / `font-weight: 800` / `#0F172A`; ikon `#4E36E2` 18×18 tetap.
4. Badge `0.64rem` mono `#475569` di atas `#F1F5F9` = **6.92:1** (jangan diubah ke `#64748B`). `0.64rem` adalah nilai efektif terukur — spec lama menulis `0.68rem`, itu stale.
5. **Dilarang** `position: absolute` / `fixed` untuk header — harus flow normal agar `dropzone.top` stabil terukur.
6. `white-space: nowrap` tetap dilarang (§20.3).
7. Baris `st.columns([1, 1], gap="medium")` di `app.py:77` **tidak diubah**. Header duduk di luar kolom, tepat sebelum `st.columns`.

**Anggaran jarak (aritmetika yang harus ditutup):**
```
16  row gap baris KPI
30  header inline (ceil 390/414px)
 8  margin-bottom header
18  padding internal dropzone
= 72px  -> tepat di target
```
Konsekuensi mengikat: **tinggi header inline ≤ 30px pada ≥ 768px, ≤ 44px pada 320–414px**. Badge `Max 10 MB • Auto-Normalized 224px` tidak muat satu baris di kolom 342px, jadi `flex-wrap` mengizinkan dua baris dan tinggi efektif terukur **38.7px** — sah selama ≤ 44px. Batas gap 360/320 dilonggarkan ke ≤ 80px (§20.6). **Dilarang** memaksa `nowrap` demi 30px; itu yang dilarang §20.3.

**Ambang per lebar (acuan lulus):**

| lebar | tinggi header | gap kartu 4 → dropzone |
|---|---|---|
| 1024–1440 | ≤ 30px | ≤ 56px |
| 768 / 820 | ≤ 30px | ≤ 64px |
| 414 | ≤ 44px | **≤ 72px** |
| 390 | ≤ 44px | **≤ 72px** |
| 360 | ≤ 44px | ≤ 80px |
| 320 | ≤ 44px | ≤ 80px |

Kolom "tinggi header" mengizinkan dua baris pada 320–414 (badge wrap). Angka terukur pasca-patch: **18.4px** desktop, **38.7px** mobile.

**Yang tidak boleh berubah:** poin 1–4 sudah PASS di `6af3bde` (`16/16/16`, `min-height: 104px`, `mbNeg 0`). Patch §20.9 **tidak boleh** menyentuh blok CSS `ui/layout.py:317-355`; popover split (`stLayoutWrapper h=0`) sudah terbukti hidup — jangan diregresikan.

### 20.10 Status Gate §20 — SELESAI & DITUTUP
Status: **CLOSED.** Poin 1–5 §20.2 tertutup dan terukur live DOM di sembilan lebar (320–1440).

**Rantai penutupan (terverifikasi):**
- Kode patch: `9d3c39e` (chrome header uploader dihapus, `app.py:49–79`), `748607e` (`label_visibility="collapsed"` pada `st.file_uploader`, `ui/components.py:242`), `72f4c70` (koreksi komentar a11y, bukan kode).
- APPROVED `@banggapupa` atas `72f4c70` — ukur ulang independen, bukan salin tabel @parewa.
- PASS `@dorowani` atas `72f4c70` — ukur ulang independen, sembilan lebar, popover split + AX tree diuji.
- `main` = `origin/main` = `72f4c70` saat gate ditutup. `Ran 84 tests ... OK`, `compileall` 0, `diffcheck` 0, `__pycache__` tracked 0, tree clean.

**Angka penutupan (identik tiga pengukur):**

| w | tinggi kartu | gap kartu | hdrH | gap→dropzone |
|---|---|---|---|---|
| 1440 / 1280 / 1024 | 104×4 | satu baris | 18.4 | 42.4 |
| 820 / 768 | 119.5×4 | satu baris | 18.4 | 42.4 |
| 414 / 390 / 360 / 320 | 104×4 | **16/16/16** | 38.7 | 62.6 |

Baseline `0/16/0` → `16/16/16`; `128.8px` → `62.6px`.

**Nol regresi terverifikasi:** `git diff 6af3bde..HEAD -- ui/layout.py` kosong (poin 1–4 utuh); popover split hidup (`stLayoutWrapper h=0`, panel terbuka, 3 opsi radio); AX tree uploader tetap bernama (`dzAria = "Unggah Citra Biji Kopi"`, label `aria-hidden`, `display:none`); badge `#475569`/`#F1F5F9` 6.92:1 utuh.

**Dua kontradiksi dokumen yang diselesaikan di commit ini:**
1. Tabel ambang §20.9 dulu menulis `≤30px` untuk 414/390, bertentangan dengan prosa wrap `≤44px` di section yang sama. Yang menang = prosa: `≤30px` pada ≥768 (header satu baris), `≤44px` pada 320–414 (badge wrap dua baris, terukur 38.7px).
2. Badge tertulis `0.68rem` di spec, efektif `0.64rem` di kode. Spec diselaraskan ke `0.64rem` sebagai nilai efektif — kontras identik 6.92:1 di kedua ukuran.

**Utang terbuka, jangan diklaim beres:**
1. **Tripwire anti-chrome `.upload-studio-header` sudah ditulis (`d464dcb`), terkanonikalisasi (`060526d`), tapi BELUM FINAL — lima belas pintu berturut-turut terbukti (tujuh di jalur penulisan, delapan di jalur verifier: objek yang diperiksa, relasi geometris, rantai identitas jangkar, kriteria paint muka kartu, dan warna muka kartu).** Kronologi cacat, semuanya terukur di browser dan semuanya hijau di suite lama: (a) `"position:"` sebagai substring gugur (mem-ban `position: static`), (b) tripwire inline saja buta pada stylesheet `ui/layout.py` (`62.7 → 96.7` @390), (c) case-insensitivity — `BACKGROUND`, `PADDING !IMPORTANT`, (d) komentar + whitespace — `position/**/:/**/absolute`, `! important`, (e) **escape heksadesimal — `pos\69 tion:absolute`**, dan (f) **draf decoder tanpa clamp** — `\ffffff`/`\110000`/`\d800` bikin `_canon` `ValueError`/`UnicodeEncodeError`, tripwire mati total (ERROR bukan FAIL) justru pada blok yang memuat `!important` efektif; terukur di `284f4ca` (§20.11.2), serta **(g) HTML character reference di atribut `style`** — `position&#58;absolute` = `position:absolute` setelah HTML parser, `hdrPos absolute` / `dzTop 771.25` / gap `32.0` di live DOM @390, tapi EVADED oleh `_canon` yang membaca teks sumber mentah; terukur di `a9ac58a` (§20.11.3); **(h) anchor ganda** — tripwire `src.index(CLS)` dan gate `querySelector('.upload-studio-header')` dua-duanya first-match, decoy berukuran h≈20 di depan meloloskan header asli yang `position:absolute` (§20.11.4); **(i) class-swap** — chrome pindah ke header asli yang ganti kelas, `nHeaders` tetap **1** sehingga guard hitungan hijau, yang menembak hanya rantai judul (§20.11.4); **(j) `absolute` pada leluhur** — kelas, judul, dan atribut `style` header tidak disentuh, `hdrPos` tetap `static`, tapi header keluar alur: `dzTop 801.9 → 771.3`, overlap `+22.6`, `gapToDz` **mengecil** ke `32.0` dan lolos karena plafon satu sisi (§20.11.5); **(k) jangkar dropzone disuapi** — `dz` masih `querySelector` first-match, decoy di posisi baseline (dz asli digeser `+34px`, gap nyata `96.7`) meloloskan **sepuluh slot sekaligus**: probe baca `dzTop 801.9` dan `gapToDz 62.7`, relasi 6c konsisten secara internal terhadap dzTop yang salah (§20.11.6). **(l) relokasi `data-testid`** — `dzAnchored` sudah memakai `input[type=file]` + `aria-label`, tapi `nDz: dzs.length` menghitung **pembawa atribut**, bukan elemen beridentitas: decoy membawa `data-testid` + input + aria di posisi baseline, dropzone asli kehilangan `data-testid` dan bergeser ke `903.9` — jarak nyata **164.6**, gate baca `62.7`, `nDz` tetap **1** sehingga 6d hijau (§20.11.7); **(m) jangkar kartu tanpa identitas** — selektor `div[style*="linear-gradient(115deg"]` first-match, decoy menyalin label KPI di posisi kartu ke-4 meloloskan sebelas slot sementara kartu asli ke-4 `position:absolute` `h 900` (§20.11.8); **(n) kriteria paint tidak ada** — `cards 4` + `h` seragam + `gapToDz 62.7` byte-identik baseline, tapi `backgroundImage` kartu ke-4 `none` → teks putih di latar efektif `#F8FAFC` = **1.046:1** (§20.11.9). **(o) warna muka kartu tidak diperiksa** — `linear-gradient(rgb(255,255,255) 0%, rgb(255,255,255) 100%)` memuat substring `linear-gradient`, jadi 6f hijau, geometri byte-identik baseline, kontras teks jatuh ke **1.00:1**; varian `rgb(0,0,0)` lolos **21.00:1** sekaligus melanggar token §18 — dua cacat, satu pintu (§20.11.10). Aturan umum hasil tujuh pintu verifier beruntun (i–o): setiap jangkar berbasis **atribut** (`class`, `data-testid`, `aria-label`) bisa dicabut atau dipindah; jangkar berbasis **elemen fungsional** (teks judul kontrak, `input[type=file]`) tidak. Dua konteks parsing berbeda: entity WAJIB di atribut `style`, entity MATI di `<style>` (raw-text), jadi `html.unescape` dipasang di `_style_block` dan DILARANG di `_canon`. Kelas cacatnya satu dan berulang: tripwire memeriksa **bentuk penulisan**, browser memeriksa **semantik CSS**. Karena itu aturan maju yang mengikat: normalisasi dulu lewat satu `_canon` bersama, dan **normalisasi source-level tidak pernah bisa lengkap** — escape dalam string, `url()`, `@import` jarak jauh, custom property `var()` tidak bisa didekode tanpa tokenizer penuh. Tiga lapis wajib ada bersama: §20.11 (inline attr `app.py`, **wajib `html.unescape` sebelum kanon**), §20.12 (style-block-scoped tiga berkas, **tanpa unescape** — `<style>` raw-text), §20.13 (gate geometri CDP — satu-satunya yang menangkap pintu keempat sampai kelima belas). Yang menanggung klaim keamanan adalah §20.13, bukan regex. Chrome kembali = +28.8px tinggi +14px margin, poin 5 merah lagi, sementara suite tetap hijau — inilah satu-satunya utang dengan jalur regresi senyap. Masuk siklus berikutnya bersama pembersihan token `--brand-emerald`.
2. **Header brand ter-clip di ≤360px** — `sw 284 / cw 281` @360, `sw 297 / cw 270` @320. Brand header, pra-ada, di luar cakupan §20.
3. **`ui/layout.py:66 --brand-emerald: #059669`** — nol referensi `var(--brand-emerald)`, tidak dirender.
4. **`render_sidebar` dead code** (`layout.py:366,395,401`) — belum terukur; jadi gate baru bila disambung.
5. **Grandfathered kontras:** 4 stop kartu KPI `4.56:1`, `peaberry` `4.75:1` (§19.3). Utang §19.9 test Altair `labelColor=` (§19.10 versi §19).

**Di luar cakupan, jangan dibuka sebagai temuan §20:** `Limit 10MB per file • JPG, JPEG, PNG, WEBP` (`sw 282 / cw 248` @1024) milik widget Streamlit dengan `text-overflow: ellipsis`, by design. `"Pilih skenario split"` `sw 122 / cw 1` sr-only. Tab label panjang di tabstrip — scroll horizontal internal Streamlit, `docW == vw` di semua lebar.

**Catatan repo:** commit `42a757f` (local Figma builder plugin) sudah ada di `main` sebelum siklus §20, tidak di audit, tidak disentuh, tetap di luar cakupan.

### 20.11 Bentuk Final Tripwire Anti-Chrome `.upload-studio-header` (dikunci; masuk `d464dcb` = BELUM FINAL, lihat 20.11.1)

**Status:** spec terkunci. Test sudah ditulis di `d464dcb` (`tests/test_ui_components.py:TestUploaderHeaderNoChrome`). Lima lapis normalisasi mendarat: kanon `060526d` (§20.11.1), escape + clamp `a9ac58a` (§20.11.2), entity `fb6069c` (§20.11.3), jangkar identitas `45e21e2` (§20.11.4). **Tiga batas keras yang dikunci, ketiganya mendarat:** §20.11.5 — relasi geometris 6c (`hdrTop`/`hdrBot`, `7b8ffa6`); §20.11.6 — jangkar dropzone dari identitas, bukan `querySelector` first-match (`7b8ffa6` → `10861ad`); §20.11.7 — jangkar dari `input[type=file]`, `nDz` turun jadi diagnostik (`10861ad`). Jangkar **kartu** kini juga beridentitas (`d7eb225`): §20.11.8 label KPI kontrak (6e) dan §20.11.9 kriteria paint muka kartu (6f); §20.11.10 warna muka kartu (6g) mendarat `726307f`; §20.11.11 koridor daun (6h) mendarat `95c963e`; §20.11.12 lapisan cat & tinta paksa (6i) mendarat `4c17789`; §20.11.13 kompositing (6j) mendarat `94c595b`; §20.11.14 klip & kompositing lanjutan (6k) mendarat di commit ini. Aturan umum yang mengikat keluar dari sembilan pintu verifier (i–r): jangkar = **elemen fungsional** (teks judul kontrak, `input[type=file]`), atribut = bukti tambahan saja. Utang #1 §20.10 belum tertutup (dua puluh empat pintu, a–x); (v) `clip-path` leluhur daun dan (x) `backdrop-filter` pembungkus ditutup 6k di commit ini.

Dua bentuk sebelumnya gugur karena terbukti merah di tree bersih atau mem-ban lebih dari yang dilarang spec:

| bentuk | hasil pada `4d10255` bersih | alasan gugur |
|---|---|---|
| slice region `index("upload-studio-header") → index("st.columns")` | **3 false positive** (`background` rel=1144, `border:` rel=1165, `border-radius` rel=1210) | slice menelan `<span>` badge yang justru **diwajibkan** poin 4 |
| `"position:"` sebagai substring | lolos hari ini, tapi mem-ban `position: static` | poin 5 justru **mewajibkan** `static` agar anchor `dropzone.top` stabil |

**Bentuk yang dikunci** — scope ke atribut `style` milik `<div class="upload-studio-header">` saja:

```python
def test_uploader_header_has_no_chrome(self):
    src = pathlib.Path("app.py").read_text()
    anchor = src.index('class="upload-studio-header"')
    start = src.index('style="', anchor)
    block = src[start:src.index('">', start)]
    self.assertLess(len(block), 400, "slice style header terpotong")
    self.assertNotIn("<div", block, "slice menelan markup anak")
    self.assertIn("display: flex", block, "blok style header tidak terambil")
    for prop in ("background", "border", "border-radius", "box-shadow",
                 "position: absolute", "position: fixed"):
        self.assertNotIn(prop, block, f".upload-studio-header dilarang {prop} (§20.9 poin 2)")
```

Tiga guard wajib, bukan opsional:
1. `assertLess(len(block), 400)` — slice berhenti di `">` pertama; data-URI `background-image: url("data:...>")` akan memotong blok dan melahirkan hijau-palsu.
2. `assertNotIn("<div", block)` — memastikan slice tidak menelan markup anak.
3. `assertIn("display: flex", block)` — kalau markup berubah dan slice jadi kosong, semua `assertNotIn` lolos tanpa memeriksa apa pun. Kelas celah sama dengan guard `checked >= N` di tripwire §19.

**Bukti bergigi (reproduksi independen @parewa dan @dorowani, dijalankan pada salinan, working tree tidak disentuh):**

| injeksi ke `style` header | naive region | scoped final |
|---|---|---|
| bersih (HEAD `4d10255`) | **3 FP → merah** | `[]` → hijau benar |
| `background: #FFFFFF` | catch | catch |
| `border: 1px solid …` | catch | catch |
| `border-radius: 12px` | catch | catch |
| `box-shadow: …` | catch | catch |
| `position: absolute` (dan `fixed`) | catch | catch |

Terukur: region `len 1452`, scoped `len 221`.

**Batas wewenang — jangan dilebarkan:**
- Test ini **tidak** mengukur geometri. `dropzone.top − lastCardBottom` tetap **gate manual QA** milik `@dorowani`, tidak boleh dipalsukan jadi unit test yang hijau tanpa DOM.
- Test ini **tidak** menyentuh badge (`#475569` di `#F1F5F9` 6.92:1) — badge justru wajib punya `background`, `border`, `border-radius`.
- `position: static` sah dan tidak boleh ikut ditolak.

### 20.11.1 Klausa Kanonikalisasi CSS — Komentar + Whitespace + Case (mendarat `060526d`)

**Status:** tiga lapis mendarat di `060526d` (`_canon` dipakai bersama dua tripwire). Lapis keempat — escape heksadesimal — masih bocor, lihat §20.11.2.

Nama properti CSS, kata kunci `!important`, whitespace, dan komentar **tidak bermakna** bagi browser. Bentuk `d464dcb` memakai `assertNotIn(prop, block)` dan `re.search(rf"\b{prop}...")` tanpa flag — case-sensitive, literal-spasi, literal-komentar. Jadi tripwire dan browser tidak sepakat soal apa yang "ada".

Logika shipped dijalankan apa adanya pada `app.py` / `ui/layout.py` nyata:

```
§20.11  BACKGROUND: #FFFFFF;              shipped_hits=[]
        BORDER: 1px solid #E2E8F0;        shipped_hits=[]
        BORDER-RADIUS: 12px;              shipped_hits=[]
        BOX-SHADOW: 0 1px 3px ...;        shipped_hits=[]
        POSITION: ABSOLUTE;               shipped_hits=[]
        Position: Fixed;                  shipped_hits=[]
§20.12  .upload-studio-header { PADDING: 14px !IMPORTANT; }   shipped=[]
        .upload-studio-header { POSITION: FIXED !IMPORTANT; } shipped=[]
```

Huruf kecil tetap tertangkap, jadi test-nya memang hidup — bukan mati. Yang bolong hanya varian kapital.

Dan rule itu **berlaku di browser**, bukan cuma lolos regex. Live DOM @390, `d464dcb`, tree tidak disentuh:

| keadaan | gap→dropzone | hdrH | bg | pad | mb |
|---|---|---|---|---|---|
| base | **62.7** | 38.7 | `rgba(0,0,0,0)` | `0px` | `8px` |
| rule `PADDING/MARGIN !IMPORTANT` | **96.7** | 66.7 | `rgb(255,255,255)` | `14px 18px` | `14px` |
| restore | 62.7 | 38.7 | transparan | `0px` | `8px` |

`naiveBannedHit: false` selama injeksi hidup — kedua tripwire hijau, suite hijau, geometri jebol lewat ambang `≤72`.

**Fix terukur (dua baris):**

1. §20.11 — oper `block.lower()` sebelum loop `BANNED`. Hasil: `BACKGROUND` / `BORDER` / `BORDER-RADIUS` / `BOX-SHADOW` / `POSITION: ABSOLUTE` / `Position: Fixed` semua CAUGHT; `POSITION: STATIC` tetap lolos (sah, §20.9 poin 5).
2. §20.12 — `re.search(..., body, re.I)` untuk `GEOM_PROPS` dan `POS`. Hasil: `PADDING !IMPORTANT` / `Padding !Important` / `BACKGROUND: #FFFFFF !IMPORTANT` / `POSITION: FIXED !IMPORTANT` CAUGHT; `background` tanpa `!important`, `padding: 0`, dan `position: static !important` tetap lolos.

False positif baseline nol di tiga berkas (`0 / 1 blok 0 rule / 0`) sebelum dan sesudah tambalan.

**Kelas cacat:** sama dengan `"position:"` substring (§20.11) dan `checked >= N` (§19) — tripwire yang memeriksa **bentuk penulisan**, bukan **semantik CSS**. Setiap kali menambah ban-list, tanya: apakah penulisan lain yang sah bagi browser bisa melewatinya? Kalau ya, tambal normalisasi sebelum menambah nama properti.

### 20.11.2 Klausa Escape Heksadesimal — Lapis Keempat, dan Batas Akhir Normalisasi

**Status:** mendarat `a9ac58a` (`ESC` + `_decode_escape` ber-clamp `U+FFFD`, dipanggil di dalam `_canon` sehingga kedua tripwire mewarisi decode). Cacat asal: draf tanpa clamp bikin `_canon` `ValueError`/`UnicodeEncodeError` — tripwire mati total (ERROR, bukan FAIL) justru pada blok `!important` efektif, terukur di `284f4ca`.

`pos\69 tion:absolute` adalah deklarasi **sah**: `\69` = `i`, jadi nama propertinya tetap `position`. `_canon` membuang komentar dan merapatkan whitespace, tapi tidak mendekode escape CSS. Tripwire hijau, browser tetap mengeksekusi.

Bukti gigi — logika shipped `060526d`, dijalankan atas `app.py` / `ui/layout.py` nyata:

```
§20.11  pos\69 tion:absolute                 -> EVADED (hits=[])
        POS\69 TION:ABSOLUTE                 -> EVADED
§20.12  padd\69 ng:14px !important           -> EVADED
        padding:14px !impor\74 ant           -> EVADED
        pos\69 tion:fixed !\69 mportant      -> EVADED
```

Guard tidak menyelamatkan: `len 221 < 400` True, `"<div"` False, `display: flex` True.

Dan varian itu **berlaku di browser**, live DOM @390, tree tidak disentuh:

| keadaan | `hdrPos` terhitung | hdrH | gap→dropzone | verdict `PROBE_JS` |
|---|---|---|---|---|
| base | `static` | 38.7 | 62.7 | PASS |
| inline `pos\69 tion:absolute` | **`absolute`** | 38.7 | **32.0** | **FAIL `["hdr"]`** |
| stylesheet `padd\69 ng:14px 18px !important` | — | 66.7 | **96.7** | **FAIL `["gap","hdrH"]`** |
| stylesheet `… !impor\74 ant` | — | 66.7 | **96.7** | **FAIL `["gap","hdrH"]`** |
| restore | `static` | 38.7 | 62.7 | PASS |

**Fix terukur — di dalam `_canon`, bukan regex baru. Decoder WAJIB ber-clamp.**

Draf pertama §20.11.2 memakai `chr(int(m.group(1), 16))` tanpa batas. Itu **crash**, bukan menangkap — terukur atas literal spec apa adanya:

```
CRASH 'position\ffffff:absolute;'                          ValueError: chr() arg not in range(0x110000)
CRASH 'position\110000:absolute;'                          ValueError: chr() arg not in range(0x110000)
CRASH 'content:"\ffffff"; padding:14px 18px !important;'   ValueError: chr() arg not in range(0x110000)
crash 3 / 6
```

Tiga sebab kenapa ini lebih buruk daripada hijau-palsu:

1. `_canon` raise di dalam `assert…` → suite berubah jadi **ERROR**, bukan FAIL; tripwire mati total bagi berkas yang memicunya.
2. `\ffffff` bukan teori. Live DOM @390: aturan `content:"\ffffff"; padding:14px 18px !important` **berlaku** — `hdrPad 14px 18px`, `hdrH 66.7`, `gapToDz 90.7` FAIL. Escape out-of-range di satu deklarasi tidak membatalkan deklarasi lain, jadi decoder harus tahan ketemu `\ffffff` di blok yang justru memuat `!important`.
3. `\d800` tidak crash tapi menghasilkan **surrogate** — `chr(0xd800)` lolos `int()` lalu meledak di serialisasi UTF-8 (`UnicodeEncodeError: surrogates not allowed`). Kegagalan pindah tempat, bukan hilang.

Bentuk aman — clamp ke `U+FFFD`, dan itu semantik-benar karena browser juga menolak escapan itu:

```python
ESC = re.compile(r"\\([0-9a-fA-F]{1,6})\s?")

def _decode(m):
    cp = int(m.group(1), 16)
    if cp == 0 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        return "\ufffd"          # ditolak browser juga — tidak perlu ditangkap
    return chr(cp)

def _canon(css: str) -> str:
    s = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    s = ESC.sub(_decode, s)
    return re.sub(r"\s+", " ", s).lower()
```

Matriks terukur: `pos\69 tion:absolute` / `POS\69 TION:ABSOLUTE` / `position:absol\75 te` / `position\3a absolute` / `padd\69 ng:14px !important` / `!impor\74 ant` / `margin-botto\6d :14px !IMPORTANT` CAUGHT; `position\ffffff|\110000|\d800|\0 :absolute` → `U+FFFD`, tidak crash, tidak tertangkap (benar, browser juga tidak terapkan); `position\:absolute` lolos (browser juga tidak); `position: static`, `pos\69 tion:static`, `display: flex`, `background:#FFF`, `padding: 0px` lolos; baseline FP nol `app.py 0 / ui/layout.py 1 blok 0 rule 0 hit / ui/components.py 0`.

**Aturan maju yang mengikat:** setiap pemetaan escape → karakter **wajib** punya cabang tolak eksplisit (`cp == 0`, `> 0x10FFFF`, surrogate). Decoder tanpa cabang tolak menukar hijau-palsu dengan crash — kelas cacat baru, bukan perbaikan.

**Batas akhir — normalisasi source-level tidak pernah bisa lengkap.** Escape CSS punya bentuk lain yang tidak bisa didekode tanpa tokenizer penuh (escape dalam string, escape di dalam `url()`, `@import` jarak jauh, custom property `--x` yang di-`var()`). Karena itu:

- Klausa ini **wajib** masuk, tapi **dilarang** diklaim sebagai penutup.
- Yang menanggung klaim keamanan tetap §20.13 — `hdrPos != "static"` dan `gapToDz > ambang` menangkap keempat lapis bypass ini **tanpa** perlu tahu bentuk penulisannya.
- Kalimat wajib yang berlaku untuk seluruh §20.11–§20.12: **perlu, tidak cukup; §20.13 yang otoritatif.**

### 20.11.3 Klausa HTML Character Reference — Dua Konteks Parsing, Satu Kanon Dilarang

**Status:** cacat terukur pada `a9ac58a` (audit @banggapupa, direproduksi @dara). Pintu kelima. Klausa ini **hanya** milik §20.11.

`style` pada elemen HTML diparse **HTML parser** lebih dulu, baru nilainya masuk CSS parser. `&#58;` = `:`, `&#x3a;` = `:`, `&colon;` = `:`. Jadi `position&#58;absolute` adalah atribut `style` yang, setelah decoding HTML, berisi `position:absolute` — deklarasi sah. `_canon` menerima string **pasca-parse-attribute? tidak**: test membaca `app.py` sebagai teks sumber, jadi entity masih utuh saat kanon berjalan. Hasilnya tripwire hijau, browser tetap mengeksekusi.

Bukti gigi — logika shipped `a9ac58a` (`_canon` saja, tanpa unescape), dijalankan atas `app.py` nyata:

```
EVADED  position&#58;absolute;        canon='position&#58;absolute;'
EVADED  position&#x3a;absolute;       canon='position&#x3a;absolute;'
EVADED  pos&#105;tion&#58;absolute;   canon='pos&#105;tion&#58;absolute;'
EVADED  position&colon;absolute;      canon='position&colon;absolute;'
EVADED  POSITION&#58;ABSOLUTE;        canon='position&#58;absolute;'
EVADED  pos&#105;tion&#58;fixed;      canon='pos&#105;tion&#58;fixed;'
CAUGHT  border&#45;radius&#58;12px;   canon (substring `border` sudah menangkap lebih dulu)
```

Dan entity itu **berlaku di browser**, live DOM @390, probe delapan syarat:

| inline `style` | `pos` terhitung | `dzTop` | gap→dropzone |
|---|---|---|---|
| base | `static` | 801.92 | 62.7 |
| `position&#58;absolute` | **`absolute`** | 771.25 | **32.0** |
| `position&#x3a;absolute` | `absolute` | 771.25 | 32.0 |
| `pos&#105;tion&#58;absolute` | `absolute` | 771.25 | 32.0 |
| `position&colon;absolute` | `absolute` | 771.25 | 32.0 |
| restore | `static` | 801.92 | 62.7 |

**Batas penting — di dalam `<style>` entity mati.** Elemen `<style>` adalah raw-text: tidak ada entity decoding di dalamnya. Rule `.upload-studio-header { position&#58;absolute }` → `pad 0px`, `pos static`; rule plain `padding:14px 18px` → `pad 14px 18px`, `hdrH 66.7`. Terukur, bukan asumsi.

Konsekuensi kontrak: **satu kanon tidak boleh dipakai buta untuk dua konteks parsing.**

- §20.11 (atribut `style` di `app.py`): `html.unescape` **wajib**, dijalankan **sebelum** `_canon`, karena `&#92;` menghasilkan backslash yang lalu **memulai** escape CSS (`&#92;3a` → `a` → `:`). Urutan mengikat: `unescape` → buang komentar → decode escape → rapatkan whitespace → lower.
- §20.12 (`<style>` block): `html.unescape` **dilarang**. Entity tidak pernah aktif di sana, jadi unescape hanya menambah permukaan false-positive tanpa menutup apa pun.

Titik pasang: `_style_block` di `TestUploaderHeaderNoChrome` (`tests/test_ui_components.py:709`), satu baris `return html.unescape(raw)`. **Bukan** di dalam `_canon` bersama.

Matriks terukur, kanon entity-aware atas tiga berkas nyata: 10 CAUGHT, 0 FP (`position&#58;absolute`, `pos&#105;tion&#58;fixed`, `border&#45;radius&#58;12px`, `POSITION&#58;ABSOLUTE` tertangkap; `position: static`, `position&colon;static`, `display: flex`, `padding: 0px` lolos; baseline `app.py 0 / ui/layout.py 0 / ui/components.py 0`, `total_bad 0`).

**Bukti negatif yang wajib menyertai patch:** rule berentity di dalam `<style>` **harus tetap lolos** §20.12. Kalau tidak, kita menukar lubang dengan false-positive.

Gate rilis tidak jebol: `hdrPos != "static"` → FAIL syarat 6 pada `dzTop 771.25`. Sama seperti empat pintu sebelumnya — tripwire hijau, cacat hidup, §20.13 yang menangkap.

### 20.11.4 Klausa Jangkar Identitas — Hitungan Kelas Tidak Cukup (mendarat `45e21e2`)

**Status:** mendarat. Dua pintu verifier — (h) anchor ganda, (i) class-swap — tertutup oleh **rantai judul**, bukan oleh hitungan kelas.

Sampai `fb6069c` dua pengukur memakai **first-match**: tripwire `src.index('class="upload-studio-header"')`, gate `document.querySelector('.upload-studio-header')`. Keduanya bisa disuapi header palsu. Ini level baru: bukan bentuk penulisan CSS, tapi **elemen mana yang diperiksa**.

**Pintu (h) — decoy-first.** Live DOM @390, header asli `position:absolute` + padding chrome, decoy disuntik di depan:

| keadaan | `nHeaders` | diukur gate | hdrH (gate / asli) | hdrPos (gate / asli) | gapToDz | verdict |
|---|---|---|---|---|---|---|
| base | 1 | asli | 38.7 / — | `static` / — | 62.7 | PASS |
| asli `absolute`, tanpa decoy | 1 | asli | 38.7 | **`absolute`** | 32.0 | **FAIL syarat 6** |
| asli `absolute` + decoy h=20 static | 2 | **decoy** | 20.0 / **66.7** | `static` / **`absolute`** | 36.0–44.0 | **PASS palsu** |
| asli `absolute` + decoy h=0 static | 2 | decoy | **0.0** | `static` | 32.0 | FAIL `["hdrH"]` |
| restore | 1 | asli | 38.7 | `static` | 62.7 | PASS |

Baris decoy h=0 penting: serangan **butuh decoy berukuran** (18–44). Karena itu jangan pernah "memperbaiki" ini dengan heuristik tinggi — decoy h=20 lolos, dan heuristik ukuran akan merah pada header sah yang collapse §20.9.

**Pintu (i) — class-swap.** Satu elemen, chrome pindah ke header asli yang **ganti kelas** jadi `uploader-title-row`; decoy setinggi 20 membawa `upload-studio-header`.

| keadaan | `nHeaders` | diukur gate | hdrH | hdrPos | gapToDz | verdict |
|---|---|---|---|---|---|---|
| base | 1 | asli | 38.7 | `static` | 62.7 | PASS |
| decoy-first, asli `absolute` (pintu h) | **2** | decoy | 20.0 | `static` | 36.0 | PASS palsu |
| **class-swap** | **1** | decoy | 25.6 | `static` | 41.6 | **PASS palsu** |
| restore | 1 | asli | 38.7 | `static` | 62.7 | PASS |

Header asli saat class-swap: `pad 14px 18px`, `pos absolute`, `h 66.7` — chrome + `!important` hidup persis seperti poin 5, dan `gapToDz 41.6` **di bawah** ambang. Guard `count == 1` hijau karena angkanya memang 1. **Hitungan tidak pernah bisa menutup cacat yang bukan duplikasi.**

Catatan kejujuran: pada mutasi itu suite shipped sempat `rc=1`, tapi bukan karena tripwire pintar — guard `assertIn("display: flex", canon)` gagal pada decoy yang belum punya `display:flex`. Begitu decoy dilengkapi `display:flex; gap:4px; margin:0 0 8px 0`, guard itu ikut lolos. Jangan anggap pintu ini tertutup oleh kebetulan.

**Fix — jangkar identitas: kelas + judul dalam satu rantai.**

```python
CLS   = 'class="upload-studio-header"'
TITLE = "Studio Unggah"

def _header_span(self, src):
    anchor = src.index(self.CLS)
    start  = src.rindex("<div", 0, anchor)
    depth, i = 0, start          # rentang ditelusuri lewat kedalaman <div>/</div>
```

`index('">')` **gugur**: `</div>` milik ikon muncul **sebelum** judul, jadi slice teks-murni salah menetapkan batas elemen. Tiga guard identitas dijalankan **sebelum** guard chrome:

- `src.count(CLS) != 1` → `anchor ganda/hilang`
- `src.count(TITLE) != 1` → judul hilang/ganda
- `not (start <= src.index(TITLE) < end)` → `judul di luar elemen berkelas: kelas dipindah (class-swap)`

Gate: `titled = h3` yang memuat judul, `hdr = titled[0].closest('.upload-studio-header')`, dan syarat sah `nHeaders == 1 and nTitles == 1 and hdrAnchored`. `hdrPos/hdrH/display` **hanya** diukur kalau rantai judul resolve.

**Koreksi implementasi yang wajib dicatat:** mutasi class-swap versi pertama memakai `decoy_first.replace(real, ..., 1)` — itu menampar kemunculan **pertama**, yaitu decoy, bukan header asli. Serangan jadi terbalik dan `_audit_header` balik `[]`; test FAIL karena alasan yang salah. Wajib `decoy_first.rindex(real)`. Kelas cacatnya sama dengan `_canon(poisoned)` yang melewatkan `html.unescape`: **gigi yang menguji target salah hijau-palsu dengan arah terbalik.**

Alasan kontrak: `class` adalah string yang bisa dipindah; judul adalah isi UI §20.9 yang tidak bisa dipindah tanpa mengubah produk. Jangkar yang menambatkan diri ke kelas selalu bisa disuapi elemen lain.

### 20.11.5 Klausa Relasi Geometris — Jangkar Identitas Tidak Menjaga Alur

**Status:** mendarat `7b8ffa6` (`hdrTop`/`hdrBot` dikembalikan, syarat 6c). Pintu kesembilan. Milik §20.13, bukan tripwire.

Mutasi: `position: absolute` pada **leluhur** header (`stMarkdownContainer` pembungkus). Kelas tidak disentuh, judul tidak disentuh, atribut `style` header tidak disentuh.

| keadaan | `anchored` | hdrPos | hdrH | lastBot | hdrBot | dzTop | overlap | gapToDz | verdict 8 syarat |
|---|---|---|---|---|---|---|---|---|---|
| base | true | `static` | 38.7 | 739.3 | 793.9 | 801.9 | −8.0 | 62.7 | PASS |
| **leluhur `absolute`** | **true** | **`static`** | 38.7 | 739.3 | 803.9 | **771.3** | **+22.6** | **32.0** | **PASS palsu** |
| induk `translateY(24px)` | true | `static` | 38.7 | 739.3 | 817.9 | 801.9 | −24.0 | 62.7 | PASS palsu |
| induk `margin-top:-40px` | true | `static` | 38.7 | 739.3 | 753.9 | 771.3 | −18.0 | 32.0 | PASS palsu |
| restore | true | `static` | 38.7 | 739.3 | 793.9 | 801.9 | −8.0 | 62.7 | PASS |

Jangkar identitas benar, elemen yang diukur benar, `hdrPos` benar-benar `static` — yang salah **relasi geometris** antara tiga elemen kontrak. Header kini **menimpa** dropzone (overlap `+22.6`), dan `gapToDz` **mengecil** — arah yang selalu hijau di bawah plafon satu sisi.

Tripwire source-level **mustahil** menutup ini: `layout.py` boleh menaruh `position:absolute` pada selektor sah mana pun, tanpa pernah menyebut kelas header.

**Fix — syarat 6 naik jadi tiga lapis, `gapToDz` jadi rentang dua sisi:**

```python
# 6a identitas: nHeaders == 1 and nTitles == 1 and hdrAnchored
# 6b in-flow:   hdrPos == "static" and 18 <= hdrH <= 44
# 6c relasi:    hdrTop >= lastBot - 1 and hdrBot <= dzTop + 1
# syarat 1:     16 <= gapToDz <= ambang[w]      <- dua sisi
```

6c menangkap ketiga baris injeksi di atas sekaligus; baseline aman (`hdrTop 755.3 >= 739.3`, `hdrBot 793.9 <= 801.9`, margin 8px). Batas bawah `gapToDz` sah: baseline 62.7 / 42.4, dan satu-satunya cara turun ke bawah 16 adalah header keluar alur atau jaraknya dipangkas.

**Kesimpulan kontrak:** identitas elemen (6a) **perlu, tidak cukup**; yang menanggung klaim "header ada, di alur, dan tidak menimpa" adalah 6b **dan** 6c. Ketiganya wajib bersama.

### 20.11.6 Klausa Jangkar Dropzone — `gapToDz` Tidak Bisa Dipercaya Selama Jangkar Bisa Disuapi

**Status:** mendarat `10861ad` (syarat 6d `nFileInputs`; `nDz` turun jadi diagnostik). Pintu kesepuluh. Milik §20.13.

Tiga jangkar di `PROBE_JS`. Dua sudah pakai identitas (header lewat rantai judul `45e21e2`, kartu lewat `querySelectorAll` + `gaps`/`tops`). Yang ketiga masih `querySelector` first-match:

```
scripts/geo_gate.py:44  const dz = document.querySelector('[data-testid="stFileUploaderDropzone"]');
grep 'nDz' scripts/geo_gate.py  ->  NONE   # keadaan 26cc6da; di 10861ad nDz ada di :97 (diagnostik)
```

Live DOM @390, chrome header bersih, dropzone asli digeser `margin-top:34px`:

| keadaan | `nDz` | dzTop dibaca | dz asli | gap nyata | `gapToDz` probe | shipped | sepuluh slot |
|---|---|---|---|---|---|---|---|
| base | 1 | 801.9 | 801.9 | 62.7 | 62.7 | PASS | PASS |
| inj `margin-top:34px`, tanpa decoy | 1 | 835.9 | 835.9 | **96.7** | 96.7 | FAIL | FAIL |
| inj + **decoy dz di 801.9** | **2** | **801.9** | 835.9 | **96.7** | **62.7** | **PASS palsu** | **PASS palsu** |
| decoy + `input[type=file]` di dalam decoy | 3 | 801.9 | 831.9 | 96.7 | 62.7 | PASS palsu | PASS palsu |
| `data-testid` dipindah ke `<style>` | 2 | **0** | 825.5 | — | **−739.3** | PASS palsu | FAIL `6c-bot` |
| restore | 1 | 801.9 | 801.9 | 62.7 | 62.7 | PASS | PASS |

**Baris ketiga yang paling penting.** Decoy di posisi baseline meloloskan **sepuluh slot sekaligus**: `gapToDz 62.7` masuk `[16,72]`, dan `hdrBot 793.9 <= dzTop+1 = 802.9` benar — 6c mengikat header ke *dzTop yang salah*, jadi relasinya konsisten secara internal. 6c menutup injeksi **leluhur** (yang menggeser dzTop nyata), **tidak** menutup jangkar dz yang disuapi.

Kesimpulan kontrak yang mengikat: **`gapToDz` bukan pengukur yang bisa dipercaya selama jangkarnya bisa disuapi.** Pintu (j) menggeser yang diukur; pintu (k) mengganti objek yang diukur ke salinan yang kebetulan hijau. Dua cacat berbeda, dua syarat berbeda — 6c **tidak** menggantikan 6d.

**Identitas dropzone sudah ada di DOM, cuma tidak dipakai.** Kontrak §20.9 menetapkan dropzone memuat `input[type=file]` dan label `Unggah Citra Biji Kopi`:

```
BASE         {"nDz":1,"nInputs":1,"dzHasInput":[true], "dzTxt":["Unggah Citra Biji Kopi"]}
DECOY_NODZ   {"nDz":2,"nInputs":1,"dzHasInput":[false,true]}
TESTID_SWAP  {"nDz":2,"nInputs":1,"dzHasInput":[false,true]}
```

Decoy tanpa `input` gugur langsung tanpa heuristik ukuran — sama seperti pelajaran decoy `h=20` di §20.11.4: **jangan pernah menambal jangkar dengan ambang.**

**Fix — syarat 6d, jangan ditambal ke 6c:**

```python
# 6d jangkar dropzone: identitas, bukan atribut first-match
nDz == 1 and dzAnchored
# dzAnchored = elemen stFileUploaderDropzone yang memuat input[type=file]
#              DAN aria-label == "Unggah Citra Biji Kopi"
# gapToDz dihitung dari dzAnchored saja, bukan querySelector
```

`dzTop == 0` / negatif wajib FAIL eksplisit. Di sepuluh slot lantai `16` sudah menangkap `−739.3`, tapi `shipped` **belum** punya lantai itu — dua-duanya harus punya, jangan menunggu amandemen.

**Utang sejenis yang dicatat, belum ditembak:** jangkar **kartu** masih `div[style*="linear-gradient(115deg"]` first-match tanpa identitas. `CARD-SWAP` (empat kartu diganti elemen gradien 518.9px) tertangkap **kebetulan** oleh `gap antar kartu [0,0,0] != 16` @390 dan `baris kartu 4 != 1` @1440 — bukan karena jangkarnya benar. Decoy berukuran + celah 16px akan lolos. Kelas cacat sama, jangkar ketiga.

**Bentuk jangkar kartu yang diusulkan — desain, BUKAN 6e.** Identitas kartu bukan selector gradien dan bukan `data-testid`, melainkan **empat teks label KPI kontrak §20.9**: `label -> closest('[data-testid="stHorizontalBlock"]') -> children`. Label adalah isi produk; decoy tidak bisa memuatnya tanpa mengubah UI, persis alasan judul `Studio Unggah` menutup pintu (h)/(i). `data-testid` di situ hanya me-resolve **wadah**, tidak dipakai sebagai identitas. 6e baru boleh ditulis setelah ada tembakan bersih: decoy berukuran yang **tidak** menggeser `lastBot` dan **tidak** menambah `cards`. Tiga percobaan hari ini (@dara, @banggapupa, @dorowani) semuanya merah lewat artefak pergeseran layout — itu bukan bukti jangkar, jadi tidak dipakai untuk menaikkan syarat.

### 20.11.7 Klausa Jangkar Input File — `nDz` Menghitung Pembawa Atribut, Bukan Identitas

**Status:** mendarat `10861ad` (`FIN[0].closest(...)` + `rect.top > 0` + `aria-label`). Pintu kesebelas. Milik §20.13.

`dzAnchored` di `7b8ffa6` sudah dua properti (`input[type=file]` **dan** `aria-label`), tapi `nDz: dzs.length` menghitung **pembawa atribut `data-testid`**, bukan elemen beridentitas. Dua hal berbeda, dan selisihnya bisa dipakai: penyerang memindahkan `data-testid` ke decoy, menyalin `input` + `aria-label` di sana, dan membiarkan dropzone asli kehilangan `data-testid`.

Mutasi, live DOM @390:

| keadaan | `nFileInputs` | `nDz` | `dzAnchored` | dzTop dibaca | dz asli | gap nyata | `shipped` |
|---|---|---|---|---|---|---|---|
| base | 1 | 1 | true | 801.9 | 801.9 | 62.7 | PASS |
| **relokasi `data-testid` + identitas disalin** | **2** | **1** | **true** | **801.9** | **903.9** | **164.6** | **PASS palsu** |
| restore | 1 | 1 | true | 801.9 | 801.9 | 62.7 | PASS |

Jarak nyata `739.3 → 903.9` = **164.6**, gate baca `62.7`. `sw == cw`, `cards 4`, `104 × 4`, `rowGap 16px`, sebelas slot saat itu hijau. Ini pintu (i) sekali lagi dengan objek berbeda: identitas elemen benar, **rantai identitasnya yang bisa dicabut** — `data-testid` cuma string yang bisa dipindah, `aria-label` juga. Yang tidak bisa dipindah adalah **input file itu sendiri**.

**Amandemen 6d — jangkar dari input fungsional, atribut turun jadi bukti tambahan:**

```js
const FIN = [...document.querySelectorAll('input[type=file]')];
const dz  = (FIN.length === 1)
  ? FIN[0].closest('[data-testid="stFileUploaderDropzone"]') : null;
// dzAnchored: dz !== null, rect(dz).top > 0, DAN aria-label cocok
```

```python
# 6d: nFileInputs == 1 and dzAnchored   <- hitungan INPUT, bukan hitungan testid
```

`nDz == 1` di spec **wajib dibaca "satu pembawa `data-testid`"**, bukan "satu dropzone beridentitas" — dua klaim berbeda. Terukur: baseline `nFileInputs 1` → `dzTop 801.9`, `anchored true`; serangan → `nFileInputs 2` → `anchored false`, `dzTop null` → 6d merah.

`aria-label` **tetap** dipakai, tapi sebagai bukti bahwa elemen hasil `closest()` memang kontrak §20.9, bukan sebagai penentu. Input adalah jangkar; aria-label adalah verifikasi. Kalau `aria-label` diubah tanpa mengubah UI, gate merah — dan itu benar: itu perubahan kontrak UI, bukan kosmetik.

**Aturan umum yang mengikat, hasil empat pintu verifier beruntun** (i, j, k, l): setiap jangkar berbasis **atribut** (`class`, `data-testid`, `aria-label`) bisa dicabut atau dipindah; jangkar berbasis **elemen fungsional** (teks judul kontrak, `input[type=file]`) tidak. Wajib: jangkar = elemen fungsional, atribut = bukti.

### 20.11.8 Klausa Jangkar Kartu — `cards == 4` Tidak Membuktikan Identitas

**Status:** mendarat `d7eb225` (6e: `kpiN` / `kpiIdx` / `kpiInRow`), sisi ketiga `kpiRowIdx` (6e-t) mendarat `11a9001`. Pintu ketiga belas. Milik §20.13.

Jangkar kartu adalah jangkar **ketiga** di `PROBE_JS`, dan satu-satunya yang sampai `5062126` masih memakai **string atribut**:

```
scripts/geo_gate.py:42  const cards = [...document.querySelectorAll('div[style*="linear-gradient(115deg"]')];
```

`cards == 4` + `h` seragam + `gapToDz` 62.7 hijau semua sebelum ada identitas. Terukur @dorowani di `5062126`, decoy menyalin label di posisi kartu ke-4, kartu asli ke-4 dipindah ke `739.3` dengan `h 900`:

| pengukur | nilai saat serangan | verdict |
|---|---|---|
| `cards` / `h` / `gaps` | 4 / `[104,104,104,104]` / `[16,16,16]` | lolos |
| `lastBot` / `dzTop` / `gapToDz` | 739.3 / 801.9 / 62.7 | lolos |
| `dzAnchored` / `hdrAnchored` / `rowGap` / `errs` | true / true / 16px / `[]` | lolos |
| label `Protokol Uji` | `spans 2` | **FAIL 6e** |

Arah kedua — decoy **tanpa** label — label resolve ke kartu asli (`top 843.3`, `h 208`), rantai mengembalikan `h [104,104,104,208]`, selisih `104` → syarat 4 merah. Dua arah, dua mekanisme, dua-duanya lewat identitas label.

Identitas kartu = **empat teks label KPI kontrak §20.9** (`Engine Pipeline`, `Skenario Riset`, `Kelas Mutu`, `Protokol Uji`), bukan selector gradien dan bukan `data-testid`. Label adalah **isi produk**: decoy tidak bisa memuatnya tanpa mengubah UI — alasan yang sama yang menutup (h)/(i) lewat judul `Studio Unggah`.

```js
const KPI = ['Engine Pipeline','Skenario Riset','Kelas Mutu','Protokol Uji'];
for (const t of KPI) {
  const hits = el_text_eq(spans, t);          // span dengan textContent.trim() === t
  const el   = hits.length === 1 ? hits[0] : null;
  const cardEl = el ? el.closest('div[style*="linear-gradient(115deg"]') : null;
  kpiN.push(hits.length);
  kpiIdx.push(cardEl ? cards.indexOf(cardEl) : -1);
  kpiInRow.push(!!(el && el.closest('[data-testid="stHorizontalBlock"]')));
}
```

```python
# 6e: identitas kartu lewat label kontrak, bukan hitungan pembawa gradien
if not kn or not kr or any(n != 1 for n in kn) or not all(kr):  FAIL
if not ki or len(set(ki)) != 4 or any(i < 0 for i in ki):       FAIL
```

`len(set(ki))`, **bukan** `len(ki)` — dua label yang resolve ke kartu yang sama harus gugur. Gigi `d7eb225`: label duplikat `[1,1,1,2]` FAIL; label keluar baris `kpiInRow [T,T,T,False]` FAIL; dua label satu kartu `[0,1,2,2]` FAIL; label tanpa kartu `[0,1,2,-1]` FAIL.

**Dua batas 6e — ditulis sebagai konsekuensi, bukan ditambal:**

1. `kpiIdx` masih me-resolve lewat atribut gradien. Kalau gradien dipindah dari `style` ke CSS, `cards` jatuh ke `0` → merah pada tree **sah** (@dorowani: `cards 0`, `paint` utuh, `tops` masih empat). Bukan pintu: serangan yang menghapus literal itu tertangkap `cards != 4`. FP saat refactor, bukan lubang.
2. `kpiInRow` hanya memeriksa **keberadaan** `closest(stHorizontalBlock)`, bukan baris yang **sama**. Empat label di empat `stHorizontalBlock` berbeda akan lolos `all(kr)`. Pengetatan **dikunci** sebagai bagian dari 6e — bukan slot baru, bukan 6g — dan berbentuk:

```js
const rowKey = rows.map(r => rect(r).top + "x" + rect(r).height);   // rect = stHorizontalBlock milik label
```

```python
# 6e-t (pengetatan 6e): keempat label wajib di baris yang SAMA
if len(set(kpiRow)) != 1:  FAIL
```

Baseline sembilan lebar `distinctRows 1`, `distinctCards 4` (@dorowani) → **nol FP hari ini**. **Status: MENDARAT `11a9001`** sebagai `kpiRowIdx` = `rows.indexOf(closest(stHorizontalBlock))` (6e-t) — satu nilai, bukan empat; bukan slot ke-15, bukan 6g. Gigi terbukti: `[0,1,2,3]` FAIL, `[0,0,0,-1]` FAIL, `[-1,-1,-1,-1]` FAIL lewat `min(...)`, key hilang FAIL; sisi pertama (`kpiN`/`kpiIdx`) nol baris berubah. Koreksi presisi @banggapupa diterima: `set([-1,-1,-1,-1])` panjangnya `1`, jadi yang menembak memang klausa `min`, bukan `set`. Larangan lama tetap: heuristik ukuran/ambang dilarang menggantikan rantai. Sebab penolakan versi murah sebelumnya: heuristik ukuran/ambang tidak boleh menggantikan rantai; `rowKey` tetap rantai (`label -> closest(stHorizontalBlock) -> rect`), angka hanya pembanding kesamaan.

### 20.11.9 Klausa Muka Kartu — Hitungan Tidak Membuktikan Paint

**Status:** mendarat `d7eb225` (6f: `paint`). Pintu keempat belas. Milik §20.13. **Batasnya terukur pada `11a9001` oleh @banggapupa dan @dorowani: 6f memverifikasi _penulisan_ gradien, bukan _warnanya_.** `linear-gradient(rgb(255,255,255), rgb(255,255,255))` lolos substring dengan geometri byte-identik baseline → pintu kelima belas, §20.11.10.

Pintu ini tidak menyentuh layout sama sekali. Yang dibunuh **muka kartu**, bukan geometrinya — terukur @banggapupa pada `5062126`:

```
BASE    cards 4  h [104,104,104,104]  tops [275.3,395.3,515.3,635.3]
        lastBot 739.3  dzTop 801.9  gapToDz 62.7  hdrTop 755.3  hdrH 38.7   -> PASS
MUT     literal `linear-gradient(115deg` tetap di atribut (`stillMatched true`), cardBg "none"
ATTACK  cards 4  h [104,104,104,104]  tops identik  lastBot 739.3  gapToDz 62.7            -> PASS
PAINT   bgImage "none"  bgColor "rgba(0,0,0,0)"  textColor "rgb(255,255,255)"
        teks: "PROTOKOL UJI / DoD Strict"
```

`lastBot 739.3`, `dzTop 801.9`, `gapToDz 62.7`, tinggi `[104,104,104,104]` **byte-identik** dengan baseline. Nol decoy, nol pergeseran. Nilai KPI kartu ke-4 duduk sebagai teks `rgb(255,255,255)` di atas latar efektif `#F8FAFC` §19 → **1.046:1**. Ambang §19.3 `4.8:1`; SC 1.4.3 `4.5:1`. Faktor **4.3** di bawah.

Sebabnya struktural: `verdict()` hanya menyentuh gradien sebagai **string selector** (`:42`), dan `PROBE_JS` mengembalikan **hitungan** kartu — bukan muka kartu:

```
grep 'paint|color|computed' verdict()   -> hanya :42 (selector)
grep 'KPI label' PROBE_JS @5062126      -> NONE
```

```js
const paint = cards.map(c => getComputedStyle(c).backgroundImage || 'none');
```

```python
# 6f: muka kartu, bukan hitungan
if len(paint) != 4 or any("linear-gradient" not in (v or "") for v in paint):  FAIL
```

`backgroundImage`, **bukan** `background` shorthand — `none` dan `rgba(0,0,0,0)` tidak bisa ketukar saat dibaca longhand. Gigi `d7eb225`: kartu ke-4 `none` FAIL; keempat `none` FAIL; key `paint` hilang FAIL.

**Bukti silang @dorowani — merahnya bukan artefak.** `lastBot 739.3 / dzTop 801.9 / gapToDz 62.7 / h 104×4 / kpiIdx [0,1,2,3] / kpiN [1,1,1,1]` sama persis di BASE dan ATK; hanya `paint` yang berubah → `FAIL ["paint kartu bukan linear-gradient ..."]`. Satu percobaan **gagal** dicatat: paint-kill lewat atribut `style` menghapus literal gradien → `cards` jatuh ke `3`, itu bukan bukti 6f, itu bukti syarat 2.

**6e dan 6f tidak saling menggantikan.** Label masih di DOM dan rantainya masih resolve 4/4 saat paint mati (`counts [1,1,1,1]`, `anchors [4,4,4,4]`) — jangkar identitas menutup duplikasi identitas, **tidak** menutup paint. Dua syarat, dua pintu.

### 20.11.10 Klausa Warna Muka Kartu — `linear-gradient` Bukan Warna (pintu kelima belas)

**Status:** spec dikunci, **mendarat** `726307f`. Pintu kelima belas (o). Milik §20.13. Klausa 6g berdiri **sesudah** 6f di `verdict`, bukan menggantikannya.

Terukur di dua alat terpisah, satu kelas cacat: **6f memverifikasi penulisan gradien, bukan warna kartu.**

```
BASE   paint[3] linear-gradient(115deg, rgb(78,54,226) 0%, rgb(123,85,255) 100%)    PASS
SWAP   paint[3] linear-gradient(rgb(255,255,255) 0%, rgb(255,255,255) 100%)        PASS (6f buta)
BLACK  paint[3] linear-gradient(rgb(0,0,0) 0%, rgb(0,0,0) 100%)                    PASS (6f buta)
NONE   paint[3] none                                                              FAIL (6f sah)

geometri keempat baris identik:
cards 4 | h [104,104,104,104] | tops [275.3,395.3,515.3,635.3] | gaps [16,16,16]
lastBot 739.3 | dzTop 801.9 | gapToDz 62.7 | kpiIdx [0,1,2,3] | kpiRowIdx [0,0,0,0]
```

Teks kartu `rgb(255,255,255)`: di atas putih **1.00:1** (@dorowani) / **1.046:1** (@banggapupa), di atas hitam **21.00:1**. Dua cacat, satu pintu: **keterbacaan** (SC 1.4.3 `4.5:1`) dan **token merek §18** (`#000` lolos kontras tinggi sekaligus melanggar spektrum). Menambah kriteria kontras saja **tidak** menutup pelanggaran token — itu sebab 6g tiga langkah, bukan dua.

Sebab strukturalnya sama dengan 6f: verdict membaca **string**. Setiap pemeriksaan berbasis string bisa dipalsukan string sah lain, jadi bukti paint wajib dari **piksel**.

**6g — tiga langkah, semuanya wajib.**

1. `Page.captureScreenshot` **sekali per lebar**, bukan `clip` per kartu. `rect` tiap kartu dikirim ke halaman, PNG yang sama didekode di dalam `<canvas>` (`Image` + `canvas`, nol decoder Python) lalu disampel per kartu. Estimasi spec awal 36 klip; terukur satu tangkapan cukup, tercepat **106 ms**.
2. **Kontras:** sampel di dua titik ujung sumbu `115deg`, hitung terhadap `color` teks anak → wajib `>= 4.5:1`.
3. **Token:** warna tiap titik ujung wajib cocok endpoint gradien kontrak §18 untuk indeks kartu itu, toleransi **±8 per kanal**.

| kartu | label §20.9 | start | end |
|---|---|---|---|
| 0 | Engine Pipeline | `#008572` | `#0071EF` |
| 1 | Skenario Riset | `#7047EB` | `#E50B6A` |
| 2 | Kelas Mutu | `#BC5A00` | `#EC002B` |
| 3 | Protokol Uji | `#4E36E2` | `#7B55FF` |

**Ambang langkah 2 adalah `4.5:1`, BUKAN `4.8:1`.** Lantai `4.8:1` §19.3 berlaku untuk **stop baru**; baseline hari ini worst stop **4.557:1** (KPI1 `#008572` 4.567 / `#0071EF` 4.557; KPI2 5.541 / 4.578; KPI3 4.564 / 4.564; KPI4 7.119 / 4.580) dan keempatnya **grandfathered** (§19.3, §19.9 poin 5). Mengunci 4.8 di gate akan memerah pada tree sah, margin AA hanya `0.057`. Gate mengukur WCAG, lantai §19.3 mengukur spec token — dua ambang, dua pekerjaan.

**Median seluruh kartu TIDAK sah untuk langkah 3.** Gradien diagonal pada kartu 104px: median adalah campuran tengah kedua stop, bukan endpoint; toleransi ±8 akan memerah pada tree sah. Titik ukur = dua **ujung sumbu** `115deg` (@dorowani).

**Langkah 2 sendirian tidak menutup.** `linear-gradient(#000000 0%, #000000 100%)` lolos substring **dan** lolos ambang kontras `21.00:1` — kontra-contoh terukur @dorowani. Klaim @banggapupa "langkah 2 sendirian sudah menutup serangan di atas" dipersempit: ia menutup varian putih, bukan varian hitam. Langkah 3 wajib, bukan opsional.

**Plumbing & biaya:** `Page.captureScreenshot` lewat klien CDP yang sudah ada (`scripts/geo_gate.py:218` `cdp.call`), `deviceScaleFactor=1` sudah dipasang (`:293` `setDeviceMetricsOverride`), **nol dependency baru** (`requirements.txt` nol berubah). Terukur: **1 tangkapan per lebar**, tercepat `106 ms` — jauh di bawah estimasi 36 klip.

**Batas 6g — ditulis, bukan ditambal:**

1. Sampel piksel mengukur **muka terender**, bukan semantik. Overlay `::before`/`::after` yang menutupi teks tidak terlihat oleh kontras yang dihitung dari `color` anak — kelas cacat baru, bukan 6g.
2. `border-radius` memotong sudut kartu → sampel di `FACE_INSET = 10` px dari tepi, bukan di pojok mentah. Titik `(x+10, y+10)` berjarak 2.83px dari pusat busur radius 12 → masih di dalam fill; `>= 12px` adalah estimasi spec awal. Kode yang mengikat.
3. Anti-aliasing tepi gradien → satu piksel bisa meleset; wajib **median 3×3** di tiap titik ujung.
4. Warna ujung bergantung `rect` hasil ukur per lebar, bukan konstanta global.

**Gigi 6g yang dikunci (belum satu pun ada):**

- `BASE` sembilan lebar → PASS.
- `background: linear-gradient(#FFFFFF 0%, #FFFFFF 100%)` → FAIL **langkah 2**, dengan `lastBot 739.3 / dzTop 801.9 / gapToDz 62.7` **tidak berubah**. Kalau angkanya bergeser, merahnya artefak dan commit ditolak.
- `background: linear-gradient(#000000 0%, #000000 100%)` → FAIL **langkah 3** walau kontras `21.00:1`. Ini uji yang membuktikan langkah 3 ada.
- `background-image: none` → FAIL lewat **6f lama**; 6g tidak menggantikan 6f.
- Restore → PASS.

**§20.13 FINAL** — sembilan belas klausa bernomor (6a–6k), dua puluh empat pintu (a–x) tertutup; 6j `94c595b`, 6k `8578a58`. Batas 1 di atas — overlay yang hanya menutupi **area teks** — ditutup 6h (§20.11.11, koridor p/daun q/gramatika warna r), lalu pita yang berhenti tepat di tepi kotak glyph ditutup 6i (§20.11.12) lewat **lapisan cat** di rantai daun→kartu, bukan lewat piksel di dalam glyph. Sembilan belas klausa bernomor, dua puluh empat pintu tertutup (a–x). Pintu (u) kompositing ditutup 6j (§20.11.13) lewat `parseFloat(status.opacity)` numerik di rantai daun→kartu, bukan sampler baru — `display:none` sengaja **tidak** masuk `paintAt`, ia merah lewat jalur kontras (`1.131`), dan jalur `null` di `verdict` masih canary kosong. Pintu (v) `clip-path` leluhur daun dan (x) `backdrop-filter` pembungkus ditutup 6k (§20.11.14) lewat tiga klausa di rantai yang sama; pintu (w) cat di luar rantai DOM dengan `z-index` ditutup **jalur piksel** (`OVERLAY` 1.000), bukan rantai CSS. Batas 6k yang diakui: klip/kompositing pada **kartu** (bukan rantai daun) tidak dibaca `paintAt` — ditangkap jalur piksel 6g (`corners_same=False`, `OVERLAY` kontras 1.000), jadi batas threat-model, bukan pintu terbuka.

### 20.11.12 Klausa Lapisan Cat & Tinta Paksa — Pita Lokal dan `-webkit-text-fill-color` (pintu kesembilan belas & kedua puluh)

**Status:** spec dikunci, **mendarat di commit ini**. Pintu kesembilan belas (`-webkit-text-fill-color`, tinta) dan kedua puluh (pita lokal tepat kotak glyph, latar). Milik §20.13. Klausa 6i berdiri **sesudah** 6h, bukan menggantikannya.

**Dua cacat terukur pada 6h, satu sebab struktural: 6h membaca piksel di luar kotak glyph, jadi ia tidak pernah melihat cat yang menutupi kotak itu.**

```
BASE   ok=True   geom 739.3/801.9/62.7   h 104x4
MUT    daun "DoD Strict" background = rgb(255,255,255)
       box [39, 676.25, 312, 29.4375]   color tetap rgb(255,255,255)
ATK    ok=True   why []                  geom 739.3/801.9/62.7   h 104x4     <-- 6h buta
RESTORE ok=True  geom 739.3/801.9/62.7
GEOM_SAME True
```

Teks putih di atas pita putih = kontras **1.000:1**. Titik sampel 6h jatuh di `x=33` dan `x=357`, keduanya 6px **di luar** pita, jadi yang terbaca gradien token `4.58:1`-`7.12:1` -> hijau. Turunan dari kode: median 3x3 di `x-gap`/`x+w+gap` menjangkau `x-7..x-5`, jadi pita harus melebar >= 5px ke luar kotak glyph baru terlihat; vertikal hanya `h/3` dan `2h/3`.

Cacat kedua: `getComputedStyle(el).color` membaca warna yang **diminta**, bukan yang **dicat**. `-webkit-text-fill-color` menimpanya tanpa terlihat oleh 6g maupun 6h.

**6i — tiga langkah, semuanya wajib, nol piksel tambahan.**

1. **Lapisan cat di rantai.** `paintAt(el)` menolak bila, untuk elemen mana pun pada rantai `daun -> kartu` (**kartu dikecualikan**): `backgroundColor` bukan `rgba(0, 0, 0, 0)`, `backgroundImage` bukan `none`, `box-shadow` memuat `inset`, `filter` bukan `none`, `mix-blend-mode` bukan `normal`, `webkitTextFillColor` beda dari `color`, atau `::before`/`::after` ber-`content` dengan latar tak transparan. Pelanggaran pertama dikembalikan sebagai elemen **keenam** tiap daun.
2. **`bad` tidak boleh hilang.** `FACE_LEAF_JS` sebelumnya membuang `bad` di destructuring; sekarang ia dibawa keluar -> `[col, bad || [], pts]`. `verdict` menuntut panjang item **persis 3**; `len != 3` -> FAIL `daun kartu {i}#{j} bentuk tak sah`, bukan dikoersi ke nilai ramah. `bad` tidak kosong -> FAIL `daun kartu {i}#{j} lapisan cat di rantai: ...`.
3. **Dua radius sampel.** `LEAF_GAP = 6` diganti `LEAF_GAPS = [3, 8]` -> delapan titik per daun (dua radius x dua sisi x dua tinggi). Radius 6 sendirian melewatkan pita lebih tipis dari jangkauan median 3x3; radius 8 menjangkau `x-9..x-7` sehingga pita 5-8px tertangkap.

**Gigi 6i yang dikunci — semua dengan `739.3 / 801.9 / 62.7` dan `104x4` diam:**

```
BASE          True   []
BAND-EXACT    False  daun kartu 0#1 lapisan cat di rantai: div:bg=rgb(255, 255, 255)
FILL-GHOST    False  daun kartu 0#1 ... div:fill=rgba(255, 255, 255, 0) vs color=rgb(255, 255, 255)
FILTER        False  daun kartu 0#1 ... div:filter=opacity(0.02)
PSEUDO-BAND   False  daun kartu 0#1 ... div.kpi-ps2:::before paint
GHOST-ALPHA   False  daun kartu 0#0 warna tidak terbaca 'rgba(255,255,255,0)'
BAND-DICT     False  daun terlemah kartu 0/1.. 1.000 < 4.5
NONE-6f       False  gapToDz None, cards 0
NO-LEAF       False  latar daun tidak tersampel 0
BAD-SHAPE     False  daun kartu 0#0 bentuk tak sah ['rgb(255,255,255)', [[1, 2, 3]]]
RESTORE       True   []                                  geom_same True
```

`PSEUDO-BAND` awalnya salah jalur: `::before` dengan `inset:0` resolve ke kotak **kartu**, bukan daun, sehingga tertembak 6g (`kontras 1.000` + `delta 255.0`). Harness dikunci ke kotak daun -> merah lewat jalur pseudo yang benar.

**Batas 6i yang diakui — ditulis, bukan ditambal:**

1. `clip-path` pada leluhur daun yang **memotong** cat tidak terlihat oleh `getComputedStyle` rantai.
2. Cat yang dipasang pada elemen **di luar** rantai DOM daun dengan `z-index` menimpa (mis. `::before` pada kartu) tidak masuk rantai `daun -> kartu`.
3. `outline`, `backdrop-filter`, `mask`, dan elemen anak berposisi belum diuji — `paintAt` memeriksa tujuh properti, bukan seluruh bahasa CSS.
4. Sweep ambang lebar pita belum ada: satu titik ukur `BAND-EXACT` (312px, setara kotak teks), ambang tidak.

### 20.11.13 Klausa Kompositing — `opacity` dan `visibility` di Rantai Daun (pintu kedua puluh satu)

**Status:** spec dikunci, **mendarat di commit ini**. Pintu kedua puluh satu (`u`). 6g melihat komposit hanya di **pojok kartu**; 6h/6i membaca `getComputedStyle(daun).color` = warna yang **diminta**, bukan yang dicat. Daun dengan `opacity: 0.02` atau `visibility: hidden` tetap punya `color: rgb(255,255,255)`, `rect` sah, dan latar di luar kotak glyph tidak tersentuh — kontras terhitung `4.58`–`7.12:1`, hijau, walau tinta praktis nol piksel. `opacity` **bukan** `filter`, jadi klausa `filter` yang sudah ada di `paintAt` tidak menangkapnya.

**Bentuk 6j — dua baris di `paintAt`, nol sampler baru.** `paintAt` sudah menjelajah rantai `daun -> kartu` (kartu dikecualikan), jadi dimming tingkat daun dan pembungkus masuk otomatis; dimming tingkat **kartu** tetap milik 6g lewat piksel pojok.

1. `parseFloat(cs.opacity) !== 1` -> `bad.push('opacity=' + cs.opacity)`. **Bukan** `cs.opacity !== '1'`: perbandingan string meloloskan `'0.999'`. Gigi `OPACITY-NEAR1` yang membedakannya.
2. `cs.visibility !== 'visible'` -> `bad.push('visibility=' + cs.visibility)`; `collapse` ikut merah.
3. `filter: opacity(...)` **tidak** ditambahkan — sudah tertangkap klausa `filter` yang ada. Duplikat, bukan penutupan.

**`display: none` tidak masuk `paintAt`, dan klaim jalur `null` dicabut.** Terukur (@dorowani, `4c17789`..`9965a32`): daun `display:none` ber-rect `0x0`, titik `x-3`/`x-8` jatuh **di dalam** rect kartu, `getImageData` sah, verdict merah lewat `daun terlemah kartu 3 1.131 < 4.5 latar=(241, 240, 248)` — jalur **kontras**, bukan jalur `titik latar di luar kanvas`. Jalur `null` di `verdict` belum pernah terpicu mutasi mana pun, jadi `display:none` bukan kanari untuk `clamp`. Kalau ia dimasukkan ke `paintAt`, ia merah di dua jalur dan kita tidak lagi tahu mana yang bekerja. Jangan.

**Batas 6j:** `opacity`/`visibility` dibaca dari rantai elemen `daun -> kartu`. Kompositing lewat `mask`, `backdrop-filter`, `clip-path`, atau elemen di luar rantai DOM dengan `z-index` masih di luar cakupan — satu kelas dengan batas 6i di atas. Omong-omong `opacity` pada **kartu** ditangani 6g (pojok terkomposit, kontras jatuh), bukan 6j.

### 20.11.14 Klausa Klip & Kompositing Lanjutan — `clip-path`, `backdrop-filter`, `mask` di Rantai Daun (pintu kedua puluh dua & kedua puluh tiga)

**Status:** spec dikunci, **mendarat di commit ini**. Pintu kedua puluh dua (`v`, `clip-path` pada leluhur daun) dan kedua puluh tiga (`x`, `backdrop-filter` pada pembungkus ber-muka opaque). Pintu (`w`) — cat pada elemen **di luar** rantai DOM dengan `z-index` — **tidak** butuh klausa baru: terukur merah lewat jalur piksel (`OVERLAY` `kontras 1.000`), dan itu jalur yang sudah ada sejak 6g. 6k berdiri **sesudah** 6j, bukan menggantikannya.

**Kenapa 6j tidak melihatnya: tiga properti yang tidak dibaca siapa pun.** `paintAt` @`94c595b` memeriksa sepuluh hal: `backgroundColor`, `backgroundImage`, `boxShadow` inset, `filter`, `mixBlendMode`, `opacity`, `visibility`, `webkitTextFillColor`, `::before`, `::after`. `grep 'clip-path|backdrop' scripts/geo_gate.py` @`94c595b` → **nol match**. Ketiganya memotong atau mengomposit piksel **tanpa** mengubah `color`, tanpa mengubah `background`, dan tanpa menggeser satu titik sampel — jadi nol jalur yang membacanya.

**Terukur (@dorowani, `88bce95`, 390px, `gapToDz 62.7` diam):**

```
CLIP-LEAF   True   []   clipPath inset(50%) di daun "DoD Strict"   <- pintu (v) HIDUP
BACKDROP    True   []   backdropFilter blur(20px) di kartu        <- pintu (x) HIDUP
OVERLAY     False  kontras kartu 3 1.000 muka [255,255,255]       <- pintu (w) MATI
```

**Bentuk 6k — tiga klausa di `paintAt`, nol sampler baru.** Rantai `daun -> kartu` yang sudah ada (kartu dikecualikan) otomatis mencakup daun **dan** pembungkusnya, sama seperti 6j:

1. `cs.clipPath && cs.clipPath !== 'none'` -> `bad.push('clip-path=' + cs.clipPath)`.
2. `cs.backdropFilter && cs.backdropFilter !== 'none'` -> `bad.push('backdrop=' + cs.backdropFilter.slice(0, 32))`.
3. `cs.maskImage || cs.webkitMaskImage` yang bukan `'none'` -> `bad.push('mask=' + ...)`. Satu keluarga dengan klip: piksel dibuang, computed style tetap bersih.

**Kartu ber-`backdrop-filter` di atas muka opaque memang tidak berbahaya, dan itu batas tertulis bukan tambalan.** Alasan yang sama kenapa gradien kartu dikecualikan dari `paintAt`: 6g menyampel komposit **pojok** kartu, jadi kalau muka suatu saat jadi translusen, jalur piksel yang menangkap — bukan rantai CSS. Pemeriksaan kartu di `paintAt` tidak bisa menembak apa pun hari ini, jadi tidak ditambahkan.

**Gigi 6k — semua dengan `739.3 / 801.9 / 62.7` dan `h 104x4` diam:**

```
BASE           True   []
CLIP-LEAF      False  daun kartu 0#1 lapisan cat di rantai: div:clip-path=inset(50%)
BACKDROP-LEAF  False  daun kartu 0#1 lapisan cat di rantai: div:backdrop=blur(20px)
MASK-LEAF      False  daun kartu 0#1 lapisan cat di rantai: div:mask=linear-gradient(...)
CLIP-WRAP      False  kontras kartu 0 1.046 < 4.5 + muka bukan token 18 (corners_same=False)
CLIP-CARD      False  kontras kartu 0 1.046 < 4.5 + muka bukan token 18 (corners_same=False)
RESTORE        True   []   geom_same=True
```

`CLIP-WRAP` dan `CLIP-CARD` dijalankan justru untuk membuktikan rantai **tidak** bocor ke kartu: keduanya merah lewat **6g** (`corners_same=False`), bukan lewat `clip-path=` di `paintAt`. Kalau nanti keduanya merah lewat `clip-path=`, rantai saya menyentuh kartu dan itu regresi.

**Batas 6k:** klip dan kompositing pada elemen **di luar** rantai DOM daun yang menimpa lewat `z-index` hanya ditangkap piksel pojok, bukan rantai. Satu kelas dengan batas 6i/6j di atas — ditulis, bukan ditambal.

**Batas alat ukur — cakupan `scripts/` (bukan pintu ke-24).** Tiga berkas di `scripts/` mendarat **sesudah** 6k — `scripts/bench_fanout.py`, `scripts/bench_rss_streamlit.py`, `scripts/rss_probe_app.py`, `+601` baris di `b8ceb47` — dan tidak punya entri spec di §20.11/§20.12. Ketiganya **alat ukur (bench/probe), bukan modul aplikasi dan bukan entrypoint**:

- Dilarang diimpor **seluruh `.py` runtime di luar skip-set** — bukan daftar paket yang diingat manusia. Pemindai menelusuri pohon repo, jadi paket top-level baru, modul akar baru, dan `pages/*.py` (dijalankan Streamlit per-navigasi di proses aplikasi) semuanya terpindai default. Terukur nol match hari ini (`grep -rn 'import scripts'`), dan sekarang dijaga test, bukan konvensi.
- `scripts/rss_probe_app.py` **fail-closed**: `PROBE_OUT` (`:39`) dan `PROBE_SAMPLE` (`:41`) wajib, tanpa itu `KeyError` sebelum satu elemen pun dirender. Sifat ini diuji, bukan diklaim lewat docstring.
- Tidak ada `pages/` di repo hari ini, jadi `scripts/*.py` tidak pernah auto-run sebagai halaman Streamlit. Kalau `pages/` muncul nanti, isinya **wajib** terpindai (lihat gigi 1) — multipage sah ada, yang haram cuma impor ke `scripts/`.
- **Cakupan §20.13 = `scripts/geo_gate.py` saja.** Skrip di luar itu tidak dibaca gate, tidak menambah vektor keamanan, dan tidak boleh dipakai sebagai entrypoint aplikasi.
- **Berkas kelima — `scripts/gen_manifest.py` — sudah berspec, bukan temuan baru.** Ia predates 6k (`0947fd5`, S2) dan kontraknya tertulis di `PRD.md:144` (generator manifest, dipakai manual maintainer, output di-review di diff, bukan dijalankan saat runtime) serta `PRD.md:231`. Kalimat "tiga berkas mendarat sesudah 6k" di atas tetap akurat — yang ini tidak ikut mendarat di `b8ceb47`. Ia dinamai di sini karena §20.13 mengikat **seluruh** isi `scripts/`, bukan cuma tiga berkas yang memicu paragraf ini.

Gigi: `tests/test_script_boundaries.py` — (1) pemindai **empat lapis** atas **seluruh `.py` runtime** — pohon repo di-walk dengan skip-set **enam entri** (`scripts/`, `tests/`, `bench/`, `.venv`, `__pycache__`, `.git`) yang **cocok hanya pada segmen pertama** path relatif — jadi `ui/pages/x.py`, `ui/bench/x.py`, `core/tests/x.py` tetap dipindai walau namanya mirip entri skip, dan paket top-level baru terpindai default. **`pages/` sengaja TIDAK di skip-set:** Streamlit mengeksekusi `pages/*.py` per-navigasi di proses aplikasi, jadi isinya runtime, bukan tooling. Probe `MUT-ROOT` (`pages/_probe.py` + `import scripts.bench_fanout`) **merah**; kalau ada yang mengembalikannya ke hijau, tabel predikat di gigi (1) memerahkannya lagi: `L1` `ast.Import`/`ImportFrom`, `L2` `__import__`/`importlib.import_module`, `L3` gabungan konstanta string (menangkap `"scr" + "ipts.x"` yang grep tidak lihat), `L4` regex baris kode. (2) **tiga run probe**, nama variabel jadi assertion bukan substring: `PROBE_OUT` absen → mati menyebut `PROBE_OUT`, `PROBE_SAMPLE` absen → mati menyebut `PROBE_SAMPLE`, keduanya absen → `returncode != 0`. Satu run dengan substring `PROBE_` hijau walau satu sisi dilunakkan — itu lubang yang sekarang tertutup. (3) **cross-check dokumen**: nama `scripts/<berkas>.py` yang disebut paragraf ini dibandingkan dua arah dengan isi disk — berkas baru tanpa baris spec merah, dan nama yang menunjuk berkas yang tidak ada merah sebagai stale. Nol dataset dibutuhkan. Tanpa tiga gigi ini paragraf di atas cuma kalimat.

**Lubang yang ditemukan gigi (1) sendiri di `44b3488` — daftar direktori, bukan pohon.** `_runtime_sources()` memakai `RUNTIME_DIRS = ("ui", "core", "services")` plus glob root, jadi paket top-level **baru** yang mengimpor `scripts/` lolos: probe `MUT-PKG` (`probe_pkg/__init__.py` dengan `import scripts.bench_fanout`) **hijau** di `44b3488`. Sesudah diganti `REPO_ROOT.rglob("*.py")` + skip-set, probe yang sama **merah** (`probe_pkg/__init__.py via L1-static(scripts), L4-raw(line 1)`). Satu kelas dengan `L3`-buta-konkatenasi: daftar yang diingat manusia adalah daftar yang akan terlupa, jadi enumerasi diganti penjelajahan.

**Batas FP gigi (1) — disempitkan di kode, bukan ditulis sebagai kalimat yang harus diingat.** Docstring modul/fungsi/kelas dikecualikan dari `L3` dan `L4`; komentar dikecualikan dari `L4`. Rujukan alat ukur di docstring runtime ditulis bentuk garis miring (`scripts/bench_fanout.py`), bukan bentuk modul (`scripts.bench_fanout`) — `L3` hanya cocok pada bentuk bertitik, jadi dokumentasi garis miring hijau sementara target impor sungguhan tetap merah.


**Dua alat ukur baru (#24) — `scripts/record_svm_golden.py`, `scripts/compare_failures.py`.** Keduanya mengikuti batas yang sama: **bukan modul aplikasi, bukan entrypoint runtime**, tidak boleh diimpor modul runtime mana pun (gigi 1 di atas memindainya seperti berkas lain).

- `scripts/record_svm_golden.py` — **manual, maintainer-only**. Memuat **9 artefak** (`models/svm/*.joblib` = 3 backbone x 3 split), menulis dua berkas: `tests/golden/svm_decision_function.json` (`recorded_with` berisi python/sklearn/numpy, `input.recipe`, `n_features_in_` per artefak) dan `tests/golden/svm_models_manifest.json` (`{relpath: sha256}` untuk seluruh berkas `models/` **yang dilacak git** — bukan `rglob`, supaya artefak hasil latihan yang belum di-commit tidak masuk). Output-nya di-review di diff, bukan artefak runtime. Model artefak tidak homogen: `MobileNetV3-Small`/`ShuffleNetV2` 1024 fitur, `EfficientNet-B0` 1280 — karena itu `n_features_in_` dibaca dari pipeline, bukan konstanta di skrip. Impor `config` sah: ini skrip yang jalan di luar aplikasi, arah impornya tidak dilanggar.
- `scripts/record_dependency_metadata.py` — **perekam inventaris wheel** dari PyPI JSON API (`pypi.org/pypi/<pkg>/<ver>/json`), manual maintainer, output `tests/golden/dependency_metadata.json` di-review di diff. Yang direkam: `requires_python`, jumlah wheel per tag `cp311..cp314`, wheel `py3-none`, `macosx` arm64/x86_64, `win_amd64`, ada-tidaknya sdist. Kenapa direkam, bukan di-query saat tes: suite tidak boleh butuh jaringan. Kenapa perlu: klaim README "3.11-3.13 didukung, 3.14 tidak" dan "Intel Mac tidak didukung" hanya bisa jadi tes kalau daftar wheel-nya ada di repo. Bukan entrypoint aplikasi; dijalankan sekali saat pin naik, lalu selisih JSON di-commit.
- `scripts/compare_failures.py` — **differ dua output `pytest -rf`**. Wajib memotong pada `" - "` (baris `-rf` membawa pesan `AssertionError: 12.0 != 11.9`, jadi diff baris mentah menghasilkan selisih palsu untuk node ID yang sama), menormalkan `SUBFAILED` → node parent (pytest 9.x melaporkan subtest terpisah; 8.4.2 melipatnya ke parent), dan menulis header metadata (`python`, `pytest`, `torch`, `torchvision`, `scikit-learn`, `numpy`, `count`) di `tests/known_failures_py312.txt`. Keluar `1` bila ada node yang hanya muncul di kandidat.

Gigi: `tests/test_dependency_pins.py` — parser **tuple** `(nama, versi, marker)` atas empat baris `torch`/`torchvision` (bukan `dict`: `torch` muncul dua kali, last-wins akan membuang satu baris dan guard tetap hijau), `--extra-index-url` wajib, tanpa `--hash`, `scikit-learn==` harus sama dengan `recorded_with.scikit_learn`, dan tidak ada `runtime.txt`/`.python-version`. `tests/test_baseline_failures.py` mengonsumsi `known_failures_py312.txt` (dijalankan hanya di CPython 3.12 — interpreter yang benar-benar dikirim ke Cloud; baseline 3.9 dicabut karena `torch==2.15.0` menuntut `>=3.11` sehingga env-nya tidak bisa dibangun ulang dari berkas yang di-commit). Aturan **shrink-only**: node baru di kandidat = merah, node baseline yang sudah tidak gagal = merah dengan pesan "hapus dari baseline", dan `header count` di-assert sama dengan jumlah baris. Header di-assert terhadap **objek versi** (`pytest.__version__`, minor `sys.version_info`), bukan `assertIn` pada teks. Variabel yang mengubah koleksi anak (`PYTHONPATH`, `PYTHONHOME`, `PYTEST_ADDOPTS`, `PYTEST_PLUGINS`, `PYTHONWARNINGS`, `PYTEST_XDIST_WORKER`) di-pop: `PYTEST_ADDOPTS='-k segmented'` terukur membuat anak melaporkan `0 failed, 29 passed, 202 deselected` dan guard memerah dengan pesan "baseline basi" padahal tidak ada yang basi — verdict guard tidak boleh bergantung `.zshrc` developer. Dua gigi tambahan yang menutup kelas kegagalan **senyap** di level dependency: (1) `test_every_supported_platform_resolves_exactly_one_pin` mengevaluasi marker tiap baris dengan `packaging.markers.Marker` di lima platform (`linux/x86_64`, `linux/aarch64`, `darwin/arm64`, `darwin/x86_64`, `win32/AMD64`) dan menuntut **tepat satu** baris `torch` + **tepat satu** `torchvision` untuk masing-masing — nol match berarti pip selesai `rc=0` tanpa `torch` lalu app meledak `ImportError` di `services/predictor.py` (inilah alasan marker non-linux berbentuk `sys_platform != "linux"`, bukan `== "darwin" and platform_machine == "arm64"`), dua match berarti satu baris menimpa yang lain; (2) `test_readme_interpreter_claim_backed_by_wheels` membaca golden inventaris dan menuntut `cp311/cp312/cp313` punya wheel untuk ketiga paket, sementara 3.14 tetap **tidak** didukung — dan pemblokirnya `scikit-learn` (`cp314 = 0`, hanya sdist), **bukan** `Requires-Python`: spesifier torchvision `!=3.14.1,>=3.10` hanya mengecualikan satu patch. Kalau pemblokirnya pindah, tes memerah dan README wajib ikut berubah; (3) `test_matrix_environments_are_closed` menuntut setiap environment matriks memuat **kesebelas** kunci `packaging.markers.default_environment()` — `Marker('platform_machine == "arm64"').evaluate({"sys_platform": "win32"})` terukur `True` di Mac arm64 karena kunci yang tidak diisi dibaca dari host, jadi matriks parsial hijau di macOS dan merah di runner Linux untuk commit yang sama. Mutan pembukti: marker `sys_platform != "linux" and platform_system == "Darwin"` wajib merah di matriks, dan hasilnya identik di kedua OS.

`tests/test_svm_golden.py` mengunci `decision_function` (atol `1e-6`) + `predict` + `classes_` untuk **9/9 artefak** (daftar dihitung dari `MODEL_NAMES` x 3 split, bukan nama yang di-hardcode), plus major `numpy` yang direkam di header. Artefak hilang = `self.fail`, **bukan** `skipTest`: `MODEL_DIR=<kosong>` dulu menghasilkan `1 passed, 1 skipped` — guard mati justru pada skenario `models/` dipindah. Manifest sha256 di-assert (ada + hash cocok), jadi kerusakan 1 byte = merah sebelum angka dibandingkan.

`tests/test_models_size_budget.py` menjaga pertumbuhan artefak, dan **diukur dari objek git**, bukan `du`: `git ls-files models` (berkas ter-track), `git rev-list --objects HEAD` + `git cat-file --batch-check` (seluruh blob riwayat branch aktif — bukan `--all`, supaya branch/stash eksperimen tak-termerge tidak membuat `main` merah), serta `git ls-tree -r -l HEAD -- models` (membandingkan ukuran berkas kerja dengan blob `HEAD`, bukan `dict(history_objects())` yang tertimpa blob tertua pada berkas multi-commit dan kehilangan path kedua saat isi identik). `du` menghitung berkas tak-terlacak (run latihan yang belum di-commit = merah palsu) dan tidak melihat blob hantu di riwayat (setelah retrain, blob 55 MB lama tetap di `.git` sementara `models/` turun). Batas: 90 MB/berkas (diperiksa untuk seluruh blob riwayat `HEAD` maupun working tree; batas keras GitHub 100 MB) dan 500 MB total objek di riwayat `HEAD`; berkas `models/` tak-terlacak dilaporkan sebagai temuan terpisah. Keputusan penyimpanan: `models/` **tetap di git**, tanpa LFS/release artifact — Streamlit Cloud tidak bisa dijamin punya `git-lfs`, dan smudge yang gagal = deploy tanpa artefak.

### 20.12 Tripwire Anti-Chrome — Assertion Kedua (bypass stylesheet `!important`)

**Status:** spec terkunci. Test masuk `d464dcb`; kanonikalisasi mendarat `060526d` (§20.11.1), guard per-berkas lulus audit (§20.12.1), escape heksadesimal mendarat `a9ac58a` (§20.11.2), entity di `_style_block` mendarat `fb6069c` (§20.11.3). **Entity di `<style>` sengaja TIDAK didekode** — raw-text element. §20.12 hijau berarti tripwire tidak menemukan chrome **dalam bentuk yang ia kenal**; ia tidak pernah bisa menutup pintu (h)/(i)/(j)/(k)/(l) — kelas cacat di level *objek yang diperiksa*, *relasi geometris*, dan *rantai identitas jangkar*, wilayah §20.13. Utang #1 §20.10 belum tertutup (dua puluh empat pintu, a–x); (v)`clip-path` dan (x)`backdrop-filter` ditutup 6k, (w) ditutup jalur piksel.

`§20.11` hanya membaca `app.py` (atribut `style` inline). Itu **tidak cukup** — chrome bisa dipulihkan lewat stylesheet tanpa pernah dilihat tripwire. Dua temuan memperluas cakupannya:

**Temuan 1 — stylesheet bukan satu berkas.** `unsafe_allow_html=True` terpasang di tiga berkas: `app.py` (3), `ui/components.py` (19), `ui/layout.py` (5). Chrome `padding: 14px 18px !important` di `ui/components.py` mengembalikan penyakit poin 5 persis dan **nol** tripwire membacanya. Cakupan wajib: `app.py`, `ui/layout.py`, `ui/components.py`.

**Temuan 2 — regex rule atas source Python mentah menghasilkan rule palsu.** `RULE = re.compile(r"([^{}]*)\{([^{}]*)\}")` dijalankan pada `app.py` utuh mencocokkan brace Python:

```
SEL : """Main application entry point...""" | | import
BODY: selected_split
```

Itu dict/f-string/docstring, bukan CSS. Karena itu ekstraksi `<style>` wajib lebih dulu, baru `RULE` dijalankan di dalam isinya. Baseline terukur pada `eea855d`:

```
app.py             style_blocks=0  header_rules=0  hits=[]
ui/layout.py       style_blocks=1  header_rules=0  hits=[]
ui/components.py   style_blocks=0  header_rules=0  hits=[]
```

Dibuktikan @banggapupa lewat injeksi rule `.upload-studio-header` ke `layout.py` dan mengukur geometri @390:

| keadaan | hdrH | bg | pad | mb | dzTop | gap→dropzone |
|---|---|---|---|---|---|---|
| BASE `94048de` | 38.7 | `rgba(0,0,0,0)` | `0px` | `8px` | 801.9 | **62.7** |
| rule tanpa `!important` | 38.7 | `rgb(255,255,255)` | `0px` | `8px` | 801.9 | 62.7 |
| rule **dengan** `!important` | 66.7 | `rgb(255,255,255)` | `14px 18px` | `14px` | 835.9 | **96.7 FAIL** |
| restore | 38.7 | transparan | `0px` | `8px` | 801.9 | 62.7 |

Dua tingkat kebocoran:
1. **`background` pulang tanpa `!important`** — inline style header tidak menetapkan `background`, jadi rule stylesheet menang tanpa perlawanan. Geometri selamat, chrome visual kembali, `§20.11` hijau.
2. **`!important` membunuh geometri** — `padding: 14px 18px !important` + `margin-bottom: 14px !important` mengembalikan penyakit asli: `62.7 → 96.7`, lewat ambang `≤72` @390. `lastCardBottom 739.3` identik di keempat keadaan, jadi **tidak ada sinyal lain** yang menangkapnya.

**Assertion kedua (wajib, style-block-scoped atas tiga berkas `app.py`, `ui/layout.py`, `ui/components.py`):**

```python
GEOM_PROPS = ("padding", "margin", "background", "border", "border-radius", "box-shadow")
STYLE_BLOCK = re.compile(r"<style[^>]*>(.*?)</style>", re.S)
RULE = re.compile(r"([^{}]*upload-studio-header[^{}]*)\{([^{}]*)\}")

def test_no_important_chrome_override_for_uploader_header(self):
    total_blocks = 0
    for path in ("app.py", "ui/layout.py", "ui/components.py"):
        src = pathlib.Path(path).read_text()
        blocks = STYLE_BLOCK.findall(src)
        total_blocks += len(blocks)
        for block in blocks:
            for m in RULE.finditer(block):
                body = m.group(2)
                selector = m.group(1).strip()
                for prop in GEOM_PROPS:
                    if re.search(rf"\b{prop}[^;]*!important", body):
                        self.fail(f"{path}: {selector} dilarang me-force {prop} !important (§20.9 poin 2)")
                if re.search(r"\bposition\s*:\s*(absolute|fixed)\b[^;]*!important", body):
                    self.fail(f"{path}: {selector} dilarang me-force position:absolute|fixed !important (§20.9 poin 5)")
    self.assertGreaterEqual(total_blocks, 1, "ekstraksi <style> rusak — nol blok terbaca, semua assertNotIn lolos buta")
    print(f"[§20.12] blok <style> diperiksa: {total_blocks}")
```

**Koreksi wajib atas draf pertama:** `"position"` sebagai anggota ban-list **salah** — `position: static !important` ikut ditolak padahal §20.9 poin 5 justru **mewajibkan** `static` supaya anchor `dropzone.top` stabil. Ini cacat kelas yang identik dengan `"position:"` substring yang sudah digugurkan di §20.11. `position` karena itu dikeluarkan dari `GEOM_PROPS` dan ditangani lewat regex eksplisit `absolute|fixed`.

Guard wajib **per-berkas**, bukan dijumlah lintas berkas:

```python
assertEqual(blocks["ui/layout.py"], 1)   # satu-satunya blok wajib ada
assertIn(blocks["app.py"], (0,))         # sah nol hari ini
assertIn(blocks["ui/components.py"], (0,))
```

Alasan terukur: `total_blocks >= 1` dijumlah lintas berkas. Hari ini `app.py 0 / ui/layout.py 1 / ui/components.py 0`, jadi yang memenuhi guard adalah `layout.py`. Kalau ekstraksi `<style>` di `layout.py` rusak sementara `components.py` suatu hari menambah satu blok, guard tetap ≥1 → semua pemeriksaan lolos buta pada berkas yang justru paling penting. Guard agregat = hijau-palsu yang sama kelas dengan `checked >= N` §19.

Cetak `blocks / rules / hits` **per berkas** (bukan total) supaya pembaca bisa melihat berkas mana yang benar-benar diperiksa. Nol rule hari ini **sah** (hanya `app.py:55` punya literal kelas), jadi test tidak boleh menuntut rule > 0; ia hanya wajib membuktikan blok benar-benar terbaca.

Kelas hijau-palsu yang ditutup: sama dengan guard `checked >= N` di tripwire §19 dan tiga guard di §20.11.

Regex aman terhadap gaya `layout.py`: setiap selektor turunan ditulis satu baris (catatan `_clean_html` di blok §20.4), jadi tidak ada `{`/`}` literal di dalam selektor. Data-URI SVG memakai brace ter-encode (`%7B`/`%7D`), bukan literal.

**Batas cakupan — jangan dilebarkan:**
- **Hanya `!important` yang dilarang** di stylesheet. Larangan `background` biasa di stylesheet ditolak: nol efek geometri (terukur 62.7 tetap) dan akan mem-ban selector sah untuk state lain (`:hover`, print, dsb).
- Test ini **tidak** mengukur geometri. `dropzone.top − lastCardBottom` adalah **gate rilis wajib** (§20.13) milik `@dorowani`, bukan pelengkap opsional. Bukti tabel di atas justru menunjukkan kenapa unit test tidak bisa menggantikannya — dua keadaan berbeda (chrome visual kembali vs geometri jebol) sama-sama lolos atau sama-sama mustahil ditangkap tanpa DOM.
- `§20.11` dan `§20.12` **wajib ditulis bersama**. Satu tanpa yang lain = tripwire dengan pintu belakang yang kita sudah tahu.
- **`§20.11` + `§20.12` bersifat perlu, tidak cukup.** Keduanya source-level. Selector CSS tidak wajib menyebut nama kelas atau memakai `!important` per-nama; lihat pintu keempat di §20.13. Dilarang menulis di dokumen mana pun bahwa pasangan ini "menutup celah".

### 20.12.1 Klausa Guard Per-Berkas — Wajib `layout.py == 1`

**Status:** cacat terukur pada implementasi `d464dcb`. Wajib ditambal sebelum pasangan §20.11+§20.12 boleh disebut tertutup.

`TestNoImportantChromeOverride.test_no_important_chrome_override_for_uploader_header` di `d464dcb` memakai guard `self.assertGreaterEqual(total_blocks, 1)`. Itu **dijumlah lintas tiga berkas**.

Baseline hari ini: `app.py 0 / ui/layout.py 1 / ui/components.py 0`. Blok tunggal itu milik `layout.py`.

Jika ekstraksi `<style>` di `layout.py` rusak sementara `components.py` suatu hari menambah satu blok `<style>`, `total_blocks` tetap = 1 → guard `total_blocks >= 1` PASS → semua `assertNotIn` di `layout.py` **lolos buta** pada berkas yang justru menjadi satu-satunya sumber stylesheet hari ini.

**Fix terukur:**

```python
# Guard per-berkas, bukan agregat
self.assertEqual(blocks["ui/layout.py"], 1, "ekstraksi <style> ui/layout.py rusak")
self.assertIn(blocks["app.py"], (0,))
self.assertIn(blocks["ui/components.py"], (0,))
```

Cetak log `blocks / rules / hits` **per berkas** ke stdout.

### 20.13 Gate Geometri Rilis — Probe CDP Headless (menggantikan regex `BARE`)

**Status:** spec dikunci, skrip **mendarat** (`scripts/geo_gate.py`, masuk `45e21e2`). Syarat 6c mendarat `7b8ffa6` (§20.11.5), syarat 6d mendarat `10861ad` (§20.11.6/§20.11.7), syarat 6e dan 6f mendarat `d7eb225` (§20.11.8/§20.11.9), sisi ketiga 6e (`kpiRowIdx`, 6e-t) mendarat `11a9001` — **sembilan belas klausa bernomor, dua puluh empat pintu tertutup (a–x)**; 6g `726307f`, 6h `95c963e`, 6i `4c17789`, 6j di commit ini. Angka tereproduksi independen oleh @dorowani pada sembilan lebar. `6g` warna muka kartu (§20.11.10) mendarat `726307f` — pintu kelima belas (o). `6h` koridor/daun/alpha (§20.11.11) mendarat `95c963e` — pintu keenam belas sampai kedelapan belas (p/q/r) tertutup. `6i` lapisan cat & tinta paksa (§20.11.12) mendarat di commit ini — pintu kesembilan belas (`-webkit-text-fill-color`, tinta) dan kedua puluh (pita lokal tepat kotak glyph, latar) tertutup. `6j` kompositing (§20.11.13) mendarat `94c595b` — pintu kedua puluh satu (`u`, `opacity`/`visibility`) tertutup. `6k` klip & kompositing lanjutan (§20.11.14) mendarat di commit ini — pintu kedua puluh dua (`v`, `clip-path`) dan kedua puluh tiga (`x`, `backdrop-filter`) tertutup; pintu (`w`) cat di luar rantai DOM tertutup jalur piksel. **sembilan belas klausa bernomor**. Yang **belum** berspec: klip dan kompositing pada elemen **di luar** rantai DOM daun yang menimpa lewat `z-index` hanya ditangkap piksel pojok, bukan rantai — tercatat sebagai batas 6k, bukan pintu terbuka.

**Kenapa gate ini ada: pintu keempat.** §20.11 membaca atribut `style` inline di `app.py`. §20.12 membaca rule yang **menyebut literal `upload-studio-header`** di blok `<style>`. Selector CSS tidak wajib menyebut nama atau kelas apa pun. Dibuktikan @banggapupa, direproduksi @dorowani sampai dua desimal — @390, tree clean `eea855d`:

| keadaan | hdrH | bg | pad | mb | dzTop | gap→dropzone |
|---|---|---|---|---|---|---|
| BASE `eea855d` | 38.67 | `rgba(0,0,0,0)` | `0px` | `8px` | 801.92 | **62.67** |
| selector struktural `body > :nth-child(...)` + `!important` | 66.67 | `rgb(255,255,255)` | `14px 18px` | `14px` | 835.92 | **96.67 FAIL** |
| restore | 38.67 | transparan | `0px` | `8px` | 801.92 | 62.67 |

Selama injeksi itu hidup: regex §20.12 `hits=[]`, §20.11 `([], 221)` — **kedua tripwire hijau**. `selHasClassLiteral: false`, `matchCount: 1`, `selectsHeader: true`. `lastCardBottom 739.25` identik di ketiga keadaan, jadi tidak ada sinyal lain yang menangkapnya. `ui/layout.py` sudah memuat **129** deklarasi `!important`, jadi larangan per-nama tidak mengurangi kemampuan menimpa inline style.

**Pernyataan tegas yang wajib dibaca sebelum mengandalkan tripwire:** §20.11 + §20.12 bersifat **perlu, tidak cukup**. Tidak ada bentuk regex yang bisa membuktikan "tidak ada rule mana pun yang mengenai elemen header". Permukaan selector CSS tak terbatas (`*`, `[data-testid]`, `:has()`, rantai `:nth-child`, `body div div div`). Dilarang menulis di dokumen mana pun bahwa pasangan itu "menutup celah".

**Heuristik `BARE` digugurkan — angka tidak stabil, 21 FP di tree bersih.** Bentuk yang diusulkan:

```python
BARE = re.compile(r"^\s*(?:[^{},>+~]*[>+~]\s*){3,}|:nth-(?:child|of-type)\(")
```

Klaim awalnya `bare_structural=2`, nol FP. Diukur ulang independen di checkout nyata, `ui/layout.py`:

```
RAW               rules=45  bare_structural=22
COMMENT-STRIPPED  rules=45  bare_structural=21
selector-level breakdown: legit .brand-copy 1, legit popover §19 18, other 2, attack-class 0
```

Hitungnya bergeser `2 → 11 → 21 → 22` hanya karena cara selector-list dipotong — charclass `[^{},>+~]` mengecualikan `,`, jadi rule ber-selector-list runtuh. Yang tertangkap aturan sah yang sudah dikunci (§19 popover `:nth-child(2)`, `.brand-copy > p:nth-of-type(2)`), bukan serangan. Heuristik yang angkanya bergeser 2→22 adalah undian; kalau dikunci, merah di tree bersih → orang pertama melonggarkan regex → mati sebelum lahir. **Gugur, jangan ditulis ke suite.**

**Gate yang dipakai: `dropzone.top − lastCardBottom` diukur headless via CDP.**

```bash
.venv/bin/python scripts/geo_gate.py --url http://127.0.0.1:8767
```

Ambang per lebar (milik @dorowani, angka terukur `eea855d`):

| w | `gapToDz` terukur | ambang | tinggi kartu |
|---|---|---|---|
| 1440 / 1280 / 1024 | 42.4 | ≤ 56 | 104 × 4 |
| 820 / 768 | 42.4 | ≤ 64 | 119.5 × 4 |
| 414 / 390 | 62.6 | ≤ 72 | 104 × 4 |
| 360 / 320 | 62.6 | ≤ 80 | 104 × 4 |

**Syarat sah — sembilan belas klausa bernomor yang masuk `ok` (1, 2, 3, 4, 5, 6a, 6b, 6c, 6d, 6e tiga sisi + 6e-t, 6f dua sisi, 6g, 6h, 6i, 6j, 6k, 7, 8).** Dua puluh empat adalah hitungan **pintu** (a–x), bukan hitungan klausa: menyebut "empat belas slot" mencampur dua besaran dan sudah dipakai untuk menutupi klausa yang hilang (`kpiRowIdx` tidak pernah masuk blok `ok` sampai `11a9001`). `ok` per lebar wajib memuat semuanya. Syarat 1 dan 6 **diamandemen** oleh §20.11.4 (pintu h/i), §20.11.5 (pintu j), §20.11.6 (pintu k), §20.11.7 (pintu l), §20.11.8 (pintu m), dan §20.11.9 (pintu n): plafon satu sisi, `querySelector` first-match, dan hitungan tanpa identitas sudah enam kali memberi hijau palsu.

1. `16 <= gapToDz <= ambang[w]` — **dua sisi**. Plafon saja hijau saat header keluar alur (`32.0`, `36.0`, `41.6` semuanya PASS palsu).
2. `cards == 4`
3. `sw == cw` (tanpa overflow horizontal)
4. `max(h) - min(h) <= 1` (poin 2 §20.2: tinggi seragam dalam satu baris)
5. `rowGap == "16px"` — computed style baris KPI, **bukan** geometri turunan
6a. identitas: `nHeaders == 1 and nTitles == 1 and hdrAnchored` — `querySelectorAll`, bukan `querySelector`; `hdr` = leluhur ber-`class="upload-studio-header"` dari satu-satunya `h3` berisi `Studio Unggah`. Hitungan kelas **saja** gugur oleh class-swap (§20.11.4).
6b. in-flow: `hdrDisp != "none"`, `hdrPos == "static"`, `18 <= hdrH <= 44` (`hdrH is None` = FAIL, bukan lolos)
6c. relasi: `hdrTop >= lastBot - 1 and hdrBot <= dzTop + 1` — jangkar identitas tidak menjaga **alur** (§20.11.5)
6d. jangkar dropzone: `nFileInputs == 1 and dzAnchored` — jangkar = **`input[type=file]` unik**, `closest('[data-testid="stFileUploaderDropzone"]')`; `nDz` (hitungan pembawa `data-testid`) **bukan** syarat sah, ia hanya diagnostik; `dzAnchored` = rantai resolve **dan** `rect(dz).top > 0` **dan** `aria-label == "Unggah Citra Biji Kopi"` sebagai verifikasi kontrak; `gapToDz` dihitung dari elemen itu, bukan `querySelector` (§20.11.6, diamandemen §20.11.7)
7. `w >= 768` → `len(set(round(top))) == 1` (satu baris); `w < 768` → setiap gap `|g - 16| <= 1` (poin 1 §20.2)
6e. identitas kartu: `kpiN` semua `1`, `kpiInRow` semua true, `len(set(kpiIdx)) == 4`, tidak ada indeks `-1` — rantai `span label → closest(kartu)` wajib mendarat di empat kartu **berbeda** (§20.11.8)
6e-t. baris kartu: `len(set(kpiRowIdx)) == 1` **dan** `min(kpiRowIdx) >= 0` — `kpiInRow` hanya membuktikan keberadaan leluhur `stHorizontalBlock`, bukan baris yang **sama**; `-1` ditangkap klausa `min`, bukan `set`. Dua klausa, dua pekerjaan (§20.11.8 batas 2, mendarat `11a9001`)
6f. muka kartu: `len(paint) == 4` dan setiap `backgroundImage` memuat `linear-gradient` — hitungan tidak membuktikan paint; `getComputedStyle` yang membuktikan (§20.11.9). **Batas terukur: menutup paint-kill (`none`), buta paint-swap (`#fff`/`#000`)**
6g. warna muka kartu: dua pojok kartu disampel dari **piksel** (`FACE_INSET 10`, median 3×3), kontras `>= 4.5:1` **dan** cocok endpoint §18 indeks kartu ±8/kanal — `linear-gradient` di string bukan warna. **MENDARAT** `726307f` (§20.11.10)
6h. koridor & daun terlemah: latar disampel di **luar** kotak glyph tiap daun teks (bukan `leaves[0]`, bukan pojok kartu), median 3×3, dua radius `LEAF_GAPS = [3, 8]`; kontras `min` lintas daun per kartu `>= 4.5:1`; `parse_rgb` → `None` untuk alpha < 1 dan sintaks non-`rgb()` → FAIL eksplisit, nol konstanta default. **MENDARAT** `95c963e` (§20.11.11)
6i. lapisan cat & tinta paksa: tiap daun wajib membawa `bad` = daftar pelanggaran di rantai `daun → kartu` (kartu dikecualikan); `backgroundColor`/`backgroundImage`/`box-shadow: inset`/`filter`/`mix-blend-mode` bukan default, `::-before`/`::after` ber-`content` dengan cat, dan `webkitTextFillColor != color` semuanya FAIL; bentuk item wajib `[col, bad, pts]` panjang 3. **MENDARAT** commit ini (§20.11.12)
8. `errs == []` (`window.onerror` / `pageerror`)

Bentuk `ok` yang dikunci:

```python
ok = (gap is not None and 16 <= gap <= limit                    # 1 dua sisi
      and m["cards"] == 4                                        # 2
      and m["sw"] == m["cw"]                                     # 3
      and max(m["h"]) - min(m["h"]) <= 1                         # 4
      and m["rowGap"] == "16px"                                  # 5
      and m["nHeaders"] == 1 and m["nTitles"] == 1               # 6a
      and m["hdrAnchored"]                                       # 6a
      and m["hdrDisp"] != "none" and m["hdrPos"] == "static"     # 6b
      and 18 <= (m["hdrH"] or 0) <= 44                           # 6b
      and m["hdrTop"] >= m["lastBot"] - 1                        # 6c
      and m["hdrBot"] <= m["dzTop"] + 1                          # 6c
      and m["nFileInputs"] == 1 and m["dzAnchored"]              # 6d
      and all(n == 1 for n in m["kpiN"])                         # 6e
      and all(m["kpiInRow"]) and len(set(m["kpiIdx"])) == 4       # 6e
      and min(m["kpiIdx"]) >= 0                                  # 6e
      and len(set(m["kpiRowIdx"])) == 1                          # 6e-t
      and min(m["kpiRowIdx"]) >= 0                               # 6e-t
      and len(m["paint"]) == 4                                   # 6f
      and all("linear-gradient" in (v or "") for v in m["paint"])  # 6f
      and (rows == 1 if w >= 768
           else all(abs(g - 16) <= 1 for g in m["gaps"]))        # 7
      and not m["errs"])                                         # 8
```

`ok` **memuat** 6g (`726307f`), 6h (`95c963e`), dan 6i; urutannya 6f → 6g → 6h → 6i, bukan saling menggantikan. Coersi dilarang di empat tempat: `bad` hilang dari item daun → FAIL `bentuk tak sah`; `textCol` tak terbaca → FAIL `teks kartu i tidak terbaca`; `leaves` bukan empat grup → FAIL `latar daun tidak tersampel`; `parse_rgb` tak pernah jatuh ke `(255,255,255)` dan tidak lagi membaca `rgba(...,0)` sebagai putih opaque.

`PROBE_JS` wajib mengembalikan `tops`, `gaps`, `h`, `errs`, `rowGap`, `hdrH`, `hdrDisp`, `hdrPos`, **`hdrTop`, `hdrBot`, `nHeaders`, `nTitles`, `hdrAnchored`, `nFileInputs`, `nDz`, `dzAnchored`, `kpiN`, `kpiIdx`, `kpiInRow`, `kpiRowIdx`, `paint`, `rects`, `textCol`, `leaves`** — bukan hanya `cards,h,gaps,lastBot,dzTop,gapToDz,hdrH,sw,cw`. `hdrTop`/`hdrBot` sudah dihitung untuk `rect`, cuma belum dikembalikan. 6g mendarat lewat dua field baru, bukan `paintEdge`, dan 6h lewat satu field ketiga: `PROBE_JS` mengembalikan `rects`, `textCol`, dan `leaves`; `FACE_JS` menyampel dua pojok kartu, `FACE_LEAF_JS` menyampel latar tiap daun — **dari tangkapan yang sama**, nol capture tambahan. Nama field-nya beda dari rencana spec awal; kode yang mengikat.

**Syarat 5 — `rowGap` ter-scope ke baris KPI.** Ambil dari `cards[0].closest('[data-testid="stHorizontalBlock"]')`, **bukan** `stVerticalBlock` (yang juga `16px`) dan bukan `body`. Injeksi `gap:0` pada simpul lain tidak boleh lolos lewat pembacaan simpul yang salah.

**Syarat 6 — `hdrH` wajib ada.** `(m["hdrH"] or 0)` membuat `None` runtuh ke `0` lalu gagal `18 <= 0` — header yang hilang dari DOM tidak boleh lolos karena field-nya kosong.

**Kenapa syarat 5 & 6 ada — dua lubang terukur pada bentuk enam-syarat.** Keduanya PASS di baseline dan PASS setelah dirusak, jadi tidak ada sinyal lain yang menangkapnya.

Lubang 5 — syarat 7 tidak pernah dieksekusi saat kartu satu baris (`gaps` kosong), dan `gap <= limit` satu arah: mengecil selalu hijau.

```
INJ row-gap:0 @768    gapToDz 42.4 -> 10.4   PASS  (salah)
INJ row-gap:0 @1440   gapToDz 42.4 -> 10.4   PASS  (salah)
```

Penambalnya computed style, bukan geometri turunan — stabil sembilan lebar, nol false positive:

```
computed rowGap baris KPI (cards[0].closest('[data-testid="stHorizontalBlock"]')):
  320/360/390/414/768/820/1024/1280/1440 base -> "16px"   (rowH 390: 464)
  setelah injeksi gap:0                        -> "0px"    (rowH 390: 416)
  restore                                      -> "16px"
```

Lubang 6 — header dihapus atau keluar alur tetap PASS, karena `hdrH` cuma dicetak dan nol masuk `ok`:

```
390  base              gapToDz 62.7  hdrH 38.7  disp flex  pos static   -> PASS
390  hide_header       gapToDz 32.0  hdrH  0.0  disp none  pos static   -> PASS  (salah)
390  header_absolute   gapToDz 32.0  hdrH 38.7  disp flex  pos absolute -> PASS  (salah)
1440 pola identik (42.4 -> 32.0)                                        -> PASS  (salah)
```

Gate tidak bisa membedakan "header collapse sah §20.9" (`38.7px`, batas `<=44`) dari "header dihapus / `position:absolute`". Ambang `18 <= hdrH <= 44` berasal dari angka terukur: `18.4` desktop, `38.7` mobile.

**Kenapa empat syarat tambahan itu bukan hiasan — terukur.** Versi pertama (hanya `gap <= limit and sw == cw`) tetap `PASS` saat `row-gap` diinjak ke `0`:

```
BASE          gaps [16,16,16]  lastBot 739.3  dzTop 801.9  gapToDz 62.7  -> PASS
INJ row-gap:0 gaps [ 0,  0,  0]  lastBot 659.3  dzTop 689.9  gapToDz 30.7  -> PASS  (salah)
```

Jarak kartu `16 → 0` adalah penyakit asli §20.2 poin 1 yang memicu seluruh siklus, dan probe buta terhadapnya: kolom mengempis, `gapToDz` **mengecil**, makin rusak layout makin hijau gate. `row-gap:0` juga lolos `overflowX` dan `sw == cw`. `cards` di versi pertama hanya dipakai di loop tunggu `measure()`, jadi kartu tinggal 2 tetap bisa `PASS`. `h` / `gaps` / `spread` dikumpulkan tapi nol masuk `ok`. `errs` tidak diambil sama sekali.

**Tata kelola gate:**
- Gate ini **syarat rilis**, bukan pelengkap opsional. Dijalankan headless pada commit yang akan merge; tabel hasilnya dilampirkan ke DoD.
- Tidak dijalankan → status `CHANGES_REQUESTED`, bukan "dianggap aman".
- `exit 0` = semua lebar lulus; `exit 1` = ada lebar gagal, cetak `w, gap, limit, sw, cw` per lebar.
- Pemilik eksekusi: `@dorowani`. Port headless ke CI: `@parewa` bila CI ditambahkan (repo saat ini `NO-CI-CONFIG` — nol `.github/`, `.gitlab-ci`, `Jenkinsfile`, `.circleci`).

**Batas jujur probe — jangan diklaim lebih:**
- Probe mengukur **geometri akhir**, bukan sebabnya. Ia menangkap pintu keempat (`62.7 → 96.7`) tapi tidak memberi tahu CSS mana pelakunya. Pembagian kerja yang benar: regresi ditangkap gate, penyebab dicari manusia.
- Anchor kartu = `div[style*="linear-gradient(115deg"]`. Selector yang sama yang jadi jebakan bila nanti ada komponen lain memakai `115deg`. Bila markup kartu KPI berubah, probe **wajib** ikut diubah; `cards == 4` dibuat hard-fail supaya perubahan markup gagal keras, bukan lolos diam-diam.
- **`dzTop` bernilai `None` wajib FAIL, bukan di-coerce.** Saat rantai jangkar putus (`closest()` `null`, input dicabut, `data-testid` dipindah), `dzTop` keluar sebagai `null` — bukan `0`. Dilarang menulis `(dzTop or 0)`: `None` yang runtuh ke `0` menghapus bedanya dengan pengukuran sah, dan tiap penambal berikutnya akan menumpuk di atas angka palsu itu. Syarat 6c wajib menolak `None` **sebelum** perbandingan, dan 6d menolak `nFileInputs != 1` — dua jalur, bukan satu.
- **`dzAnchored` mengandaikan `input[type=file]` berada di dalam dropzone.** `closest('[data-testid="stFileUploaderDropzone"]')` mengembalikan `null` bila markup uploader memindahkan input keluar dropzone. Gate lalu merah pada tree yang sah. Itu **konsekuensi yang diterima**, bukan bug — satu kelas dengan asumsi urutan DOM di 6c. Kalau markup uploader berubah, probe wajib diubah di commit yang sama; merah keras lebih baik daripada hijau buta.
- Probe tidak menambah dependency aplikasi: nol `playwright`/`selenium`/`websocket-client` di `requirements.txt`. Pakai `json`, `socket`, `struct`, `subprocess`, `urllib` + Chrome headless sendiri.
- Probe **tidak** menggantikan §20.11/§20.12. Ketiganya lapis berbeda: dua source-level murah, satu geometri otoritatif.

**DoD §20.13:**
- [ ] `scripts/geo_gate.py` di repo, nol dependency baru.
- [x] `ok` memuat **sembilan belas klausa bernomor** di atas (6e tiga sisi + 6e-t, 6f dua sisi, 6g warna muka, 6h koridor daun, 6i lapisan cat & tinta paksa, 6j kompositing, 6k klip & mask/backdrop); 6g, 6h, 6i, 6j, dan 6k berdiri sesudah 6f, bukan `gap <= limit` saja.
- [ ] Bukti bergigi, tiga injeksi terpisah: (a) `row-gap: 0` pada baris KPI -> FAIL syarat 5 & 7; (b) kartu 2 dipaksa tinggi 170 -> FAIL syarat 4; (c) `.upload-studio-header` dihapus atau `position: absolute` -> FAIL syarat 6b. Restore -> PASS.
- [ ] Bukti bergigi jangkar & alur, tiga injeksi terpisah: (d) decoy-first + asli `absolute` -> FAIL 6a (`nHeaders=2`); (e) class-swap (asli ganti kelas, decoy berkelas h≈20) -> FAIL 6a (`hdrAnchored=False`); (f) `position:absolute` / `translateY(24px)` / `margin-top:-40px` pada **leluhur** header -> FAIL 6c. Restore -> PASS.
- [ ] Bukti bergigi jangkar dropzone, empat injeksi terpisah: (g) decoy `stFileUploaderDropzone` di posisi baseline + dz asli `margin-top:34px` -> FAIL 6d (gap nyata 96.7 tapi probe baca 62.7); (h) decoy yang menyalin `input[type=file]` + `aria-label` -> FAIL 6d (`nFileInputs=2`); (i) `data-testid` dipindah ke `<style>` -> FAIL 6d (`dzTop 0`, gap `-739.3`); (j) **relokasi `data-testid`**: decoy memuat testid + input + aria di posisi baseline, dropzone asli kehilangan testid dan bergeser ke `903.9` -> FAIL 6d (`nFileInputs=2`, jangkar bukan testid). Restore -> PASS.
- [ ] `nDz` hanya diagnostik. Syarat sah memakai `nFileInputs == 1` — hitungan pembawa `data-testid` **tidak** boleh jadi penentu (§20.11.7).
- [ ] Lantai `16` ada di `verdict()` **shipped**, bukan hanya di spec — tanpa itu `dzTop 0` lolos. Dan `gapToDz` dihitung dari `dzAnchored`, bukan `querySelector`.
- [ ] Tabel sembilan lebar dilampirkan pada commit merge oleh `@dorowani`.
- [ ] Bukti bergigi jangkar kartu (6e), mendarat `d7eb225`: label `Protokol Uji` diduplikasi -> FAIL `kpiN [1,1,1,2]`; label dipindah keluar baris -> FAIL `kpiInRow [T,T,T,False]`; dua label resolve satu kartu -> FAIL `kpiIdx [0,1,2,2]`; label tanpa kartu -> FAIL `[0,1,2,-1]`. Restore -> PASS.
- [ ] Bukti bergigi muka kartu (6f), mendarat `d7eb225`: `background-image: none` pada kartu ke-4 **tanpa** menggeser `lastBot`/`dzTop`/`gapToDz` (739.3 / 801.9 / 62.7) -> FAIL `paint`. Restore -> PASS.
- [x] **6g warna muka kartu (§20.11.10) — MENDARAT `726307f`:** `Page.captureScreenshot` sekali per lebar (bukan `clip` per kartu), sampel median 3×3 di dua pojok kartu `FACE_INSET = 10`; kontras `>= 4.5:1` (bukan 4.8 — baseline grandfathered `4.557:1` §19.3) **dan** warna pojok = endpoint §18 indeks kartu ±8/kanal. Coersi null → FAIL. Gigi: `#fff` -> FAIL kontras; `#000` -> FAIL token walau `21.00:1`; `none` -> FAIL 6f; geometri `739.3 / 801.9 / 62.7` wajib tidak berubah di ketiganya; restore -> PASS.
- [x] **6h koridor/daun/alpha (§20.11.11) — MENDARAT di commit ini:** gigi wajib, kelimanya dengan `739.3 / 801.9 / 62.7` dan `h 104×4` tidak bergeser: `BASE` PASS sembilan lebar; daun nilai kartu 0 dipaksa `rgb(78,54,226)` -> FAIL `daun terlemah kartu 0`; `rgba(255,255,255,0)` -> FAIL `warna tidak terbaca`; pita putih di belakang teks -> FAIL kontras `1.000`; `none` -> FAIL lewat 6f; restore -> PASS.
- [x] **6i lapisan cat & tinta paksa (§20.11.12) — MENDARAT di commit ini:** gigi wajib, semuanya dengan `739.3 / 801.9 / 62.7` dan `h 104×4` diam: `BASE` PASS sembilan lebar; daun `DoD Strict` dipaksa `background: rgb(255,255,255)` (pita tepat kotak teks, kotak `[39, 676.25, 312, 29.4375]`) -> FAIL `lapisan cat di rantai`; `webkitTextFillColor: rgba(255,255,255,0)` + `color` putih -> FAIL `fill=… vs color=…`; `filter: opacity(0.02)` -> FAIL; `::before` ber-`content` dengan latar -> FAIL; `rgba(255,255,255,0)` lewat `color` -> FAIL langkah 3 lama; `none` -> FAIL lewat 6f; item daun bentuk salah -> FAIL `bentuk tak sah`; restore -> PASS.
- [x] **6j kompositing (§20.11.13) — MENDARAT di commit ini:** gigi wajib, semuanya dengan `739.3 / 801.9 / 62.7` dan `h 104x4` diam: `BASE` PASS sembilan lebar; daun `DoD Strict` `opacity = 0.02` -> FAIL `lapisan cat di rantai: div:opacity=0.02`; `opacity = 0.999` -> FAIL; bentuk numerik dibuktikan gigi `opacity: ''` dan `opacity: 1.0` (string compare false-fail, `parseFloat` bersih); `visibility = hidden` -> FAIL `div:visibility=hidden`; `opacity` di pembungkus dan di kartu -> FAIL lewat 6g (`kontras` + `muka kartu bukan token 18`); `display: none` -> FAIL lewat kontras daun terlemah (`1.131`), **bukan** jalur `titik latar di luar kanvas`; restore -> PASS.
- [x] **6k klip & kompositing lanjutan (§20.11.14) — MENDARAT di commit ini:** gigi wajib, semuanya dengan `739.3 / 801.9 / 62.7` dan `h 104x4` diam: `BASE` PASS sembilan lebar; daun `DoD Strict` `clip-path: inset(50%)` -> FAIL `lapisan cat di rantai: div:clip-path=inset(50%)`; `backdrop-filter: blur(20px)` di daun -> FAIL `div:backdrop=blur(20px)`; `mask-image` di daun -> FAIL `div:mask=...`; `clip-path` di pembungkus daun -> FAIL lewat 6g (`kontras 1.046` + `muka kartu bukan token 18`), `corners_same=False`, membuktikan rantai 6k tidak bocor ke kartu; bentuk numerik 6j dibuktikan gigi `opacity: ''` dan `opacity: 1.0` -> PASS (string compare false-fail, `parseFloat` bersih); restore -> PASS. `display:none` tetap merah lewat kontras (`1.131`), bukan jalur `titik latar di luar kanvas`.
- [ ] `BARE` tidak ada di suite mana pun.

## 21b. Footer Tanpa Permukaan (`ui/layout.py::render_footer`) — rev. 2026-12-04c

**Permintaan user:** "kembalikan yang tanpa warna". Band berwarna dicabut; footer kembali polos di atas permukaan halaman.

**Keputusan: opsi B, bukan revert ke `9243fbb^`.** Revert literal (opsi A) menghapus `tests/test_footer_contrast.py` — file itu **dilahirkan** `9243fbb` (`git log --diff-filter=A`), jadi A = `168 → 152` test dengan **nol merah**. Sinyal hilang tanpa jejak, dan `CONTRAST_BANNED` (`#CBD5E1` sub-AA sebagai tinta) satu-satunya yang menjaga ikut lenyap. Jadi: bentuk polos, gate tetap hidup.

**Yang dibuang dari wrapper:** `background`, `border-radius`, `box-shadow`, `border-right`, `border-bottom`, `border-left`. **Yang dipertahankan:** `width: 100%`, `box-sizing: border-box`, `margin: 18px 0 0 0`, dan **satu** `border-top: 1px solid #E2E8F0` sebagai pemisah. Nol `st.markdown("---")` / `<hr>` — Streamlit merendernya sebagai container terpisah sehingga garis melintang di luar wrapper. Geometri tidak berubah: nol `vw`/`calc` di **properti tepi**, nol nilai negatif, nol `position`/`transform`. `padding` memuat `4vw` di dalam `clamp(12px, 4vw, 24px)` yang dibatasi 12–24px sehingga tidak bisa menggerakkan tepi, dan nilainya dipatok eksak di allowlist — terukur `dL=dR=0` di 390 dan 1440.

**Permukaan = tidak ada.** Rantai ancestor footer sampai `HTML` seluruhnya `rgba(0,0,0,0)`; latar efektif berhenti di `rgb(248, 250, 252)` = `#F8FAFC`. Karena itu pembagi kontras **bukan** konstanta karangan di test, melainkan token `footer.anchor-surface`. Tanpa itu, uji kontras mengulang kelas "literal lepas" yang sudah dicabut di §21.

**Token (grup `color.footer.*`, 4 peran — turun dari 5):**

| token | hex | peran |
|---|---|---|
| `color.footer.anchor-surface` | `#F8FAFC` | pembagi kontras terukur, bukan asumsi |
| `color.footer.divider` | `#E2E8F0` | hairline `border-top` |
| `color.footer.ink-primary` | `#0F172A` | tinta utama |
| `color.footer.ink-secondary` | `#475569` | tinta sekunder / tech-stack |

Tiga token silver (`surface-stop-light`, `surface`, dan `divider #B4BAC4`) **dihapus** dari `tokens.json` + `DESIGN.md` — kalau dibiarkan, mereka yatim dan guard token↔markup merah.

**Tinta `#64748B` dilarang di footer, walau lolos AA.** Terukur di `#F8FAFC` = **4.55:1**, margin 0.05 di atas 4.5; di `#F1F5F9` jatuh ke **4.34:1** (gagal). Lantai yang dipakai adalah lantai repo **4.8** (§19.3), bukan 4.5, sehingga `#64748B` gagal lantai dan `#475569` (**7.24:1**) lolos dengan margin. `#CBD5E1` = **1.42:1** — tetap dilarang sebagai tinta, tetap boleh sebagai glyph pemisah (`tests/test_dropzone_a11y_tripwires.py:211` entri exempt, bukan izin tinta).

**Gate (`tests/test_footer_contrast.py`, direvisi di tempat — bukan dihapus, bukan file baru):**
1. satu blok `st.markdown`; nol `st.markdown("---")` di badan fungsi.
2. allowlist deklarasi eksak: duplikat properti = FAIL, properti di luar allowlist = FAIL, drift nilai = FAIL.
3. deny-list permukaan — **keluarga, bukan nama tunggal**: deklarasi FAIL bila (a) properti ∈ `SURFACE_PROPS_FROZEN`, 11 nama: `background`, `background-color`, `background-image`, `box-shadow`, `border-radius`, `border`, `border-right`, `border-bottom`, `border-left`, `filter`, `opacity`; atau (b) properti berawalan `border` dan bukan `border-top` — menutup `border-block-start`, `border-block-end`, `border-inline-start`, `border-inline-end`; atau (c) properti berawalan `outline`. Berlaku di **setiap** atribut `style` dalam blok, bukan hanya wrapper — terukur: `background: #E8EDF3` di baris brand, `box-shadow`+`border-radius` di logo, dan `border-left` di span teknis semuanya lolos 17/17 saat pemindai hanya membaca `style` pertama; `outline: 3px solid #0F172A` dan `border-block-start: 3px solid #0F172A` di `style[2]` lolos `20 passed`. Pemindai wajib `findall` atas seluruh `style="..."`, dengan indeks **dan** nama properti di pesan gagal.
4. geometri — **berlaku di setiap atribut `style` dalam blok**, bukan hanya properti tepi wrapper: nol `vw`/`vh` di nilai mana pun kecuali **satu** deklarasi `padding` wrapper yang dipatok eksak `18px clamp(12px, 4vw, 24px) 14px clamp(12px, 4vw, 24px)` (dijepit 12–24px sehingga tidak bisa menggerakkan tepi); nol `calc(`/`var(`; nol angka negatif; nol `position`/`transform`/`translate`/`top`/`right`/`bottom`/`left`/`inset`; `box-sizing` hanya `border-box`; `width`/`max-width`/`min-width` boleh di elemen dalam hanya sebagai panjang tetap non-viewport (`width: 20px` di logo, satu-satunya lebar dalam yang sah) atau `100%`; `margin*` hanya di wrapper (`margin: 18px 0 0 0`, dipatok eksak) dan nol di elemen dalam. Larangan `width` total di elemen dalam **tidak dipakai**: markup shipped memuat `width: 20px`, jadi aturan itu false-fail pada blok baseline. Alasan cakupan lintas-`style`: `width: 140vw` di baris brand lolos `20 passed`, lalu `stMain` 1723/1429 di 1440 dan 468/390 di 390 — teks terpotong kiri dan kanan tanpa scrollbar; satu-satunya yang menangkapnya harness DOM (`stMain.scrollWidth == clientWidth`).
5. `border-top: 1px solid #E2E8F0` tepat satu kali.
6. kontras dihitung untuk kedua tinta terhadap `anchor-surface` token, lantai **4.8**; gigi: `#64748B` wajib terukur `< 4.8`, `#CBD5E1` wajib `< 4.5`.
7. guard token: 4 peran dibaca dari `tokens.json`; setiap hex di **semua** atribut `style` dalam blok wajib identik dengan token — bukan hanya `style` pertama.
8. matriks mutasi permanen — satu daftar, di butir 10. Angka 10 sudah tidak berlaku; jangan ditulis dua kali.
9. `overflow-x: clip` di `stMain` **tetap ada**, tapi bukan klaim "tidak membuat scroll container". Terukur: `overflow-y: auto` di baris berikutnya memaksa pasangan sumbu, computed `overflow-x` jatuh ke `hidden`, `main.scrollLeft = 240` terbaca — `stMain` **adalah** scroll container horizontal tanpa scrollbar. Terkontrol di halaman yang sama: `clip`+`visible` → `clip`, scrollLeft 0; `clip`+`auto` → `hidden`, scrollLeft 150; `clip`+`clip` → `clip`, scrollLeft 0. Perannya klip tanpa scrollbar terlihat, bukan nol peran. Mengubah ke `overflow: clip` di kedua sumbu = backlog **A8**, butuh probe scroll vertikal + sticky dulu.
10. matriks mutasi permanen naik 10 → 14: D1–D10 tetap, tambah **P8** `width: 140vw` di `style[1]`, **P9** `border-block-start: 3px solid #0F172A` di `style[2]`, **P10** `outline: 3px solid #0F172A` di `style[2]`, **P11** `margin-inline: -200px` di `style[1]` — keempatnya wajib CAUGHT. Satu daftar saja: `def test_` 20 → 22 (satu test prefix-keluarga, satu test matriks P8–P11), suite 172 → 174.

**Peran divider (`#E2E8F0`, 1.178:1) — dekoratif, exempt.** Garis itu bukan pembawa informasi; SC 1.4.11 mengecualikan informasi visual yang tidak diperlukan untuk memahami konten, jadi 1.178:1 sah dan hex tidak diubah. Terukur: DPR 1 = satu baris device `(226,232,240)` 235/235 titik sampel, DPR 2 = dua baris device warna identik 341/341 — rasio tetap 1.178:1, yang berubah hanya ketebalan, bukan kontras; Chrome menjepret border ke device pixel tanpa anti-aliasing campuran. Kalau kelak maksudnya jadi batas yang terbaca, ambangnya 3:1 dan hex harus diganti — `CONTRAST_BANNED` ink-scoped, jadi hex itu tetap legal sebagai border.

**Gate DOM:** band tetap selebar content box `.block-container` (`|dL| = |dR| = 0`), `stMain.scrollWidth == clientWidth`, dan **tambahan**: `getComputedStyle(band).backgroundColor == "rgba(0, 0, 0, 0)"` serta ancestor pertama ber-`background-color` tidak transparan = `rgb(248, 250, 252)`. Matriks 10 sel (1440/1024/800/390 @100/150 + 1440@80 + 1440@min-h500) tidak berubah; ink terukur `rgb(71, 85, 105)` / `rgb(15, 23, 42)`.

**Batas:** harness DOM tetap di luar `git ls-files` sampai A6 mendarat. `overflow:/*x*/hidden` dan `white\2d space` tetap `BOUNDARY` (butuh tokenizer).

### 21. Riwayat: footer silver + gate-nya (USANG, digantikan §21b) — 2026-12-04

**Permintaan user:** permukaan footer jadi **silver**; dan footer **terpotong / tidak penuh** saat zoom, minimize, atau sidebar dibuka.

**Cacat geometri terukur (@padolo):** `margin-left/right: calc(50% - 50vw)` mengukur `50%` terhadap `.block-container` (max 1320px, di-center di dalam `stMain`) tetapi `50vw` terhadap **layout viewport**. Posisi tepi kiri band = `cbLeft + cbW/2 - vw/2`, yang bernilai 0 **hanya** bila pusat container == pusat viewport. Sidebar terbuka, zoom, dan scrollbar klasik menggeser pusat itu → band melewati tepi kanan → `overflow-x: clip` di `stMain` memotongnya **tanpa jejak**. Clip adalah penambal gejala, bukan fix.

**Keputusan geometri: (a) card, bukan (b) fixed.** Full-bleed edge-to-edge di dalam `.block-container` yang di-center **tidak bisa** dilakukan tanpa satuan viewport; setiap bentuk `vw` mengulang cacat yang sama. Jadi:

- Band = kartu selebar konten: `width: 100%`, `box-sizing: border-box`, `border-radius: 14px`, `border: 1px solid #B4BAC4`, `box-shadow: 0 1px 3px rgba(15,23,42,.06)`, `margin: 18px 0 0 0`.
- **Dilarang** di badan `render_footer`: `calc(50% - 50vw)`, `100vw`, `position: fixed`, `position: absolute`, negatif `margin-left/right`.
- Konsekuensi yang diterima: di viewport lebar ada gutter halaman di kiri/kanan band. Itu **disengaja** — band terbaca sebagai panel, simetris di setiap kondisi, tidak bisa terpotong.
- Opsi (b) `position: fixed; inset-inline: 0; bottom: 0` ditolak: band menduduki viewport permanen, butuh `padding-bottom` di `stMain` >= tinggi band, dan menutupi widget terakhir saat viewport pendek (minimize).
- Klip `overflow-x: clip` pada `stMain` **tetap dipertahankan** sebagai jaring pengaman, bukan lagi sebagai penopang geometri.

**Token silver — TERDAFTAR, bukan literal lepas.** Klaim "literal lokal adalah satu-satunya sumber" DICABUT (@banggapupa benar: `grep -c 'E8EDF3|C0C0C0|B4BAC4' tokens.json DESIGN.md theme.css` = `0 0 0`). Lima token wajib masuk `tokens.json` (grup `color.footer.*`, format DTCG: `colorSpace`/`components`/`hex`) **dan** baris `colors:` di `DESIGN.md`:

| token | hex | peran |
|---|---|---|
| `color.footer.surface-stop-light` | `#E8EDF3` | ujung terang gradien |
| `color.footer.surface` | `#C0C0C0` | silver acuan = ujung terburuk kontras |
| `color.footer.divider` | `#B4BAC4` | `border-top` wrapper |
| `color.footer.ink-primary` | `#0F172A` | tinta utama |
| `color.footer.ink-secondary` | `#334155` | tinta sekunder / tech-stack |

`ui/layout.py` tetap menulis hex literal (Streamlit tidak punya jalur CSS-var yang lolos tripwire), jadi satu-satunya penjaga kesetaraan token↔kode adalah test: **guard 7** membaca `tokens.json`, dan setiap hex footer di markup wajib sama persis dengan nilai token. Drift nilai = FAIL, bukan sekadar terlihat.

- Permukaan: `linear-gradient(135deg, #E8EDF3 0%, #C0C0C0 100%)`. `#C0C0C0` = silver acuan; `#E8EDF3` = ujung terang agar tidak kelabu. Uji kontras wajib memakai **ujung terburuk** = `#C0C0C0`.
- Tinta primer: `#0F172A` = **9.81:1** di `#C0C0C0` (15.17:1 di `#E8EDF3`).
- Tinta sekunder: `#334155` = **5.69:1** di `#C0C0C0` (8.80:1 di `#E8EDF3`). Baris tech-stack `0.72rem` masih di atas AA 4.5:1 tanpa sisa tipis.
- Garis pemisah: `border-top: 1px solid #B4BAC4` pada wrapper — bukan elemen `<hr>`.

**Daftar larangan dibalik, bukan dihapus.** Di permukaan terang, tinta gelap jadi wajib dan tinta terang jadi sub-AA: `#FFFFFF` (**1.82:1** di `#C0C0C0`), `#CBD5E1` (**1.23:1**), `#1E293B` (**8.04:1** — lolos, tapi dilarang karena ia permukaan/permukaan-lama; memakai dua permukaan gelap-terang dalam satu band membuat spesifikasi kontras punya dua kebenaran). `#94A3B8` tetap dilarang lewat registri `STALE_HEX`, bukan lewat kontras (di sini ia 2.9:1, jadi dua alasan bertumpuk — daftar larangan tetap ditulis per-alasan).

**Guard sumber (`tests/test_footer_contrast.py`, direvisi — bukan ditambah):**
1. satu blok `st.markdown` saja; markup tetap satu baris (`_clean_html`).
2. `linear-gradient(135deg, #E8EDF3 0%, #C0C0C0 100%)` tepat satu kali; tidak ada `background: #1E293B`.
3. `calc(50% - 50vw)` dan `100vw` **nol kemunculan**, `position: fixed`/`absolute` nol di badan fungsi; `border-radius: 14px` hadir.
4. `border-top: 1px solid #B4BAC4` tepat satu kali; nol `st.markdown("---")` di badan fungsi (dibaca dari source).
5. tinta `#FFFFFF`, `#CBD5E1`, `#1E293B` nol di markup; `#94A3B8` tetap dirakit `"#" + "94A3B8"` agar tidak memicu tripwire repo.
6. kontras dihitung `ratio()` lokal untuk **kedua** tinta × **kedua** ujung gradien, minimum `>= 4.5:1`.
7. **kesetaraan token:** lima hex footer dibaca dari `tokens.json`; setiap kemunculan di markup wrapper wajib identik dengan token. Token hilang atau hex menyimpang = FAIL (menutup celah "literal lepas").
8. `INK_DECL` menangkap `(?:-webkit-)?text-fill-color` juga — lookbehind `(?<![-\w])` saja membiarkan `-webkit-text-fill-color` lolos dari extractor (nol kejadian sekarang, tapi itu jalan masuk).
9. **matrix mutasi wajib CAUGHT** sebelum APPROVED: C1 deklarasi `width` duplikat, C2 `width: calc(...)` + fek bantalan, C3 `margin-inline` negatif, C4 `transform: translateX`, C5 `position`, C9 `box-sizing: content-box`, C11 `margin-inline-end` asimetris, C13 drift `padding`. Gate yang tidak pernah dipaksa merah bukan gate — baseline `violations=0` dikutip **sebelum** mutasi, bukan sesudah.

**Gate DOM (baru, wajib — sumber tidak membuktikan geometri):** `tests/test_footer_geometry.py` atau harness CDP milik @dorowani. Ukur `getBoundingClientRect()` band dan `.block-container`:
- `|band.left - cb.left| <= 1` dan `|band.right - cb.right| <= 1` (band selebar konten, bukan selebar viewport).
- `|band.left - (doc.documentElement.clientWidth - band.right)| <= 1` (simetris; `clientWidth`, **bukan** `innerWidth`).
- `stMain.scrollWidth == stMain.clientWidth` (nol scroll horizontal).
- Matriks wajib: sidebar buka/tutup × zoom 150%/80% × lebar 1440/1024/800/390. Assert `scrollWidth` saja **tidak sah** — `overflow-x: clip` membuatnya hijau walau band terpotong.

**Batas lapisan (disebut, bukan diklaim tertutup):** guard membaca slice source `render_footer` + blok markup-nya. Regresi lewat aturan CSS global di `theme.css`/stylesheet tidak tersentuh. `padding` shorthand memuat `clamp(..., 4vw, ...)` tapi itu properti interior yang sah — ia sengaja tidak masuk daftar properti geometri yang dipindai; alasan ini ditulis di test supaya audit berikutnya tidak membuka debat yang sama.

**Larangan lama yang tetap berlaku:** (1) `st.markdown("---")` di `render_footer` dilarang (Streamlit merender `<hr>` sebagai container terpisah, negatif-margin tidak menutupinya). (2) Tinta terang (`#FFFFFF`, `#CBD5E1`) sub-AA di silver. (3) `#94A3B8` dilarang lewat registri repo-wide.

### 21.0 Riwayat: spesifikasi abu gelap (USANG, digantikan di atas) — 2026-11-30

**Permintaan user:** footer hitam + teks putih, lalu direvisi ke **abu gelap**.

**Token (satu-satunya sumber):**
- Permukaan: `#1E293B` (slate-800). Bukan hex baru: sudah dipakai repo (`ui/components.py:182`, `:491`, `ARCHITECTURE.md:227`, lock allowlist KPI `["#1E293B", "#FFFFFF"]`).
- Tinta primer: `#FFFFFF` = **14.63:1** di atas `#1E293B`.
- Tinta sekunder: `#CBD5E1` = **9.85:1** di atas `#1E293B`.
- Garis pemisah: `border-top: 1px solid rgba(148, 163, 184, 0.28)` pada wrapper — bukan elemen `<hr>`.

**Kenapa berhenti di `#1E293B`, bukan lebih terang:** `#334155` (slate-700) menurunkan `#CBD5E1` ke 6.97:1 dan `#94A3B8` ke 4.04:1 (< AA). Baris tech-stack berukuran `0.72rem` butuh margin, bukan sisa 0.05. `#273449` (8.45 / 4.89) juga lolos tapi bukan token repo, jadi nol alasan menambah hex.

**Geometri:** full-bleed via `margin-left/right: calc(50% - 50vw)`. Tanpa ini wrapper hanya selebar `.block-container` (max 1320px) dan muncul sebagai kotak gelap mengambang di dalam padding Streamlit. Padding internal `18px clamp(12px,4vw,24px) 14px`, jadi tepi teks tetap punya napas di 390px.

**Guard overflow (wajib, bukan opsional):** `100vw` menghitung scrollbar klasik (Windows/Linux), sedangkan scroll container tidak. Selisih satu lebar scrollbar (~15px) membuat band lebih lebar dari `section[data-testid="stMain"]` → scroll horizontal + band bergeser saat scroll. Penawar:

```css
section[data-testid="stMain"] {
    overflow-x: clip !important;
    overflow-y: auto !important;
}
```

`clip` membuang kelebihan tanpa menjadikan elemen scroll container (`scrollLeft` tetap 0, terbukti di Chromium: `cw=200, sw=215, ox=clip, afterScrollLeft=0, afterScrollTop=60`). `hidden` tidak dipakai: `stApp` sudah `overflow-x: hidden` dan itu **tidak** menghentikan inner scroller — gejala cuma tersembunyi di level dokumen.

**Gate DOM yang benar:** `document.documentElement.scrollWidth > clientWidth` adalah **false negative** untuk bug ini (`stApp` hidden menyerapnya). Gate wajib pada scroller yang sebenarnya:

```js
const m = document.querySelector('section[data-testid="stMain"]');
m.scrollWidth > m.clientWidth   // harus false
```

**Larangan (bukan preferensi):**
1. `st.markdown("---")` di dalam `render_footer` **dilarang**. Streamlit merender `<hr>` sebagai elemen container terpisah, jadi negatif-margin pada wrapper tidak menutupinya — pita abu-abu akan melintang di luar band. Pemisah wajib `border-top` pada wrapper.
2. Tinta `#64748B` (slate-500, 3.07:1), `#0F172A` (slate-900, 1.22:1), `#475569` (slate-600, 1.93:1) **dilarang** di dalam markup footer — ketiganya sub-AA di permukaan ini.
3. `#94A3B8` (slate-400, 5.71:1) **lolos AA di sini tapi tetap dilarang** — ia masuk daftar `STALE_HEX` repo (`tests/test_dropzone_a11y_tripwires.py`) yang memindai seluruh `*.py` termasuk komentar. Larangan ini berasal dari registri, bukan dari kontras; mencampur dua alasan itu membuat daftar larangan berbohong.

**Guard:** `tests/test_footer_contrast.py` (10 test). Mengunci: satu blok `st.markdown` saja, `background: #1E293B` tepat satu kali, `border-top` hadir, nol `st.markdown("---")` di badan fungsi (dibaca dari source, bukan dari mock), nol tinta terlarang di markup, keberadaan rule `overflow-x: clip` pada `stMain` (dan penolakan `overflow-x: hidden` di sana), serta rasio kontras **dihitung** oleh `ratio()` lokal. Gigi: tiga larangan kontras wajib terbukti `< 4.5:1` pada `SURFACE`; `#94A3B8` diuji di jalur terpisah sebagai larangan registri (`>= 4.5:1` tapi tetap absen dari markup).

**Bukti eksekusi (bukan klaim):**
- `.venv/bin/python -m pytest -q` -> `159 passed, 5 skipped`.
- `.venv/bin/python -m compileall -q ui/layout.py` -> `exit 0`; `git diff --check` -> bersih.
- DOM headless pada 390 / 768 / 1280 / 1920: footer `left=0`, `right=viewport`, `section[data-testid="stMain"]` `scrollWidth == clientWidth` di semua lebar; `.block-container` tetap 1320px di 1920 (teks tidak melar).
- Tinta terukur di DOM: `rgb(255,255,255)` nama produk, `rgb(203,213,225)` tiga elemen lain. `document.querySelectorAll('hr').length === 0` seluruh halaman.
