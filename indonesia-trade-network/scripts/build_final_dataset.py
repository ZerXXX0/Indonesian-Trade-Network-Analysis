"""Tahap 3: assemble the final submission package in final_dataset/ with the course's standard file structure.

  nodes.csv, edges.csv   unified multilayer network (kab/kota + provinces; trade, logistics, hierarchy layers)
  metadata.json          machine-readable description (read automatically when the class corpus is merged)
  layers/                the per-layer tables with their original schemas, plus evidence and review files
  graphs/                GEXF/GraphML for Gephi / NetworkX
  analysis/              per-node metrics and community assignments produced by stage3_analysis.py
  code/                  copy of the pipeline scripts
datasheet.pdf and notebook.ipynb are produced by build_datasheet.py and build_notebook.py; README.md is
maintained by hand. Run order: stage3_analysis.py -> build_final_dataset.py -> build_datasheet.py ->
build_notebook.py -> build_stage3_report.py.

Run: python scripts/build_final_dataset.py
"""

import json
import shutil
from datetime import date
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
FINAL = ROOT / "final_dataset"
VERSION = "1.1.0"

LAYER_DEF = {
    "trade_kabkota": (
        "kab/kota commodity trade (observed flows)",
        "documented_flow",
        "1 = one documented origin->destination record for one commodity and one year",
    ),
    "logistics_ferry": (
        "ferry crossings between kab/kota (PDDA 2023)",
        "trips/year",
        "trips per year of all ferry services on the crossing",
    ),
    "logistics_pioneer": (
        "scheduled pioneer shipping legs (Hubla decrees TA 2023 and TA 2025)",
        "voyages/year",
        "scheduled round voyages per year using the leg (max over the decree years; not summed across years)",
    ),
    "logistics_tollsea": (
        "toll-sea (tol laut) public-service cargo legs (Hubla decree TA 2024)",
        "routes",
        "number of distinct decreed routes that use the leg (the decree gives no frequency)",
    ),
    "trade_province": (
        "province-level trade 2024 (BPS PAW, top-3 partners)",
        "IDR billion",
        "trade value of the printed partner relation",
    ),
    "part_of": (
        "administrative hierarchy kab/kota -> province",
        "membership",
        "1 = membership (derived from the Kemendagri code prefix)",
    ),
}


def main():
    FINAL.mkdir(exist_ok=True)
    nA = pd.read_csv(PROC / "nodes.csv", dtype=str)
    nB = pd.read_csv(PROC / "logistics_nodes.csv", dtype=str)
    nC = pd.read_csv(PROC / "province_nodes.csv", dtype=str)
    eA = pd.read_csv(PROC / "edges.csv", dtype=str)
    eB = pd.read_csv(PROC / "logistics_edges.csv", dtype=str)
    eC = pd.read_csv(PROC / "province_edges.csv", dtype=str)
    ml = pd.read_csv(PROC / "multilevel_nodes.csv", dtype=str)
    gz = pd.read_csv(PROC / "interim" / "port_gazetteer.csv", dtype=str)

    # ------------------------------------------------------------ nodes.csv
    coords = {r.id: (r.lon, r.lat, r.coord_source) for r in ml.itertuples() if pd.notna(r.lon)}
    gz = gz[gz.lat.notna() & gz.kab_id.notna()].copy()
    gz["lat"], gz["lon"] = gz.lat.astype(float), gz.lon.astype(float)
    for kid, g in gz.groupby("kab_id"):
        if kid in coords:
            continue
        gm = g[g.port_confidence == "Medium"]
        use = gm if len(gm) else g
        coords[kid] = (
            f"{use.lon.mean():.5f}",
            f"{use.lat.mean():.5f}",
            "osm_port_mean_medium" if len(gm) else "osm_port_mean_low",
        )

    kab = pd.concat([nA, nB]).drop_duplicates("id").reset_index(drop=True)
    inA, inB = set(nA.id), set(nB.id)
    prov_ids = set(nC.id)
    assert all(i[:2] in prov_ids for i in kab.id), (
        "kab/kota whose province code is not in the province list"
    )
    rows = []
    for r in kab.itertuples():
        lon, lat, cs = coords.get(r.id, ("", "", ""))
        rows.append(
            {
                "id": r.id,
                "label": r.region_name,
                "level": "kabupaten_kota",
                "region_type": r.region_type,
                "region_code": r.region_code,
                "island_group": r.island_group,
                "parent_province": r.id[:2],
                "lon": lon,
                "lat": lat,
                "coord_source": cs,
                "in_layer_trade_kabkota": int(r.id in inA),
                "in_layer_logistics": int(r.id in inB),
                "in_layer_trade_province": 0,
            }
        )
    for r in nC.itertuples():
        lon, lat, cs = coords.get(r.id, ("", "", ""))
        rows.append(
            {
                "id": r.id,
                "label": r.region_name,
                "level": "province",
                "region_type": r.region_type,
                "region_code": r.region_code,
                "island_group": r.island_group,
                "parent_province": "",
                "lon": lon,
                "lat": lat,
                "coord_source": cs,
                "in_layer_trade_kabkota": 0,
                "in_layer_logistics": 0,
                "in_layer_trade_province": 1,
            }
        )
    nodes = pd.DataFrame(rows)
    nodes.to_csv(FINAL / "nodes.csv", index=False, encoding="utf-8")

    # ------------------------------------------------------------ edges.csv
    cols = [
        "edge_id",
        "source",
        "target",
        "weight",
        "weight_unit",
        "timestamp",
        "layer",
        "directed",
        "relation",
        "commodity_code",
        "commodity_name",
        "trade_volume",
        "volume_unit",
        "trade_value_idr_billion",
        "trips_per_year",
        "passengers_per_year",
        "vehicles_per_year",
        "scheduled_voyages_per_year",
        "stated_distance_nm",
        "source_type",
        "confidence",
        "evidence_ref",
    ]
    out = []
    for r in eA.itertuples():
        out.append(
            dict(
                edge_id=r.edge_id,
                source=r.source,
                target=r.target,
                weight=1,
                weight_unit="documented_flow",
                timestamp=r.year,
                layer="trade_kabkota",
                directed=True,
                relation="supplies_commodity_to",
                commodity_code=r.commodity_code,
                commodity_name=r.commodity_name,
                trade_volume=r.trade_volume,
                volume_unit=r.volume_unit,
                source_type=r.source_type,
                confidence=r.extraction_confidence,
                evidence_ref=f"edge_evidence.csv:{r.edge_id}",
            )
        )
    for r in eB.itertuples():
        kind = {
            "ferry_crossing": "ferry",
            "pioneer_sea_route": "pioneer",
            "toll_sea_route": "tollsea",
        }[r.layer]
        w = {
            "ferry": r.trips_per_year,
            "pioneer": r.scheduled_voyages_per_year,
            "tollsea": r.n_services,
        }[kind]
        unit = {"ferry": "trips/year", "pioneer": "voyages/year", "tollsea": "routes"}[kind]
        rel = {
            "ferry": "ferry_crossing_between",
            "pioneer": "pioneer_shipping_leg_to",
            "tollsea": "toll_sea_leg_to",
        }[kind]
        out.append(
            dict(
                edge_id=r.edge_id,
                source=r.source,
                target=r.target,
                weight=w,
                weight_unit=unit,
                timestamp=r.year,
                layer=f"logistics_{kind}",
                directed=(r.directed == "True"),
                relation=rel,
                trips_per_year=r.trips_per_year,
                passengers_per_year=r.passengers_per_year,
                vehicles_per_year=r.vehicles_per_year,
                scheduled_voyages_per_year=r.scheduled_voyages_per_year,
                stated_distance_nm=r.stated_distance_nm,
                source_type="Table (PDF)",
                confidence="Medium",
                evidence_ref=f"pdf p.{r.source_pages}; {r.refs}",
            )
        )
    for r in eC.itertuples():
        out.append(
            dict(
                edge_id=r.edge_id,
                source=r.source,
                target=r.target,
                weight=r.trade_value,
                weight_unit="IDR billion",
                timestamp=r.year,
                layer="trade_province",
                directed=True,
                relation="sells_to",
                commodity_code=r.commodity_code,
                commodity_name=r.commodity_name,
                trade_value_idr_billion=r.trade_value,
                source_type=r.source_type,
                confidence=r.extraction_confidence,
                evidence_ref=r.source_page,
            )
        )
    k = 0
    for r in kab.itertuples():
        k += 1
        out.append(
            dict(
                edge_id=f"H{k:04d}",
                source=r.id,
                target=r.id[:2],
                weight=1,
                weight_unit="membership",
                timestamp="",
                layer="part_of",
                directed=True,
                relation="part_of",
                source_type="Derived (Kemendagri code prefix)",
                confidence="High",
                evidence_ref="all_regions_reference.csv",
            )
        )
    edges = pd.DataFrame(out)[cols]
    edges.to_csv(FINAL / "edges.csv", index=False, encoding="utf-8")

    # ------------------------------------------------------------ integrity checks
    ids = set(nodes.id)
    assert nodes.id.is_unique and edges.edge_id.is_unique
    assert edges.source.isin(ids).all() and edges.target.isin(ids).all()
    assert (edges.source != edges.target).all()
    bad = edges[~(pd.to_numeric(edges.weight, errors="coerce") >= 0)]
    assert bad.empty, bad.head().to_string()
    by_layer = edges.layer.value_counts().to_dict()
    zero_w = int((pd.to_numeric(edges.weight) == 0).sum())
    n_obs = len(edges) - by_layer["part_of"]
    years = pd.to_numeric(edges.timestamp, errors="coerce").dropna().astype(int)

    # ------------------------------------------------------------ copy layer files, graphs, analysis, code
    for sub, files in {
        "layers/A_trade_kabkota": [
            "nodes.csv",
            "edges.csv",
            "edge_evidence.csv",
            "edges_supplementary.csv",
        ],
        "layers/B_logistics": ["logistics_nodes.csv", "logistics_edges.csv"],
        "layers/C_province_trade": [
            "province_nodes.csv",
            "province_edges.csv",
            "province_edge_evidence.csv",
            "province_edges_supplementary.csv",
            "province_review.csv",
        ],
        "layers/D_multilevel": [
            "multilevel_nodes.csv",
            "multilevel_edges.csv",
            "multilevel_rollup_check.csv",
        ],
        "review": ["extraction_review.csv"],
        "reference": ["all_regions_reference.csv", "source_inventory.csv"],
    }.items():
        d = FINAL / sub
        d.mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copy(PROC / f, d / f)
    gdir = FINAL / "graphs"
    gdir.mkdir(exist_ok=True)
    for f in (PROC / "graphs").glob("*"):
        shutil.copy(f, gdir / f.name)
    # unified multigraph for Gephi / NetworkX
    G = nx.MultiDiGraph()
    for r in nodes.itertuples():
        a = {
            k: v
            for k, v in r._asdict().items()
            if k not in ("Index", "id") and not (isinstance(v, float) and pd.isna(v)) and v != ""
        }
        try:
            a["lon"], a["lat"] = float(r.lon), float(r.lat)
        except ValueError:
            a.pop("lon", None), a.pop("lat", None)
        G.add_node(r.id, **a)
    for r in edges.itertuples():
        a = {
            k: v
            for k, v in r._asdict().items()
            if k not in ("Index", "source", "target")
            and not (isinstance(v, float) and pd.isna(v))
            and v != ""
        }
        a["weight"] = float(r.weight)
        a["directed"] = str(bool(r.directed))
        G.add_edge(r.source, r.target, key=r.edge_id, **a)
    nx.write_graphml(G, gdir / "all_layers.graphml")
    cdir = FINAL / "code"
    if cdir.exists():
        shutil.rmtree(cdir)
    shutil.copytree(ROOT / "scripts", cdir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy(ROOT / "requirements.txt", FINAL / "requirements.txt")
    s3 = ROOT / "reports" / "stage3"
    adir = FINAL / "analysis"
    adir.mkdir(exist_ok=True)
    for f in s3.glob("communities_*.csv"):
        shutil.copy(f, adir / f.name)
    if (s3 / "results3.json").exists():
        shutil.copy(s3 / "results3.json", adir / "results.json")

    # ------------------------------------------------------------ metadata.json
    inv = pd.read_csv(PROC / "source_inventory.csv", dtype=str)
    used = inv[inv.used_in_dataset.fillna("").str.startswith("Yes")]
    old = json.loads((ROOT / "data" / "metadata.json").read_text(encoding="utf-8"))
    meta = {
        "name": "Indonesia Interregional Trade and Logistics Network (multilayer)",
        "name_id": "Jaringan Perdagangan dan Logistik Antarwilayah Indonesia (multilapis)",
        "version": VERSION,
        "date_published": date.today().isoformat(),
        "domain": "Domain 9: Perdagangan dan logistik antarwilayah (interregional trade and logistics)",
        "course": "Analisis Jejaring Sosial 2026-1 (S1 Informatika / S1 Data Science)",
        "description": (
            "Multilayer network of Indonesian regions built from public official documents that are not published as networks: "
            "documented kab/kota commodity flows, ferry, pioneer-shipping and toll-sea connectivity, and BPS province-level trade for 2024. "
            "All layers share one node table keyed by Kemendagri region codes."
        ),
        "creators": [
            "Peregrinus Peteradric Putra Crhistopher",
            "Muhammad Ghozy Abdurrahman",
            "Ezra Mangasi Andika Sibuea",
        ],
        "affiliation": "Fakultas Informatika, Telkom University",
        "node_definition": (
            "One administrative region: a kabupaten/kota (level=kabupaten_kota, 4-digit Kemendagri code) or a province "
            "(level=province, 2-digit code)."
        ),
        "edge_definition": {
            k: {"description": v[0], "weight_unit": v[1], "weight_meaning": v[2]}
            for k, v in LAYER_DEF.items()
        },
        "directed": "mixed: see the per-edge column 'directed'. trade_*, pioneer, toll-sea edges and part_of are directed source->target; ferry crossings are undirected (False).",
        "weighted": True,
        "weight_note": f"weight is NOT comparable across layers (see weight_unit). Never sum or compare weights across layers; analyse per layer. {zero_w} ferry crossings are listed in PDDA 2023 with 0 trips in 2023 (weight 0 = crossing exists but no trips reported); structural analyses treat them as present, unweighted.",
        "multigraph": "Yes. layer trade_kabkota has one edge per (origin, destination, commodity, year): 57 edges, 25 distinct directed pairs. Collapse before computing structural metrics.",
        "counts": {
            "nodes": int(len(nodes)),
            "nodes_kabupaten_kota": int((nodes.level == "kabupaten_kota").sum()),
            "nodes_province": int((nodes.level == "province").sum()),
            "edges_total": int(len(edges)),
            "edges_observed_relations": int(n_obs),
            "edges_by_layer": {k: int(v) for k, v in by_layer.items()},
            "nodes_by_layer": {
                "trade_kabkota": int(len(nA)),
                "logistics": int(len(nB)),
                "trade_province": int(len(nC)),
            },
            "distinct_directed_pairs_trade_kabkota": int(eA.groupby(["source", "target"]).ngroups),
        },
        "size_note": (
            f"Total {len(nodes)} nodes and {len(edges)} edges ({n_obs} observed relations plus {len(edges) - n_obs} derived hierarchy edges). "
            f"The combined multilayer graph meets the 200-node / 500-edge target; no single observed layer does on its own "
            f"(largest layer: logistics, {len(nB)} nodes). Weights are never comparable across layers; see datasheet.pdf."
        ),
        "time_range": {
            "start": int(years.min()),
            "end": int(years.max()),
            "by_layer": {
                "trade_kabkota": "2016-2026 (mixed: 2016, 2021, 2023, 2025, 2026)",
                "logistics_ferry": "2023",
                "logistics_pioneer": "2023 and 2025 (decrees)",
                "logistics_tollsea": "2024 (decree)",
                "trade_province": "2024",
            },
            "timestamp_column": "edges.csv:timestamp = year of observation; blank for part_of (time-invariant, Kemendagri 2025 codes)",
        },
        "collection_period": "2026-11-12 to 2026-11-15 (documents retrieved); analysis completed December 2026",
        "geography": f"Indonesia; {int((nodes.level == 'kabupaten_kota').sum())} kab/kota and {int((nodes.level == 'province').sum())} provinces; coordinates in nodes.csv (WGS84, lon/lat) with coord_source",
        "id_scheme": old["node_id_scheme"],
        "commodity_code_scheme": old["commodity_code_scheme"],
        "sources": [
            {
                "id": r.source_id,
                "name": r.source_name,
                "publisher": r.publisher,
                "url": r.url,
                "observation_year": r.observation_year,
            }
            for r in used.itertuples()
        ],
        "license": {
            "dataset": "CC BY 4.0 (compiled tables and annotations)",
            "source_documents": "Public official documents and open data of Indonesian government bodies (BPS, Kemenhub, Bapanas, Pemkot Surabaya, Pemprov DKI Jakarta, Barantin); facts and relations extracted, not the documents themselves",
            "coordinates": "OpenStreetMap contributors, ODbL 1.0 (Nominatim geocoding)",
            "code": "MIT",
        },
        "personal_data": "None. Nodes are administrative regions; no individuals are represented.",
        "files": {
            "nodes.csv": "unified node table",
            "edges.csv": "unified edge table (layer column)",
            "metadata.json": "this file",
            "datasheet.pdf": "datasheet following Gebru et al. (2021): 7 sections",
            "notebook.ipynb": "executable analysis from nodes.csv/edges.csv",
            "README.md": "bilingual (ID/EN) summary, usage and citation",
            "layers/": "per-layer tables, evidence and review files",
            "graphs/": "GEXF/GraphML (per layer, analysis-annotated, and all_layers.graphml)",
            "analysis/": "node metrics and community assignments",
            "code/": "pipeline scripts",
            "requirements.txt": "library versions",
        },
        "known_limitations": [
            "Layer trade_kabkota is a pool of documented flows (27 nodes), concentrated on Jakarta and Surabaya supply sheds; not nationally representative.",
            "Layer trade_province contains only each province's top-3 partners (VLM-transcribed from map PDFs).",
            "Layers use different years and weight units.",
            "Port-to-kab/kota mapping depends on OSM geocoding; 2,029 candidate logistics legs were excluded.",
        ],
        "software": {"python": "3.14", "networkx": nx.__version__, "pandas": pd.__version__},
        "cite_as": f"[Authors] (2026). Indonesia Interregional Trade and Logistics Network (multilayer), version {VERSION}. Analisis Jejaring Sosial 2026-1. [DOI to be assigned on deposit].",
    }
    (FINAL / "metadata.json").write_text(
        json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(f"nodes={len(nodes)} edges={len(edges)} {by_layer}")


if __name__ == "__main__":
    main()
