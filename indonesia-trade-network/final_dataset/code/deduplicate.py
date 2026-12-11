"""Deduplicate / aggregate records into edges and route excluded records to review.

Trade layer
  key = (source, target, commodity_name, year). Records sharing a key are the same
  relationship reported twice (e.g. the two overlapping Surabaya datasets, or two
  Berita Jakarta articles in the same year) -> one edge, all evidence kept.
  Volumes are never summed across duplicate reports; a volume is kept only if all
  reports carrying a volume agree.
Logistics layer
  ferry crossings: undirected kab-pair edges (production totals are two-way).
  pioneer sea routes: directed kab->kab legs in scheduled port-call order.
  A leg/crossing is accepted only if BOTH ports have port_confidence == 'Medium'
  (every incident leg distance-consistent) and the leg itself passes the distance
  check; intra-kab/kota legs are excluded from the inter-regional network.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "processed" / "interim"
CONF_RANK = {"High": 3, "Medium": 2, "Low": 1}


def dedup_trade():
    tr = pd.read_csv(INTERIM / "trade_records.csv", dtype={"source": str, "target": str})
    review = tr[tr.exclusion_reason.notna()].copy()
    ok = tr[tr.exclusion_reason.isna()].copy()
    edges, evid = [], []
    for i, (key, g) in enumerate(
        ok.groupby(["source", "target", "commodity_name", "year"], sort=True), start=1
    ):
        g = g.assign(_r=g.extraction_confidence.map(CONF_RANK)).sort_values("_r", ascending=False)
        rep = g.iloc[0].to_dict()
        vols = g.trade_volume.dropna().unique()
        rep["trade_volume"] = vols[0] if len(vols) == 1 else None
        if len(vols) > 1:
            rep["notes"] = (
                rep.get("notes") or ""
            ) + f" Conflicting volumes across reports: {list(vols)}."
        rep["edge_id"] = f"T{i:04d}"
        rep["n_evidence"] = len(g)
        rep["evidence_record_ids"] = ";".join(g.record_id)
        edges.append(rep)
        for r in g.itertuples():
            evid.append(
                {
                    "edge_id": rep["edge_id"],
                    "record_id": r.record_id,
                    "source_url": r.source_url,
                    "source_title": r.source_title,
                    "publisher": r.publisher,
                    "publication_year": r.publication_year,
                    "observation_year": r.observation_year,
                    "evidence_type": r.evidence_type,
                    "evidence_excerpt": r.evidence_excerpt,
                    "retrieval_date": r.retrieval_date,
                    "verification_status": r.verification_status,
                }
            )
    e = pd.DataFrame(edges)
    ev = pd.DataFrame(evid)
    e.to_csv(INTERIM / "trade_edges_dedup.csv", index=False)
    ev.to_csv(INTERIM / "trade_evidence.csv", index=False)
    review.to_csv(INTERIM / "trade_review.csv", index=False)
    print(
        f"trade: {len(tr)} records -> {len(ok)} usable -> {len(e)} unique edges "
        f"({len(ok) - len(e)} duplicate reports merged); {len(review)} to review"
    )
    return e, ev, review


def dedup_logistics():
    legs = pd.read_csv(INTERIM / "logistics_legs_resolved.csv", dtype={"kab_a": str, "kab_b": str})
    gaz = pd.read_csv(INTERIM / "port_gazetteer.csv", dtype={"kab_id": str})
    conf = {(r.port_raw, r.context): r.port_confidence for r in gaz.itertuples()}
    ferry = pd.read_csv(INTERIM / "ferry_crossings_2023.csv")
    per = pd.read_csv(INTERIM / "perintis_legs_2023.csv")
    ferry["ref"] = ferry.table.str.split().str[0] + "#" + ferry.row_no.astype(str)
    per["ref"] = per.route_code.astype(str) + "#" + per.leg_seq.astype(str)
    extra = []
    for fn in (
        "perintis_legs_2025.csv",
        "tollaut_legs_2024.csv",
    ):  # later-added decrees (extract_tables_2425.py)
        if (INTERIM / fn).exists():
            x = pd.read_csv(INTERIM / fn)
            x["ref"] = x.route_code.astype(str) + "#" + x.leg_seq.astype(str)
            extra.append(x)
    if extra:
        per = pd.concat([per] + extra, ignore_index=True)
    # five 2023 routes (R-60, R-62..64, R-66) are printed on two table rows with the same code, so their refs repeat;
    # the per-route metadata is identical, and merging on a repeated key would duplicate legs (and double-count voyages)
    per = per.drop_duplicates("ref")
    legs = legs.merge(
        ferry[
            [
                "ref",
                "crossing_raw",
                "trips",
                "passengers",
                "vehicles",
                "service",
                "source_url",
                "year",
            ]
        ],
        on="ref",
        how="left",
    )
    legs = legs.merge(
        per[["ref", "route_code", "target_voyages_per_year", "source_url", "year"]],
        on="ref",
        how="left",
        suffixes=("", "_p"),
    )
    legs["source_url"] = legs.source_url.fillna(legs.source_url_p)
    legs["year"] = legs.year.fillna(legs.year_p)
    legs["conf_a"] = [conf.get((a, c)) for a, c in zip(legs.port_a_raw, legs.port_a_ctx)]
    legs["conf_b"] = [conf.get((b, c)) for b, c in zip(legs.port_b_raw, legs.port_b_ctx)]

    def reason(r):
        if pd.isna(r.kab_a) or pd.isna(r.kab_b):
            return "port not resolved to kab/kota"
        if not r.distance_ok:
            return f"geocoded distance {r.straight_nm} nm inconsistent with stated {r.stated_nm} nm"
        if r.conf_a != "Medium" or r.conf_b != "Medium":
            return "a port has other legs failing the distance check (Low port confidence)"
        if r.kab_a == r.kab_b:
            return "intra-kab/kota leg (same region at both ends)"
        return None

    legs["exclusion_reason"] = legs.apply(reason, axis=1)
    acc = legs[legs.exclusion_reason.isna()].copy()

    rows = []
    f = acc[acc.layer == "ferry_crossing"].copy()
    f["u"] = f[["kab_a", "kab_b"]].min(axis=1)
    f["v"] = f[["kab_a", "kab_b"]].max(axis=1)
    for (u, v), g in f.groupby(["u", "v"]):
        rows.append(
            {
                "layer": "ferry_crossing",
                "directed": False,
                "source": u,
                "target": v,
                "n_services": len(g),
                "services": "; ".join(g.crossing_raw.astype(str)),
                "trips_per_year": g.trips.sum(),
                "passengers_per_year": g.passengers.sum(),
                "vehicles_per_year": g.vehicles.sum(),
                "scheduled_voyages_per_year": None,
                "stated_distance_nm": g.stated_nm.min(),
                "year": 2023,
                "source_pages": ";".join(sorted({str(int(p)) for p in g.source_page})),
                "refs": ";".join(g.ref),
                "source_url": g.source_url.iloc[0],
            }
        )
    p = acc[acc.layer == "pioneer_sea_route"].copy()
    p["yr"] = p.year.astype(int)
    for (u, v), g in p.groupby(["kab_a", "kab_b"]):
        # one edge per leg; the same leg listed in several annual decrees is NOT double counted:
        # annual voyages = max over the decree years of that year's summed target frequency
        per_year = g.groupby("yr").target_voyages_per_year.apply(lambda x: x.fillna(0).sum())
        rows.append(
            {
                "layer": "pioneer_sea_route",
                "directed": True,
                "source": u,
                "target": v,
                "n_services": g.route_code.nunique(),
                "services": "; ".join(sorted(g.route_code.astype(str).unique())),
                "trips_per_year": None,
                "passengers_per_year": None,
                "vehicles_per_year": None,
                "scheduled_voyages_per_year": per_year.max(),
                "stated_distance_nm": g.stated_nm.min(),
                "year": int(g.yr.max()),
                "decree_years": ";".join(str(y) for y in sorted(g.yr.unique())),
                "source_pages": ";".join(sorted({str(int(x)) for x in g.source_page})),
                "refs": ";".join(g.ref),
                "source_url": g.sort_values("yr").source_url.iloc[-1],
            }
        )
    t = acc[acc.layer == "toll_sea_route"].copy()
    for (u, v), g in t.groupby(["kab_a", "kab_b"]):
        rows.append(
            {
                "layer": "toll_sea_route",
                "directed": True,
                "source": u,
                "target": v,
                "n_services": g.route_code.nunique(),
                "services": "; ".join(sorted(g.route_code.astype(str).unique())),
                "trips_per_year": None,
                "passengers_per_year": None,
                "vehicles_per_year": None,
                "scheduled_voyages_per_year": None,
                "stated_distance_nm": g.stated_nm.min(),
                "year": 2024,
                "decree_years": "2024",
                "source_pages": ";".join(sorted({str(int(x)) for x in g.source_page})),
                "refs": ";".join(g.ref),
                "source_url": g.source_url.iloc[0],
            }
        )
    le = pd.DataFrame(rows)
    le.insert(0, "edge_id", [f"L{i:04d}" for i in range(1, len(le) + 1)])
    le.to_csv(INTERIM / "logistics_edges_agg.csv", index=False)
    legs.to_csv(INTERIM / "logistics_legs_screened.csv", index=False)
    print("logistics legs:", len(legs), "| accepted:", len(acc), "| edges:", len(le))
    print(legs.exclusion_reason.fillna("ACCEPTED").value_counts().to_string())
    return le, legs


if __name__ == "__main__":
    dedup_trade()
    if (INTERIM / "logistics_legs_resolved.csv").exists():
        dedup_logistics()
    else:
        print("logistics: waiting for geocode_ports.py output")
