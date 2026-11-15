# Rancangan Dataset dan Bukti Kelayakan Pengumpulan Data

**Proyek:** Jaringan Perdagangan Antarwilayah Kabupaten/Kota di Indonesia melalui *Web Scraping*
**Tanggal pengambilan data:** 12–15 November 2026
**Lokasi berkas:** seluruh berkas yang dirujuk berada di folder `indonesia-trade-network/`

---

## 4. Rancangan Dataset

### 4.1 Tujuan dan bentuk jaringan

Dataset dirancang untuk analisis jaringan sosial (*Social Network Analysis*, SNA) atas hubungan perdagangan antarwilayah di Indonesia. Bentuknya adalah **jaringan berarah dan berbobot** (*directed weighted network*). Setiap sisi menyatakan aliran barang dari wilayah asal ke wilayah tujuan yang terdokumentasi dalam sumber resmi.

Prinsip utama rancangan:

1. Setiap sisi harus dapat ditelusuri ke dokumen sumber, berupa URL, halaman dan kutipan.
2. Data produksi atau konsumsi tidak boleh diubah menjadi aliran perdagangan.
3. Konektivitas transportasi dipisahkan dari perdagangan dan tidak dianggap sebagai perdagangan.
4. Volume, nilai, kode komoditas dan tahun tidak boleh direka.

Berdasarkan ketersediaan sumber, dataset disusun dalam **tiga lapisan** yang disimpan terpisah, ditambah **satu graf gabungan dua tingkat**:

| Lapisan | Tingkat wilayah | Isi sisi | Berkas |
|---|---|---|---|
| **A. Perdagangan komoditas** (lapisan inti) | Kabupaten/kota | Aliran komoditas asal → tujuan | `nodes.csv`, `edges.csv`, `edge_evidence.csv` |
| **B. Konektivitas logistik** (pendukung) | Kabupaten/kota | Lintas penyeberangan dan ruas pelayaran perintis | `logistics_nodes.csv`, `logistics_edges.csv` |
| **C. Perdagangan antarprovinsi** (agregat) | Provinsi | Nilai transaksi perdagangan antarprovinsi | `province_nodes.csv`, `province_edges.csv`, `province_edge_evidence.csv` |
| **D. Graf dua tingkat** (gabungan A + C) | Kabupaten/kota dan provinsi | Sisi lapisan A, sisi lapisan C, dan sisi keanggotaan `part_of` (kab/kota → provinsinya) | `multilevel_nodes.csv`, `multilevel_edges.csv`, `graphs/multilevel.gexf` |

Lapisan B dan C **tidak digabungkan** ke `edges.csv`. Lapisan B menggambarkan jalur angkutan, bukan transaksi dagang. Lapisan C berada pada tingkat provinsi.

Lapisan D menggabungkan A dan C **tanpa mengubah keduanya**:

* nilai provinsi tidak dipecah ke kab/kota;
* volume kab/kota (ton) tidak dijumlahkan dengan nilai provinsi (rupiah);
* setiap simpul diberi atribut `level` dan setiap sisi diberi atribut `layer`.

Graf ini dipakai untuk analisis hierarkis dan visualisasi. Ukuran jaringan seperti derajat dan sentralitas tetap dihitung per tingkat, karena provinsi dan kabupaten bukan aktor yang setara.

### 4.2 Definisi simpul (*node*)

**Simpul adalah satu kabupaten atau kota** (daerah otonom tingkat II) menurut kode wilayah Kementerian Dalam Negeri (Kepmendagri No. 300.2.2-2138 Tahun 2025). Kerangka acuannya berisi **514 kabupaten/kota**, yaitu 416 kabupaten dan 98 kota di 38 provinsi. Seluruhnya disimpan di `all_regions_reference.csv`. Sebuah wilayah baru menjadi simpul dalam jaringan jika memiliki minimal satu sisi yang terdokumentasi.

* **ID simpul:** kode Kemendagri empat digit tanpa titik (PPKK). Contoh: `3578` untuk Kota Surabaya.
* **Aturan pencocokan nama:** nama tempat di sumber dicocokkan ke kode resmi dengan normalisasi (singkatan "Kab.", "Kep.", "Adm.", ejaan lama) dan daftar alias. Nama yang sama-sama dipakai kabupaten dan kota (misalnya Malang, Kediri, Blitar, Probolinggo, Cirebon) **tidak ditebak**. Catatan semacam itu dipindahkan ke berkas tinjauan.
* **Nama tempat di bawah kabupaten**, seperti pasar induk, kecamatan atau pelabuhan, dipetakan ke kabupaten/kota induknya disertai alasan tertulis. Contoh: Pasar Induk Kramat Jati → Kota Adm. Jakarta Timur, dan Batulicin → Kabupaten Tanah Bumbu.
* **Lapisan C** memakai simpul provinsi (38 provinsi) dengan kode provinsi Kemendagri.
* **Lapisan D** memuat kedua jenis simpul dalam satu graf. ID kab/kota empat digit dan ID provinsi dua digit tidak pernah bertabrakan. Atribut `level` bernilai `kabupaten_kota` atau `province`; `parent_province` mencatat provinsi induk setiap kab/kota.
* **Koordinat simpul** dipakai untuk visualisasi peta:
  * provinsi: koordinat ibu kota provinsi;
  * kab/kota: hasil Nominatim yang alamatnya terverifikasi kembali ke kode kab/kota yang sama (24 simpul), satu simpul yang hanya cocok sampai tingkat provinsi, dan 2 simpul yang ditetapkan manual ke pusat pemerintahannya dengan alasan tertulis (Gresik, karena titik OSM jatuh di laut akibat Pulau Bawean; dan Jakarta Timur).

### 4.3 Definisi sisi (*edge*)

**Sisi adalah hubungan berarah asal → tujuan** untuk satu komoditas dan satu tahun observasi, yang didukung bukti dari sumber publik. Bukti diklasifikasikan sebagai berikut:

| Kategori | Arti | Perlakuan |
|---|---|---|
| **Kategori 1 (langsung)** | Tabel atau dokumen resmi yang menyebut asal, tujuan dan komoditas, kadang disertai volume | Menjadi sisi; keyakinan *High* |
| **Kategori 2 (tidak langsung)** | Teks resmi (berita pemerintah, siaran pers) yang menyebut daerah pemasok dan daerah tujuan | Menjadi sisi; keyakinan *Medium*; kutipan harus ditemukan kata per kata di halaman yang disimpan |
| **Kategori 3 (pendukung)** | Data produksi, konsumsi, stok atau total pemasukan tanpa asal | **Tidak** menjadi sisi; hanya untuk konteks |

Aturan tambahan:

* Rencana pengiriman ("akan didistribusikan") tidak dihitung sebagai aliran.
* Laporan ganda untuk pasangan (asal, tujuan, komoditas, tahun) yang sama digabung menjadi satu sisi, dan semua buktinya disimpan.
* Volume tidak dijumlahkan antarlaporan dan tidak dibagi rata antarasal. Jika sumber hanya memberi volume gabungan beberapa asal, volume dikosongkan dan angka gabungan dicatat di kolom catatan.
* Sisi lapisan B berbobot frekuensi layanan (trip atau *voyage* per tahun), bukan volume dagang.
* Sisi lapisan C berbobot nilai transaksi dalam rupiah.
* Sisi `part_of` di lapisan D menghubungkan setiap kab/kota ke provinsinya. Sisi ini tidak berbobot dan hanya menyatakan hierarki administratif, bukan perdagangan.

### 4.4 Sumber data

Penelusuran menemukan **24 sumber**. Semuanya tercatat di `source_inventory.csv` beserta tingkat wilayah, ketersediaan asal–tujuan, status akses dan alasan dipakai atau tidak dipakai. Sumber yang digunakan:

| ID | Sumber | Penerbit | Peran |
|---|---|---|---|
| S00 | Kode dan data wilayah administrasi (Kepmendagri 2025) | Kemendagri | Daftar acuan 514 simpul |
| S01 | Data asal komoditas pangan yang masuk ke Kota Surabaya (Open Data Surabaya, CKAN) | Pemkot Surabaya – DKPP | Sisi Kategori 1 |
| S11 | Berita dan siaran pers resmi (Pemprov DKI, Pemkot Surabaya, Badan Pangan Nasional, Badan Karantina Indonesia, Kementan) | Instansi pemerintah | Sisi Kategori 2, dan Kategori 1 bila volume disebut |
| S06 | *Perhubungan Darat Dalam Angka* 2023 (produksi lintas penyeberangan) | Ditjen Hubdat Kemenhub | Lapisan B |
| S09 | SK Dirjen Hubla tentang jaringan trayek angkutan laut perintis TA 2023 | Ditjen Hubla Kemenhub | Lapisan B |
| S12 | OpenStreetMap Nominatim | OSM | Pemetaan pelabuhan → kabupaten/kota |
| S21 | *Perdagangan Antarwilayah Indonesia 2024* | BPS | Lapisan C |

Sumber yang ditemukan tetapi tidak dapat dipakai:

* **ATTN Barang** (matriks asal–tujuan barang nasional Kemenhub): portalnya tidak aktif.
* **Sistem sertifikasi Karantina** (IQFAST/PTK): data tidak publik.
* **Situs BPS provinsi dan BPS SIG**: dilindungi tantangan anti-bot.
* **JDIH Barantin**: HTTP 403.
* **PPID Kemendagri**: sertifikat TLS bermasalah.
* **Situs Ditjen Hortikultura**: sedang dalam pemeliharaan.

Semua pembatasan akses ini dihormati dan tidak dibobol.

### 4.5 Cara pengumpulan

Pengumpulan dilakukan dengan *pipeline* Python yang dapat dijalankan ulang (`scripts/run_all.py`):

| Tahap | Skrip | Teknik |
|---|---|---|
| 1. Penemuan sumber | `discover_sources.py` | Pencarian web dan penyisiran otomatis 51 portal data terbuka CKAN dengan 13 kata kunci (1.313 hasil) |
| 2. Pengunduhan dokumen | `download_documents.py` | `requests` dengan *cache* dan log (URL, status HTTP, SHA-256, ukuran, tanggal); tidak mengunduh ulang berkas yang sama |
| 3. *Scraping* data dan halaman | `scrape_web.py` | API CKAN (`package_show`, `datastore_search`) untuk tabel Surabaya; `requests` + BeautifulSoup untuk halaman berita, yang disimpan sebagai HTML dan teks |
| 4. Ekstraksi tabel PDF | `extract_tables.py` | `pdfplumber` dengan nomor halaman; parser trayek perintis berbasis pola teks |
| 5. Ekstraksi klaim naratif | `extract_trade_flows.py` | Klaim diekstrak dengan bantuan LLM, lalu **diverifikasi otomatis**: kutipan harus muncul persis di teks halaman yang disimpan |
| 6. Ekstraksi visual (VLM) | `render_paw_pages.py`, `extract_paw_province.py` | Halaman peta BPS dirender dengan PyMuPDF dan ditranskripsi secara visual, karena lapisan teks PDF tidak terbaca |
| 7. Normalisasi | `normalize_regions.py`, `normalize_commodities.py` | Nama wilayah → kode Kemendagri; nama komoditas → kode HS 2022 |
| 8. Geocoding pelabuhan | `geocode_ports.py` | Nominatim (≤ 1 permintaan/detik, *cache*, jeda 60 detik saat HTTP 503); lokasi pelabuhan diterima hanya jika konsisten dengan jarak pelayaran resmi |
| 9. Deduplikasi dan ekspor | `deduplicate.py`, `export_dataset.py` | Penggabungan laporan ganda; ekspor CSV, GEXF dan GraphML |
| 10. Graf dua tingkat | `build_multilevel.py` | Penggabungan lapisan A dan C dengan sisi `part_of`; pemeriksaan agregasi kab/kota → provinsi |
| 11. Validasi dan visualisasi | `validate.py`, `visualize_province_network.py` | 48 pemeriksaan integritas, 114 pemeriksaan lapisan provinsi, dan 10 pemeriksaan graf dua tingkat; peta interaktif `reports/province_network.html` |

Etika pengambilan data:

* Hanya informasi publik yang diambil.
* Laju permintaan dibatasi dan permintaan yang gagal dicoba ulang dengan jeda.
* Hasil disimpan di *cache* supaya situs yang sama tidak diakses berulang.
* Tidak ada CAPTCHA, autentikasi atau pembatasan yang dilewati.

### 4.6 Perkiraan dan realisasi jumlah simpul dan sisi

| Lapisan | Target awal | Realisasi | Keterangan |
|---|---:|---:|---|
| A. Perdagangan komoditas kab/kota | 200 simpul / 500 sisi | **27 simpul / 57 sisi** | Target belum tercapai karena tidak ada sumber publik asal–tujuan perdagangan kab/kota berskala nasional |
| B. Konektivitas logistik kab/kota | – | **137 simpul / 233 sisi** | 80 lintas penyeberangan dan 153 ruas pelayaran perintis berarah |
| Gabungan simpul kab/kota (A ∪ B) | – | **155 kabupaten/kota** | Dari 514 kab/kota acuan; 9 simpul ada di kedua lapisan |
| C. Perdagangan antarprovinsi | – | **38 simpul / 183 sisi** | Mencakup semua provinsi; 37 sisi dikonfirmasi oleh kedua provinsi |
| D. Graf dua tingkat (A + C) | – | **65 simpul / 267 sisi** | 27 kab/kota + 38 provinsi; 57 sisi kab/kota + 183 sisi provinsi + 27 sisi `part_of`; satu komponen terhubung |

Kandidat yang tersaring masuk ke `extraction_review.csv` (2.093 catatan) dan tidak dibuang. Rinciannya 64 catatan perdagangan dan 2.029 ruas logistik. Sebagian dapat dipulihkan dengan verifikasi manual, misalnya memperbaiki lokasi pelabuhan atau menentukan nama kab/kota yang ambigu.

**Proyeksi.** Lapisan A dapat diperluas hingga mencakup sebagian besar dari 514 kab/kota jika diperoleh salah satu dari:

* matriks **ATTN Barang** Kemenhub (515 zona kab/kota, sekitar 33 kelompok komoditas), melalui permohonan PPID;
* data sertifikat **karantina domestik** (asal UPT → tujuan, komoditas, volume).

Tanpa sumber tersebut, angka realisasi di atas adalah jumlah maksimum yang dapat dipertanggungjawabkan.

### 4.7 Atribut yang diambil

**Simpul** (`nodes.csv`, `logistics_nodes.csv`, `province_nodes.csv`):

| Atribut | Tipe | Contoh | Keterangan |
|---|---|---|---|
| `id` | teks | `3578` | Kode Kemendagri tanpa titik |
| `region_name` | teks | Kota Surabaya | Nama resmi |
| `region_code` | teks | `35.78` | Kode resmi bertitik |
| `region_type` | kategori | City / Regency / Province | Kota, Kabupaten, Provinsi |
| `island_group` | kategori | Java | Sumatra, Java, Bali-Nusa Tenggara, Kalimantan, Sulawesi, Maluku, Papua |

**Sisi perdagangan** (`edges.csv`, 14 kolom):

| Atribut | Keterangan |
|---|---|
| `edge_id` | ID unik (T0001…) |
| `source`, `target` | ID simpul asal dan tujuan |
| `commodity_code`, `commodity_name` | Kode HS 2022 dan nama komoditas baku |
| `trade_volume`, `volume_unit` | Volume dan satuannya, hanya jika disebut eksplisit untuk pasangan tersebut |
| `trade_value`, `value_currency` | Nilai dan mata uang, hanya jika tersedia |
| `year` | Tahun observasi |
| `trade_direction` | Arah perdagangan bila dinyatakan sumber |
| `source_page` | Halaman dokumen sumber |
| `source_type` | Table / Narrative text / Image/visualization |
| `extraction_confidence` | High / Medium (Low dipisahkan ke berkas tinjauan) |

**Bukti per sisi** (`edge_evidence.csv`, 10 kolom): `edge_id`, `source_url`, `source_title`, `publisher`, `publication_year`, `observation_year`, `evidence_type`, `evidence_excerpt`, `retrieval_date`, `verification_status`.

**Sisi logistik** (`logistics_edges.csv`):

* identitas dan arah: `layer`, `directed`;
* bobot: `trips_per_year`, `passengers_per_year`, `vehicles_per_year` (penyeberangan) dan `scheduled_voyages_per_year` (perintis);
* rujukan: `stated_distance_nm`, `source_pages`, `source_url`.

**Sisi provinsi** (`province_edges.csv`): skema 14 kolom yang sama. `trade_value` diisi nilai transaksi dalam miliar rupiah, `year` = 2024, dan `source_page` memuat halaman PDF dan halaman buku.

**Graf dua tingkat** (`multilevel_nodes.csv`, `multilevel_edges.csv`):

* Simpul: atribut simpul di atas ditambah `level`, `parent_province`, `lon`, `lat`, `coord_source`, `coord_ref`.
* Sisi:
  * identitas: `edge_id`, `layer` (`kab_trade` / `province_trade` / `part_of`), `source`, `target`, `source_level`, `target_level`;
  * komoditas dan bobot: `commodity_code`, `commodity_name`, `trade_volume`, `volume_unit` (khusus kab/kota), `trade_value`, `value_currency` (khusus provinsi);
  * rujukan: `year`, `source_type`, `extraction_confidence`.

### 4.8 Pengendalian mutu

* **Keterlacakan:** setiap sisi memiliki URL, judul, penerbit, kutipan dan tanggal akses.
* **Verifikasi kutipan:** klaim naratif hanya diterima bila kutipannya ditemukan kata per kata di salinan halaman.
* **Validasi geografis:** pelabuhan dipetakan ke kab/kota hanya jika jarak garis lurus konsisten dengan jarak pelayaran resmi (≤ 1,15 × jarak resmi + 15 mil laut).
* **Validasi silang lapisan provinsi:** nilai yang dicetak kedua provinsi harus sama; urutan mitra harus menurun; jumlah tiga mitra teratas tidak boleh melebihi total pembelian di Lampiran 2.
* **Uji kesiapan jaringan:** derajat, derajat berbobot, komponen terhubung, serta ekspor dan impor ulang GEXF diuji dengan NetworkX.

* **Integritas graf dua tingkat:**
  * sisi tiap lapisan hanya menghubungkan simpul pada tingkat yang benar;
  * setiap kab/kota punya tepat satu sisi `part_of` ke provinsinya sendiri;
  * tidak ada pencampuran satuan bobot;
  * jumlah simpul dan sisi tetap sama setelah ekspor dan impor ulang GEXF.

Hasil validasi terakhir: **48/48** pemeriksaan utama, **114/114** pemeriksaan lapisan provinsi, dan **10/10** pemeriksaan graf dua tingkat lulus.

---

## 5. Bukti Kelayakan Pengumpulan Data

### 5.1 Ringkasan uji coba

Uji coba pengambilan data dijalankan pada 12–15 November 2026 dengan seluruh *pipeline* di atas. Bukti akses tercatat dalam log mesin:

* **`data/raw/download_log.csv`:** 9 dokumen resmi berhasil diunduh (HTTP 200) dengan total sekitar 40 MB. Dokumen tersebut adalah:
  * kode wilayah Kemendagri;
  * empat edisi *Perhubungan Darat Dalam Angka*;
  * Permenhub PM 5/2024;
  * SK trayek perintis TA 2023;
  * laporan Bapanas;
  * buku Kementan.

  Empat URL lain gagal (403, TLS, atau berkas tidak ditemukan). Masing-masing dicoba tiga kali, lalu dihentikan.
* **`data/raw/narrative/fetch_log.csv`:** 32 halaman berita resmi berhasil disimpan (HTML dan teks, dengan SHA-256). Sebanyak 48 percobaan ke situs yang sedang dalam pemeliharaan dicatat dan tidak disimpan.
* **API CKAN Surabaya:** 2 dataset (metadata dan seluruh rekaman *datastore*) disimpan sebagai JSON.
* **Nominatim:** sekitar 1.700 kueri geocoding disimpan di *cache*.
* **PDF BPS** *Perdagangan Antarwilayah 2024*: 76 halaman peta berhasil dirender dan ditranskripsi, menghasilkan 227 nilai mitra.

**Hasil:** **155 kabupaten/kota** berhasil diidentifikasi sebagai simpul dengan minimal satu sisi terdokumentasi. Angka ini melebihi syarat minimal 50 simpul. Ditambah lagi 38 simpul provinsi di lapisan C.

### 5.2 Potongan data simpul (60 dari 155 kabupaten/kota)

Tabel berikut adalah contoh 60 simpul hasil pengambilan. Semua 27 simpul lapisan perdagangan disertakan, ditambah 33 simpul lapisan logistik yang dipilih bergiliran per kelompok pulau. Kolom derajat menunjukkan jumlah sisi pada lapisan perdagangan (A) dan logistik (B). Daftar lengkap ada di `nodes.csv` dan `logistics_nodes.csv`.

| No | id | region_name | region_code | region_type | island_group | Provinsi | Derajat A | Derajat B |
|---:|---|---|---|---|---|---|---:|---:|
| 1 | 1109 | Kabupaten Simeulue | 11.09 | Regency | Sumatra | Aceh | 0 | 5 |
| 2 | 2101 | Kabupaten Bintan | 21.01 | Regency | Sumatra | Kepulauan Riau | 0 | 11 |
| 3 | 2103 | Kabupaten Natuna | 21.03 | Regency | Sumatra | Kepulauan Riau | 0 | 7 |
| 4 | 2104 | Kabupaten Lingga | 21.04 | Regency | Sumatra | Kepulauan Riau | 0 | 5 |
| 5 | 2172 | Kota Tanjung Pinang | 21.72 | City | Sumatra | Kepulauan Riau | 0 | 7 |
| 6 | 3175 | Kota Administrasi Jakarta Timur | 31.75 | City | Java | DKI Jakarta | 13 | 0 |
| 7 | 3210 | Kabupaten Majalengka | 32.10 | Regency | Java | Jawa Barat | 1 | 0 |
| 8 | 3212 | Kabupaten Indramayu | 32.12 | Regency | Java | Jawa Barat | 1 | 0 |
| 9 | 3307 | Kabupaten Wonosobo | 33.07 | Regency | Java | Jawa Tengah | 1 | 0 |
| 10 | 3309 | Kabupaten Boyolali | 33.09 | Regency | Java | Jawa Tengah | 1 | 0 |
| 11 | 3321 | Kabupaten Demak | 33.21 | Regency | Java | Jawa Tengah | 1 | 0 |
| 12 | 3323 | Kabupaten Temanggung | 33.23 | Regency | Java | Jawa Tengah | 2 | 0 |
| 13 | 3324 | Kabupaten Kendal | 33.24 | Regency | Java | Jawa Tengah | 1 | 0 |
| 14 | 3329 | Kabupaten Brebes | 33.29 | Regency | Java | Jawa Tengah | 1 | 0 |
| 15 | 3404 | Kabupaten Sleman | 34.04 | Regency | Java | DI Yogyakarta | 1 | 0 |
| 16 | 3508 | Kabupaten Lumajang | 35.08 | Regency | Java | Jawa Timur | 3 | 0 |
| 17 | 3509 | Kabupaten Jember | 35.09 | Regency | Java | Jawa Timur | 2 | 0 |
| 18 | 3510 | Kabupaten Banyuwangi | 35.10 | Regency | Java | Jawa Timur | 3 | 2 |
| 19 | 3512 | Kabupaten Situbondo | 35.12 | Regency | Java | Jawa Timur | 0 | 1 |
| 20 | 3515 | Kabupaten Sidoarjo | 35.15 | Regency | Java | Jawa Timur | 2 | 0 |
| 21 | 3517 | Kabupaten Jombang | 35.17 | Regency | Java | Jawa Timur | 1 | 0 |
| 22 | 3518 | Kabupaten Nganjuk | 35.18 | Regency | Java | Jawa Timur | 4 | 0 |
| 23 | 3522 | Kabupaten Bojonegoro | 35.22 | Regency | Java | Jawa Timur | 2 | 0 |
| 24 | 3524 | Kabupaten Lamongan | 35.24 | Regency | Java | Jawa Timur | 2 | 2 |
| 25 | 3525 | Kabupaten Gresik | 35.25 | Regency | Java | Jawa Timur | 2 | 0 |
| 26 | 3526 | Kabupaten Bangkalan | 35.26 | Regency | Java | Jawa Timur | 0 | 1 |
| 27 | 3529 | Kabupaten Sumenep | 35.29 | Regency | Java | Jawa Timur | 1 | 3 |
| 28 | 3578 | Kota Surabaya | 35.78 | City | Java | Jawa Timur | 19 | 1 |
| 29 | 3672 | Kota Cilegon | 36.72 | City | Java | Banten | 0 | 1 |
| 30 | 5301 | Kabupaten Kupang | 53.01 | Regency | Bali-Nusa Tenggara | Nusa Tenggara Timur | 0 | 9 |
| 31 | 5306 | Kabupaten Flores Timur | 53.06 | Regency | Bali-Nusa Tenggara | Nusa Tenggara Timur | 0 | 9 |
| 32 | 5307 | Kabupaten Sikka | 53.07 | Regency | Bali-Nusa Tenggara | Nusa Tenggara Timur | 0 | 6 |
| 33 | 5313 | Kabupaten Lembata | 53.13 | Regency | Bali-Nusa Tenggara | Nusa Tenggara Timur | 0 | 6 |
| 34 | 5371 | Kota Kupang | 53.71 | City | Bali-Nusa Tenggara | Nusa Tenggara Timur | 0 | 6 |
| 35 | 6101 | Kabupaten Sambas | 61.01 | Regency | Kalimantan | Kalimantan Barat | 0 | 6 |
| 36 | 6111 | Kabupaten Kayong Utara | 61.11 | Regency | Kalimantan | Kalimantan Barat | 0 | 5 |
| 37 | 6171 | Kota Pontianak | 61.71 | City | Kalimantan | Kalimantan Barat | 0 | 5 |
| 38 | 6302 | Kabupaten Kotabaru | 63.02 | Regency | Kalimantan | Kalimantan Selatan | 0 | 9 |
| 39 | 6310 | Kabupaten Tanah Bumbu | 63.10 | Regency | Kalimantan | Kalimantan Selatan | 7 | 3 |
| 40 | 6571 | Kota Tarakan | 65.71 | City | Kalimantan | Kalimantan Utara | 0 | 5 |
| 41 | 7103 | Kabupaten Kepulauan Sangihe | 71.03 | Regency | Sulawesi | Sulawesi Utara | 6 | 4 |
| 42 | 7104 | Kabupaten Kepulauan Talaud | 71.04 | Regency | Sulawesi | Sulawesi Utara | 6 | 0 |
| 43 | 7109 | Kabupaten Kep. Siau Tagulandang Biaro | 71.09 | Regency | Sulawesi | Sulawesi Utara | 6 | 5 |
| 44 | 7171 | Kota Manado | 71.71 | City | Sulawesi | Sulawesi Utara | 18 | 1 |
| 45 | 7209 | Kabupaten Tojo Una Una | 72.09 | Regency | Sulawesi | Sulawesi Tengah | 0 | 7 |
| 46 | 7211 | Kabupaten Banggai Laut | 72.11 | Regency | Sulawesi | Sulawesi Tengah | 0 | 10 |
| 47 | 7301 | Kabupaten Kepulauan Selayar | 73.01 | Regency | Sulawesi | Sulawesi Selatan | 0 | 11 |
| 48 | 7371 | Kota Makassar | 73.71 | City | Sulawesi | Sulawesi Selatan | 7 | 4 |
| 49 | 7472 | Kota Bau Bau | 74.72 | City | Sulawesi | Sulawesi Tenggara | 0 | 7 |
| 50 | 7571 | Kota Gorontalo | 75.71 | City | Sulawesi | Gorontalo | 0 | 7 |
| 51 | 8104 | Kabupaten Buru | 81.04 | Regency | Maluku | Maluku | 0 | 7 |
| 52 | 8171 | Kota Ambon | 81.71 | City | Maluku | Maluku | 0 | 7 |
| 53 | 8172 | Kota Tual | 81.72 | City | Maluku | Maluku | 0 | 4 |
| 54 | 8205 | Kabupaten Kepulauan Sula | 82.05 | Regency | Maluku | Maluku Utara | 0 | 10 |
| 55 | 8208 | Kabupaten Pulau Taliabu | 82.08 | Regency | Maluku | Maluku Utara | 0 | 6 |
| 56 | 9106 | Kabupaten Biak Numfor | 91.06 | Regency | Papua | Papua | 0 | 8 |
| 57 | 9202 | Kabupaten Manokwari | 92.02 | Regency | Papua | Papua Barat | 0 | 4 |
| 58 | 9203 | Kabupaten Fak Fak | 92.03 | Regency | Papua | Papua Barat | 0 | 4 |
| 59 | 9208 | Kabupaten Kaimana | 92.08 | Regency | Papua | Papua Barat | 0 | 5 |
| 60 | 9404 | Kabupaten Mimika | 94.04 | Regency | Papua | Papua Tengah | 0 | 3 |

Sebaran seluruh 155 simpul kab/kota per kelompok pulau:

| Sulawesi | Sumatra | Java | Maluku | Papua | Bali-Nusa Tenggara | Kalimantan |
|---:|---:|---:|---:|---:|---:|---:|
| 38 | 28 | 24 | 20 | 16 | 15 | 14 |

### 5.3 Potongan data sisi

**Lapisan A: perdagangan komoditas kab/kota** (contoh 10 dari 57 sisi, `edges.csv`)

| edge_id | Asal | Tujuan | Komoditas (kode HS) | Volume | Tahun | Jenis sumber | Keyakinan |
|---|---|---|---|---|---:|---|---|
| T0051 | Kota Makassar | Kabupaten Tanah Bumbu | Bawang merah (HS2022:0703.10) | 165 ton | 2026 | Narrative text | Medium |
| T0052 | Kota Makassar | Kabupaten Tanah Bumbu | Cabai (HS2022:0709.60) | 5 ton | 2026 | Narrative text | Medium |
| T0053 | Kota Makassar | Kabupaten Tanah Bumbu | Cabai merah (HS2022:0709.60) | 6,5 ton | 2026 | Narrative text | Medium |
| T0012 | Kabupaten Lumajang | Kota Surabaya | Daging ayam ras (HS2022:0207.1) | – | 2021 | Table | High |
| T0013 | Kabupaten Lumajang | Kota Surabaya | Ikan (HS2022:03) | – | 2021 | Table | High |
| T0014 | Kabupaten Jember | Kota Surabaya | Beras (HS2022:1006.30) | – | 2021 | Table | High |
| T0015 | Kabupaten Jember | Kota Surabaya | Ikan (HS2022:03) | – | 2021 | Table | Medium |
| T0001 | Kabupaten Majalengka | Kota Adm. Jakarta Timur | Bawang merah (HS2022:0703.10) | – | 2016 | Narrative text | Medium |
| T0002 | Kabupaten Indramayu | Kota Adm. Jakarta Timur | Bawang merah (HS2022:0703.10) | – | 2016 | Narrative text | Medium |
| T0003 | Kabupaten Wonosobo | Kota Adm. Jakarta Timur | Cabai (HS2022:0709.60) | – | 2025 | Narrative text | Medium |

Tanda "–" pada volume berarti sumber hanya memberi volume gabungan semua daerah asal. Volume itu sengaja tidak dibagi; angka gabungannya dicatat di `edges_supplementary.csv`.

**Lapisan B: konektivitas logistik** (contoh 10 dari 233 sisi, `logistics_edges.csv`)

| edge_id | Jenis | Simpul A | Simpul B | Berarah | Bobot | Jarak resmi (mil laut) | Hal. sumber |
|---|---|---|---|---|---|---:|---|
| L0013 | Penyeberangan | Kabupaten Lampung Selatan | Kota Cilegon | Tidak | 74.752 trip; 4.550.449 kendaraan/th | 17 | 169 |
| L0037 | Penyeberangan | Kabupaten Kotabaru | Kabupaten Tanah Bumbu | Tidak | 32.196 trip; 2.050.147 kendaraan/th | 35 | 169 |
| L0054 | Penyeberangan | Kabupaten Maluku Tengah | Kabupaten Seram Bagian Barat | Tidak | 8.729 trip; 1.166.869 kendaraan/th | 5 | 169; 175 |
| L0015 | Penyeberangan | Kabupaten Bintan | Kota Batam | Tidak | 8.160 trip; 1.128.058 kendaraan/th | 18 | 169 |
| L0009 | Penyeberangan | Kabupaten Bengkalis | Kota Dumai | Tidak | 8.329 trip; 936.120 kendaraan/th | 4 | 170 |
| L0148 | Perintis laut | Kabupaten Tanah Bumbu | Kabupaten Kotabaru | Ya | 144 *voyage* terjadwal/th | 22 | 9 |
| L0144 | Perintis laut | Kabupaten Kotabaru | Kabupaten Tanah Bumbu | Ya | 144 *voyage* terjadwal/th | 22 | 9 |
| L0159 | Perintis laut | Kabupaten Kep. Siau Tagulandang Biaro | Kabupaten Kepulauan Sangihe | Ya | 144 *voyage* terjadwal/th | 25 | 12; 13 |
| L0168 | Perintis laut | Kabupaten Parigi Moutong | Kabupaten Tojo Una Una | Ya | 133 *voyage* terjadwal/th | 90 | 14; 15 |
| L0169 | Perintis laut | Kabupaten Tojo Una Una | Kabupaten Parigi Moutong | Ya | 133 *voyage* terjadwal/th | 90 | 14; 15 |

Sumber halaman: PDDA 2023 (Tabel T.6.15/T.6.16) untuk penyeberangan, dan lampiran SK trayek perintis TA 2023 untuk pelayaran perintis.

**Lapisan C: perdagangan antarprovinsi** (contoh 8 dari 183 sisi, `province_edges.csv`)

| edge_id | Asal | Tujuan | Nilai (Rp miliar) | Tahun | Halaman sumber | Keyakinan |
|---|---|---|---:|---:|---|---|
| PV0004 | Sumatera Utara | Aceh | 137.990,00 | 2024 | PDF hlm. 36 dan 44 | High |
| PV0046 | DKI Jakarta | Jawa Barat | 124.250,00 | 2024 | PDF hlm. 98 dan 102 | High |
| PV0104 | Banten | Jawa Barat | 78.650,00 | 2024 | PDF hlm. 102 dan 128 | High |
| PV0049 | DKI Jakarta | Jawa Timur | 75.050,00 | 2024 | PDF hlm. 98 dan 120 | High |
| PV0005 | Sumatera Utara | Riau | 63.620,00 | 2024 | PDF hlm. 44 dan 54 | High |
| PV0083 | Jawa Timur | DKI Jakarta | 14.160,00 | 2024 | PDF hlm. 122 | Medium |
| PV0012 | Riau | Sumatera Utara | 4.050,00 | 2024 | PDF hlm. 42 | Medium |
| PV0163 | Maluku Utara | Kalimantan Timur | 1.450,00 | 2024 | PDF hlm. 224 | Medium |

*High* berarti nilai yang sama dicetak oleh provinsi penjual (peta penjualan) dan provinsi pembeli (peta pembelian).

### 5.4 Graf dua tingkat dan validasi silang antartingkat

Penggabungan lapisan A dan C menghasilkan graf **65 simpul dan 267 sisi** dalam **satu komponen terhubung**. Lapisan kab/kota saja terdiri atas 3 komponen (rantai pasok Jakarta–Surabaya, Makassar–Tanah Bumbu, dan Manado–kepulauan Sulawesi Utara). Sisi `part_of` menyambungkan ketiganya ke jaringan provinsi.

Penggabungan ini juga berfungsi sebagai **uji silang** antarsumber yang independen. Dari 57 sisi kab/kota, 37 berada di dalam satu provinsi, misalnya Lumajang → Surabaya. Sisi semacam ini tidak punya padanan di tingkat provinsi. Sisanya, 20 sisi, melintasi batas provinsi dan teragregasi menjadi 5 pasangan provinsi (`multilevel_rollup_check.csv`):

| Provinsi asal | Provinsi tujuan | Sisi kab/kota | Komoditas | Ada di lapisan C? | Nilai lapisan C (Rp miliar) |
|---|---|---:|---|---|---:|
| Jawa Barat | DKI Jakarta | 2 | Bawang merah | Ya (*High*) | 63.540,00 |
| Jawa Tengah | DKI Jakarta | 7 | Bawang merah; Cabai | Ya (*Medium*) | 14.310,00 |
| DI Yogyakarta | DKI Jakarta | 1 | Cabai | Ya (*Medium*) | 440,00 |
| Jawa Timur | DKI Jakarta | 3 | Bawang merah; Cabai | Ya (*Medium*) | 14.160,00 |
| Sulawesi Selatan | Kalimantan Selatan | 7 | Bawang merah, cabai, cabai merah, kol, labu siam, mangga, tomat | Tidak (bukan tiga mitra teratas) | – |

Empat dari lima pasangan provinsi yang tersirat dari bukti kab/kota (berita dan tabel pemda) juga tercatat dalam publikasi BPS. Kedua sumber dikumpulkan secara terpisah, sehingga kesesuaian ini menguatkan keabsahan keduanya. Pasangan kelima, Sulawesi Selatan → Kalimantan Selatan, tidak bertentangan dengan BPS. Pasangan ini hanya tidak termasuk tiga mitra terbesar yang dipublikasikan.

Peta interaktif kedua tingkat tersedia di `reports/province_network.html`. Peta ini memiliki pilihan tampilan Provinsi / Kab/kota / Keduanya. Simpul provinsi digambar sebagai lingkaran, simpul kab/kota sebagai persegi, dan sisi `part_of` sebagai garis titik-titik.

### 5.5 Contoh catatan bukti (`edge_evidence.csv`)

**Sisi T0012 (Kategori 1, tabel resmi)**

| Kolom | Isi |
|---|---|
| `source_url` | https://opendata.surabaya.go.id/dataset/1300-6162-234 |
| `source_title` | Jumlah komoditas bahan pangan yang harus dicari OD-nya |
| `publisher` | Pemerintah Kota Surabaya – DKPP, Open Data Surabaya |
| `publication_year` / `observation_year` | 2022 / 2021 |
| `evidence_type` | official_dataset_origin_destination |
| `evidence_excerpt` | origin list='Gresik, Lamongan, Bojonegoro, Bitar, Mojokerto, Lumajang'; commodity='Daging Ayam Ras'; … avg monthly supply (all origins) = 1,935,655 kg |
| `retrieval_date` | 2026-11-12 |
| `verification_status` | verified_against_api_record |

**Sisi T0051 (berita resmi dengan volume per komoditas)**

| Kolom | Isi |
|---|---|
| `source_url` | https://karantinaindonesia.go.id/inspektorat/berita/karantina-sulawesi-selatan-kawal-pengiriman-ratusan-ton-komoditas-pertanian-ke-batulicin |
| `publisher` | Badan Karantina Indonesia |
| `publication_year` / `observation_year` | 2026 / 2026 |
| `evidence_type` | official_narrative_shipment_with_volume |
| `evidence_excerpt` | "tercatat sebanyak 165 ton bawang merah, 5 ton cabai, 1,5 ton labu siam, dan 1,6 ton kol tengah, 2,5 ton tomat 6,5 ton cabe merah dan 5 ton mangga dipersiapkan untuk diberangkatkan menuju Batulicin, Kalimantan Selatan" |
| `retrieval_date` | 2026-11-12 |
| `verification_status` | excerpt_verified |

Dalam tabel Surabaya, "Bitar" dibaca sebagai salah ketik "Blitar". Karena Blitar adalah nama kabupaten sekaligus kota, asal tersebut dikirim ke berkas tinjauan dan tidak ditebak.

### 5.6 Kendala akses dan penanganannya

| Kendala | Sumber | Penanganan |
|---|---|---|
| Tantangan anti-bot (JavaScript) | Situs BPS provinsi, BPS SIG, Pemprov Jateng | Tidak dilewati; PDF BPS nasional dipakai dari salinan manual |
| HTTP 403 | JDIH Barantin | Dicatat, tidak dibobol |
| Sertifikat TLS bermasalah | PPID Kemendagri | Verifikasi TLS tidak dimatikan; sumber dilewati |
| Situs dalam pemeliharaan | Ditjen Hortikultura (24 halaman) | Dicatat sebagai `maintenance_or_empty`; dicek ulang, masih tidak tersedia |
| Domain tidak aktif | Portal ATTN Barang, katalog data | Direkomendasikan permohonan data melalui PPID |
| Pembatasan laju Nominatim (HTTP 503) | OpenStreetMap | Jeda 60 detik lalu coba ulang; hasil di-*cache* |
| Lapisan teks PDF tidak terbaca | BPS *Perdagangan Antarwilayah 2024* | Halaman dirender dan ditranskripsi visual (VLM), lalu divalidasi silang dua sisi |
| Kesalahan dalam publikasi BPS | Kotak penjualan Sulawesi Tengah identik dengan Kalimantan Utara; konflik nilai DKI → Kalsel; kolom Lampiran 3 teracak | Ditandai dan dipindahkan ke `province_review.csv` |

### 5.7 Kesimpulan kelayakan

1. **Sumber dapat diakses.** Data berhasil diambil dari API data terbuka (CKAN Surabaya), PDF resmi Kemenhub, halaman berita resmi kementerian dan pemda, serta publikasi BPS. Setiap pengambilan tercatat dengan tanggal, status HTTP dan *checksum*.
2. **Syarat minimal 50 simpul terpenuhi.** Ada **155 kabupaten/kota** dengan sisi terdokumentasi, ditambah 38 provinsi. Contoh 60 simpul ditampilkan pada Bagian 5.2.
3. **Data siap dianalisis.** Jaringan tersedia dalam CSV, GEXF dan GraphML, dan lolos uji NetworkX: derajat, derajat berbobot, komponen terhubung, serta ekspor dan impor ulang GEXF.
4. **Tingkat kab/kota dan provinsi dapat digabung secara sah.** Graf dua tingkat (65 simpul, 267 sisi) menyatukan kedua tingkat tanpa memindahkan nilai antartingkat. Uji silangnya menunjukkan bahwa 4 dari 5 pasangan provinsi yang tersirat dari bukti kab/kota juga tercatat oleh BPS.
5. **Keterbatasan.** Lapisan perdagangan komoditas kab/kota (27 simpul, 57 sisi) masih terkonsentrasi pada wilayah pemasok Jakarta dan Surabaya. Perluasan ke skala nasional memerlukan data ATTN Barang atau sertifikat karantina domestik melalui permohonan resmi. Konektivitas logistik dan perdagangan antarprovinsi tersedia sebagai lapisan pendamping untuk analisis struktur jaringan nasional.
