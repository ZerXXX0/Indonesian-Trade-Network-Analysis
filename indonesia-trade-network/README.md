# Indonesia Kabupaten/Kota Interregional Trade & Logistics Network

A directed, weighted network of Indonesian kabupaten/kota, built by discovering, scraping and integrating public, mostly official sources, and checked for traceability and integrity.

> **Bottom line.** Publicly accessible sources contain far fewer documented kab→kab **commodity trade** flows than the 200-node / 500-edge assignment target. The trade network (`nodes.csv` / `edges.csv`) has **27 nodes and 57 commodity-level edges**, and every edge traces to an official source. A larger, separate **logistics connectivity network** (ferry crossings and scheduled pioneer-shipping legs; **137 nodes, 233 edges**) is provided in `logistics_*.csv`. It describes transport links, **not** trade, and is never merged into `edges.csv`.
>
> A third, **province-level trade network** (`province_*.csv`; **38 provinces, 183 directed edges**, IDR values for 2024) comes from BPS *Perdagangan Antarwilayah Indonesia 2024*. That PDF publishes only provincial data. Its rotated "top-3 partner" text boxes were transcribed visually (VLM), and 37 edges are confirmed by both trading provinces reporting the same value. See `reports/province_layer_report.md`.

## Outputs (`data/processed/`)

| File | Content |
|---|---|
| `nodes.csv` | Trade-network nodes: `id, region_name, region_code, region_type, island_group` |
| `edges.csv` | Confirmed trade edges, using the exact 14-column schema from the brief |
| `edge_evidence.csv` | One row per supporting record: URL, title, publisher, years, evidence type, verbatim excerpt, retrieval date, verification status |
| `edges_supplementary.csv` | Evidence category, number of reports merged, notes (e.g. aggregate volumes not split) |
| `logistics_nodes.csv`, `logistics_edges.csv` | Separate logistics connectivity network (ferry: undirected, 2023 vehicles/passengers/trips; pioneer shipping: directed legs, scheduled voyages/yr) |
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

**Logistics network (137 nodes / 233 edges), not trade**
* 80 ferry-crossing edges (PDDA 2023: trips, passengers and vehicles in 2023, undirected).
* 153 directed pioneer-shipping legs (Hubla SK TA 2023: scheduled voyages per year).
* Nodes span all seven island groups: Sulawesi 37, Sumatra 28, Maluku 20, Papua 16, Bali-NT 15, Kalimantan 14, Java 7.
* Of 1,155 port names, 587 resolved with confidence (all legs consistent with officially stated distances), 312 Low, and 256 not found in OSM.
* 2,029 legs were not accepted, mostly because a port was not resolved with confidence or the leg failed the distance check. They are listed in `extraction_review.csv`, so manual port fixes can recover more edges.

## Recommended ways to reach a defensible 200/500 network

1. **Request ATTN Barang OD matrices** (Kemenhub BKT, 515 kab/kota zones, ~33 commodity groups) via PPID. This is the only known kab/kota freight OD source with national coverage, but its portal is offline.
2. **Request Karantina domestic certificate data** (IQFAST/Best Trust/PTK: origin UPT → destination, commodity, volume).
3. **Download BPS provincial *Pola Distribusi Perdagangan* PDFs manually** (the sites block automated access) and check for kab-level tables. The national *Perdagangan Antarwilayah 2024* has already been checked: it is province-level only and is used as the province layer.
4. **Alternative scope:** analyse the *logistics connectivity network* as the main SNA object (it is official and national), using the trade edges as a validated overlay. Alternatively, restrict the trade study to the *Jakarta and Surabaya food-supply sheds*, where evidence is densest.
