# Indonesia Kabupaten/Kota Interregional Trade & Logistics Network

> **Tahap 3 (final) / Stage 3 (final).** The submission package with the standard file structure (`nodes.csv`, `edges.csv`, `metadata.json`, `datasheet.pdf`, `notebook.ipynb`, bilingual `README.md`) is in [`final_dataset/`](final_dataset/). Final analysis: `scripts/stage3_analysis.py`; package: `scripts/build_final_dataset.py`, `build_datasheet.py`, `build_notebook.py`; report: `scripts/build_stage3_report.py` (output `../docs/Laporan_Akhir_Tahap3.pdf`). Run order: `stage3_analysis.py` → `build_final_dataset.py` → `build_datasheet.py` → `build_notebook.py` → `build_stage3_report.py`. Extra requirements: python-igraph, ipykernel, nbformat, nbclient.

A directed, weighted network of Indonesian kabupaten/kota, built by discovering, scraping and integrating public, mostly official sources, and checked for traceability and integrity.

> **Bottom line.** Publicly accessible sources contain far fewer documented kab→kab **commodity trade** flows than the 200-node / 500-edge assignment target. The trade network (`nodes.csv` / `edges.csv`) has **27 nodes and 57 commodity-level edges**, and every edge traces to an official source. A larger, separate **logistics connectivity network** (ferry crossings, scheduled pioneer-shipping legs and toll-sea legs; **157 nodes, 335 edges** after the December 2026 update) is provided in `logistics_*.csv`. It describes transport links, **not** trade, and is never merged into `edges.csv`.
>
> A third, **province-level trade network** (`province_*.csv`; **38 provinces, 183 directed edges**, IDR values for 2024) comes from BPS *Perdagangan Antarwilayah Indonesia 2024*. That PDF publishes only provincial data. Its rotated "top-3 partner" text boxes were transcribed visually (VLM), and 37 edges are confirmed by both trading provinces reporting the same value. See `reports/province_layer_report.md`.

## Outputs (`data/processed/`)

| File | Content |
|---|---|
| `nodes.csv` | Trade-network nodes: `id, region_name, region_code, region_type, island_group` |
| `edges.csv` | Confirmed trade edges, using the exact 14-column schema from the brief |
| `edge_evidence.csv` | One row per supporting record: URL, title, publisher, years, evidence type, verbatim excerpt, retrieval date, verification status |
| `edges_supplementary.csv` | Evidence category, number of reports merged, notes (e.g. aggregate volumes not split) |
| `logistics_nodes.csv`, `logistics_edges.csv` | Separate logistics connectivity network (ferry: undirected, 2023 vehicles/passengers/trips; pioneer and toll-sea shipping: directed legs, scheduled voyages/yr or number of routes) |
| `province_nodes.csv`, `province_edges.csv`, `province_edge_evidence.csv`, `province_review.csv` | Province x province trade layer from BPS PAW 2024 (top-3 partners per province, value in IDR billion). Same 14-column edge schema; `source`/`target` are province codes |
| `multilevel_nodes.csv`, `multilevel_edges.csv`, `multilevel_rollup_check.csv`, `graphs/multilevel.gexf` | Two-level graph: kab/kota trade layer + province layer, joined by `part_of` edges (65 nodes, 267 edges). Weights keep their own units; compute measures per `level`. See `reports/multilevel_report.md` |
| `extraction_review.csv` | Every excluded or low-confidence record, with the reason |
| `source_inventory.csv` | 21 discovered sources: granularity, OD availability, access status, use |
| `all_regions_reference.csv` | 514 kab/kota (416 kabupaten + 98 kota, 38 provinces), Kemendagri 2025 codes |
| `graphs/*.gexf, *.graphml` | Gephi-ready graphs: trade unweighted, trade volume-weighted, logistics connectivity |
| `../metadata.json` | Counts, coding schemes, units, caveats |

Reports are in `reports/`: `source_inventory_report.md`, `validation_report.md` and `datasheet.pdf`.

## Method in one paragraph

Sources were discovered with web search and a programmatic sweep of 51 CKAN open-data portals (`discover_sources.py`). Structured tables were read through APIs (Surabaya DKPP origin tables), and official PDFs were parsed with pdfplumber, keeping page numbers (Hubdat *PDDA 2023* ferry production; Dirjen Hubla pioneer-route decree TA 2023). Official narrative pages (Bapanas, Pemprov DKI, Pemkot Surabaya, Karantina) were saved locally. Claims from them were extracted with an LLM and **accepted only if the verbatim excerpt is found in the saved text**. Region names are resolved to Kemendagri codes, and a bare name matching both a Kabupaten and a Kota (Malang, Kediri, Blitar, Probolinggo, Magelang, Mojokerto, Cirebon) is never guessed. Ports were mapped to kab/kota with OpenStreetMap Nominatim, and each choice was validated against the **officially stated sailing distances**: a port is accepted only if all its legs are distance-consistent. Duplicate reports of the same (origin, destination, commodity, year) are merged, and volumes are never summed across reports or split across origins.

## Research-integrity rules applied

* No edge was created from production/consumption data, and no volumes, values, codes or years were inferred.
* Transport connectivity is kept separate from trade (`logistics_*` files).
* Planned or announced movements (e.g. a Bapanas *akan didistribusikan* mobilisation), ambiguous commodities and unresolvable places all go to `extraction_review.csv`.
* Anti-bot challenges (BPS regional sites, BPS SIG), HTTP 403 (Karantina JDIH) and TLS failures (PPID Kemendagri) were respected, not bypassed.

## Reproduce

```powershell
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\run_all.py            # full run (network steps are cached)
.venv\Scripts\python scripts\run_all.py --offline  # rebuild from data/raw only
```

## Where coverage is (and isn't)

**Trade network (27 nodes / 57 edges)**
* Destinations: Kota Surabaya (19 edges), Kota Adm. Jakarta Timur, i.e. Pasar Induk Kramat Jati (13), Kab. Tanah Bumbu (7), and Kab. Kepulauan Talaud / Sangihe / Sitaro (6 each).
* Islands: Java 21 nodes, Sulawesi 5, Kalimantan 1. There are no nodes in Sumatra, Bali-Nusa Tenggara, Maluku or Papua.
* Commodities (15, all food): bawang merah 12 edges, cabai 8, beras 8, ikan 6, daging ayam 4, bawang putih 4, and others.
* Years: 2025 (25 edges), 2021 (18), 2026 (7), 2016 (6), 2023 (1).
* Evidence: 25 edges are Category 1 (structured table or shipment with volume) and 32 are Category 2 (official narrative). Confidence is High for 16 and Medium for 41.
* Only **7 edges carry a volume**: the Makassar → Batulicin quarantine shipment, in tonnes. Every other source reports volume aggregated across origins, and those aggregates are kept in the notes rather than split.
* **64 trade records excluded** (see `extraction_review.csv`):
  * ambiguous Kab/Kota names (Malang, Kediri, Blitar, Probolinggo, Cirebon, …)
  * Madura (four kabupaten) and an import origin
  * one planned (not observed) Bapanas mobilisation
  * one ambiguous-commodity sentence

**Logistics network (157 nodes / 335 edges), not trade** (updated December 2026; Tahap 2 had 137 nodes / 233 edges)
* 87 ferry-crossing edges (PDDA 2023: trips, passengers and vehicles in 2023, undirected).
* 210 directed pioneer-shipping legs (Hubla decrees TA 2023 and TA 2025: scheduled voyages per year; a leg listed in both years is not double counted).
* 38 directed toll-sea legs (Hubla decree TA 2024; no frequency is published, so the weight is the number of routes). The two newer decrees were downloaded manually because the PPID Kemendagri certificate chain is incomplete; the TA 2025 toll-sea decree (`KP_DJPL_702_2024_tollaut_TA2025_scan.pdf`) is an image-only scan and was not transcribed.
* Nodes span all seven island groups: Sulawesi 44, Sumatra 29, Bali-Nusa Tenggara 24, Maluku 21, Kalimantan 15, Papua 15, Java 9.
* Of 1,389 port name-context pairs, 750 resolved with confidence (all legs consistent with officially stated distances), 402 Low, and 237 not resolved (OSM county is read from the display name when missing, accepted only inside the known province).
* 3,524 of 4,107 candidate legs were not accepted, mostly because a port was not resolved with confidence or the leg failed the distance check. They are listed in `extraction_review.csv`, so manual port fixes can recover more edges.

## Stage 3 results (dataset v1.1.0)

| Layer | Nodes | Edges | Notes |
|---|---|---|---|
| A: kab/kota commodity trade | 27 | 57 | unchanged |
| B: logistics (ferry, pioneer, toll sea) | 157 | 335 | was 137 / 233 in Tahap 2 |
| C: province trade (BPS, 2024) | 38 | 183 | unchanged |
| `part_of` hierarchy | | 175 | kab/kota to province |
| **Unified multilayer** | **213** | **750** | 175 kab/kota + 38 provinces |

* Layer B: 13 components, giant component 104 of 157 nodes (66%), Louvain modularity 0.805 (z = 12.0 against a configuration-model null). Makassar is the main hub (degree 12); removing it detaches 18 nodes from the giant component.
* Layer C: one component, density 0.13, 67% of trade value stays within an island.
* Toll-sea TA 2025 (KP-DJPL 702/2024) is an image-only scan and is not transcribed yet.
* Full numbers: `final_dataset/analysis/results.json`, `docs/Laporan_Akhir_Tahap3.pdf`.

## Recommended ways to reach a defensible 200/500 network

1. **Request ATTN Barang OD matrices** (Kemenhub BKT, 515 kab/kota zones, ~33 commodity groups) via PPID. This is the only known kab/kota freight OD source with national coverage, but its portal is offline.
2. **Request Karantina domestic certificate data** (IQFAST/Best Trust/PTK: origin UPT → destination, commodity, volume).
3. **Download BPS provincial *Pola Distribusi Perdagangan* PDFs manually** (the sites block automated access) and check for kab-level tables. The national *Perdagangan Antarwilayah 2024* has already been checked: it is province-level only and is used as the province layer.
4. **Alternative scope:** analyse the *logistics connectivity network* as the main SNA object (it is official and national), using the trade edges as a validated overlay. Alternatively, restrict the trade study to the *Jakarta and Surabaya food-supply sheds*, where evidence is densest.

## Dataset notes

**Where the files are.** Everything is under `data/`: final tables in `data/processed/`, Gephi/NetworkX graph files in `data/processed/graphs/` (`.gexf` and `.graphml`), raw downloads in `data/raw/`, and `data/metadata.json`.

**Year of observation differs per layer.** Do not treat the layers as one snapshot.

| Layer | File | Year(s) |
|---|---|---|
| A: commodity trade, kab/kota | `edges.csv` | Mixed: 2016 (6 edges), 2021 (18), 2023 (1), 2025 (25), 2026 (7) |
| B: logistics | `logistics_edges.csv` | 2023 (ferry, pioneer), 2024 (toll sea), 2025 (pioneer) |
| C: provinces | `province_edges.csv` | 2024 (all 183) |

Layer A is a pool of every documented link, not a single-year picture. Filter on `year` if you need a consistent period.

**Commodity is an edge attribute, not a node.** In Layer A one edge = origin → destination + one commodity + one year, so it is a **multigraph**: 57 edges but only 25 distinct origin-destination pairs (14 commodity codes). For example, Makassar → Tanah Bumbu has 7 parallel edges, and Manado → Talaud/Sangihe/Sitaro has 6 each. Layer B has no commodity column. Layer C uses `commodity_code = ALL` (total trade).
* Loading into a plain `nx.DiGraph` silently overwrites parallel edges (you get 25, not 57). Use `nx.MultiDiGraph`, or collapse first.
* Degree on the multigraph is inflated by commodity count. For structural metrics (degree, centrality, communities), collapse to one edge per pair (weight = number of commodities, or summed volume where present) and state this in the report.
* Alternatively, filter by `commodity_code` to analyse one commodity network at a time.

**Weights are not comparable across layers.** A = volume in tonnes (only 7 edges have one), B = trips or voyages per year, C = IDR billion. Compute metrics per layer or per `level` in the two-level graph, and never sum across units.

**Size vs. brief.** The core layer (A) has 27 nodes / 57 edges, below the 200 / 500 minimum, and needs lecturer approval. The 175 distinct kab/kota nodes come from A and B combined; with the 38 provinces the unified multilayer dataset in `final_dataset/` has 213 nodes and 750 edges, which meets the combined size target but no single layer does.

**Submission file names.** The course brief requires `nodes.csv`, `edges.csv`, `metadata.json`, `datasheet.pdf`, `notebook.ipynb`, `README.md`. Only Layer A already uses the standard names. Decide which layer, or which combination, is submitted as the main `edges.csv`.

**Known limitations.** Coverage is concentrated on the Jakarta and Surabaya supply sheds and the North Sulawesi islands, with no Layer A nodes in Sumatra, Bali–Nusa Tenggara, Maluku or Papua. Layer C holds only each province's top-3 partners. Those values come from visual transcription of BPS map PDFs, and 37 edges are confirmed by both provinces. Some BPS errors are flagged in `province_review.csv`.
