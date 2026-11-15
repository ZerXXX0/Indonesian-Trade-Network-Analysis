# Source inventory report

Full machine-readable inventory: [`data/processed/source_inventory.csv`](../data/processed/source_inventory.csv) (21 sources).

## How discovery was done

1. **Search-engine discovery** using the queries in the project brief (e.g. *data perdagangan antar kabupaten kota*, *asal tujuan pengiriman barang*, *distribusi komoditas antar kabupaten*, *arus barang antar daerah*, *lalu lintas ternak antar kabupaten*), plus targeted searches restricted to `.go.id` domains (Bapanas, Kementan, Kemenhub, Karantina, Pemprov DKI).
2. **Programmatic CKAN sweep** (`scripts/discover_sources.py`): 13 origin/destination keywords against 51 provincial and kabupaten/kota open-data portals. 1,313 keyword hits were saved to `data/raw/discovery/ckan_hits.csv`, 248 of them commodity-related, and every candidate was screened for real origin **and** destination fields.
3. **Direct probing** of each candidate (API, PDF or HTML), recording access status. Anti-bot challenges, HTTP 403 responses and TLS failures were respected, not bypassed.

## Classification summary

| Category | Sources | Used |
|---|---|---|
| 1 – direct origin->destination records | S01 Surabaya DKPP OD tables; S11 (Karantina shipment with per-commodity volumes) | yes |
| 2 – official narrative relationships | S11 Bapanas / Pemprov DKI / BPKD pages | yes |
| Logistics (transport connectivity, not trade) | S06 PDDA 2023 ferry production; S09 pioneer sea-route decree TA 2023 | yes, as a **separate** dataset |
| 3 – supporting statistics only | S03, S13, S14, S16, S18, S19 | no edges created |
| Reference / auxiliary | S00 Kemendagri codes; S12 OSM Nominatim | yes |
| Inaccessible | S04 and S05 (BPS anti-bot challenge), S08 and S09b (TLS), S10 (403), S11b (site under maintenance), S15 ATTN (offline), S17 (DNS), S20 (not public) | no |

## Key findings

* **No public, machine-readable kab/kota-level commodity OD dataset with national coverage was found.** BPS interregional trade statistics are province-level (S02). BPS commodity-distribution surveys sample kab/kota but publish only national or provincial patterns (S03). Regional open data reports livestock or inter-island intake *totals*, with origin at province level at best (S16, S19).
* The best structured kab/kota trade source found is the **Surabaya DKPP origin table** (S01). It covers one destination city, 2021 only, and its volumes are combined across origins.
* The most valuable missing sources are **ATTN Barang** (Kemenhub national freight OD survey, 515 kab/kota zones), whose portal is offline, and **Karantina certificate data** (IQFAST/Best Trust/PTK), which is not public. Both should be requested through PPID.
* Transport-connectivity sources are rich and official (S06, S09), but they describe logistics links, **not** commodity trade. They are kept in `logistics_edges.csv` and never merged into `edges.csv`.
