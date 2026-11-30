# Jaringan Perdagangan dan Konektivitas Logistik Antarwilayah Indonesia / Indonesia Interregional Trade & Logistics Network

---

## Bahasa Indonesia

Korpus jaringan berarah dan berbobot (*directed weighted network*) multi-lapisan yang memetakan aliran perdagangan komoditas domestik serta konektivitas transportasi laut dan penyeberangan antarwilayah di Indonesia (Domain 9 — Mata Kuliah Analisis Jejaring Sosial, Fakultas Informatika, Telkom University, Semester 2026-1).

### Arsitektur Multi-Lapisan (`data/processed/`)

| Lapisan | Berkas Utama | Cakupan & Satuan Bobot | Ringkasan Topologi |
|---|---|---|---|
| **A. Perdagangan Komoditas Kab/Kota** | `nodes.csv`, `edges.csv`, `edge_evidence.csv` | 27 simpul, 57 sisi komoditas (25 pasangan berarah); tonase eksplisit pada 7 sisi | 3 komponen lemah (WCC), *density* 0,0356, diameter LCC = 4 |
| **B. Konektivitas Logistik** | `logistics_nodes.csv`, `logistics_edges.csv` | 137 simpul, 233 sisi (80 penyeberangan + 153 pelayaran perintis TA 2023); trip/*voyage* per tahun | 16 komponen (Giant Component = 64 simpul), *density* 0,0154, diameter LCC = 18 |
| **C. Perdagangan Antarprovinsi** | `province_nodes.csv`, `province_edges.csv` | 38 provinsi, 183 sisi berarah (BPS PAW 2024 *top-3 partners*); miliar Rupiah | 1 komponen utuh (WCC & SCC = 38), *density* 0,1302, diameter berarah = 4 (tak berarah = 3), Louvain *Q* = 0,3279 (4 komunitas) |
| **D. Graf Dua Tingkat** | `multilevel_nodes.csv`, `multilevel_edges.csv` | 65 simpul (27 kab/kota + 38 provinsi), 267 sisi (`kab_trade`, `province_trade`, `part_of`) | 1 WCC terhubung penuh, koordinat `lon`/`lat` terverifikasi |

* **Matriks Ketetanggaan & Tabel Sentralitas (`data/processed/metrics/`):** `province_adjacency_value_idr_bn.csv`, `province_adjacency_binary.csv`, `kab_trade_adjacency_commodities.csv`, `structural_summary.csv`, `province_centrality_communities.csv`, `logistics_centrality_communities.csv`, dan `kab_trade_centrality_communities.csv`.
* **Berkas Graf Gephi & NetworkX (`data/processed/graphs/`):** Tersedia dalam format `.gexf` dan `.graphml`, termasuk `province_sna_annotated.gexf` dan `logistics_sna_annotated.gexf` yang sudah memuat atribut sentralitas dan komunitas Louvain/Girvan-Newman.
* **Visualisasi & Laporan (`reports/`):** `datasheet.pdf`, `laporan_progres_tahap2.md` (beserta `laporan_progres_tahap2.pdf`), peta interaktif `province_network.html`, dan gambar resolusi tinggi di `reports/figures/`.

### Cara Menjalankan Ulang (Reproduksi)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\run_all.py --offline   # membangun ulang seluruh tabel, metrik SNA, gambar, dan datasheet dari data/raw/
```

Untuk eksplorasi interaktif dan verifikasi sel-per-sel, buka `notebooks/exploratory_analysis.ipynb`.

### Cara Mengutip (Citation) & Lisensi

* **Lisensi Dataset:** Creative Commons Attribution 4.0 International (**CC BY 4.0**). Kode skrip dirilis di bawah **MIT License**.
* **Kutipan:**
  > Crhistopher, P. P. P., Abdurrahman, M. G., & Sibuea, E. M. A. (2026). *Indonesia Interregional Trade and Logistics Network Dataset (Multi-Layer SNA Corpus)*. Fakultas Informatika, Telkom University.

---

## English

A multi-layer directed, weighted network corpus of Indonesian interregional commodity trade and maritime/ferry logistics connectivity, built from official public sources with strict research-integrity and source-traceability checks.

### Multi-Layer Outputs (`data/processed/`)

* **Layer A — Kab/Kota Commodity Trade (`nodes.csv`, `edges.csv`, `edge_evidence.csv`):** 27 kabupaten/kota nodes and 57 documented commodity-level edges (25 distinct directed pairs; HS 2022 commodity codes). Every narrative claim is verified verbatim against locally archived pages.
* **Layer B — Maritime & Ferry Logistics Connectivity (`logistics_nodes.csv`, `logistics_edges.csv`):** 137 kabupaten/kota nodes and 233 transport service links (80 ferry crossings from Hubdat *PDDA 2023* and 153 directed pioneer-shipping legs from Dirjen Hubla TA 2023 decree), validated against official nautical-mile distances. Kept strictly separate from commodity trade.
* **Layer C — Interprovincial Trade Backbone (`province_nodes.csv`, `province_edges.csv`):** All 38 provinces and 183 directed edges weighted in IDR billion (2024), extracted from BPS *Perdagangan Antarwilayah Indonesia 2024* top-3 sales and purchase partner maps (37 two-sided mirror-confirmed *High* confidence edges; 146 single-sided *Medium* edges).
* **Layer D — Two-Level Hierarchical Graph (`multilevel_nodes.csv`, `multilevel_edges.csv`):** 65 nodes and 267 edges joining Layer A and Layer C via administrative `part_of` links without mixing measurement units across geographic levels.
* **SNA Metrics, Adjacency Matrices & Visualizations:** Precomputed structural summaries, adjacency matrices, centrality rankings (Degree, Strength, Betweenness, Closeness, Eigenvector, PageRank), and community partitions (Louvain & Girvan-Newman) are in `data/processed/metrics/`, with high-resolution NetworkX figures in `reports/figures/` and full documentation in `reports/datasheet.pdf`.

### How to Use & Reproduce

1. Load CSV edge lists with `pandas` (`dtype={'id': str, 'source': str, 'target': str}` to preserve leading zeros in Kemendagri codes) or open `data/processed/graphs/*.gexf` directly in **Gephi** / **NetworkX**.
2. Compute network measures **within each layer/level** (do not sum tonnes from Layer A with IDR billions from Layer C or voyage frequencies from Layer B).
3. Run `.venv\Scripts\python scripts\run_all.py --offline` to deterministically regenerate all processed CSVs, GEXF/GraphML graphs, SNA metrics, figures, and `reports/datasheet.pdf` from `data/raw/`.

### Citation

```bibtex
@misc{crhistopher2026indonesiatrade,
  author       = {Crhistopher, Peregrinus Peteradric Putra and Abdurrahman, Muhammad Ghozy and Sibuea, Ezra Mangasi Andika},
  title        = {Indonesia Interregional Trade and Logistics Network Dataset},
  year         = {2026},
  publisher    = {School of Computing (Fakultas Informatika), Telkom University},
  note         = {Licensed under CC BY 4.0}
}
```
