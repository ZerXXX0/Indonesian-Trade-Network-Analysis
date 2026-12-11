"""Two-level (kabupaten/kota + province) trade network.

  python scripts/build_multilevel.py

Combines, WITHOUT changing either layer:
  * kab/kota commodity trade layer  (nodes.csv / edges.csv, 57 edges, weights in tonnes where stated)
  * province trade layer            (province_nodes.csv / province_edges.csv, 183 edges, IDR billion)
and links them with one "part_of" membership edge per kab/kota node (kab/kota -> its province).

Rules
  * No values are moved between levels: province values are never split to kab/kota, kab/kota tonnes are
    never added to province rupiah. Each weight keeps its own column and unit.
  * Every node carries `level`; every edge carries `layer`. Network measures must be computed per level
    (a province and a kabupaten are not comparable actors). The mixed graph is for visual/hierarchical
    analysis.
  * Roll-up check: kab/kota edges that cross a province border are aggregated to province pairs and
    compared with the province layer (independent corroboration). Nothing is added to the province layer.

Outputs
  data/processed/multilevel_nodes.csv, multilevel_edges.csv, multilevel_rollup_check.csv
  data/processed/graphs/multilevel.gexf, multilevel.graphml
  reports/multilevel_report.md ; metadata.json key "multilevel_network"
"""

import json
import sys
from pathlib import Path

import networkx as nx
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geocode_ports as gp  # noqa: E402  (cached, rate-limited Nominatim helper)
from visualize_province_network import CAPITALS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"


# Documented manual seat coordinates where the OSM point is unusable for drawing
COORD_OVERRIDE = {
    "3525": (
        112.651,
        -7.157,
        "OSM point of Kabupaten Gresik falls in the Java Sea (the regency includes Bawean "
        "island); seat of government, Gresik town, used instead",
    ),
    "3175": (
        106.900,
        -6.225,
        "Nominatim returned no result resolving to Kota Adm. Jakarta Timur; approximate "
        "centre of Jakarta Timur used (Pasar Induk Kramat Jati lies inside it)",
    ),
}


def geocode_kab(row, pname):
    """Locate a kab/kota with Nominatim; accept only a result whose address resolves back to the same code."""
    if row.id in COORD_OVERRIDE:
        lon, lat, why = COORD_OVERRIDE[row.id]
        return lon, lat, "manual_seat_coordinates", why
    first_in_prov = None
    for q in (
        f"{row.region_name}, {pname}",
        row.region_name.replace("Kota Administrasi ", "")
        .replace("Kabupaten ", "")
        .replace("Kota ", "")
        + f", {pname}",
    ):
        for c in gp.nominatim(q):
            rid, pc, how = gp.admin_from_address(c.get("address", {}))
            if rid == row.id:
                return float(c["lon"]), float(c["lat"]), "osm_nominatim_verified", c["osm"]
            if pc == row.id[:2] and first_in_prov is None:
                first_in_prov = (
                    float(c["lon"]),
                    float(c["lat"]),
                    "osm_nominatim_province_match",
                    c["osm"],
                )
    if first_in_prov:
        return first_in_prov
    lon, lat = CAPITALS[row.id[:2]][1:3]
    return lon, lat, "province_capital_fallback", ""


def main():
    ref = pd.read_csv(PROC / "all_regions_reference.csv", dtype=str)
    pname = dict(zip(ref.province_code, ref.province_name))
    kn = pd.read_csv(PROC / "nodes.csv", dtype=str)
    ke = pd.read_csv(PROC / "edges.csv", dtype={"source": str, "target": str})
    pn = pd.read_csv(PROC / "province_nodes.csv", dtype=str)
    pe = pd.read_csv(PROC / "province_edges.csv", dtype={"source": str, "target": str})

    # ---------------------------------------------------------------- nodes
    rows = []
    for r in kn.itertuples():
        lon, lat, how, osm = geocode_kab(r, pname[r.id[:2]])
        rows.append(
            {
                "id": r.id,
                "region_name": r.region_name,
                "region_code": r.region_code,
                "region_type": r.region_type,
                "island_group": r.island_group,
                "level": "kabupaten_kota",
                "parent_province": r.id[:2],
                "lon": round(lon, 5),
                "lat": round(lat, 5),
                "coord_source": how,
                "coord_ref": osm,
            }
        )
    gp.CACHE.write_text(json.dumps(gp._cache, ensure_ascii=False), encoding="utf-8")
    for r in pn.itertuples():
        _, lon, lat, _ = CAPITALS[r.id]
        rows.append(
            {
                "id": r.id,
                "region_name": r.region_name,
                "region_code": r.region_code,
                "region_type": r.region_type,
                "island_group": r.island_group,
                "level": "province",
                "parent_province": "",
                "lon": lon,
                "lat": lat,
                "coord_source": "provincial_capital_approx",
                "coord_ref": "",
            }
        )
    N = pd.DataFrame(rows)

    # ---------------------------------------------------------------- edges
    cols = [
        "edge_id",
        "layer",
        "source",
        "target",
        "source_level",
        "target_level",
        "commodity_code",
        "commodity_name",
        "trade_volume",
        "volume_unit",
        "trade_value",
        "value_currency",
        "year",
        "source_type",
        "extraction_confidence",
    ]
    k = ke.assign(layer="kab_trade", source_level="kabupaten_kota", target_level="kabupaten_kota")
    p = pe.assign(layer="province_trade", source_level="province", target_level="province")
    m = pd.DataFrame(
        {
            "edge_id": [f"M{i:04d}" for i in range(1, len(kn) + 1)],
            "layer": "part_of",
            "source": kn.id.values,
            "target": kn.id.str[:2].values,
            "source_level": "kabupaten_kota",
            "target_level": "province",
        }
    )
    E = pd.concat([k, p, m], ignore_index=True)[cols]

    # ---------------------------------------------------------------- roll-up check
    x = ke.assign(ps=ke.source.str[:2], pt=ke.target.str[:2])
    intra = int((x.ps == x.pt).sum())
    inter = x[x.ps != x.pt]
    roll = (
        inter.groupby(["ps", "pt"])
        .agg(
            kab_edges=("edge_id", "count"),
            kab_edge_ids=("edge_id", lambda s: ";".join(s)),
            commodities=("commodity_name", lambda s: ";".join(sorted(set(s)))),
        )
        .reset_index()
    )
    roll = roll.merge(
        pe[["source", "target", "edge_id", "trade_value", "extraction_confidence"]],
        left_on=["ps", "pt"],
        right_on=["source", "target"],
        how="left",
    )
    roll["in_province_layer"] = roll.edge_id.notna()
    roll = roll.rename(
        columns={
            "ps": "source_province",
            "pt": "target_province",
            "edge_id": "province_edge_id",
            "trade_value": "province_value_idr_billion",
            "extraction_confidence": "province_confidence",
        }
    ).drop(columns=["source", "target"])
    roll.insert(1, "source_name", roll.source_province.map(pname))
    roll.insert(3, "target_name", roll.target_province.map(pname))

    # ---------------------------------------------------------------- graph + checks
    G = nx.MultiDiGraph()
    for r in N.itertuples():
        G.add_node(
            r.id,
            label=r.region_name,
            level=r.level,
            island_group=r.island_group,
            parent_province=r.parent_province,
            lon=float(r.lon),
            lat=float(r.lat),
        )
    for r in E.itertuples():
        attrs = {"layer": r.layer, "edge_id": r.edge_id}
        for c in ("commodity_name", "volume_unit", "value_currency", "extraction_confidence"):
            v = getattr(r, c)
            if pd.notna(v):
                attrs[c] = str(v)
        for c in ("trade_volume", "trade_value", "year"):
            v = getattr(r, c)
            if pd.notna(v):
                attrs[c] = float(v)
        G.add_edge(r.source, r.target, key=r.edge_id, **attrs)
    (PROC / "graphs").mkdir(exist_ok=True)
    nx.write_gexf(G, PROC / "graphs" / "multilevel.gexf")
    nx.write_graphml(G, PROC / "graphs" / "multilevel.graphml")
    G2 = nx.read_gexf(PROC / "graphs" / "multilevel.gexf")

    lvl = dict(zip(N.id, N.level))
    checks = [
        ("node ids unique", N.id.is_unique),
        ("every edge endpoint is a node", set(E.source) | set(E.target) <= set(N.id)),
        (
            "kab_trade edges join two kab/kota nodes",
            all(lvl[a] == "kabupaten_kota" == lvl[b] for a, b in zip(k.source, k.target)),
        ),
        (
            "province_trade edges join two province nodes",
            all(lvl[a] == "province" == lvl[b] for a, b in zip(p.source, p.target)),
        ),
        (
            "one part_of edge per kab/kota node",
            m.source.is_unique and len(m) == (N.level == "kabupaten_kota").sum(),
        ),
        (
            "part_of target is the kab/kota's own province",
            all(t == s[:2] for s, t in zip(m.source, m.target)),
        ),
        ("edge count preserved (57 + 183 + memberships)", len(E) == len(ke) + len(pe) + len(kn)),
        ("no weight mixing: kab rows have no trade_value", k.trade_value.isna().all()),
        ("no weight mixing: province rows have no trade_volume", p.trade_volume.isna().all()),
        (
            "GEXF round-trip keeps node and edge counts",
            G2.number_of_nodes() == G.number_of_nodes()
            and G2.number_of_edges() == G.number_of_edges(),
        ),
    ]
    sub = lambda L: G.edge_subgraph(
        [(u, v, kk) for u, v, kk, d in G.edges(keys=True, data=True) if d["layer"] == L]
    )
    gk, gpv = sub("kab_trade"), sub("province_trade")
    stats = {
        "nodes_total": G.number_of_nodes(),
        "kab_nodes": int((N.level == "kabupaten_kota").sum()),
        "province_nodes": int((N.level == "province").sum()),
        "edges_total": G.number_of_edges(),
        "kab_trade_edges": len(k),
        "province_trade_edges": len(p),
        "part_of_edges": len(m),
        "wcc_whole_graph": nx.number_weakly_connected_components(G),
        "wcc_kab_layer": nx.number_weakly_connected_components(gk),
        "wcc_province_layer": nx.number_weakly_connected_components(gpv),
        "kab_edges_intra_province": intra,
        "kab_edges_inter_province": len(inter),
        "rollup_province_pairs": len(roll),
        "rollup_pairs_in_province_layer": int(roll.in_province_layer.sum()),
        "coord_sources": N[N.level == "kabupaten_kota"].coord_source.value_counts().to_dict(),
    }
    failed = [c for c in checks if not c[1]]

    N.to_csv(PROC / "multilevel_nodes.csv", index=False)
    E.to_csv(PROC / "multilevel_edges.csv", index=False)
    roll.to_csv(PROC / "multilevel_rollup_check.csv", index=False)

    meta_p = ROOT / "data" / "metadata.json"
    if meta_p.exists():
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        meta["multilevel_network"] = {
            **stats,
            "layers": ["kab_trade", "province_trade", "part_of"],
            "note": "Two-level graph; weights stay in their own units; compute measures per level.",
        }
        meta_p.write_text(
            json.dumps(meta, indent=1, ensure_ascii=False, default=int), encoding="utf-8"
        )

    lines = [
        "# Two-level trade network (kabupaten/kota + province)",
        "",
        "Built by `scripts/build_multilevel.py` from the kab/kota trade layer and the BPS province layer. "
        "Neither layer is changed; they are joined by `part_of` edges (kab/kota -> its province).",
        "",
        "## Counts",
        "",
        f"* Nodes: **{stats['nodes_total']}** ({stats['kab_nodes']} kabupaten/kota + {stats['province_nodes']} provinces)",
        f"* Edges: **{stats['edges_total']}** ({stats['kab_trade_edges']} kab/kota trade, "
        f"{stats['province_trade_edges']} province trade, {stats['part_of_edges']} part_of)",
        f"* Weakly connected components: whole graph {stats['wcc_whole_graph']}; kab/kota layer alone "
        f"{stats['wcc_kab_layer']}; province layer alone {stats['wcc_province_layer']}",
        f"* Kab/kota coordinates: {', '.join(f'{a}: {b}' for a, b in stats['coord_sources'].items())}",
        "",
        "## Checks",
        "",
        f"{len(checks)} checks, {len(failed)} failed.",
        "",
    ]
    lines += [f"* {'PASS' if ok else 'FAIL'} - {name}" for name, ok in checks]
    lines += [
        "",
        "## Roll-up check (kab/kota evidence vs province layer)",
        "",
        f"{intra} of {len(ke)} kab/kota edges stay inside one province and have no province-level counterpart. "
        f"The other {len(inter)} reduce to {len(roll)} province pairs:",
        "",
        "| Origin province | Destination province | Kab/kota edges | Commodities | In province layer | Province value (Rp bn) |",
        "|---|---|---:|---|---|---:|",
    ]
    for r in roll.itertuples():
        val = f"{r.province_value_idr_billion:,.2f}" if r.in_province_layer else "-"
        lines.append(
            f"| {r.source_name} | {r.target_name} | {r.kab_edges} | {r.commodities} | "
            f"{'Yes (' + str(r.province_confidence) + ')' if r.in_province_layer else 'No (not in either top-3)'} | {val} |"
        )
    lines += [
        "",
        "## How to use it",
        "",
        "* Filter by `layer` (edges) and `level` (nodes). Compute degree, centrality and similar measures "
        "inside one level only.",
        "* `trade_volume` (tonnes, kab/kota layer) and `trade_value` (IDR billion, province layer) are different "
        "units. Never add or compare them directly.",
        "* `part_of` edges carry no weight. They encode the administrative hierarchy for aggregation, "
        "visual grouping and hierarchical layouts.",
    ]
    (REPORTS / "multilevel_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(stats, indent=1, default=int))
    print(f"checks {len(checks)}, failed {len(failed)}")
    for c in failed:
        print("  FAILED", c[0])
    print(roll.to_string())


if __name__ == "__main__":
    main()
