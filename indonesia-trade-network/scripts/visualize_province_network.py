"""Interactive map of the province-level trade network (BPS PAW 2024 layer).

  python scripts/visualize_province_network.py

Reads data/processed/province_nodes.csv, province_edges.csv, province_edges_supplementary.csv,
province_review.csv and the Lampiran 2 purchase totals; writes reports/province_network.html
(self-contained: data embedded, no network access needed except Google Fonts).

Node positions are provincial capitals (approximate WGS84 lon/lat). Jakarta, Banten and Jawa Barat are
nudged apart by a fraction of a degree so their circles do not overlap; this is stated on the page.
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
TEMPLATE = Path(__file__).resolve().parent / "templates" / "province_network.html"
OUT = ROOT / "reports" / "province_network.html"

# code: (short label, capital lon, capital lat, label position)  label position: r l t b bl br
CAPITALS = {
    "11": ("Aceh", 95.32, 5.55, "r"),
    "12": ("Sumut", 98.67, 3.59, "r"),
    "13": ("Sumbar", 100.35, -0.95, "l"),
    "14": ("Riau", 101.45, 0.51, "r"),
    "15": ("Jambi", 103.61, -1.61, "r"),
    "16": ("Sumsel", 104.76, -2.98, "r"),
    "17": ("Bengkulu", 102.26, -3.80, "l"),
    "18": ("Lampung", 105.26, -5.43, "l"),
    "19": ("Babel", 106.11, -2.13, "r"),
    "21": ("Kepri", 104.45, 0.92, "t"),
    "31": ("Jakarta", 106.85, -6.05, "t"),  # nudged north from -6.21
    "32": ("Jabar", 107.75, -7.05, "b"),  # Bandung 107.61,-6.91, nudged
    "33": ("Jateng", 110.42, -6.99, "t"),
    "34": ("DIY", 110.37, -7.80, "b"),
    "35": ("Jatim", 112.75, -7.25, "r"),
    "36": ("Banten", 105.80, -6.40, "l"),  # Serang 106.15,-6.12, nudged
    "51": ("Bali", 115.22, -8.65, "bl"),
    "52": ("NTB", 116.12, -8.58, "br"),
    "53": ("NTT", 123.61, -10.18, "r"),
    "61": ("Kalbar", 109.33, -0.03, "r"),
    "62": ("Kalteng", 113.92, -2.21, "l"),
    "63": ("Kalsel", 114.83, -3.44, "r"),
    "64": ("Kaltim", 117.15, -0.50, "l"),
    "65": ("Kaltara", 117.36, 2.84, "r"),
    "71": ("Sulut", 124.84, 1.47, "r"),
    "72": ("Sulteng", 119.87, -0.90, "r"),
    "73": ("Sulsel", 119.43, -5.15, "b"),
    "74": ("Sultra", 122.51, -3.97, "r"),
    "75": ("Gorontalo", 123.06, 0.54, "b"),
    "76": ("Sulbar", 118.89, -2.68, "l"),
    "81": ("Maluku", 128.18, -3.70, "r"),
    "82": ("Malut", 127.57, 0.73, "r"),
    "91": ("Papua", 140.72, -2.53, "t"),
    "92": ("Papua Barat", 134.06, -0.86, "t"),
    "93": ("Papua Selatan", 140.40, -8.49, "l"),
    "94": ("Papua Tengah", 135.50, -3.37, "b"),
    "95": ("Papua Pegunungan", 138.95, -4.10, "b"),
    "96": ("PBD", 131.25, -0.88, "t"),
}
REGIONS = [  # faint island-group captions (approximate centres)
    {"name": "SUMATRA", "lon": 99.2, "lat": -2.6},
    {"name": "JAVA", "lon": 109.0, "lat": -8.9},
    {"name": "KALIMANTAN", "lon": 113.2, "lat": 1.2},
    {"name": "SULAWESI", "lon": 121.3, "lat": -6.8},
    {"name": "NUSA TENGGARA", "lon": 120.0, "lat": -10.6},
    {"name": "MALUKU", "lon": 129.6, "lat": -6.2},
    {"name": "PAPUA", "lon": 137.6, "lat": -6.4},
]
BPS_TO_KEMENDAGRI = {"91": "92", "92": "96", "94": "91", "95": "93", "96": "94", "97": "95"}


def main():
    nodes = pd.read_csv(PROC / "province_nodes.csv", dtype=str)
    edges = pd.read_csv(PROC / "province_edges.csv", dtype={"source": str, "target": str})
    sup = pd.read_csv(PROC / "province_edges_supplementary.csv")
    review = pd.read_csv(PROC / "province_review.csv")
    raw = json.loads(
        (ROOT / "data" / "raw" / "S21_bps_paw2024" / "paw_top3.json").read_text(encoding="utf-8")
    )
    buy = {
        BPS_TO_KEMENDAGRI.get(k, k): v / 1000.0
        for k, v in raw["_appendix2_purchase_totals_juta_rupiah_by_bps_code"].items()
        if k != "Indonesia"
    }
    reps = pd.read_csv(
        ROOT / "data" / "raw" / "S21_bps_paw2024" / "paw_reports.csv",
        dtype={"source": str, "target": str},
    )

    e = edges.merge(sup, on="edge_id")
    out_edges = []
    for _, r in e.iterrows():
        rr = reps[(reps.source == r.source) & (reps.target == r.target) & reps.suspect.isna()]
        out_edges.append(
            {
                "id": r.edge_id,
                "s": r.source,
                "t": r.target,
                "v": float(r.trade_value),
                "conf": r.extraction_confidence,
                "reported": [{"map": m, "page": int(p)} for m, p in zip(rr["map"], rr.pdf_page)],
            }
        )
    out_nodes = []
    for _, n in nodes.iterrows():
        short, lon, lat, lp = CAPITALS[n.id]
        out_nodes.append(
            {
                "id": n.id,
                "name": n.region_name.replace(
                    "Daerah Khusus Ibukota Jakarta", "DKI Jakarta"
                ).replace("Daerah Istimewa Yogyakarta", "DI Yogyakarta"),
                "short": short,
                "lon": lon,
                "lat": lat,
                "lp": lp,
                "island": n.island_group,
                "buy": round(buy.get(n.id, 0), 3) or None,
            }
        )
    # kabupaten/kota level (from build_multilevel.py outputs, if present)
    knodes, kedges = [], []
    mn_p, me_p = PROC / "multilevel_nodes.csv", PROC / "multilevel_edges.csv"
    if mn_p.exists() and me_p.exists():
        mn = pd.read_csv(mn_p, dtype={"id": str, "parent_province": str})
        me = pd.read_csv(me_p, dtype={"source": str, "target": str})
        for r in mn[mn.level == "kabupaten_kota"].itertuples():
            short = (
                r.region_name.replace("Kota Administrasi ", "")
                .replace("Kabupaten Kepulauan ", "Kep. ")
                .replace("Kabupaten ", "")
            )
            knodes.append(
                {
                    "id": r.id,
                    "name": r.region_name,
                    "short": short,
                    "lon": float(r.lon),
                    "lat": float(r.lat),
                    "prov": r.parent_province,
                    "island": r.island_group,
                }
            )
        kt = me[me.layer == "kab_trade"]
        for (s, t), g in kt.groupby(["source", "target"], sort=True):
            items = [
                {
                    "eid": x.edge_id,
                    "c": x.commodity_name,
                    "y": int(x.year),
                    "conf": x.extraction_confidence,
                    "vol": (float(x.trade_volume) if pd.notna(x.trade_volume) else None),
                    "unit": (x.volume_unit if pd.notna(x.volume_unit) else ""),
                }
                for x in g.itertuples()
            ]
            kedges.append(
                {
                    "id": f"K{len(kedges) + 1:03d}",
                    "s": s,
                    "t": t,
                    "items": items,
                    "conf": "High" if any(i["conf"] == "High" for i in items) else "Medium",
                }
            )
    data = {
        "nodes": out_nodes,
        "edges": out_edges,
        "regions": REGIONS,
        "review": int(len(review)),
        "knodes": knodes,
        "kedges": kedges,
    }
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "/*__DATA__*/null", json.dumps(data, ensure_ascii=False)
    )
    OUT.write_text(html, encoding="utf-8")
    print(
        f"wrote {OUT} ({len(out_nodes)} province nodes, {len(out_edges)} province edges, "
        f"{len(knodes)} kab/kota nodes, {len(kedges)} kab/kota pairs)"
    )


if __name__ == "__main__":
    main()
