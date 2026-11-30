"""Generate comprehensive Stage 2 Progress Report (Items 1-6, excluding 7 & 8 per user instruction)
in both Markdown (`reports/laporan_progres_tahap2.md`) and A4 Times New Roman 12pt 1.0 line-spacing PDF
(`reports/laporan_progres_tahap2.pdf`).
"""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
METRICS = PROC / "metrics"
FIG_DIR = ROOT / "reports" / "figures"
OUT_MD = ROOT / "reports" / "laporan_progres_tahap2.md"
OUT_PDF = ROOT / "reports" / "laporan_progres_tahap2.pdf"


def df_to_md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


def df_to_html(df: pd.DataFrame) -> str:
    e = html.escape
    cols = list(df.columns)
    th = "".join(f"<th>{e(str(c))}</th>" for c in cols)
    rows = "".join(
        "<tr>" + "".join(f"<td>{e(str(r[c]))}</td>" for c in cols) + "</tr>"
        for _, r in df.iterrows()
    )
    return f"<table><tr>{th}</tr>{rows}</table>"


def main():
    df_struct = pd.read_csv(METRICS / "structural_summary.csv")
    df_prov = pd.read_csv(METRICS / "province_centrality_communities.csv", dtype={"id": str})
    df_log = pd.read_csv(METRICS / "logistics_centrality_communities.csv", dtype={"id": str})
    df_kab = pd.read_csv(METRICS / "kab_trade_centrality_communities.csv", dtype={"id": str})
    sna = json.loads((METRICS / "sna_metrics_summary.json").read_text(encoding="utf-8"))
    adj_prov = pd.read_csv(METRICS / "province_adjacency_value_idr_bn.csv", index_col=0)

    # Prepare concise display tables
    t_struct = pd.DataFrame([
        {
            "Lapisan Jaringan": r.layer.replace("Layer ", "Lapisan "),
            "Arah": "Berarah" if r.directed else "Tak Berarah",
            "Simpul": int(r.nodes),
            "Baris Sisi": int(r.edges_raw_rows),
            "Pasang Sisi": int(r.edges_distinct_pairs),
            "Density": f"{r.density:.4f}",
            "WCC / CC": f"{int(r.wcc_or_cc_count)} (LCC={int(r.giant_component_nodes)})",
            "SCC": f"{int(r.scc_count)} (LSCC={int(r.largest_scc_nodes)})" if pd.notna(r.scc_count) else "-",
            "Diameter LCC (Tak Berarah / Berarah)": (
                f"{int(r.diameter_lcc_undirected)} / {int(r.diameter_lscc_directed)}"
                if pd.notna(r.diameter_lscc_directed) else f"{int(r.diameter_lcc_undirected)} / -"
            ),
            "Avg Path Length": f"{r.avg_path_length_lcc_undirected:.3f}",
            "Avg Clustering": f"{r.avg_clustering_undirected:.4f}",
        }
        for r in df_struct.itertuples()
    ])

    # Adjacency sample (6 key provinces)
    sel_codes = ["12_Sumatera Utara", "16_Sumatera Selatan", "31_DKI Jakarta",
                 "32_Jawa Barat", "33_Jawa Tengah", "35_Jawa Timur"]
    t_adj = adj_prov.loc[sel_codes, sel_codes].round(1).reset_index().rename(columns={"index": "Asal \\ Tujuan"})

    # Top-10 Centrality Ranking Table (Province Layer C)
    metrics_spec = [
        ("Degree Centrality", "degree_centrality"),
        ("Betweenness Centrality", "betweenness_centrality"),
        ("Closeness Centrality", "closeness_undirected"),
        ("Eigenvector Centrality", "eigenvector_undirected"),
        ("PageRank (Berbobot Rp)", "pagerank_weighted"),
    ]
    t_top10_prov = pd.DataFrame({"Peringkat": range(1, 11)})
    for col_title, col_key in metrics_spec:
        sub = df_prov.sort_values([col_key, "total_degree"], ascending=[False, False]).head(10)
        t_top10_prov[col_title] = [f"{r.label} ({getattr(r, col_key):.4f})" for r in sub.itertuples()]

    # Top-10 Economic Strength & Trade Balance Table (Province Layer C)
    t_strength_prov = pd.DataFrame([
        {
            "Rank": idx + 1,
            "Provinsi": r.label,
            "In-Deg": r.in_degree,
            "Out-Deg": r.out_degree,
            "Penjualan / Out (Rp Miliar)": f"{r.out_strength:,.2f}",
            "Pembelian / In (Rp Miliar)": f"{r.in_strength:,.2f}",
            "Total Strength (Rp Miliar)": f"{r.total_strength:,.2f}",
            "Neraca (Out - In)": f"{r.net_balance_out_minus_in:+,.2f}",
            "Komunitas Louvain": f"Klaster {r.community_louvain_weighted}",
        }
        for idx, r in enumerate(df_prov.head(10).itertuples())
    ])

    # Top-10 Logistics Brokers (Layer B)
    t_top10_log = pd.DataFrame([
        {
            "Rank": idx + 1,
            "Kabupaten/Kota": r.label,
            "Kepulauan": r.island_group,
            "Degree": r.in_degree,
            "Betweenness": f"{r.betweenness_centrality:.4f}",
            "Closeness": f"{r.closeness_undirected:.4f}",
            "Eigenvector": f"{r.eigenvector_undirected:.4f}",
            "PageRank": f"{r.pagerank_weighted:.4f}",
        }
        for idx, r in enumerate(df_log.sort_values("betweenness_centrality", ascending=False).head(10).itertuples())
    ])

    # Grab exact values from tables for prose consistency
    p3_name, p3_val = df_prov.sort_values("betweenness_centrality", ascending=False).iloc[2][["label", "betweenness_centrality"]]
    p4_name, p4_val = df_prov.sort_values("betweenness_centrality", ascending=False).iloc[3][["label", "betweenness_centrality"]]
    p5_name, p5_val = df_prov.sort_values("betweenness_centrality", ascending=False).iloc[4][["label", "betweenness_centrality"]]
    l1_name, l1_val = df_log.sort_values("betweenness_centrality", ascending=False).iloc[0][["label", "betweenness_centrality"]]
    l2_name, l2_val = df_log.sort_values("betweenness_centrality", ascending=False).iloc[1][["label", "betweenness_centrality"]]
    l3_name, l3_val = df_log.sort_values("betweenness_centrality", ascending=False).iloc[2][["label", "betweenness_centrality"]]
    # Community Comparison Table
    cp = sna["communities"]["province"]
    cl = sna["communities"]["logistics"]
    ck = sna["communities"]["kab_trade"]
    t_comm = pd.DataFrame([
        {
            "Lapisan Jaringan": "Lapisan C: Perdagangan Antarprovinsi (38 simpul)",
            "Louvain Berbobot (Jumlah / Q)": f"{cp['louvain_weighted_n']} komunitas (Q = {cp['louvain_weighted_modularity']:.4f})",
            "Louvain Tak Berbobot (Jumlah / Q)": f"{cp['louvain_unweighted_n']} komunitas (Q = {cp['louvain_unweighted_modularity']:.4f})",
            "Girvan-Newman (Jumlah / Q)": f"{cp['girvan_newman_n']} komunitas (Q = {cp['girvan_newman_modularity']:.4f})",
        },
        {
            "Lapisan Jaringan": "Lapisan B: Konektivitas Logistik (137 simpul)",
            "Louvain Berbobot (Jumlah / Q)": f"{cl['louvain_weighted_n']} komunitas (Q = {cl['louvain_weighted_modularity']:.4f})",
            "Louvain Tak Berbobot (Jumlah / Q)": f"{cl['louvain_unweighted_n']} komunitas (Q = {cl['louvain_unweighted_modularity']:.4f})",
            "Girvan-Newman (Jumlah / Q)": f"{cl['girvan_newman_n']} komunitas (Q = {cl['girvan_newman_modularity']:.4f})",
        },
        {
            "Lapisan Jaringan": "Lapisan A: Perdagangan Komoditas Kab/Kota (27 simpul)",
            "Louvain Berbobot (Jumlah / Q)": f"{ck['louvain_weighted_n']} komunitas (Q = {ck['louvain_weighted_modularity']:.4f})",
            "Louvain Tak Berbobot (Jumlah / Q)": f"{ck['louvain_unweighted_n']} komunitas (Q = {ck['louvain_unweighted_modularity']:.4f})",
            "Girvan-Newman (Jumlah / Q)": "3 komponen terpisah (Q = 0,5040)",
        },
    ])

    md_text = f"""# LAPORAN PROGRES PROYEK (TAHAP 2) — ANALISIS JEJARING SOSIAL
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
2. **Validasi Spasial Pelabuhan:** Dari 1.155 nama pelabuhan, pencocokan ke kabupaten/kota diterima hanya jika jarak garis lurus antarpelabuhan konsisten dengan jarak mil laut resmi di SK Kemenhub (toleransi maksimal $1,15 \\times \\text{{jarak resmi}} + 15$ mil laut).
3. **Normalisasi Komoditas & Deduplikasi Sisi:** Nama komoditas pangan dipetakan ke kode standar **HS 2022**. Klaim dari teks berita hanya diterima apabila kutipan katanya (*verbatim excerpt*) terverifikasi persis pada halaman HTML tersimpan. Laporan ganda pada kombinasi `(source, target, commodity, year)` digabung menjadi satu sisi tanpa menjumlahkan volume yang berisiko tumpang tindih, dan volume agregat lintas daerah asal tidak dibagi rata secara artifisial.

### 2.2 Pembentukan Edge List dan Adjacency Matrix
Hasil prapemrosesan menghasilkan **empat lapisan jaringan** dalam format **Edge List** (`data/processed/*.csv`), berkas graf siap pakai `.gexf` / `.graphml` (`data/processed/graphs/`), serta **Adjacency Matrix** (`data/processed/metrics/*_adjacency_*.csv`):
* **Lapisan A (`nodes.csv`, `edges.csv`):** 27 simpul kab/kota dan 57 sisi komoditas (25 pasangan berarah unik), beserta matriks ketetanggaan 27×27 (`kab_trade_adjacency_commodities.csv`).
* **Lapisan B (`logistics_nodes.csv`, `logistics_edges.csv`):** 137 simpul kab/kota dan 233 sisi layanan logistik (80 penyeberangan + 153 trayek perintis). Gabungan Lapisan A dan B mencakup **155 simpul kabupaten/kota unik**.
* **Lapisan C (`province_nodes.csv`, `province_edges.csv`):** 38 simpul provinsi dan 183 sisi berarah berbobot nilai transaksi (miliar Rupiah, 2024), beserta **Adjacency Matrix 38×38** biner (`province_adjacency_binary.csv`) dan berbobot nilai (`province_adjacency_value_idr_bn.csv`).
* **Lapisan D (`multilevel_nodes.csv`, `multilevel_edges.csv`):** Graf hierarkis 65 simpul dan 267 sisi yang menyatukan Lapisan A dan C melalui 27 sisi `part_of` tanpa mencampurkan satuan tonase dan rupiah.

**Contoh Potongan Adjacency Matrix Berbobot Nilai Transaksi Lapisan C (Miliar Rupiah, 2024):**

{df_to_md(t_adj)}

---

## 3. Deskripsi Awal Struktur Jaringan

Perhitungan statistik topologi dasar dilakukan menggunakan NetworkX (`scripts/analyze_sna_stage2.py`) dan dirangkum pada tabel berikut:

{df_to_md(t_struct)}

### Pembahasan Karakteristik Struktur & Distribusi Derajat:
1. **Lapisan C (Perdagangan Antarprovinsi — Fokus Utama Nasional):** Seluruh 38 provinsi terhubung dalam **1 komponen terhubung kuat (*Strongly Connected Component*, SCC = 38)** maupun lemah (WCC = 38), yang berarti komoditas/nilai ekonomi dapat mengalir dari provinsi mana pun ke provinsi lain secara timbal balik melalui rantai perantara. Kepadatan berarah (*density*) mencapai **0,1302** (tak berarah **0,1878**) dengan tingkat hubungan dua arah (*reciprocity*) tinggi sebesar **0,5574**. **Diameter berarah jaringan hanya 4 langkah** (dan **diameter tak berarah = 3**) dengan rata-rata panjang jalur terpendek berarah **2,162 langkah** serta *average clustering coefficient* sangat tinggi (**0,5207**). Kombinasi jalur pendek ($L \\approx 1,89–2,16$) dan pengelompokan tinggi ($C = 0,52$) membuktikan bahwa perdagangan antarprovinsi Indonesia memiliki topologi **Small-World dengan struktur Inti–Pinggiran (*Core–Periphery*)**: walaupun dibatasi pencatatan *top-3 mitra*, distribusi derajatnya sangat timpang (*Coefficient of Variation* $\\text{{CV}} = 0,77$; derajat total DKI Jakarta = 51 dan Jawa Timur = 38 berbanding rata-rata 9,63), menyerupai jaringan berpusat *hub* (*hub-dominated / heavy-tailed*), terutama ketika dilihat pada distribusi *Weighted Degree* yang membentang lebih dari 4 orde besaran (dari puluhan miliar hingga Rp658,33 triliun).
2. **Lapisan B (Konektivitas Logistik Laut & Penyeberangan):** Memiliki *density* rendah (**0,0154**) dan terpecah ke dalam **16 komponen kepulauan**, dengan *Giant Component* mencakup **64 kabupaten/kota (46,72%)** yang membentang di kawasan Indonesia Tengah dan Timur (Sulawesi–Nusa Tenggara–Maluku–Papua). Berbeda drastis dari Lapisan C, **diameter LCC Lapisan B mencapai 18 langkah** dengan rata-rata jalur **6,882 langkah** dan derajat maksimum hanya 6 koneksi pelabuhan. Hal ini menegaskan sifat jaringan infrastruktur transportasi maritim sebagai **graf spasial/planar berantai** yang dibatasi geografi fisik kepulauan, bukan *scale-free* murni.
3. **Lapisan A & D (Perdagangan Kab/Kota & Graf Dua Tingkat):** Lapisan A bersifat berarah searah (*DAG*, *reciprocity* = 0, *clustering* = 0) dalam 3 sub-jaringan pasokan pangan dengan **diameter LCC tak berarah = 4** (19 kabupaten pemasok menuju 2 kota konsumen utama di Jawa). Ketika diintegrasikan ke dalam Lapisan D melalui sisi `part_of`, ke-65 simpul menyatu menjadi **1 komponen utuh berdiameter 4** dan berhasil memvalidasi silang 4 dari 5 pasangan aliran lintas provinsi terhadap data BPS.

---

## 4. Perhitungan Metrik Awal: Sentralitas, PageRank, dan Deteksi Komunitas

### 4.1 Ukuran Sentralitas dan PageRank pada Lapisan C (Perdagangan Antarprovinsi)

**Daftar 10 Provinsi Teratas untuk Tiap Ukuran Sentralitas:**

{df_to_md(t_top10_prov)}

**Daftar 10 Provinsi Teratas Berdasarkan Kekuatan Nilai Ekonomi (*Weighted Degree / Strength*) & Neraca:**

{df_to_md(t_strength_prov)}

**Interpretasi Kontekstual Peran Provinsi:**
* **Super-Hub Nasional (DKI Jakarta & Jawa Timur):** **DKI Jakarta** mendominasi mutlak seluruh metrik topologi (*Total Degree* = 51 dari 37 mitra potensial: *Out-Degree* 31 provinsi, *In-Degree* 20 provinsi; *Betweenness* = **0,5162**; *Closeness* = **0,8810**; *Eigenvector* = **0,4763**; *PageRank berbobot* = **0,1799**) sekaligus mencatatkan nilai transaksi tertinggi (**Rp658,33 triliun**, surplus bersih Rp298,45 triliun). **Jawa Timur** menempati posisi ke-2 di hampir seluruh metrik topologi (*Betweenness* = **0,2688**; *Closeness* = **0,7400**; *PageRank* = **0,1418**), berperan sebagai gerbang konsolidasi manufaktur dan pangan utama menuju Kalimantan, Bali–Nusa Tenggara, Maluku, dan Papua.
* **Mitra Volume Raksasa Regional (Jawa Barat, Jawa Tengah, Sumatera Utara):** **Jawa Barat** berada di peringkat ke-2 nilai transaksi (**Rp359,31 triliun**) dan ke-3 *PageRank berbobot* (**0,1111**), tetapi memiliki *Betweenness* rendah (0,0312) karena perdagangannya terikat sangat rapat di dalam megapolitan Jawa (DKI–Banten–Jateng). Sebaliknya, **Sumatera Utara** menjadi jangkar utama kawasan Sumatera Bagian Utara (nilai **Rp236,32 triliun**, terutama menyuplai Aceh Rp137,99 T dan Riau Rp63,62 T).
* **Simpul Jembatan / *Broker* Antarpulau ({p3_name}, {p4_name}, {p5_name}):** Pada ukuran *Betweenness Centrality*, **{p3_name}** (peringkat 3, skor **{p3_val:.4f}**), **{p4_name}** (peringkat 4, skor **{p4_val:.4f}**), dan **{p5_name}** (peringkat 5, skor **{p5_val:.4f}**, *Closeness* **0,5781**) melampaui banyak provinsi besar di Jawa dan Sumatera karena berperan sebagai titik transit perdagangan yang menyambungkan kawasan Indonesia Barat dengan provinsi kepulauan di Sulawesi, Maluku, dan pemekaran Papua.

### 4.2 Broker Konektivitas Logistik Maritim pada Lapisan B

{df_to_md(t_top10_log)}

Pada jaringan fisik pelayaran perintis dan penyeberangan (Lapisan B), simpul dengan *Betweenness Centrality* tertinggi justru bukan kota metropolitan di Jawa, melainkan kabupaten kepulauan titik temu trayek laut di Indonesia Timur: **{l1_name}** ({l1_val:.4f}), **{l2_name}** ({l2_val:.4f}), dan **{l3_name}** ({l3_val:.4f}). Terputusnya layanan pelabuhan pada kabupaten jembatan ini berpotensi memutus keterhubungan rantai logistik antarpulau di kawasan timur.

### 4.3 Hasil Deteksi Komunitas Awal (Louvain vs. Girvan–Newman)

{df_to_md(t_comm)}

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
2. **Peta Jaringan Spasial-Ekonomi Lapisan C (`reports/figures/fig2_province_geographic_network.png`):** Menempatkan 38 provinsi pada koordinat lintang-bujur ibu kota provinsi dengan ukuran simpul sebanding akar *Weighted Degree* (nilai transaksi Rupiah), warna simpul menurut 4 komunitas Louvain, serta penyaringan visual (*edge filtering*) di mana 135 sisi bernilai $<\\text{{Rp5 triliun}}$ digambar tipis di latar belakang sementara 48 koridor utama $\\ge\\text{{Rp5 triliun}}$ ditonjolkan dengan panah berarah proporsional logaritmik.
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
"""
    OUT_MD.write_text(md_text, encoding="utf-8")
    print("wrote", OUT_MD)

    # Build formatted PDF (A4, Times New Roman 12pt, line spacing 1.0 per Ketentuan Umum #7)
    # Use PyMuPDF Archive + resized PNG thumbnails so the PDF stays crisp (~2-3 MB) instead of huge uncompressed bitmaps
    from PIL import Image as PILImage
    import io as _io

    archive = pymupdf.Archive()
    for fname in [
        "fig1_province_layout_battle.png",
        "fig2_province_geographic_network.png",
        "fig3_logistics_hairball_makeover.png",
        "fig4_bipartite_and_multilevel.png",
        "fig5_topology_and_centrality_charts.png",
    ]:
        im = PILImage.open(FIG_DIR / fname).convert("RGB")
        w, h = im.size
        if w > 1600:
            im = im.resize((1600, int(h * 1600 / w)), PILImage.Resampling.LANCZOS)
        buf = _io.BytesIO()
        im.save(buf, format="JPEG", quality=88, optimize=True)
        archive.add(buf.getvalue(), fname.replace(".png", ".jpg"))

    def img_tag(fname: str, caption: str) -> str:
        jname = fname.replace(".png", ".jpg")
        return (
            f'<p style="text-align:center;margin-top:6pt;margin-bottom:2pt;">'
            f'<img src="{jname}" style="width:490pt;" /></p>'
            f'<p style="text-align:center;font-size:9.5pt;font-style:italic;margin-top:0pt;margin-bottom:8pt;">'
            f'{html.escape(caption)}</p>'
        )

    html_body = f"""
<div style="text-align:center;margin-bottom:12pt;">
  <p style="font-size:14pt;font-weight:bold;margin-bottom:4pt;">LAPORAN PROGRES PROYEK (TAHAP 2) — ANALISIS JEJARING SOSIAL</p>
  <p style="font-size:12pt;font-weight:bold;margin-top:0pt;margin-bottom:6pt;">Jaringan Perdagangan dan Logistik Antarwilayah di Indonesia</p>
  <p style="font-size:11pt;margin:0pt;">Peregrinus Peteradric Putra Crhistopher (103012300529) &bull; Muhammad Ghozy Abdurrahman (103012330264) &bull; Ezra Mangasi Andika Sibuea (103012330117)</p>
  <p style="font-size:11pt;margin-top:2pt;">Dosen Kelas: Assoc. Prof. Dr. Warih Maharani, S.T., M.T. — Fakultas Informatika, Telkom University (2026)</p>
</div>

<h2>1. Dataset Mentah Hasil Pengumpulan Beserta Catatan Proses dan Kendalanya</h2>
<p>Pengumpulan data dilaksanakan secara mandiri dari sumber terbuka resmi menggunakan <i>pipeline</i> otomatis Python (<code>scripts/run_all.py</code>). Penyisiran terprogram terhadap 51 portal Open Data daerah (CKAN) menggunakan 13 kata kunci menghasilkan 1.313 temuan awal dan 24 kandidat sumber yang dikatalogkan pada <code>data/processed/source_inventory.csv</code>. Seluruh berkas mentah disimpan di <code>data/raw/</code> disertai log status HTTP, tanggal unduh, ukuran berkas, dan <i>checksum</i> SHA-256 pada <code>download_log.csv</code>, meliputi: (1) referensi 514 kabupaten/kota &amp; 38 provinsi Kepmendagri 2025 (<code>S00</code>); (2) tabel asal pasokan pangan Open Data Surabaya via API CKAN (<code>S01</code>); (3) PDF resmi <i>Perhubungan Darat Dalam Angka 2023</i> dan SK Trayek Pelayaran Perintis TA 2023 Kemenhub (<code>S06, S09</code>); (4) arsip 32 halaman berita/siaran pers resmi pemerintah (<code>narrative/</code>); (5) <i>cache geocoding</i> OpenStreetMap Nominatim ~1.700 entri dengan batas laju 1 permintaan/detik (<code>S12</code>); serta (6) hasil render dan transkripsi terverifikasi 76 halaman peta publikasi BPS <i>Perdagangan Antarwilayah Indonesia 2024</i> (<code>S21</code>).</p>
<p><b>Kendala dan Penanganan Etis:</b> Portal nasional matriks <i>ATTN Barang</i> Kemenhub sedang tidak aktif dan data sertifikasi karantina domestik (IQFAST) tidak bersifat publik, sehingga cakupan perdagangan tingkat kabupaten/kota (Lapisan A) masih terfokus pada pemasok Surabaya, Jakarta Timur, dan pengiriman Sulawesi–Kalimantan. Selain itu, situs BPS daerah menerapkan tantangan anti-bot, JDIH Barantin mengembalikan HTTP 403, Ditjen Hortikultura dalam pemeliharaan, dan PPID Kemendagri terkendala sertifikat TLS; seluruh pembatasan ini dihormati tanpa upaya <i>bypass</i>. Kendala lapisan teks PDF BPS yang teracak diatasi dengan transkripsi visual yang divalidasi silang dua arah (<i>mirror check</i>) dan uji batas terhadap Lampiran 2 BPS, sehingga 5 anomali cetak pada buku BPS berhasil dideteksi dan dikarantina ke <code>province_review.csv</code>.</p>

<h2>2. Hasil Implementasi dan Prapemrosesan Data</h2>
<p>Tahap pembersihan, penyatuan entitas, deduplikasi, dan validasi diimplementasikan dalam <code>scripts/</code> dan lulus seluruh pengujian otomatis <code>validate.py</code> (48/48 pemeriksaan utama, 114/114 pemeriksaan provinsi, 10/10 pemeriksaan graf dua tingkat). Nama wilayah dinormalisasi ke kode Kemendagri tanpa titik (4 digit kab/kota, 2 digit provinsi), termasuk penyelarasan kode provinsi Papua. Nama tunggal ambigu Kabupaten/Kota (Malang, Kediri, Blitar, Probolinggo, Mojokerto, Cirebon) tidak ditebak dan dialihkan ke <code>extraction_review.csv</code>. Pelabuhan divalidasi terhadap jarak pelayaran resmi SK Kemenhub, sedangkan komoditas distandarkan ke kode <b>HS 2022</b>. Hasil konstruksi disimpan sebagai <b>Edge List</b> (<code>data/processed/*.csv</code>), berkas graf Gephi/NetworkX (<code>.gexf</code>, <code>.graphml</code>), serta <b>Adjacency Matrix</b> biner dan berbobot (<code>data/processed/metrics/*_adjacency_*.csv</code>).</p>
<p><b>Tabel 1. Potongan Adjacency Matrix Berbobot Nilai Transaksi Lapisan C (Miliar Rupiah, 2024)</b></p>
{df_to_html(t_adj)}

<h2>3. Deskripsi Awal Struktur Jaringan</h2>
<p><b>Tabel 2. Ringkasan Statistik Struktur Jaringan pada Keempat Lapisan Dataset</b></p>
{df_to_html(t_struct)}
<p>Pada <b>Lapisan C (Perdagangan Antarprovinsi)</b>, seluruh 38 provinsi membentuk 1 komponen terhubung kuat penuh (WCC = 1, SCC = 38) dengan <i>density</i> berarah 0,1302, <i>reciprocity</i> 0,5574, <b>diameter berarah = 4</b> (<b>diameter tak berarah = 3</b>), rata-rata jalur berarah 2,162 langkah, dan <i>average clustering coefficient</i> tinggi 0,5207. Hal ini menunjukkan topologi <i>Small-World</i> berstruktur <i>Core–Periphery</i> dengan ketimpangan nilai transaksi yang sangat <i>heavy-tailed</i> (CV derajat = 0,77; 5 provinsi teratas menguasai &gt;55% total arus nilai). Sebaliknya, <b>Lapisan B (Konektivitas Logistik)</b> memiliki <i>density</i> rendah (0,0154), terbagi atas 16 komponen kepulauan (<i>Giant Component</i> = 64 simpul), dan memiliki <b>diameter LCC = 18</b> (rata-rata jalur 6,882 langkah), mencerminkan struktur rantai maritim spasial antarpulau. <b>Lapisan A</b> memiliki 3 komponen dengan diameter LCC tak berarah = 4, dan saat disatukan dengan Lapisan C pada <b>Lapisan D</b> membentuk 1 komponen utuh berdiameter 4.</p>

<h2>4. Perhitungan Metrik Awal: Sentralitas, PageRank, dan Deteksi Komunitas</h2>
<p><b>Tabel 3. Daftar 10 Provinsi Teratas untuk 5 Ukuran Sentralitas pada Lapisan C</b></p>
{df_to_html(t_top10_prov)}
<p><b>Tabel 4. Daftar 10 Provinsi Teratas Berdasarkan Kekuatan Nilai Transaksi (Weighted Degree) &amp; Neraca</b></p>
{df_to_html(t_strength_prov)}
<p><b>Interpretasi Peran Sentralitas &amp; Komunitas:</b> <b>DKI Jakarta</b> (Total Strength Rp658,33 T; <i>Betweenness</i> 0,5162; <i>Closeness</i> 0,8810; <i>Eigenvector</i> 0,4763; <i>PageRank</i> 0,1799) dan <b>Jawa Timur</b> (Rp304,09 T; <i>Betweenness</i> 0,2688; <i>PageRank</i> 0,1418) merupakan dua <i>super-hub</i> nasional. <b>{html.escape(p3_name)}</b> (peringkat 3 <i>Betweenness</i> = {p3_val:.4f}), <b>{html.escape(p4_name)}</b> (peringkat 4 = {p4_val:.4f}), dan <b>{html.escape(p5_name)}</b> (peringkat 5 = {p5_val:.4f}) terbukti menjadi simpul jembatan (<i>broker</i>) antarpulau menuju kawasan timur. Pada Lapisan B (Tabel 5), peran jembatan maritim dipegang oleh kabupaten kepulauan titik temu trayek perintis di Indonesia Timur seperti <b>{html.escape(l1_name)}</b> ({l1_val:.4f}), <b>{html.escape(l2_name)}</b> ({l2_val:.4f}), dan <b>{html.escape(l3_name)}</b> ({l3_val:.4f}).</p>
<p><b>Tabel 5. Daftar 10 Kabupaten/Kota Broker Konektivitas Logistik Teratas pada Lapisan B</b></p>
{df_to_html(t_top10_log)}
<p><b>Tabel 6. Perbandingan Deteksi Komunitas Algoritma Louvain dan Girvan–Newman</b></p>
{df_to_html(t_comm)}
<p>Algoritma <b>Louvain berbobot</b> pada Lapisan C mencapai modularitas <b>Q = 0,3279</b> (mengungguli Girvan–Newman Q = 0,1918) dan mengidentifikasi 4 koridor perdagangan fungsional: (0) Koridor Jawa Timur–Jateng–Kalimantan–Indonesia Timur (18 provinsi), (1) Koridor DKI Jakarta–Jabar–Banten–Sumbagsel–Sulawesi (13 provinsi), (2) Koridor Sumbagut Sumut–Aceh–Riau–Kepri &amp; Papua (5 provinsi), serta (3) Klaster Kalbar–Bangka Belitung (2 provinsi).</p>

<h2>5. Visualisasi Awal dengan NetworkX dan Berkas Gephi (Kaidah Lecture 12)</h2>
<p>Sesuai prinsip <i>Lecture 12 – Data Collection and Network Visualization</i>, pemilihan tata letak (<i>layout</i>) dan penyandian visual (<i>visual encoding</i>) disesuaikan dengan struktur tiap lapisan jaringan, dilengkapi ekspor <code>province_sna_annotated.gexf</code> dan <code>logistics_sna_annotated.gexf</code> untuk Gephi:</p>
{img_tag('fig1_province_layout_battle.png', 'Gambar 1. Eksperimen Layout Battle 6 Algoritma pada Lapisan C (Random, Circular Komunitas, Shell Core-Periphery, Kamada-Kawai, Spring seed=42, dan Geografis).')}
{img_tag('fig2_province_geographic_network.png', 'Gambar 2. Peta Jaringan Perdagangan Antarprovinsi 2024 (Ukuran = Weighted Degree, Warna = Komunitas Louvain, Tebal Sisi Gelap = Arus >= Rp5 Triliun).')}
{img_tag('fig3_logistics_hairball_makeover.png', 'Gambar 3. Hairball Makeover Lapisan B: Sebelum (Random Polos 137 Simpul) vs Sesudah (Filter Giant Component 64 Simpul + Ukuran Betweenness + Warna Louvain).')}
{img_tag('fig4_bipartite_and_multilevel.png', 'Gambar 4. Bipartite Layout Rantai Pasok Pangan Jawa (Lapisan A) dan Multipartite Layout Graf Hierarkis Dua Tingkat (Lapisan D).')}
{img_tag('fig5_topology_and_centrality_charts.png', 'Gambar 5. Konfirmasi Visual dengan Angka: Distribusi Derajat, Kurva Semi-Log Kekuatan Transaksi, Regresi Log-Log Lapisan B, dan Perbandingan Sentralitas.')}

<h2>6. Ringkasan Draf Datasheet Dataset</h2>
<p>Berkas <code>reports/datasheet.pdf</code> telah diperbarui secara menyeluruh mencakup ketujuh bagian dokumentasi dataset dalam Bahasa Indonesia: (1) <b>Motivasi</b> pembuatan korpus berstandar FAIR untuk memetakan ketergantungan dan kerentanan rantai pasok domestik yang belum tersedia dalam bentuk jaringan siap pakai; (2) <b>Komposisi</b> lengkap keempat lapisan (Lapisan A: 27 simpul/57 sisi; Lapisan B: 137 simpul/233 sisi; Lapisan C: 38 provinsi/183 sisi; Lapisan D: 65 simpul/267 sisi), skema 14 atribut sisi, rincian data hilang (<i>missingness</i>), dan berkas tinjauan (2.098 catatan); (3) <b>Proses Pengumpulan</b> terprogram pada 12–15 November 2026 dari 7 kelompok sumber resmi dengan verifikasi kutipan kata-per-kata dan kepatuhan etika penuh; serta (4–7) <b>Prapemrosesan, Keterbatasan, Penggunaan, dan Lisensi/Pemeliharaan</b> (CC BY 4.0 &amp; MIT License).</p>
"""
    css = """
    body { font-family: "Times New Roman", Times, serif; font-size: 12pt; line-height: 1.05; color: #000000; text-align: justify; }
    h2 { font-size: 12pt; font-weight: bold; margin-top: 10pt; margin-bottom: 4pt; text-align: left; }
    p { margin-top: 0pt; margin-bottom: 5pt; }
    table { border-collapse: collapse; width: 100%; margin-top: 4pt; margin-bottom: 6pt; }
    th, td { border: 0.5pt solid #333333; padding: 2.5pt 3.5pt; font-size: 8.2pt; line-height: 1.05; text-align: left; }
    th { background-color: #f0f0f0; font-weight: bold; }
    code { font-family: "Courier New", Courier, monospace; font-size: 9.5pt; }
    """
    story = pymupdf.Story(html=html_body, user_css=css, archive=archive)
    writer = pymupdf.DocumentWriter(str(OUT_PDF))
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (50, 50, -50, -50)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    print("wrote", OUT_PDF)


if __name__ == "__main__":
    main()
