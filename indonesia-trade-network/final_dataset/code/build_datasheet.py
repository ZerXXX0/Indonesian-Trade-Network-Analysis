"""Render the final datasheet (Datasheets for Datasets, Gebru et al. 2021; seven sections) as PDF.

Outputs: final_dataset/datasheet.pdf and reports/datasheet.pdf. Numbers come from final_dataset/metadata.json,
final_dataset/analysis/results.json and the data files.
Run: python scripts/build_datasheet.py
"""

import html
import json
import shutil
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "final_dataset"
E = html.escape


def main():
    meta = json.loads((FINAL / "metadata.json").read_text(encoding="utf-8"))
    R = json.loads((FINAL / "analysis" / "results.json").read_text(encoding="utf-8"))
    c = meta["counts"]
    ed = pd.read_csv(FINAL / "edges.csv", dtype=str)
    nd = pd.read_csv(FINAL / "nodes.csv", dtype=str)
    rev = pd.read_csv(FINAL / "review" / "extraction_review.csv", dtype=str)
    prev = pd.read_csv(FINAL / "layers" / "C_province_trade" / "province_review.csv", dtype=str)
    conf = ed[ed.layer == "trade_province"].confidence.value_counts().to_dict()
    confA = ed[ed.layer == "trade_kabkota"].confidence.value_counts().to_dict()
    src_rows = "".join(
        f"<tr><td>{E(s['id'])}</td><td>{E(s['name'])}</td><td>{E(s['publisher'])}</td></tr>"
        for s in meta["sources"]
    )
    isl = nd[nd.level == "kabupaten_kota"].island_group.value_counts().to_dict()
    L = c["edges_by_layer"]
    legs_scr = pd.read_csv(ROOT / "data" / "processed" / "interim" / "logistics_legs_screened.csv")
    legs_n, legs_ex = len(legs_scr), int(legs_scr.exclusion_reason.notna().sum())
    gz = pd.read_csv(ROOT / "data" / "processed" / "interim" / "port_gazetteer.csv")
    ports_n, ports_ok = len(gz), int((gz.port_confidence == "Medium").sum())
    body = f"""
<h1>Datasheet: {E(meta["name"])}</h1>
<p>Version {E(meta["version"])} &middot; {E(meta["date_published"])} &middot; Course: {E(meta["course"])}<br/>
Format follows Gebru et al. (2021), <i>Datasheets for datasets</i>, Communications of the ACM 64(12). Files are described in <i>metadata.json</i> and <i>README.md</i>.</p>

<h2>1. Motivation</h2>
<p><b>For what purpose was the dataset created?</b> To answer, with network analysis, which Indonesian regions act as distribution hubs, whether regions form
trading communities, which nodes and links make interregional supply chains vulnerable, and whether transport connectivity mirrors trade flows
(course domain 9, interregional trade and logistics).</p>
<p><b>Why did this network not exist before?</b> Official data are scattered in documents that are not networks: province-level BPS maps in PDF whose text layer is unreadable,
Ministry of Transport PDF tables, and government news items. The only national kab/kota origin-destination matrix (ATTN Barang, Kemenhub) is not publicly accessible.
Nothing was downloaded as a ready-made network. The dataset was compiled by the course group (Peregrinus Peteradric Putra Crhistopher, Muhammad Ghozy Abdurrahman, Ezra Mangasi Andika Sibuea; Fakultas Informatika, Telkom University) for the course project; no external funder.</p>

<h2>2. Composition</h2>
<p><b>Nodes.</b> {c["nodes"]} administrative regions: {c["nodes_kabupaten_kota"]} kabupaten/kota ({", ".join(f"{k} {v}" for k, v in isl.items())}) and {c["nodes_province"]} provinces,
identified by Kemendagri codes. Attributes: label, level, region type, region code, island group, parent province, longitude, latitude, coordinate source and layer membership flags.</p>
<p><b>Edges.</b> {c["edges_total"]} rows in <i>edges.csv</i>, in six layers identified by the column <i>layer</i>:</p>
<table><tr><th>Layer</th><th>Edges</th><th>Nodes</th><th>Meaning, direction, weight</th><th>Year</th></tr>
<tr><td>trade_kabkota (A)</td><td>{L["trade_kabkota"]}</td><td>{c["nodes_by_layer"]["trade_kabkota"]}</td><td>origin&rarr;destination, one commodity (HS 2022), one year; {c["distinct_directed_pairs_trade_kabkota"]} distinct pairs; weight = 1 record; volume (tonnes) on 7 rows</td><td>2016-2026, mixed</td></tr>
<tr><td>logistics_ferry (B)</td><td>{L["logistics_ferry"]}</td><td rowspan="3">{c["nodes_by_layer"]["logistics"]}</td><td>undirected crossing; weight = trips/year; passengers, vehicles, distance as attributes</td><td>2023</td></tr>
<tr><td>logistics_pioneer (B)</td><td>{L["logistics_pioneer"]}</td><td>directed shipping leg (pioneer routes); weight = scheduled voyages/year (maximum over the decree years, never summed across years)</td><td>2023, 2025</td></tr>
<tr><td>logistics_tollsea (B)</td><td>{L["logistics_tollsea"]}</td><td>directed shipping leg (toll-sea public-service cargo routes); the decree gives no frequency, so weight = number of decreed routes using the leg</td><td>2024</td></tr>
<tr><td>trade_province (C)</td><td>{L["trade_province"]}</td><td>{c["nodes_by_layer"]["trade_province"]}</td><td>seller&rarr;buyer; weight = value in IDR billion (each province's top-3 partners only)</td><td>2024</td></tr>
<tr><td>part_of</td><td>{L["part_of"]}</td><td>&ndash;</td><td>kab/kota&rarr;province membership, derived from the code prefix; weight 1</td><td>&ndash;</td></tr></table>
<p><b>Size versus the course minimum (200 nodes, 500 edges).</b> Together the layers hold {c["nodes"]} nodes and {c["edges_total"]} edges
({c["edges_observed_relations"]} observed relations plus {L["part_of"]} derived hierarchy edges). The combined multilayer graph therefore meets the minimum, but no single observed layer does
(A: 27 nodes/57 edges; B: {c["nodes_by_layer"]["logistics"]}/{L["logistics_ferry"] + L["logistics_pioneer"] + L["logistics_tollsea"]}; C: 38/183), and weights are not comparable across layers, so the total must not be read as one homogeneous network.
Layer B was enlarged in December 2026 with two further Ministry of Transport decrees (pioneer routes TA 2025, toll-sea routes TA 2024); no node was added without a documented source. The size is declared for lecturer confirmation.</p>
<p><b>Missing data.</b> Volume exists on 7 of 57 layer-A edges (other sources give volumes aggregated over origins, kept in <i>edges_supplementary.csv</i> and never split); layer A has no
monetary value; layer C holds only the three largest partners per province in each direction, so it is not a complete matrix; {int((pd.to_numeric(ed.weight) == 0).sum())} ferry
crossings have 0 trips in 2023. {len(rev)} candidate records were excluded and are listed with reasons in <i>review/extraction_review.csv</i> ({len(prev)} more in <i>province_review.csv</i>).
Confidence labels: layer A {E(str(confA))}; layer C {E(str(conf))} (High = the same value is printed by both provinces).</p>
<p><b>Sensitive data.</b> None. Nodes are administrative regions; no person is represented.</p>

<h2>3. Collection process</h2>
<p><b>How and when.</b> Sources were found by web search and a sweep of 51 CKAN open-data portals, then retrieved on 12-15 November 2026 with Python (requests, BeautifulSoup, pdfplumber, PyMuPDF).
Every retrieval is logged with HTTP status and SHA-256 (<i>data/raw/download_log.csv</i>, <i>data/raw/narrative/fetch_log.csv</i>).
Structured data came from an official API (Open Data Surabaya CKAN); PDF tables were parsed with page references kept; official news pages were saved and claims extracted
with an LLM and accepted only if the verbatim excerpt occurs in the saved text; BPS map pages were rendered and the partner boxes transcribed visually (VLM), then cross-checked between the two provinces concerned.</p>
<table><tr><th>ID</th><th>Source</th><th>Publisher</th></tr>{src_rows}</table>
<p><b>Ethics and terms.</b> Only public government information was used; requests were rate-limited (at most one per second to Nominatim) and cached; no CAPTCHA, login, anti-bot challenge, HTTP 403 or TLS failure was bypassed
(BPS provincial sites, BPS SIG and JDIH Barantin were skipped; two Kemendagri PPID decrees whose server certificate chain is incomplete were downloaded manually in a browser by the team in December 2026). No personal data were collected.</p>
<p><b>Time frame.</b> Observation years differ by layer (see table); layer A pools records from 2016, 2021, 2023, 2025 and 2026 and is <b>not</b> a snapshot.</p>

<h2>4. Preprocessing, cleaning and labeling</h2>
<ul>
<li><b>Entity resolution.</b> Names were normalised and matched to the 514-region Kemendagri 2025 reference. Names shared by a kabupaten and a kota (Malang, Kediri, Blitar, Probolinggo, Magelang, Mojokerto, Cirebon) are never guessed and go to review. Places below kab/kota level are mapped to their parent with a written reason
(Pasar Induk Kramat Jati &rarr; Kota Adm. Jakarta Timur; Batulicin &rarr; Kabupaten Tanah Bumbu). Ports were mapped through OpenStreetMap Nominatim and accepted only if the straight-line distance is consistent with the officially stated sailing distance (&le; 1.15&times; + 15 nm); {ports_ok} of {ports_n} port name-context pairs resolved with confidence (OSM county missing for many island ports: the regency is also read from the OSM display name, accepted only if it resolves uniquely inside the known province).</li>
<li><b>Filtering.</b> Production, consumption, stock and planned shipments are not turned into flows. Typos are not guessed ("Bitar"). Five BPS printing errors were separated.</li>
<li><b>Deduplication and weighting.</b> Duplicate reports of the same (origin, destination, commodity, year) were merged; volumes are never summed across reports or divided among origins. Commodities were normalised to HS 2022.
Weights keep their source units and are <b>not comparable across layers</b>.</li>
<li><b>Derived fields.</b> <i>part_of</i> edges and parent province come from the code prefix; coordinates are OSM results (kab/kota seats, provincial capitals, or the mean of mapped port locations, see <i>coord_source</i>).</li>
<li><b>Raw data</b> are kept unchanged in <i>data/raw/</i> of the repository (not in the submission folder); the pipeline <i>code/run_all.py</i> regenerates all tables, and the automated validation checks in <i>scripts/validate.py</i> pass on all layers.</li>
</ul>

<h2>5. Uses</h2>
<p><b>Appropriate:</b> structural, community, robustness and diffusion analysis per layer; comparison of connectivity (B) with trade (C); teaching; a seed list for data requests (ATTN Barang via PPID, quarantine certificates).</p>
<p><b>Inappropriate:</b> estimating national or kab/kota trade volumes; reading layer A hubs as national hubs; treating logistics links as trade; summing or comparing weights across layers; using layer C as a full origin-destination matrix.</p>
<p><b>Known biases and limitations.</b></p>
<ul>
<li>Coverage bias: layer A concentrates on the Jakarta and Surabaya supply sheds and North Sulawesi islands; no layer-A node in Sumatra, Bali-Nusa Tenggara, Maluku or Papua. Regions with open-data portals and active press offices appear more often.</li>
<li>Degree and density of layer C are partly created by the top-3 rule. Community structure is weak and algorithm-dependent (Louvain Q {R["C"]["communities"]["algos"]["Louvain"]["modularity"]:.3f}, Girvan-Newman Q {R["C"]["communities"]["algos"]["Girvan-Newman"]["modularity"]:.3f}).</li>
<li>Layer B includes only legs whose ports were resolved: {legs_ex} of {legs_n} candidate legs were excluded (unresolved or inconsistent ports, intra-region legs), so isolated pieces may be artefacts of missing ports; ferry data cover 2023 only; the toll-sea TA 2025 decree is an image-only scan that was not transcribed.</li>
<li>VLM transcription can err: {conf.get("High", "?")} province edges are confirmed by both parties, {conf.get("Medium", "?")} by one.</li>
<li>Years differ across layers; Kemendagri rather than BPS codes are used.</li></ul>

<h2>6. Distribution</h2>
<p>Files: <i>nodes.csv, edges.csv, metadata.json, datasheet.pdf, notebook.ipynb, README.md</i> plus <i>layers/, graphs/, analysis/, code/</i>. Format: UTF-8 CSV, JSON, GEXF/GraphML. License: {E(meta["license"]["dataset"])}; source documents are public official documents; coordinates &copy; OpenStreetMap contributors (ODbL);
code MIT. No export controls or personal data. Deposit to Zenodo or Mendeley Data (DOI) is planned if the dataset is selected by the lecturer; until then the repository copy is the reference. Citation: see <i>metadata.json</i> (cite_as).</p>

<h2>7. Maintenance</h2>
<p>Maintainers: the project group (contact via the course). Errata and additional records are welcome as issues or via <i>review/extraction_review.csv</i>, which lists exactly which excluded records need manual verification. Planned updates: transcribe the toll-sea TA 2025 decree, recover logistics legs by manual port fixes,
add kab/kota flows if ATTN Barang or quarantine data are obtained, and add later BPS editions as new <i>timestamp</i> values. Versions follow semantic numbering (current {E(meta["version"])}); a changelog will be kept in README. The pipeline and logs let others reproduce or extend every table.</p>
"""
    css = """body{font-family:sans-serif;font-size:9pt} h1{font-size:15pt} h2{font-size:12pt;margin-top:10pt;color:#13233A}
    table{border-collapse:collapse;width:100%} td,th{border:1px solid #999;padding:2px;font-size:7.5pt;text-align:left} li{margin-bottom:2pt}"""
    out = FINAL / "datasheet.pdf"
    story = pymupdf.Story(html=body, user_css=css)
    writer = pymupdf.DocumentWriter(str(out))
    mb = pymupdf.paper_rect("a4")
    where = mb + (42, 42, -42, -42)
    more = True
    while more:
        dev = writer.begin_page(mb)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    shutil.copy(out, ROOT / "reports" / "datasheet.pdf")
    print("pages:", len(pymupdf.open(str(out))), "->", out)


if __name__ == "__main__":
    main()
