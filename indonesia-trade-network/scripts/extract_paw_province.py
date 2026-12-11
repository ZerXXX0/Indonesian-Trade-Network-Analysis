"""Province-level interregional trade layer from BPS *Perdagangan Antarwilayah Indonesia 2024* (source S21).

Input : data/raw/S21_bps_paw2024/paw_top3.json  (VLM transcription of the top-3 partner text boxes)
Output: data/processed/province_nodes.csv, province_edges.csv, province_edge_evidence.csv,
        province_review.csv, graphs/province_value_2024.gexf, reports/province_layer_report.md

This is a PROVINCE x PROVINCE network. It is never merged into the kabupaten/kota edges.csv.

Every province chapter reports its top-3 partners for purchases (pembelian: partner -> reporter) and for sales
(penjualan: reporter -> partner). BPS fills the matrix by mirroring, so a flow A -> B can be reported twice:
in A's sales box and in B's purchase box. Confidence:
  High   - reported by both sides with the same value (within rounding)
  Medium - reported by one side only
  Low    - the two sides disagree, or the box is flagged as a suspected publication error -> review file
"""

import json
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "S21_bps_paw2024"
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
SRC_URL = (
    "https://www.bps.go.id/id/publication (Perdagangan Antarwilayah Indonesia 2024, ISSN 2745-6706)"
)
LOCAL = "docs/BPS0000-perdagangan_antar_wilayah_indonesia_2024.pdf"
UNIT = {"triliun": 1000.0, "miliar": 1.0, "juta": 0.001}
NAME_FIX = {
    "DKI Jakarta": "Daerah Khusus Ibukota Jakarta",
    "DI Yogyakarta": "Daerah Istimewa Yogyakarta",
}
BPS_TO_KEMENDAGRI = {
    "91": "92",
    "92": "96",
    "94": "91",
    "95": "93",
    "96": "94",
    "97": "95",
}  # Papua codes
TOL = 0.006  # relative tolerance for "same value" (values are printed with 3-4 significant digits)


def main():
    js = json.loads((RAW / "paw_top3.json").read_text(encoding="utf-8"))
    ref = pd.read_csv(PROC / "all_regions_reference.csv", dtype=str)
    prov = ref.drop_duplicates("province_code")[["province_code", "province_name", "island_group"]]
    code_of = dict(zip(prov.province_name, prov.province_code))

    def code(name):
        return code_of[NAME_FIX.get(name, name)]

    # ---------------------------------------------------------------- reports (one per printed partner)
    reps, checks = [], []
    for m in js["maps"]:
        r = code(m["reporter"])
        vals = []
        for rank, (partner, num, unit) in enumerate(m["partners"], 1):
            p = code(partner)
            v = float(num.replace(",", ".")) * UNIT[unit]
            vals.append(v)
            o, t = (p, r) if m["map"] == "pembelian" else (r, p)
            verb = "pembelian" if m["map"] == "pembelian" else "penjualan"
            reps.append(
                {
                    "report_id": f"P{len(reps) + 1:04d}",
                    "reporter": r,
                    "reporter_name": m["reporter"],
                    "map": m["map"],
                    "rank": rank,
                    "partner": p,
                    "partner_name": partner,
                    "source": o,
                    "target": t,
                    "value_idr_billion": round(v, 6),
                    "printed": f"{partner} ({num} {unit} rupiah)",
                    "pdf_page": m["pdf_page"],
                    "book_page": m["pdf_page"] - 14,
                    "excerpt": (
                        f"[{m['reporter']}, PETA {verb.upper()}] Provinsi yang melakukan transaksi {verb} "
                        f"antarwilayah terbesar yaitu "
                        + ", ".join(f"{a} ({b} {c} rupiah)" for a, b, c in m["partners"])
                    ),
                    "suspect": m.get("suspect", ""),
                    "note": m.get("note", ""),
                }
            )
        checks.append(
            (
                "rank order descending",
                f"{m['reporter']}/{m['map']}",
                all(a >= b for a, b in zip(vals, vals[1:])),
            )
        )
    rep = pd.DataFrame(reps)

    # purchase top-3 must not exceed the province's total purchases (Lampiran 2)
    tot = {
        BPS_TO_KEMENDAGRI.get(k, k): v / 1000.0
        for k, v in js["_appendix2_purchase_totals_juta_rupiah_by_bps_code"].items()
        if k != "Indonesia"
    }
    for r, g in rep[rep["map"] == "pembelian"].groupby("reporter"):
        s = g.value_idr_billion.sum()
        checks.append(
            (
                "top-3 purchases <= Lampiran 2 total",
                f"{r}: {s:,.1f} <= {tot[r]:,.1f} bn",
                s <= tot[r] * 1.001,
            )
        )

    # ---------------------------------------------------------------- merge to directed flows
    edges, ev, review = [], [], []
    for (o, t), g in rep.groupby(["source", "target"], sort=True):
        good = g[g.suspect == ""]
        vals = good.value_idr_billion.tolist()
        sides = set(good["map"])
        if len(good) == 0:
            conf, status, val = "Low", "suspected_publication_error", None
        elif max(vals) - min(vals) > TOL * max(vals):
            conf, status, val = "Low", "mirror_conflict", None
        elif sides == {"pembelian", "penjualan"}:
            conf, status, val = "High", "mirror_consistent", vals[0]
        else:
            conf, status, val = "Medium", "single_side", vals[0]
        if len(good) and len(good) < len(g):
            status += "+suspect_report_ignored"
        eid = f"PV{len(edges) + 1:04d}"
        row = {
            "edge_id": eid,
            "source": o,
            "target": t,
            "commodity_code": "ALL",
            "commodity_name": "All commodities (total interregional trade)",
            "trade_volume": None,
            "volume_unit": None,
            "trade_value": val,
            "value_currency": "IDR billion",
            "year": 2024,
            "trade_direction": "",
            "source_page": "; ".join(
                f"pdf p.{a} (book p.{b})" for a, b in zip(g.pdf_page, g.book_page)
            ),
            "source_type": "Image/visualization (VLM transcription)",
            "extraction_confidence": conf,
            "verification": status,
            "n_reports": len(g),
            "values_reported": "; ".join(
                f"{m}:{v:g}" for m, v in zip(g["map"], g.value_idr_billion)
            ),
        }
        (edges if conf != "Low" else review).append(row)
        for _, x in g.iterrows():
            ev.append(
                {
                    "edge_id": eid,
                    "source_url": SRC_URL,
                    "source_title": "Perdagangan Antarwilayah Indonesia 2024",
                    "publisher": "Badan Pusat Statistik (BPS)",
                    "publication_year": 2025,
                    "observation_year": 2024,
                    "evidence_type": f"official_statistic_top3_partner_{x['map']}",
                    "evidence_excerpt": x.excerpt,
                    "retrieval_date": "user-supplied file " + LOCAL,
                    "verification_status": (
                        "suspected_publication_error" if x.suspect else f"vlm_transcribed;{status}"
                    ),
                }
            )
    E = pd.DataFrame(edges)
    R = pd.DataFrame(review)
    EV = pd.DataFrame(ev)

    # ---------------------------------------------------------------- nodes & graph
    used = sorted(set(E.source) | set(E.target))
    N = prov[prov.province_code.isin(used)].rename(
        columns={"province_code": "id", "province_name": "region_name"}
    )
    N["region_code"] = N["id"]
    N["region_type"] = "Province"
    N = N[["id", "region_name", "region_code", "region_type", "island_group"]]

    G = nx.DiGraph()
    for _, n in N.iterrows():
        G.add_node(n.id, label=n.region_name, island_group=n.island_group)
    for _, e in E.iterrows():
        G.add_edge(
            e.source,
            e.target,
            weight=float(e.trade_value),
            confidence=e.extraction_confidence,
            edge_id=e.edge_id,
        )
    (PROC / "graphs").mkdir(exist_ok=True)
    nx.write_gexf(G, PROC / "graphs" / "province_value_2024.gexf")
    nx.write_graphml(G, PROC / "graphs" / "province_value_2024.graphml")

    cols = [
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
    N.to_csv(PROC / "province_nodes.csv", index=False)
    E[cols].to_csv(PROC / "province_edges.csv", index=False)
    E[["edge_id", "verification", "n_reports", "values_reported"]].to_csv(
        PROC / "province_edges_supplementary.csv", index=False
    )
    EV.to_csv(PROC / "province_edge_evidence.csv", index=False)
    R.to_csv(PROC / "province_review.csv", index=False)
    rep.to_csv(RAW / "paw_reports.csv", index=False)

    # ---------------------------------------------------------------- report
    failed = [c for c in checks if not c[2]]
    wcc = nx.number_weakly_connected_components(G)
    name = dict(zip(prov.province_code, prov.province_name))
    top = E.sort_values("trade_value", ascending=False).head(10)
    lines = [
        "# Province-level trade layer (BPS Perdagangan Antarwilayah 2024)",
        "",
        "Source: BPS, *Perdagangan Antarwilayah Indonesia 2024* (user-supplied PDF). Its text layer is unreadable, "
        "so the rotated top-3 partner boxes on the 76 map pages were transcribed visually (VLM). Transcription: "
        "`data/raw/S21_bps_paw2024/paw_top3.json`; crops: `data/raw/S21_bps_paw2024/crops/`.",
        "",
        "**Granularity: province x province.** The publication contains no kabupaten/kota origin-destination data "
        "(the survey samples 501 kab/kota, but publishes provincial aggregates only), so these edges are NOT in "
        "`edges.csv`.",
        "",
        "## Counts",
        "",
        f"* Printed partner reports: {len(rep)} (38 provinces x 2 maps x top-3; Papua Pegunungan sales lists 2)",
        f"* Accepted directed edges: **{len(E)}** across **{len(N)} provinces** "
        f"(High, mirror-consistent: {(E.extraction_confidence == 'High').sum()}; "
        f"Medium, one side: {(E.extraction_confidence == 'Medium').sum()})",
        f"* Sent to review: {len(R)} ({', '.join(f'{k}: {v}' for k, v in R.verification.value_counts().items()) if len(R) else 'none'})",
        f"* Weakly connected components: {wcc}",
        "",
        "## Checks",
        "",
        f"{len(checks)} checks, {len(failed)} failed.",
        "",
        "* Partners are listed in descending value on every map.",
        "* On every purchase map, the top-3 sum does not exceed the province's total purchases (Lampiran 2).",
        "* Mirror check: a flow printed by both provinces must carry the same value.",
        "",
    ]
    for c in failed:
        lines.append(f"  * FAILED: {c[0]} - {c[1]}")
    lines += [
        "",
        "## Publication issues found",
        "",
        "* Sulawesi Tengah's sales box (pdf p.188) is a copy of Kalimantan Utara's (p.176): same partners "
        "and values. Its reports are ignored unless another province's box confirms them.",
        "* DKI Jakarta's sales box lists Kalimantan Selatan at 60.80 T, but Kalimantan Selatan's purchase box gives "
        "DKI Jakarta 5.22 T. The 60.80 T matches Jawa Tengah's purchases from DKI, so this is probably a wrong "
        "partner name. The conflicting DKI -> Kalimantan Selatan pair is sent to review.",
        "* Lampiran 3 (sales totals) is unusable: the value column is sorted independently of the codes.",
        "* Typos copied as printed: 'Sumaetra', 'triuliun', 'mliar'. Jambi's 'DKI Jakarta (2,377 triliun)' is "
        "kept at face value (2.377 T).",
        "",
        "## Largest flows (IDR billion, 2024)",
        "",
        "| Origin | Destination | Value | Confidence |",
        "|---|---|---:|---|",
    ]
    for _, e in top.iterrows():
        lines.append(
            f"| {name[e.source]} | {name[e.target]} | {e.trade_value:,.2f} | {e.extraction_confidence} |"
        )
    lines += [
        "",
        "## Limitations",
        "",
        "* Only each province's top-3 partners are published as numbers, so the network is a top-k "
        "backbone, not a full matrix. Missing pairs mean 'not in the top 3', not zero trade.",
        "* Values only. Per-partner volumes and per-commodity flows are not published.",
        "* Values were transcribed visually. Two-sided agreement independently confirms "
        f"{(E.extraction_confidence == 'High').sum()} edges; one-sided edges rest on a single reading.",
    ]
    (REPORTS / "province_layer_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    meta_p = ROOT / "data" / "metadata.json"
    if meta_p.exists():
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        meta["province_network"] = {
            "source": "S21 BPS Perdagangan Antarwilayah Indonesia 2024 (VLM transcription of top-3 partner boxes)",
            "nodes": len(N),
            "edges": len(E),
            "by_confidence": E.extraction_confidence.value_counts().to_dict(),
            "review_records": len(R),
            "year": 2024,
            "weight": "trade_value, IDR billion (all commodities)",
            "note": "Province x province top-3 backbone. Not kabupaten/kota; never merged into edges.csv.",
        }
        meta_p.write_text(
            json.dumps(meta, indent=1, ensure_ascii=False, default=int), encoding="utf-8"
        )
    print(
        f"reports {len(rep)} | edges {len(E)} (High {(E.extraction_confidence == 'High').sum()}, "
        f"Medium {(E.extraction_confidence == 'Medium').sum()}) | review {len(R)} | nodes {len(N)} | WCC {wcc}"
    )
    print(f"checks {len(checks)}, failed {len(failed)}")
    for c in failed:
        print("  FAILED", c)
    if len(R):
        print(R[["source", "target", "verification", "values_reported"]].to_string())


if __name__ == "__main__":
    main()
