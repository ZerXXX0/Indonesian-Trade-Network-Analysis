# LAPORAN PROGRES PROYEK (TAHAP 2) — ANALISIS JEJARING SOSIAL
## Jaringan Perdagangan dan Logistik Antarwilayah di Indonesia

**Tim Penyusun:**
* PEREGRINUS PETERADRIC PUTRA CRHISTOPHER (103012300529)
* MUHAMMAD GHOZY ABDURRAHMAN (103012330264)
* EZRA MANGASI ANDIKA SIBUEA (103012330117)

**Dosen Kelas:** Assoc. Prof. Dr. Warih Maharani, S.T., M.T.
**Program Studi / Fakultas:** S1 Informatika — Fakultas Informatika, Telkom University (2026)

---

## 1. Dataset Mentah Hasil Pengumpulan Beserta Catatan Proses dan Kendalanya

### 1.1 Proses Akuisisi Data Mentah (`data/raw/`)
Sesuai rancangan pada Proposal Tahap 1, pengumpulan data dilakukan secara mandiri dari sumber terbuka resmi pemerintah menggunakan *pipeline* otomatis Python (`scripts/run_all.py`). Penelusuran sistematis terhadap 51 portal Open Data daerah berbasis CKAN dengan 13 kata kunci menghasilkan 1.313 temuan awal dan mengerucut menjadi **24 kandidat sumber** yang terdokumentasi di `data/processed/source_inventory.csv`. Seluruh berkas mentah yang berhasil diambil disimpan di dalam `data/raw/` dilengkapi pencatatan waktu unduh, kode status HTTP, ukuran berkas, dan *checksum* SHA-256 pada `data/raw/download_log.csv`:

1. **`S00_kode_wilayah/`**: Daftar resmi 514 kabupaten/kota (416 kabupaten, 98 kota) dan 38 provinsi sesuai Kepmendagri No. 300.2.2-2138 Tahun 2025 sebagai kerangka acuan kode simpul.
2. **`S01_surabaya_ckan/`**: Dua dataset JSON dari API CKAN Open Data Pemerintah Kota Surabaya (DKPP) yang memuat daerah asal pasokan komoditas pangan ke Kota Surabaya.
3. **`S06_hubdat_pdda/` & `S09_perintis_trayek/`**: Dokumen PDF resmi *Perhubungan Darat Dalam Angka 2023* (Ditjen Hubdat Kemenhub) untuk lintas penyeberangan antarkabupaten/kota serta SK Dirjen Hubla TA 2023 untuk jaringan trayek pelayaran perintis nasional.
4. **`narrative/` (S11)**: Arsip lokal 32 halaman berita dan siaran pers resmi pemerintah (Badan Pangan Nasional, Pemprov DKI Jakarta, Pemkot Surabaya, Badan Karantina Indonesia, dan Kementan) yang mendokumentasikan pengiriman komoditas antardaerah.
5. **`S12_osm_nominatim/`**: Basis data *cache* (~1.700 entri JSON) hasil *geocoding* pelabuhan dan kabupaten/kota melalui OpenStreetMap Nominatim dengan pembatasan laju (*rate limit*) ketat 1 permintaan/detik.
6. **`S21_bps_paw2024/`**: Hasil perenderan 76 halaman peta provinsi dan transkripsi terverifikasi (`paw_top3.json`, `paw_reports.csv`) dari publikasi BPS *Perdagangan Antarwilayah Indonesia 2024*.

### 1.2 Kendala Pengumpulan dan Penanganannya Secara Etis
Dalam proses pengumpulan ditemukan beberapa hambatan teknis dan keterbatasan ketersediaan data publik, yang seluruhnya ditangani sesuai kaidah etika pengumpulan data (tanpa melakukan *bypass* keamanan):
* **Portal Nasional Tidak Aktif / Data Tidak Publik:** Portal matriks Asal–Tujuan Transportasi Nasional (*ATTN Barang*) Kemenhub sedang luring (*offline*), sedangkan basis data sertifikasi karantina domestik (IQFAST/PTK) tidak dibuka untuk akses publik. Hal ini menyebabkan data aliran komoditas tingkat kabupaten/kota (Lapisan A) terkonsentrasi pada wilayah pemasok Jakarta dan Surabaya serta pengiriman Sulawesi–Kalimantan.
* **Pembatasan Akses Server (Anti-Bot, HTTP 403, TLS):** Situs web BPS tingkat provinsi dan BPS SIG menerapkan proteksi tantangan anti-bot JavaScript, JDIH Badan Karantina mengembalikan HTTP 403, situs Ditjen Hortikultura sedang dalam pemeliharaan, dan PPID Kemendagri mengalami kendala sertifikat TLS. Seluruh pembatasan tersebut dihormati sepenuhnya.
* **Lapisan Teks PDF Teracak & Kesalahan Cetak Sumber:** Publikasi PDF BPS *Perdagangan Antarwilayah Indonesia 2024* memiliki lapisan teks yang tidak terbaca mesin pada kotak peta berotasi. Solusinya adalah merender halaman dengan `PyMuPDF` dan melakukan ekstraksi visual disertai uji konsistensi cermin (*mirror check*) dua arah serta pemeriksaan batas total terhadap Lampiran 2 BPS. Pemeriksaan ini berhasil mendeteksi anomali cetak pada buku BPS (kotak penjualan Sulawesi Tengah hlm. 188 tercetak identik dengan Kalimantan Utara hlm. 176, serta konflik nilai DKI Jakarta → Kalimantan Selatan), sehingga 5 catatan anomali tersebut dipisahkan ke `province_review.csv`.

---

## 2. Hasil Implementasi dan Prapemrosesan Data

### 2.1 Pembersihan, Penyatuan Entitas (*Entity Resolution*), dan Pengendalian Mutu
Prapemrosesan diimplementasikan secara modular melalui skrip `normalize_regions.py`, `normalize_commodities.py`, `geocode_ports.py`, `deduplicate.py`, `extract_paw_province.py`, `build_multilevel.py`, dan diuji otomatis oleh `validate.py` (**48/48 pemeriksaan utama, 114/114 pemeriksaan provinsi, dan 10/10 pemeriksaan graf dua tingkat lulus 100%**):
1. **Penyatuan Entitas Wilayah:** Seluruh variasi penulisan nama daerah dinormalisasi ke kode Kemendagri 4 digit tanpa titik (`PPKK`) untuk kabupaten/kota dan 2 digit (`PP`) untuk provinsi, termasuk penyelarasan kode provinsi pemekaran Papua antara BPS dan Kemendagri. Nama tunggal yang ambigu merujuk pada Kabupaten sekaligus Kota (misal *Malang, Kediri, Blitar, Probolinggo, Mojokerto, Cirebon*) **tidak ditebak secara otomatis** dan dikarantina ke `extraction_review.csv` (64 catatan perdagangan + 2.029 ruas pelabuhan berkeyakinan rendah). Lokasi sub-kabupaten dipetakan secara terdokumentasi ke daerah induknya (contoh: *Pasar Induk Kramat Jati* → `3175` Kota Adm. Jakarta Timur; *Batulicin* → `6310` Kab. Tanah Bumbu).
2. **Validasi Spasial Pelabuhan:** Dari 1.155 nama pelabuhan, pencocokan ke kabupaten/kota diterima hanya jika jarak garis lurus antarpelabuhan konsisten dengan jarak mil laut resmi di SK Kemenhub (toleransi maksimal $1,15 \times \text{jarak resmi} + 15$ mil laut).
3. **Normalisasi Komoditas & Deduplikasi Sisi:** Nama komoditas pangan dipetakan ke kode standar **HS 2022**. Klaim dari teks berita hanya diterima apabila kutipan katanya (*verbatim excerpt*) terverifikasi persis pada halaman HTML tersimpan. Laporan ganda pada kombinasi `(source, target, commodity, year)` digabung menjadi satu sisi tanpa menjumlahkan volume yang berisiko tumpang tindih, dan volume agregat lintas daerah asal tidak dibagi rata secara artifisial.

### 2.2 Pembentukan Edge List dan Adjacency Matrix
Hasil prapemrosesan menghasilkan **empat lapisan jaringan** dalam format **Edge List** (`data/processed/*.csv`), berkas graf siap pakai `.gexf` / `.graphml` (`data/processed/graphs/`), serta **Adjacency Matrix** (`data/processed/metrics/*_adjacency_*.csv`):
* **Lapisan A (`nodes.csv`, `edges.csv`):** 27 simpul kab/kota dan 57 sisi komoditas (25 pasangan berarah unik), beserta matriks ketetanggaan 27×27 (`kab_trade_adjacency_commodities.csv`).
* **Lapisan B (`logistics_nodes.csv`, `logistics_edges.csv`):** 137 simpul kab/kota dan 233 sisi layanan logistik (80 penyeberangan + 153 trayek perintis). Gabungan Lapisan A dan B mencakup **155 simpul kabupaten/kota unik**.
* **Lapisan C (`province_nodes.csv`, `province_edges.csv`):** 38 simpul provinsi dan 183 sisi berarah berbobot nilai transaksi (miliar Rupiah, 2024), beserta **Adjacency Matrix 38×38** biner (`province_adjacency_binary.csv`) dan berbobot nilai (`province_adjacency_value_idr_bn.csv`).
* **Lapisan D (`multilevel_nodes.csv`, `multilevel_edges.csv`):** Graf hierarkis 65 simpul dan 267 sisi yang menyatukan Lapisan A dan C melalui 27 sisi `part_of` tanpa mencampurkan satuan tonase dan rupiah.

**Contoh Potongan Adjacency Matrix Berbobot Nilai Transaksi Lapisan C (Miliar Rupiah, 2024):**

| Asal \ Tujuan | 12_Sumatera Utara | 16_Sumatera Selatan | 31_DKI Jakarta | 32_Jawa Barat | 33_Jawa Tengah | 35_Jawa Timur |
|---|---|---|---|---|---|---|
| 12_Sumatera Utara | 0.0 | 0.0 | 0.0 | 3160.0 | 0.0 | 0.0 |
| 16_Sumatera Selatan | 0.0 | 0.0 | 0.0 | 6490.0 | 0.0 | 0.0 |
| 31_DKI Jakarta | 6410.0 | 21820.0 | 0.0 | 124250.0 | 60800.0 | 75050.0 |
| 32_Jawa Barat | 0.0 | 2120.0 | 63540.0 | 0.0 | 18880.0 | 13970.0 |
| 33_Jawa Tengah | 0.0 | 0.0 | 14310.0 | 14390.0 | 0.0 | 26210.0 |
| 35_Jawa Timur | 0.0 | 0.0 | 14160.0 | 18510.0 | 21830.0 | 0.0 |

---

## 3. Deskripsi Awal Struktur Jaringan

Perhitungan statistik topologi dasar dilakukan menggunakan NetworkX (`scripts/analyze_sna_stage2.py`) dan dirangkum pada tabel berikut:

| Lapisan Jaringan | Arah | Simpul | Baris Sisi | Pasang Sisi | Density | WCC / CC | SCC | Diameter LCC (Tak Berarah / Berarah) | Avg Path Length | Avg Clustering |
|---|---|---|---|---|---|---|---|---|---|---|
| Lapisan C: Perdagangan Antarprovinsi (BPS 2024) | Berarah | 38 | 183 | 183 | 0.1302 | 1 (LCC=38) | 1 (LSCC=38) | 3 / 4 | 1.895 | 0.5207 |
| Lapisan B: Konektivitas Logistik (Berarah) | Berarah | 137 | 233 | 269 | 0.0144 | 16 (LCC=64) | 20 (LSCC=62) | 18 / 18 | 6.882 | 0.1294 |
| Lapisan B: Konektivitas Logistik (Tak Berarah) | Tak Berarah | 137 | 233 | 143 | 0.0154 | 16 (LCC=64) | - | 18 / - | 6.882 | 0.1294 |
| Lapisan A: Perdagangan Komoditas Kab/Kota | Berarah | 27 | 57 | 25 | 0.0356 | 3 (LCC=21) | 27 (LSCC=1) | 4 / - | 2.648 | 0.0000 |
| Lapisan D: Graf Dua Tingkat (Kab/Kota + Provinsi) | Berarah | 65 | 267 | 235 | 0.0565 | 1 (LCC=65) | 28 (LSCC=38) | 4 / 4 | 2.366 | 0.4578 |

### Pembahasan Karakteristik Struktur & Distribusi Derajat:
1. **Lapisan C (Perdagangan Antarprovinsi — Fokus Utama Nasional):** Seluruh 38 provinsi terhubung dalam **1 komponen terhubung kuat (*Strongly Connected Component*, SCC = 38)** maupun lemah (WCC = 38), yang berarti komoditas/nilai ekonomi dapat mengalir dari provinsi mana pun ke provinsi lain secara timbal balik melalui rantai perantara. Kepadatan berarah (*density*) mencapai **0,1302** (tak berarah **0,1878**) dengan tingkat hubungan dua arah (*reciprocity*) tinggi sebesar **0,5574**. **Diameter berarah jaringan hanya 4 langkah** (dan **diameter tak berarah = 3**) dengan rata-rata panjang jalur terpendek berarah **2,162 langkah** serta *average clustering coefficient* sangat tinggi (**0,5207**). Kombinasi jalur pendek ($L \approx 1,89–2,16$) dan pengelompokan tinggi ($C = 0,52$) membuktikan bahwa perdagangan antarprovinsi Indonesia memiliki topologi **Small-World dengan struktur Inti–Pinggiran (*Core–Periphery*)**: walaupun dibatasi pencatatan *top-3 mitra*, distribusi derajatnya sangat timpang (*Coefficient of Variation* $\text{CV} = 0,77$; derajat total DKI Jakarta = 51 dan Jawa Timur = 38 berbanding rata-rata 9,63), menyerupai jaringan berpusat *hub* (*hub-dominated / heavy-tailed*), terutama ketika dilihat pada distribusi *Weighted Degree* yang membentang lebih dari 4 orde besaran (dari puluhan miliar hingga Rp658,33 triliun).
2. **Lapisan B (Konektivitas Logistik Laut & Penyeberangan):** Memiliki *density* rendah (**0,0154**) dan terpecah ke dalam **16 komponen kepulauan**, dengan *Giant Component* mencakup **64 kabupaten/kota (46,72%)** yang membentang di kawasan Indonesia Tengah dan Timur (Sulawesi–Nusa Tenggara–Maluku–Papua). Berbeda drastis dari Lapisan C, **diameter LCC Lapisan B mencapai 18 langkah** dengan rata-rata jalur **6,882 langkah** dan derajat maksimum hanya 6 koneksi pelabuhan. Hal ini menegaskan sifat jaringan infrastruktur transportasi maritim sebagai **graf spasial/planar berantai** yang dibatasi geografi fisik kepulauan, bukan *scale-free* murni.
3. **Lapisan A & D (Perdagangan Kab/Kota & Graf Dua Tingkat):** Lapisan A bersifat berarah searah (*DAG*, *reciprocity* = 0, *clustering* = 0) dalam 3 sub-jaringan pasokan pangan dengan **diameter LCC tak berarah = 4** (19 kabupaten pemasok menuju 2 kota konsumen utama di Jawa). Ketika diintegrasikan ke dalam Lapisan D melalui sisi `part_of`, ke-65 simpul menyatu menjadi **1 komponen utuh berdiameter 4** dan berhasil memvalidasi silang 4 dari 5 pasangan aliran lintas provinsi terhadap data BPS.

---

## 4. Perhitungan Metrik Awal: Sentralitas, PageRank, dan Deteksi Komunitas

### 4.1 Ukuran Sentralitas dan PageRank pada Lapisan C (Perdagangan Antarprovinsi)

**Daftar 10 Provinsi Teratas untuk Tiap Ukuran Sentralitas:**

| Peringkat | Degree Centrality | Betweenness Centrality | Closeness Centrality | Eigenvector Centrality | PageRank (Berbobot Rp) |
|---|---|---|---|---|---|
| 1 | DKI Jakarta (1.3784) | DKI Jakarta (0.5162) | DKI Jakarta (0.8810) | DKI Jakarta (0.4763) | DKI Jakarta (0.1799) |
| 2 | Jawa Timur (1.0270) | Jawa Timur (0.2688) | Jawa Timur (0.7400) | Jawa Timur (0.3764) | Jawa Timur (0.1418) |
| 3 | Kalimantan Timur (0.4054) | Papua (0.0436) | Kalimantan Timur (0.5781) | Kalimantan Timur (0.2087) | Jawa Barat (0.1111) |
| 4 | Jawa Barat (0.3784) | Sulawesi Selatan (0.0431) | Sulawesi Selatan (0.5781) | Jawa Barat (0.1894) | Jawa Tengah (0.0962) |
| 5 | Jawa Tengah (0.3514) | Kalimantan Timur (0.0377) | Kalimantan Selatan (0.5692) | Jawa Tengah (0.1837) | Banten (0.0299) |
| 6 | Sulawesi Selatan (0.3243) | Sulawesi Utara (0.0335) | Jawa Barat (0.5606) | Sulawesi Selatan (0.1740) | Sumatera Utara (0.0293) |
| 7 | Kalimantan Selatan (0.2973) | Kalimantan Selatan (0.0324) | Jawa Tengah (0.5522) | Kalimantan Selatan (0.1729) | Lampung (0.0259) |
| 8 | Sumatera Utara (0.2432) | Jawa Barat (0.0312) | Papua Selatan (0.5522) | Papua Selatan (0.1574) | Kalimantan Timur (0.0234) |
| 9 | Sumatera Selatan (0.2432) | Papua Selatan (0.0274) | Papua (0.5441) | Banten (0.1493) | Riau (0.0220) |
| 10 | Banten (0.2162) | Riau (0.0180) | Papua Barat (0.5441) | Sulawesi Utara (0.1461) | Aceh (0.0216) |

**Daftar 10 Provinsi Teratas Berdasarkan Kekuatan Nilai Ekonomi (*Weighted Degree / Strength*) & Neraca:**

| Rank | Provinsi | In-Deg | Out-Deg | Penjualan / Out (Rp Miliar) | Pembelian / In (Rp Miliar) | Total Strength (Rp Miliar) | Neraca (Out - In) | Komunitas Louvain |
|---|---|---|---|---|---|---|---|---|
| 1 | DKI Jakarta | 20 | 31 | 422,475.02 | 235,858.85 | 658,333.87 | +186,616.17 | Klaster 1 |
| 2 | Jawa Barat | 9 | 5 | 111,270.00 | 248,035.40 | 359,305.40 | -136,765.40 | Klaster 1 |
| 3 | Jawa Timur | 16 | 22 | 92,803.73 | 211,284.08 | 304,087.81 | -118,480.35 | Klaster 0 |
| 4 | Jawa Tengah | 7 | 6 | 68,750.00 | 174,140.00 | 242,890.00 | -105,390.00 | Klaster 0 |
| 5 | Sumatera Utara | 5 | 4 | 205,462.21 | 30,860.00 | 236,322.21 | +174,602.21 | Klaster 2 |
| 6 | Banten | 5 | 3 | 132,940.00 | 39,223.84 | 172,163.84 | +93,716.16 | Klaster 1 |
| 7 | Aceh | 3 | 3 | 17,589.20 | 139,277.90 | 156,867.10 | -121,688.70 | Klaster 2 |
| 8 | Kalimantan Timur | 6 | 9 | 109,190.00 | 35,768.41 | 144,958.41 | +73,421.59 | Klaster 0 |
| 9 | Riau | 4 | 4 | 41,030.00 | 81,650.00 | 122,680.00 | -40,620.00 | Klaster 2 |
| 10 | Sumatera Selatan | 4 | 5 | 38,980.00 | 26,970.00 | 65,950.00 | +12,010.00 | Klaster 1 |

**Interpretasi Kontekstual Peran Provinsi:**
* **Super-Hub Nasional (DKI Jakarta & Jawa Timur):** **DKI Jakarta** mendominasi mutlak seluruh metrik topologi (*Total Degree* = 51 dari 37 mitra potensial: *Out-Degree* 31 provinsi, *In-Degree* 20 provinsi; *Betweenness* = **0,5162**; *Closeness* = **0,8810**; *Eigenvector* = **0,4763**; *PageRank berbobot* = **0,1799**) sekaligus mencatatkan nilai transaksi tertinggi (**Rp658,33 triliun**, surplus bersih Rp298,45 triliun). **Jawa Timur** menempati posisi ke-2 di hampir seluruh metrik topologi (*Betweenness* = **0,2688**; *Closeness* = **0,7400**; *PageRank* = **0,1418**), berperan sebagai gerbang konsolidasi manufaktur dan pangan utama menuju Kalimantan, Bali–Nusa Tenggara, Maluku, dan Papua.
* **Mitra Volume Raksasa Regional (Jawa Barat, Jawa Tengah, Sumatera Utara):** **Jawa Barat** berada di peringkat ke-2 nilai transaksi (**Rp359,31 triliun**) dan ke-3 *PageRank berbobot* (**0,1111**), tetapi memiliki *Betweenness* rendah (0,0312) karena perdagangannya terikat sangat rapat di dalam megapolitan Jawa (DKI–Banten–Jateng). Sebaliknya, **Sumatera Utara** menjadi jangkar utama kawasan Sumatera Bagian Utara (nilai **Rp236,32 triliun**, terutama menyuplai Aceh Rp137,99 T dan Riau Rp63,62 T).
* **Simpul Jembatan / *Broker* Antarpulau (Papua, Sulawesi Selatan, Kalimantan Timur):** Pada ukuran *Betweenness Centrality*, **Papua** (peringkat 3, skor **0.0436**), **Sulawesi Selatan** (peringkat 4, skor **0.0431**), dan **Kalimantan Timur** (peringkat 5, skor **0.0377**, *Closeness* **0,5781**) melampaui banyak provinsi besar di Jawa dan Sumatera karena berperan sebagai titik transit perdagangan yang menyambungkan kawasan Indonesia Barat dengan provinsi kepulauan di Sulawesi, Maluku, dan pemekaran Papua.

### 4.2 Broker Konektivitas Logistik Maritim pada Lapisan B

| Rank | Kabupaten/Kota | Kepulauan | Degree | Betweenness | Closeness | Eigenvector | PageRank |
|---|---|---|---|---|---|---|---|
| 1 | Kabupaten Banggai Laut | Sulawesi | 5 | 0.1332 | 0.1077 | 0.0000 | 0.0095 |
| 2 | Kabupaten Kepulauan Selayar | Sulawesi | 6 | 0.1010 | 0.0909 | 0.0001 | 0.0094 |
| 3 | Kabupaten Muna | Sulawesi | 3 | 0.1007 | 0.1039 | 0.0000 | 0.0043 |
| 4 | Kabupaten Kepulauan Sula | Maluku | 4 | 0.0945 | 0.0999 | 0.0000 | 0.0067 |
| 5 | Kabupaten Buru | Maluku | 3 | 0.0724 | 0.0895 | 0.0000 | 0.0074 |
| 6 | Kota Makassar | Sulawesi | 2 | 0.0680 | 0.0951 | 0.0000 | 0.0043 |
| 7 | Kota Gorontalo | Sulawesi | 3 | 0.0631 | 0.0938 | 0.0000 | 0.0078 |
| 8 | Kota Ambon | Maluku | 5 | 0.0580 | 0.0804 | 0.0000 | 0.0095 |
| 9 | Kota Bau Bau | Sulawesi | 4 | 0.0545 | 0.0989 | 0.0001 | 0.0155 |
| 10 | Kabupaten Sikka | Bali-Nusa Tenggara | 3 | 0.0532 | 0.0808 | 0.0000 | 0.0081 |

Pada jaringan fisik pelayaran perintis dan penyeberangan (Lapisan B), simpul dengan *Betweenness Centrality* tertinggi justru bukan kota metropolitan di Jawa, melainkan kabupaten kepulauan titik temu trayek laut di Indonesia Timur: **Kabupaten Banggai Laut** (0.1332), **Kabupaten Kepulauan Selayar** (0.1010), dan **Kabupaten Muna** (0.1007). Terputusnya layanan pelabuhan pada kabupaten jembatan ini berpotensi memutus keterhubungan rantai logistik antarpulau di kawasan timur.

### 4.3 Hasil Deteksi Komunitas Awal (Louvain vs. Girvan–Newman)

| Lapisan Jaringan | Louvain Berbobot (Jumlah / Q) | Louvain Tak Berbobot (Jumlah / Q) | Girvan-Newman (Jumlah / Q) |
|---|---|---|---|
| Lapisan C: Perdagangan Antarprovinsi (38 simpul) | 4 komunitas (Q = 0.3279) | 4 komunitas (Q = 0.2846) | 6 komunitas (Q = 0.1918) |
| Lapisan B: Konektivitas Logistik (137 simpul) | 23 komunitas (Q = 0.7392) | 21 komunitas (Q = 0.8699) | 22 komunitas (Q = 0.8692) |
| Lapisan A: Perdagangan Komoditas Kab/Kota (27 simpul) | 4 komunitas (Q = 0.6810) | 4 komunitas (Q = 0.5504) | 3 komponen terpisah (Q = 0,5040) |

Pada Lapisan C, algoritma **Louvain berbobot nilai transaksi** menghasilkan modularitas tertinggi (**$Q = 0,3279$**) dan membagi Indonesia ke dalam **4 klaster ekonomi fungsional** yang melampaui batas pulau semata:
1. **Komunitas 0 — Koridor Jawa Timur–Jateng–Kalimantan–Indonesia Timur (18 provinsi):** Dipimpin oleh Jawa Timur, Jawa Tengah, dan Kalimantan Timur bersama Bali, NTB, NTT, Kalsel, Kalteng, Kaltara, Sultra, Maluku, Malut, serta 5 provinsi Papua. Ini mengonfirmasi peran Surabaya/Jawa Timur sebagai tulang punggung pasokan kawasan timur Indonesia.
2. **Komunitas 1 — Koridor DKI Jakarta–Jabar–Banten–Sumbagsel–Sulawesi (13 provinsi):** Berpusat pada aglomerasi DKI Jakarta, Jawa Barat, dan Banten yang mengikat Sumatera bagian selatan/tengah (Sumsel, Lampung, Sumbar, Jambi, Bengkulu) serta poros Sulawesi (Sulsel, Sulteng, Sulut, Sulbar, Gorontalo).
3. **Komunitas 2 — Koridor Sumatera Bagian Utara & Papua (5 provinsi):** Sumatera Utara, Aceh, Riau, dan Kepulauan Riau membentuk sub-ekonomi regional Selat Malaka yang sangat kohesif (ditambah Provinsi Papua karena arus pasokan spesifik dari Sumut).
4. **Komunitas 3 — Klaster Kalbar–Bangka Belitung (2 provinsi):** Pasangan perdagangan timbal balik spesifik melintasi Selat Karimata.

Sebagai pembanding pada graf kecil, **Girvan–Newman** menghasilkan 6 komunitas dengan modularitas lebih rendah ($Q = 0,1918$) karena sifat pemotongan sisi jembatan secara sekuensial cenderung mengisolasi provinsi pinggiran menjadi klaster kecil beranggotakan 2–3 simpul dibandingkan optimasi modularitas langsung pada Louvain.

---

## 5. Visualisasi Awal Jaringan (Kaidah *Lecture 12*: Pemilihan Layout & Encoding Visual)

Mengacu pada materi *Lecture 12 – Data Collection and Network Visualization*, visualisasi dirancang tidak sekadar menggambar titik dan garis, melainkan mengikuti empat prinsip desain: **(1) Layout = keputusan desain sesuai karakteristik graf, (2) Encoding visual (ukuran = sentralitas, warna = komunitas Louvain, ketebalan = bobot, label selektif), (3) Filter untuk mengatasi *hairball*, dan (4) Konfirmasi kesan visual dengan metrik angka.** Selain berkas `.gexf` bertanda atribut SNA penuh untuk eksplorasi di Gephi (`data/processed/graphs/province_sna_annotated.gexf` dan `logistics_sna_annotated.gexf`), telah dihasilkan lima visualisasi utama menggunakan NetworkX (`scripts/visualize_sna_stage2.py`):

1. **Eksperimen *Layout Battle* 6 Algoritma pada Lapisan C (`reports/figures/fig1_province_layout_battle.png`):** Membandingkan data dan warna komunitas yang sama pada *Random Layout* (sebagai *baseline* acak yang tidak terbaca), *Circular Layout* terurut komunitas (busur pendek di tepi menunjukkan kohesi internal klaster), *Shell Layout* tiga lingkar konsentris 10%–30%–60% (menonjolkan struktur *core–periphery* dengan DKI Jakarta, Jatim, Kaltim, dan Jabar di inti pusat), *Kamada–Kawai Layout* (merepresentasikan jarak jalur terpendek berdiameter 3), *Spring / Fruchterman–Reingold Layout* (`seed=42`, memperlihatkan tarikan pegas antarklaster), dan *Geographic Layout*.
2. **Peta Jaringan Spasial-Ekonomi Lapisan C (`reports/figures/fig2_province_geographic_network.png`):** Menempatkan 38 provinsi pada koordinat lintang-bujur ibu kota provinsi dengan ukuran simpul sebanding akar *Weighted Degree* (nilai transaksi Rupiah), warna simpul menurut 4 komunitas Louvain, serta penyaringan visual (*edge filtering*) di mana 135 sisi bernilai $<\text{Rp5 triliun}$ digambar tipis di latar belakang sementara 48 koridor utama $\ge\text{Rp5 triliun}$ ditonjolkan dengan panah berarah proporsional logaritmik.
3. **Penerapan *Hairball Makeover* pada Lapisan B (`reports/figures/fig3_logistics_hairball_makeover.png`):** Membandingkan graf mentah 137 kabupaten/kota dengan *Random Layout* polos yang menumpuk 16 komponen menjadi *hairball* (kiri) melawan hasil penyaringan *Giant Component* (64 simpul, 79 sisi) dengan posisi awal *Kamada–Kawai* yang dihaluskan *Spring Layout*, ukuran simpul berdasarkan *Betweenness Centrality*, warna 6 komunitas Louvain ($Q = 0,736$), dan pelabelan selektif 10 kabupaten jembatan maritim teratas (kanan).
4. **Layout *Bipartite* & *Multipartite* pada Lapisan A dan D (`reports/figures/fig4_bipartite_and_multilevel.png`):** Karena rantai pasok pangan Jawa pada Lapisan A bersifat dua-moda terarah (19 kabupaten produsen murni → 2 kota konsumen murni), digunakan `bipartite_layout` dua kolom terurut derajat sehingga pemisahan daerah pemasok Surabaya vs. Jakarta Timur serta daerah pemasok bersama (Lumajang & Banyuwangi) terlihat bebas tumpang tindih. Untuk Lapisan D yang memiliki hierarki tingkat wilayah, digunakan `multipartite_layout` tiga kolom (27 Kab/Kota → 8 Provinsi Induk via `part_of` → 30 Provinsi Mitra).
5. **Grafik Konfirmasi Topologi & Sentralitas (`reports/figures/fig5_topology_and_centrality_charts.png`):** Mengonfirmasi temuan visual melalui kurva peringkat-derajat, kurva *semi-log* ketimpangan nilai transaksi, uji regresi *log-log* distribusi derajat Lapisan B, serta diagram batang perbandingan 4 ukuran sentralitas.

![Layout Battle 6 Algoritma pada Lapisan C](figures/fig1_province_layout_battle.png)

![Peta Jaringan Geografis Perdagangan Antarprovinsi 2024](figures/fig2_province_geographic_network.png)

![Hairball Makeover Jaringan Konektivitas Logistik Lapisan B](figures/fig3_logistics_hairball_makeover.png)

![Bipartite Layout Lapisan A dan Multipartite Layout Lapisan D](figures/fig4_bipartite_and_multilevel.png)

![Konfirmasi Angka Distribusi Derajat dan Sentralitas](figures/fig5_topology_and_centrality_charts.png)

---

## 6. Draf Datasheet Dataset

Dokumen lengkap `reports/datasheet.pdf` telah disusun dalam Bahasa Indonesia mengikuti ketujuh butir standar dokumentasi korpus kelas (Motivasi, Komposisi, Proses Pengumpulan, Prapemrosesan, Keterbatasan, Penggunaan, serta Distribusi & Pemeliharaan). Ringkasan tiga butir utama untuk Tahap 2 adalah sebagai berikut:

* **Motivasi:** Dibangun untuk menjawab kebutuhan analisis jejaring sosial atas ketergantungan perdagangan komoditas domestik, pemetaan provinsi/kabupaten *hub* serta *broker* logistik, dan evaluasi kerentanan rantai pasok nasional. Sebelum dataset ini dikonstruksi, data publik dari BPS, Kemenhub, portal Open Data CKAN daerah, dan siaran pers instansi pangan masih tersebar dalam tabel sektoral, PDF peta tanpa lapisan teks terbaca, dan teks naratif yang belum pernah diintegrasikan sebagai korpus jaringan berarah-berbobot berstandar FAIR.
* **Komposisi:** Mencakup acuan 514 kabupaten/kota dan 38 provinsi (Kepmendagri 2025) yang disusun ke dalam empat lapisan terpisah agar bebas dari bias pencampuran skala dan unit: **Lapisan A** (`nodes.csv`, `edges.csv`: 27 simpul kab/kota, 57 sisi komoditas HS 2022 tahun 2016–2026), **Lapisan B** (`logistics_nodes.csv`, `logistics_edges.csv`: 137 simpul kab/kota, 233 sisi penyeberangan & pelayaran perintis TA 2023), **Lapisan C** (`province_nodes.csv`, `province_edges.csv`: 38 provinsi, 183 sisi berarah berbobot miliar Rupiah tahun 2024), dan **Lapisan D** (`multilevel_*.csv`: 65 simpul, 267 sisi gabungan A + C + `part_of` lengkap dengan koordinat geografis). Seluruh atribut hilang (*missing values*) dicatat eksplisit — seperti 50 sisi Lapisan A yang volumenya dikosongkan karena sumber hanya mencantumkan volume gabungan lintas asal — dan 2.098 total catatan ambigu/konflik dipisahkan secara transparan di berkas `*_review.csv`.
* **Proses Pengumpulan:** Dilaksanakan pada 12–15 November 2026 melalui *pipeline* Python yang dapat dijalankan ulang (`scripts/run_all.py`), menggabungkan penyisiran API 51 portal CKAN, ekstraksi tabel PDF resmi Kemenhub (`pdfplumber`), ekstraksi klaim berita pemerintah dengan syarat verifikasi kutipan kata-per-kata (*verbatim*), transkripsi visual tervalidasi silang pada 76 peta BPS 2024, serta *geocoding* Nominatim ber-*cache* dengan *rate limit* 1 permintaan/detik dan penghormatan penuh terhadap seluruh pembatasan akses situs sumber.
