"""Render reports/datasheet.pdf (Datasheets-for-Datasets style) from final outputs."""
import html
import json
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "datasheet.pdf"


def main():
    meta = json.loads((ROOT / "data" / "metadata.json").read_text(encoding="utf-8"))
    edges = pd.read_csv(PROC / "edges.csv", dtype=str)
    le = pd.read_csv(PROC / "logistics_edges.csv", dtype=str) if (PROC / "logistics_edges.csv").exists() else None
    rv = pd.read_csv(PROC / "extraction_review.csv", dtype=str)
    inv = pd.read_csv(PROC / "source_inventory.csv", dtype=str)
    t = meta["trade_network"]
    l = meta["logistics_network"] or {}
    e = html.escape

    def table(df, cols):
        h = "".join(f"<th>{e(c)}</th>" for c in cols)
        rows = "".join("<tr>" + "".join(f"<td>{e(str(r[c]))}</td>" for c in cols) + "</tr>" for _, r in df.iterrows())
        return f"<table><tr>{h}</tr>{rows}</table>"

    used = inv[inv.used_in_dataset.str.startswith("Yes")][["source_id", "source_name", "publisher"]]
    body = f"""
<h1>Datasheet: Indonesia Kab/Kota Interregional Trade &amp; Logistics Network</h1>
<p><b>Generated:</b> {e(meta['generated'])}</p>
<h2>1. Motivation</h2>
<p>This dataset supports Social Network Analysis of interregional commodity trade between Indonesian kabupaten/kota.
It was built from multiple public, mostly official sources and does not rely on any single precompiled
interregional trade table. Research integrity took priority over size: no edge, volume, value, code or year was inferred
or fabricated.</p>
<h2>2. Composition</h2>
<ul>
<li><b>Reference:</b> {meta['reference_regions']} kab/kota (Kepmendagri 300.2.2-2138/2025).</li>
<li><b>Trade network</b> (nodes.csv / edges.csv): {t['nodes']} nodes, {t['edges_commodity_level']} commodity-level edges
({t['distinct_directed_pairs']} distinct directed pairs); {t['edges_with_volume']} edges carry a volume, {t['edges_with_value']} carry a value.
Observation years: {', '.join(map(str, t['years']))}. Confidence: {e(str(t['confidence']))}.</li>
<li><b>Logistics network</b> (logistics_nodes.csv / logistics_edges.csv): {l.get('nodes', 'n/a')} nodes, {l.get('edges', 'n/a')} edges
{e(str(l.get('by_layer', '')))}. Transport connectivity only, <b>not</b> commodity trade.</li>
<li><b>Review file:</b> {meta['review_records']} excluded or low-confidence records, each with an explicit reason.</li>
</ul>
<h2>3. Collection process</h2>
<p>Stage 1: source discovery (web search + a CKAN sweep of 51 portals). Stage 2-3: API, PDF and HTML scraping with caching and
polite rate limits. Anti-bot challenges, HTTP 403 responses and TLS failures were not bypassed. Narrative claims were extracted by an LLM and accepted only
if the verbatim excerpt is found in the saved page text. Ports were mapped to kab/kota via OpenStreetMap
Nominatim, and every mapping was validated against officially stated sailing distances.</p>
<h3>Sources used</h3>
{table(used, ['source_id', 'source_name', 'publisher'])}
<h2>4. Preprocessing</h2>
<ul><li>Region names resolved to Kemendagri codes. Bare names matching both a Kabupaten and a Kota (e.g. Malang, Kediri,
Blitar, Probolinggo, Magelang, Mojokerto) are <b>not guessed</b> and go to review.</li>
<li>Commodities normalised to HS 2022 codes (chapter level where generic).</li>
<li>Duplicate reports of the same (origin, destination, commodity, year) were merged; volumes are never summed across reports.
Aggregate volumes covering several origins are not split per edge.</li></ul>
<h2>5. Known limitations</h2>
<ul>
<li>Trade coverage is concentrated on flows into Kota Surabaya (2021) and Pasar Induk Kramat Jati, Jakarta Timur (2023-2025),
plus two shipments in Sulawesi/Kalimantan. It is not representative of national trade.</li>
<li>The 200-node / 500-edge assignment target is <b>not met</b> by the trade network. The logistics network is larger but is a different
phenomenon (connectivity, not trade) and must not be reported as trade.</li>
<li>Kemendagri codes are used; BPS-native codes could not be retrieved automatically.</li>
<li>Logistics port locations come from OSM. Ports whose legs are inconsistent with official distances are excluded.</li>
</ul>
<h2>6. Uses</h2><p>Appropriate: SNA of the documented subnetworks; logistics connectivity analysis; a seed for further
data requests. Inappropriate: national trade-volume estimates; treating logistics links as trade.</p>
<h2>7. Distribution &amp; maintenance</h2><p>All scripts are in <i>scripts/</i>; re-running the pipeline reproduces every file from <i>data/raw/</i>.
Sources are cited per edge in edge_evidence.csv and per logistics edge (PDF page + reference).</p>
"""
    css = """body{font-family:sans-serif;font-size:9pt} h1{font-size:15pt} h2{font-size:12pt;margin-top:8pt}
    h3{font-size:10pt} table{border-collapse:collapse} td,th{border:1px solid #999;padding:2px;font-size:7.5pt}"""
    story = pymupdf.Story(html=body, user_css=css)
    writer = pymupdf.DocumentWriter(str(OUT))
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (40, 40, -40, -40)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
