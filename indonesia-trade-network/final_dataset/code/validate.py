"""Automated validation + NetworkX network-readiness test.

Writes reports/validation_report.md and exits non-zero if any hard check fails.
"""

import sys
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REPORT = ROOT / "reports" / "validation_report.md"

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
NODE_COLS = ["id", "region_name", "region_code", "region_type", "island_group"]
ISLANDS = {"Sumatra", "Java", "Bali-Nusa Tenggara", "Kalimantan", "Sulawesi", "Maluku", "Papua"}
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    return ok


def island_of(code):
    p = code[:2]
    m = {
        "Sumatra": ["11", "12", "13", "14", "15", "16", "17", "18", "19", "21"],
        "Java": ["31", "32", "33", "34", "35", "36"],
        "Bali-Nusa Tenggara": ["51", "52", "53"],
        "Kalimantan": ["61", "62", "63", "64", "65"],
        "Sulawesi": ["71", "72", "73", "74", "75", "76"],
        "Maluku": ["81", "82"],
        "Papua": ["91", "92", "93", "94", "95", "96"],
    }
    return next((k for k, v in m.items() if p in v), None)


def validate_nodes(n, label, ref):
    check(f"[{label}] exact node columns", list(n.columns) == NODE_COLS, str(list(n.columns)))
    check(f"[{label}] unique node ids", n.id.is_unique, f"{n.id.duplicated().sum()} duplicates")
    check(
        f"[{label}] ids are 4-digit strings (leading zeros preserved)",
        n.id.str.fullmatch(r"\d{4}").all(),
    )
    check(f"[{label}] region_code format PP.KK", n.region_code.str.fullmatch(r"\d{2}\.\d{2}").all())
    check(
        f"[{label}] id == region_code without dot",
        (n.id == n.region_code.str.replace(".", "", regex=False)).all(),
    )
    check(
        f"[{label}] all nodes exist in official reference",
        n.id.isin(ref.id).all(),
        f"{(~n.id.isin(ref.id)).sum()} unknown",
    )
    check(
        f"[{label}] region_type in {{Regency, City}}", n.region_type.isin(["Regency", "City"]).all()
    )
    check(
        f"[{label}] no duplicate names within type",
        not n.duplicated(subset=["region_name", "region_type"]).any(),
    )
    check(
        f"[{label}] island_group valid & consistent with province code",
        all(island_of(c) == g for c, g in zip(n.id, n.island_group))
        and n.island_group.isin(ISLANDS).all(),
    )


def main():
    ref = pd.read_csv(PROC / "all_regions_reference.csv", dtype=str)
    check("[reference] 514 kab/kota", len(ref) == 514, f"{len(ref)} rows")
    check(
        "[reference] 416 regencies + 98 cities",
        (ref.region_type == "Regency").sum() == 416 and (ref.region_type == "City").sum() == 98,
    )
    check("[reference] 38 provinces", ref.province_code.nunique() == 38)
    check("[reference] unique ids", ref.id.is_unique)

    nodes = pd.read_csv(PROC / "nodes.csv", dtype=str)
    edges = pd.read_csv(
        PROC / "edges.csv",
        dtype={"edge_id": str, "source": str, "target": str, "commodity_code": str},
    )
    evid = pd.read_csv(PROC / "edge_evidence.csv", dtype=str)
    validate_nodes(nodes, "trade", ref)

    check("[trade] exact edge columns", list(edges.columns) == EDGE_COLS, str(list(edges.columns)))
    check("[trade] unique edge ids", edges.edge_id.is_unique)
    check(
        "[trade] source & target exist in nodes.csv",
        edges.source.isin(nodes.id).all() and edges.target.isin(nodes.id).all(),
    )
    check(
        "[trade] every node used by an edge", set(nodes.id) == set(edges.source) | set(edges.target)
    )
    check("[trade] no self-loops", (edges.source != edges.target).all())
    check(
        "[trade] years valid (2000-2026)",
        edges.year.between(2000, 2026).all(),
        str(sorted(edges.year.unique())),
    )
    check(
        "[trade] trade_volume numeric where present",
        pd.to_numeric(edges.trade_volume, errors="coerce").notna().sum()
        == edges.trade_volume.notna().sum(),
    )
    check(
        "[trade] trade_value numeric where present",
        pd.to_numeric(edges.trade_value, errors="coerce").notna().sum()
        == edges.trade_value.notna().sum(),
    )
    check(
        "[trade] unit present whenever volume present",
        edges.loc[edges.trade_volume.notna(), "volume_unit"].notna().all(),
    )
    check(
        "[trade] consistent volume unit",
        edges.volume_unit.dropna().nunique() <= 1,
        str(edges.volume_unit.dropna().unique()),
    )
    check(
        "[trade] trade_direction empty or Purchase/Sale",
        edges.trade_direction.astype("object").fillna("").isin(["", "Purchase", "Sale"]).all(),
    )
    check(
        "[trade] source_type documented values",
        edges.source_type.isin(["Table", "Chart", "Map", "Narrative text"]).all(),
    )
    check(
        "[trade] confidence High/Medium only in confirmed set",
        edges.extraction_confidence.isin(["High", "Medium"]).all(),
    )
    check(
        "[trade] commodity codes HS2022 format",
        edges.commodity_code.fillna("").str.fullmatch(r"(HS2022:\d{2}(\d{2}(\.\d{1,2})?)?)?").all(),
    )
    check(
        "[trade] no duplicate (source,target,commodity,year)",
        not edges.duplicated(subset=["source", "target", "commodity_name", "year"]).any(),
    )
    check("[trade] every edge has evidence", set(edges.edge_id) <= set(evid.edge_id))
    check(
        "[trade] every evidence row has URL + excerpt",
        evid.source_url.notna().all() and evid.evidence_excerpt.notna().all(),
    )
    check(
        "[trade] all evidence verified",
        evid.verification_status.isin(["verified_against_api_record", "excerpt_verified"]).all(),
        str(evid.verification_status.value_counts().to_dict()),
    )

    le_path = PROC / "logistics_edges.csv"
    G_log = None
    if le_path.exists():
        ln = pd.read_csv(PROC / "logistics_nodes.csv", dtype=str)
        le = pd.read_csv(le_path, dtype={"source": str, "target": str})
        validate_nodes(ln, "logistics", ref)
        check("[logistics] unique edge ids", le.edge_id.is_unique)
        check(
            "[logistics] endpoints exist",
            le.source.isin(ln.id).all() and le.target.isin(ln.id).all(),
        )
        check("[logistics] no self-loops", (le.source != le.target).all())
        check(
            "[logistics] no duplicate (layer,source,target)",
            not le.duplicated(subset=["layer", "source", "target"]).any(),
        )
        check(
            "[logistics] numeric weights",
            pd.to_numeric(le.vehicles_per_year, errors="coerce").notna().sum()
            == le.vehicles_per_year.notna().sum(),
        )
        check(
            "[logistics] traceable (source_url + pages + refs)",
            le.source_url.notna().all() and le.refs.notna().all(),
        )

    # ---------------- network readiness (NetworkX)
    G = nx.DiGraph()
    for r in nodes.itertuples():
        G.add_node(r.id, label=r.region_name)
    for (s, t), g in edges.groupby(["source", "target"]):
        G.add_edge(
            s,
            t,
            weight=float(pd.to_numeric(g.trade_volume, errors="coerce").fillna(0).sum()),
            n_commodities=g.commodity_name.nunique(),
        )
    check("[networkx] trade graph node count == nodes.csv", G.number_of_nodes() == len(nodes))
    deg = dict(G.degree())
    wdeg = dict(G.degree(weight="weight"))
    wcc = list(nx.weakly_connected_components(G))
    import os
    import tempfile

    tmp = Path(tempfile.gettempdir()) / "trade_test.gexf"
    nx.write_gexf(G, tmp)
    check("[networkx] GEXF round-trip", nx.read_gexf(tmp).number_of_edges() == G.number_of_edges())
    os.remove(tmp)

    lines = [
        "# Validation report",
        "",
        "Generated by `scripts/validate.py`.",
        "",
        "## Automated checks",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    for n_, ok, d in results:
        lines.append(f"| {n_} | {'PASS' if ok else 'FAIL'} | {d} |")
    names = dict(zip(nodes.id, nodes.region_name))
    lines += [
        "",
        "## Network readiness - trade network (NetworkX DiGraph)",
        "",
        f"- Nodes: **{G.number_of_nodes()}**; directed pairs: **{G.number_of_edges()}**; "
        f"commodity-level edges in edges.csv: **{len(edges)}**",
        f"- Weakly connected components: **{len(wcc)}** (sizes: {sorted([len(c) for c in wcc], reverse=True)})",
        f"- Strongly connected components: {nx.number_strongly_connected_components(G)}",
        f"- Density: {nx.density(G):.4f}",
        "",
        "Top nodes by degree (in+out, distinct partners):",
        "",
    ]
    for k, v in sorted(deg.items(), key=lambda x: -x[1])[:10]:
        lines.append(
            f"- {names[k]} ({k}): degree {v}, in {G.in_degree(k)}, out {G.out_degree(k)}, "
            f"volume-weighted degree {wdeg[k]:.1f} t"
        )
    if le_path.exists():
        Gl = nx.Graph()
        for r in ln.itertuples():
            Gl.add_node(r.id)
        for r in le.itertuples():
            Gl.add_edge(r.source, r.target)
        cc = sorted([len(c) for c in nx.connected_components(Gl)], reverse=True)
        names_l = dict(zip(ln.id, ln.region_name))
        lines += [
            "",
            "## Network readiness - logistics network (undirected projection)",
            "",
            f"- Nodes: **{Gl.number_of_nodes()}**; undirected kab-pairs: **{Gl.number_of_edges()}**; "
            f"rows in logistics_edges.csv: **{len(le)}** ({le.layer.value_counts().to_dict()})",
            f"- Connected components: **{len(cc)}**; largest: {cc[0] if cc else 0} nodes; sizes (top 10): {cc[:10]}",
            f"- Density: {nx.density(Gl):.4f}",
            "",
            "Top nodes by degree:",
            "",
        ]
        for k, v in sorted(dict(Gl.degree()).items(), key=lambda x: -x[1])[:10]:
            lines.append(f"- {names_l[k]} ({k}): degree {v}")
    t_ok = len(nodes) >= 200 and len(edges) >= 500
    lines += [
        "",
        "## Assignment thresholds (200 nodes / 500 edges)",
        "",
        f"- Trade network: {len(nodes)} nodes / {len(edges)} edges -> **{'MET' if t_ok else 'NOT MET'}**",
    ]
    if le_path.exists():
        l_ok = len(ln) >= 200 and len(le) >= 500
        lines.append(
            f"- Logistics network (separate, not trade): {len(ln)} nodes / {len(le)} edges -> "
            f"**{'MET' if l_ok else 'NOT MET'}**"
        )
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    fails = [r for r in results if not r[1]]
    print(f"{len(results)} checks, {len(fails)} failed")
    for f in fails:
        print("FAIL:", f[0], f[2])
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
