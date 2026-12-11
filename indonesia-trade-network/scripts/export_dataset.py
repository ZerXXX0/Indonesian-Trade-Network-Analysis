"""Export final dataset files (exact schemas from the project brief) + graph files.

data/processed/
  nodes.csv                 trade-network nodes          (id, region_name, region_code, region_type, island_group)
  edges.csv                 confirmed trade edges        (exact 14-column schema)
  edge_evidence.csv         evidence for every trade edge (one row per supporting record)
  logistics_nodes.csv       logistics-network nodes      (same 5 columns)
  logistics_edges.csv       logistics relationships      (separate dataset - NOT commodity trade)
  extraction_review.csv     every excluded / low-confidence record with its reason
  all_regions_reference.csv 514 kab/kota reference (built by normalize_regions.py)
data/processed/graphs/
  trade_unweighted.gexf / trade_volume.gexf / trade_volume.graphml / logistics_*.gexf
data/metadata.json
"""

import datetime as dt
import json
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
INTERIM = PROC / "interim"
GRAPHS = PROC / "graphs"
GRAPHS.mkdir(parents=True, exist_ok=True)

EDGE_COLS = [
    "edge_id",
    "source",
    "target",
    "commodity_code",
    "commodity_name",
    "trade_volume",
    "volume_unit",
    "trade_value",
    "value_currency",
    "year",
    "trade_direction",
    "source_page",
    "source_type",
    "extraction_confidence",
]
EVID_COLS = [
    "edge_id",
    "source_url",
    "source_title",
    "publisher",
    "publication_year",
    "observation_year",
    "evidence_type",
    "evidence_excerpt",
    "retrieval_date",
    "verification_status",
]
NODE_COLS = ["id", "region_name", "region_code", "region_type", "island_group"]


def nodes_for(ids, ref):
    n = ref[ref.id.isin(set(ids))][NODE_COLS].sort_values("id")
    return n


def main():
    ref = pd.read_csv(PROC / "all_regions_reference.csv", dtype=str)

    # ---------------- trade
    te = pd.read_csv(
        INTERIM / "trade_edges_dedup.csv", dtype={"source": str, "target": str, "edge_id": str}
    )
    tev = pd.read_csv(INTERIM / "trade_evidence.csv", dtype={"edge_id": str})
    edges = te.copy()
    edges["year"] = edges.year.astype("Int64")
    edges["source_page"] = edges.source_page.astype("Int64")
    edges["trade_direction"] = edges.trade_direction.astype("object").fillna("")
    edges = edges[EDGE_COLS]
    edges.to_csv(PROC / "edges.csv", index=False)
    tev[EVID_COLS].to_csv(PROC / "edge_evidence.csv", index=False)
    tn = nodes_for(pd.concat([edges.source, edges.target]), ref)
    tn.to_csv(PROC / "nodes.csv", index=False)
    # supplementary trade attributes (kept out of edges.csv to respect the exact schema)
    te[
        [
            "edge_id",
            "evidence_category",
            "evidence_type",
            "n_evidence",
            "evidence_record_ids",
            "notes",
            "origin_raw",
            "destination_raw",
        ]
    ].to_csv(PROC / "edges_supplementary.csv", index=False)

    # ---------------- logistics
    le_path = INTERIM / "logistics_edges_agg.csv"
    if le_path.exists():
        le = pd.read_csv(le_path, dtype={"source": str, "target": str})
        le.to_csv(PROC / "logistics_edges.csv", index=False)
        ln = nodes_for(pd.concat([le.source, le.target]), ref)
        ln.to_csv(PROC / "logistics_nodes.csv", index=False)
    else:
        le, ln = None, None

    # ---------------- review file
    rv = pd.read_csv(INTERIM / "trade_review.csv", dtype=str)
    review = pd.DataFrame(
        {
            "record_id": rv.record_id,
            "layer": "trade",
            "origin_raw": rv.origin_raw,
            "destination_raw": rv.destination_raw,
            "source_candidate": rv.source,
            "target_candidate": rv.target,
            "commodity_name": rv.commodity_name,
            "year": rv.year,
            "trade_volume": rv.trade_volume,
            "extraction_confidence": rv.extraction_confidence,
            "exclusion_reason": rv.exclusion_reason,
            "source_url": rv.source_url,
            "evidence_excerpt": rv.evidence_excerpt,
        }
    )
    lsp = INTERIM / "logistics_legs_screened.csv"
    if lsp.exists():
        ls = pd.read_csv(lsp, dtype=str)
        ls = ls[ls.exclusion_reason.notna()]
        review = pd.concat(
            [
                review,
                pd.DataFrame(
                    {
                        "record_id": ls.ref,
                        "layer": ls.layer,
                        "origin_raw": ls.port_a_raw,
                        "destination_raw": ls.port_b_raw,
                        "source_candidate": ls.kab_a,
                        "target_candidate": ls.kab_b,
                        "commodity_name": "",
                        "year": ls.year,
                        "trade_volume": "",
                        "extraction_confidence": "Low",
                        "exclusion_reason": ls.exclusion_reason,
                        "source_url": ls.source_url,
                        "evidence_excerpt": "PDF p." + ls.source_page.astype(str) + " " + ls.ref,
                    }
                ),
            ],
            ignore_index=True,
        )
    review.to_csv(PROC / "extraction_review.csv", index=False)

    # ---------------- graphs (Gephi-compatible)
    attrs = ref.set_index("id")[
        ["region_name", "region_code", "region_type", "island_group", "province_name"]
    ].to_dict("index")

    def add_nodes(G, ids):
        for i in ids:
            G.add_node(i, label=attrs[i]["region_name"], **{k: v for k, v in attrs[i].items()})

    # trade: unweighted connectivity (pairs) + volume-weighted (only edges with a volume) + value-weighted
    Gu = nx.DiGraph()
    add_nodes(Gu, tn.id)
    for (s, t), g in edges.groupby(["source", "target"]):
        Gu.add_edge(
            s,
            t,
            n_commodities=int(g.commodity_name.nunique()),
            commodities="; ".join(sorted(g.commodity_name.unique())),
            years="; ".join(sorted({str(y) for y in g.year})),
        )
    nx.write_gexf(Gu, GRAPHS / "trade_unweighted.gexf")
    nx.write_graphml(Gu, GRAPHS / "trade_unweighted.graphml")
    ev = edges.dropna(subset=["trade_volume"])
    Gv = nx.MultiDiGraph()
    add_nodes(Gv, pd.unique(pd.concat([ev.source, ev.target])))
    for r in ev.itertuples():
        Gv.add_edge(
            r.source,
            r.target,
            key=r.edge_id,
            weight=float(r.trade_volume),
            unit=str(r.volume_unit),
            commodity=r.commodity_name,
            year=int(r.year),
        )
    nx.write_gexf(Gv, GRAPHS / "trade_volume.gexf")
    # value-weighted: no source in the confirmed set reports trade value -> documented, not fabricated
    n_value = edges.trade_value.notna().sum()

    if le is not None:
        Gl = nx.DiGraph()
        add_nodes(Gl, ln.id)
        for r in le.itertuples():
            w_v = float(r.vehicles_per_year) if pd.notna(r.vehicles_per_year) else 0.0
            w_s = (
                float(r.scheduled_voyages_per_year)
                if pd.notna(r.scheduled_voyages_per_year)
                else 0.0
            )
            pairs = (
                [(r.source, r.target)]
                if r.directed
                else [(r.source, r.target), (r.target, r.source)]
            )
            for s, t in pairs:
                if Gl.has_edge(s, t):
                    d = Gl[s][t]
                    d["layers"] = d["layers"] + "; " + r.layer
                    d["vehicles_per_year"] += w_v
                    d["scheduled_voyages_per_year"] += w_s
                else:
                    Gl.add_edge(
                        s, t, layers=r.layer, vehicles_per_year=w_v, scheduled_voyages_per_year=w_s
                    )
        nx.write_gexf(Gl, GRAPHS / "logistics_connectivity.gexf")
        nx.write_graphml(Gl, GRAPHS / "logistics_connectivity.graphml")

    meta = {
        "dataset": "Indonesia Kabupaten/Kota Interregional Trade and Logistics Network",
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "node_id_scheme": "Kemendagri kode wilayah (Kepmendagri 300.2.2-2138/2025) PP.KK with the dot removed; "
        "region_code keeps the dotted official code. Kemendagri codes are used because the BPS "
        "code service is protected by an anti-bot challenge; they coincide with BPS codes for "
        "almost all kab/kota but equivalence is not asserted.",
        "reference_regions": int(len(ref)),
        "trade_network": {
            "nodes": int(len(tn)),
            "edges_commodity_level": int(len(edges)),
            "distinct_directed_pairs": int(Gu.number_of_edges()),
            "edges_with_volume": int(edges.trade_volume.notna().sum()),
            "edges_with_value": int(n_value),
            "years": sorted({int(y) for y in edges.year.dropna()}),
            "confidence": edges.extraction_confidence.value_counts().to_dict(),
        },
        "logistics_network": None
        if le is None
        else {
            "nodes": int(len(ln)),
            "edges": int(len(le)),
            "by_layer": le.layer.value_counts().to_dict(),
            "note": "Transport connectivity (ferry crossings, scheduled pioneer shipping legs). NOT commodity trade.",
        },
        "review_records": int(len(review)),
        "source_type_values": {
            "Table": "structured table/dataset row",
            "Narrative text": "official narrative web page (no table); excerpt stored in edge_evidence.csv",
        },
        "commodity_code_scheme": "HS 2022 (prefix 'HS2022:'), chapter/heading level where the product is generic",
        "units": {
            "trade_volume": "as in volume_unit (tonnes)",
            "vehicles_per_year": "vehicle units, two-way total",
            "scheduled_voyages_per_year": "sum over routes of target round voyages per year using the leg",
        },
        "licenses_and_terms": "Government open data / public documents; OSM geocoding results (c) OpenStreetMap "
        "contributors, ODbL.",
    }
    (ROOT / "data" / "metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {k: meta[k] for k in ("trade_network", "logistics_network", "review_records")}, indent=1
        )
    )


if __name__ == "__main__":
    main()
