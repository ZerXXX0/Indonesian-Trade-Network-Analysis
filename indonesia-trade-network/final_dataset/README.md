# Indonesia Interregional Trade & Logistics Network (multilayer) · v1.1.0
# Jaringan Perdagangan dan Logistik Antarwilayah Indonesia (multilapis)

Mata kuliah Analisis Jejaring Sosial 2026-1 · Domain 9 (perdagangan dan logistik antarwilayah) · Lisensi / License: CC BY 4.0 (OSM coordinates: ODbL; code: MIT)

---

## Bahasa Indonesia

### Ringkasan
Jaringan multilapis wilayah Indonesia yang dibangun dari dokumen publik resmi yang belum berbentuk jaringan. Semua lapisan memakai satu tabel simpul dengan kode wilayah Kemendagri.

| Lapisan (`layer`) | Sisi | Simpul | Arti sisi | Bobot (`weight`) | Tahun |
|---|---|---|---|---|---|
| `trade_kabkota` (A) | 57 | 27 | arus komoditas asal→tujuan antar kab/kota (multigraf: 25 pasangan) | 1 catatan | 2016–2026 (campuran) |
| `logistics_ferry` (B) | 87 | 157 (B gabungan) | penyeberangan, tak berarah | perjalanan/tahun | 2023 |
| `logistics_pioneer` (B) | 210 | | ruas trayek perintis, berarah (keputusan TA 2023 dan TA 2025; tidak dijumlah antartahun) | pelayaran/tahun (maks. antartahun) | 2023, 2025 |
| `logistics_tollsea` (B) | 38 | | ruas trayek tol laut, berarah (keputusan TA 2024) | jumlah trayek (keputusan tanpa frekuensi) | 2024 |
| `trade_province` (C) | 183 | 38 | penjual→pembeli antarprovinsi (3 mitra teratas) | Rp miliar | 2024 |
| `part_of` | 175 | – | kab/kota→provinsi (turunan dari kode) | 1 | – |

Total **213 simpul** (175 kab/kota + 38 provinsi) dan **750 sisi** (575 relasi hasil pengamatan + 175 sisi hierarki). Gabungan lapisan memenuhi minimum kelas (200 simpul, 500 sisi), tetapi tidak ada lapisan tunggal yang memenuhinya (terbesar: B, 157 simpul dan 335 sisi) dan bobot tidak sebanding antarlapisan, sehingga totalnya bukan satu jaringan homogen (lihat `datasheet.pdf`).

**Peringatan penting.** Bobot **tidak sebanding antarlapisan**; hitung metrik per lapisan. Lapisan A bukan potret nasional dan bukan satu tahun; hub-nya (Jakarta Timur, Surabaya) sebagian mencerminkan ketersediaan data. Lapisan B adalah konektivitas transportasi, bukan perdagangan.

### Isi folder
| Berkas | Keterangan |
|---|---|
| `nodes.csv` | `id, label, level, region_type, region_code, island_group, parent_province, lon, lat, coord_source, in_layer_*` |
| `edges.csv` | `edge_id, source, target, weight, weight_unit, timestamp, layer, directed, relation, …` (arah per sisi pada kolom `directed`) |
| `metadata.json` | deskripsi mesin-terbaca (definisi simpul/sisi, jumlah, rentang waktu, sumber, lisensi) |
| `datasheet.pdf` | datasheet 7 butir (motivasi, komposisi, pengumpulan, prapemrosesan, penggunaan, distribusi, pemeliharaan) |
| `notebook.ipynb` | analisis yang dapat dijalankan ulang dari `nodes.csv` + `edges.csv` (versi pustaka tercetak di sel pertama) |
| `layers/`, `review/`, `reference/` | tabel per lapisan (skema asli), bukti per sisi, catatan yang dikeluarkan beserta alasannya, acuan 514 kab/kota, inventaris sumber |
| `graphs/` | GEXF/GraphML untuk Gephi (`layer_*_analysis.gexf` memuat posisi, warna komunitas, dan metrik) |
| `analysis/` | metrik per simpul dan keanggotaan komunitas per lapisan; `results.json` |
| `code/`, `requirements.txt` | skrip pipeline dan versi pustaka |

### Cara memakai
```python
import pandas as pd, networkx as nx
nodes = pd.read_csv("nodes.csv", dtype={"id": str, "parent_province": str})
edges = pd.read_csv("edges.csv", dtype={"source": str, "target": str})
prov = edges[edges.layer == "trade_province"]              # satu lapisan
G = nx.from_pandas_edgelist(prov, "source", "target", ["weight"], create_using=nx.DiGraph)
```
Lapisan A adalah multigraf: gunakan `nx.MultiDiGraph` atau ringkas per pasangan sebelum menghitung degree/komunitas. Jalankan ulang seluruh analisis: buka `notebook.ipynb` (Python 3.14, NetworkX 3.7, pandas 3.1; python-igraph opsional untuk Leiden).

### Cara mengutip
Crhistopher, P. P. P., Abdurrahman, M. G., & Sibuea, E. M. A. (2026). *Indonesia Interregional Trade and Logistics Network (multilayer)*, versi 1.1.0. Analisis Jejaring Sosial 2026-1, Fakultas Informatika, Telkom University. [DOI diberikan setelah deposit ke Zenodo/Mendeley Data].

### Keterbatasan
Bias liputan (Jakarta, Surabaya, Sulawesi Utara; tidak ada simpul lapisan A di Sumatra, Bali–Nusa Tenggara, Maluku, Papua), tahun berbeda antarlapisan, lapisan C hanya memuat tiga mitra teratas per provinsi dan ditranskripsi secara visual, 3.524 dari 4.107 ruas logistik kandidat dikeluarkan karena pelabuhan belum teridentifikasi atau jarak tidak konsisten; keputusan tol laut TA 2025 berupa pindaian dan belum ditranskripsi. Rinciannya ada di `datasheet.pdf`.

---

## English

### Summary
A multilayer network of Indonesian regions compiled from public official documents that are not published as networks. All layers share one node table keyed by Kemendagri region codes.

| Layer (`layer`) | Edges | Nodes | Edge meaning | Weight | Year |
|---|---|---|---|---|---|
| `trade_kabkota` (A) | 57 | 27 | documented origin→destination commodity flows between kab/kota (multigraph, 25 pairs) | 1 record | 2016–2026 (mixed) |
| `logistics_ferry` (B) | 87 | 157 (B combined) | ferry crossings, undirected | trips/year | 2023 |
| `logistics_pioneer` (B) | 210 | | pioneer shipping legs, directed (decrees TA 2023 and TA 2025; not summed across years) | voyages/year (max over years) | 2023, 2025 |
| `logistics_tollsea` (B) | 38 | | toll-sea shipping legs, directed (decree TA 2024) | number of routes (decree has no frequency) | 2024 |
| `trade_province` (C) | 183 | 38 | seller→buyer between provinces (top-3 partners) | IDR billion | 2024 |
| `part_of` | 175 | – | kab/kota→province (derived from the code) | 1 | – |

In total **213 nodes** (175 kab/kota + 38 provinces) and **750 edges** (575 observed relations + 175 hierarchy edges). The combined multilayer graph meets the course minimum (200 nodes, 500 edges), but no single layer does (largest: B, 157 nodes and 335 edges) and weights are not comparable across layers, so the total is not one homogeneous network (see `datasheet.pdf`).

**Important.** Weights are **not comparable across layers**; compute metrics per layer. Layer A is neither a national picture nor a single year, and its hubs (Jakarta Timur, Surabaya) partly reflect data availability. Layer B is transport connectivity, not trade.

### Contents
See the table in the Indonesian section: `nodes.csv`, `edges.csv`, `metadata.json`, `datasheet.pdf` (7 sections), `notebook.ipynb` (re-runs the analysis from `nodes.csv` + `edges.csv`), `layers/`, `review/`, `reference/`, `graphs/` (Gephi-ready GEXF with positions, community colours and metrics), `analysis/`, `code/`, `requirements.txt`.

### Usage
See the Python snippet above. Layer A is a multigraph (`nx.MultiDiGraph`, or collapse per pair first). To re-run the analysis open `notebook.ipynb` (Python 3.14, NetworkX 3.7, pandas 3.1; python-igraph optional for Leiden). To rebuild the tables from raw files use `code/run_all.py --offline` in the full repository (`data/raw/`, about 48 MB, is not part of this folder; every download is logged with URL and SHA-256).

### How to cite
Crhistopher, P. P. P., Abdurrahman, M. G., & Sibuea, E. M. A. (2026). *Indonesia Interregional Trade and Logistics Network (multilayer)*, version 1.1.0. Analisis Jejaring Sosial 2026-1, Faculty of Informatics, Telkom University. [DOI to be assigned on deposit to Zenodo/Mendeley Data].

### Limitations
Coverage bias (Jakarta, Surabaya, North Sulawesi; no layer-A nodes in Sumatra, Bali–Nusa Tenggara, Maluku, Papua), different years per layer, layer C holds only each province's top-3 partners and was transcribed visually, 3,524 of 4,107 candidate logistics legs were excluded because ports could not be resolved or distances were inconsistent; the toll-sea TA 2025 decree is an image-only scan and was not transcribed. Details in `datasheet.pdf`.

### Changelog
- 1.1.0 (December 2026): logistics layer B enlarged with two further Ministry of Transport decrees (pioneer routes TA 2025, toll-sea routes TA 2024; new layer `logistics_tollsea`), OSM display-name regency fallback for port matching, and a fix that stopped five repeated 2023 route codes from duplicating legs; combined size now 213 nodes / 750 edges. Layer-B figures differ from 1.0.0.
- 1.0.0 (December 2026): final submission; unified `nodes.csv`/`edges.csv`, final datasheet, executable notebook.
