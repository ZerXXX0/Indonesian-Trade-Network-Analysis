"""Build and execute notebooks/exploratory_analysis.ipynb so all code outputs, tables,
inline plots, and library versions are saved cleanly inside the notebook.
"""
from pathlib import Path
import base64
import contextlib
import io
import os
import nbformat
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell, new_output

ROOT = Path(__file__).resolve().parents[1]
NB_PATH = ROOT / "notebooks" / "exploratory_analysis.ipynb"

CELLS = [
    new_markdown_cell(
        "# Eksplorasi, Konstruksi, dan Analisis Jejaring Sosial (Tahap 2)\n"
        "## Jaringan Perdagangan dan Konektivitas Logistik Antarwilayah Indonesia (Lapisan A–D)\n\n"
        "Notebook ini mendokumentasikan secara *reproducible* seluruh tahapan **Tahap 2 (Laporan Progres Proyek)**:\n"
        "1. **Pemeriksaan Dataset Mentah & Inventaris Sumber** (`data/raw/`, `source_inventory.csv`, dan kendala pengumpulan).\n"
        "2. **Prapemrosesan, Penyatuan Entitas, Edge List & Adjacency Matrix** (Lapisan A, B, C, dan D).\n"
        "3. **Deskripsi Awal Struktur Jaringan**: jumlah simpul, sisi, *density*, komponen terhubung, *diameter*, *average path length*, *clustering coefficient*, *reciprocity*, dan distribusi derajat (*scale-free check*).\n"
        "4. **Perhitungan Metrik Sentralitas & Komunitas Awal**: *Degree (In/Out), Weighted Degree (Strength), Betweenness, Closeness, Eigenvector, PageRank*, serta deteksi komunitas **Louvain** (*Modularity Q*) dan **Girvan–Newman**.\n"
        "5. **Visualisasi Awal Jaringan dengan NetworkX** mengikuti prinsip **Lecture 12** (*Layout Battle*, *Geographic Layout*, *Hairball Makeover*, *Bipartite & Multipartite Layout*, dan *Encoding Visual*).\n"
        "6. **Versi Pustaka Python** untuk menjamin keterulangan (*reproducibility*)."
    ),
    new_code_cell(
        "import sys, json, math, platform\n"
        "from pathlib import Path\n"
        "import numpy as np\n"
        "import pandas as pd\n"
        "import networkx as nx\n"
        "import scipy\n"
        "import matplotlib\n"
        "import matplotlib.pyplot as plt\n"
        "import community as community_louvain\n\n"
        "pd.set_option('display.max_columns', 20)\n"
        "pd.set_option('display.width', 140)\n\n"
        "ROOT = Path('..').resolve()\n"
        "RAW = ROOT / 'data' / 'raw'\n"
        "PROC = ROOT / 'data' / 'processed'\n"
        "METRICS = PROC / 'metrics'\n"
        "FIG_DIR = ROOT / 'reports' / 'figures'\n\n"
        "print('Python      :', sys.version.split()[0], f'({platform.system()} {platform.release()})')\n"
        "print('pandas      :', pd.__version__)\n"
        "print('numpy       :', np.__version__)\n"
        "print('networkx    :', nx.__version__)\n"
        "print('scipy       :', scipy.__version__)\n"
        "print('matplotlib  :', matplotlib.__version__)\n"
        "print('louvain     :', getattr(community_louvain, '__version__', '0.16 (python-louvain)'))"
    ),
    new_markdown_cell(
        "---\n"
        "## 1. Inventaris Dataset Mentah & Catatan Kendala Pengumpulan\n"
        "Memeriksa catatan pengunduhan berkas mentah (`download_log.csv`), katalog 24 kandidat sumber (`source_inventory.csv`), serta rekapitulasi catatan yang dikarantina ke berkas tinjauan (`extraction_review.csv` dan `province_review.csv`)."
    ),
    new_code_cell(
        "inv = pd.read_csv(PROC / 'source_inventory.csv')\n"
        "dl_log = pd.read_csv(RAW / 'download_log.csv')\n"
        "rev_kab = pd.read_csv(PROC / 'extraction_review.csv')\n"
        "rev_prov = pd.read_csv(PROC / 'province_review.csv')\n\n"
        "print(f'Total sumber ditelusuri : {len(inv)} sumber | Digunakan: {inv.used_in_dataset.str.startswith(\"Yes\").sum()} sumber')\n"
        "print(f'Log unduhan dokumen     : {len(dl_log)} entri di data/raw/download_log.csv')\n"
        "print(f'Catatan tinjauan A & B  : {len(rev_kab)} baris | Tinjauan konflik Provinsi (C): {len(rev_prov)} baris\\n')\n\n"
        "display(inv[['source_id', 'source_name', 'geographic_granularity', 'extraction_method', 'used_in_dataset']])\n"
        "print('\\nRingkasan alasan eksklusi pada extraction_review.csv:')\n"
        "display(rev_kab['exclusion_reason'].value_counts().head(10).to_frame('jumlah_catatan'))"
    ),
    new_markdown_cell(
        "---\n"
        "## 2. Hasil Prapemrosesan: Penyatuan Entitas, Edge List, dan Adjacency Matrix\n"
        "Memuat keempat lapisan jaringan yang telah dinormalisasi terhadap **514 kabupaten/kota & 38 provinsi (Kepmendagri No. 300.2.2-2138 Tahun 2025)** dan kode komoditas **HS 2022**, serta menampilkan potongan **Edge List** dan **Adjacency Matrix**."
    ),
    new_code_cell(
        "ref = pd.read_csv(PROC / 'all_regions_reference.csv', dtype=str)\n"
        "nodes_a = pd.read_csv(PROC / 'nodes.csv', dtype=str)\n"
        "edges_a = pd.read_csv(PROC / 'edges.csv', dtype={'source': str, 'target': str})\n"
        "nodes_b = pd.read_csv(PROC / 'logistics_nodes.csv', dtype=str)\n"
        "edges_b = pd.read_csv(PROC / 'logistics_edges.csv', dtype={'source': str, 'target': str})\n"
        "nodes_c = pd.read_csv(PROC / 'province_nodes.csv', dtype=str)\n"
        "edges_c = pd.read_csv(PROC / 'province_edges.csv', dtype={'source': str, 'target': str})\n"
        "nodes_d = pd.read_csv(PROC / 'multilevel_nodes.csv', dtype=str)\n"
        "edges_d = pd.read_csv(PROC / 'multilevel_edges.csv', dtype={'source': str, 'target': str})\n\n"
        "summary_layers = pd.DataFrame([\n"
        "    {'Lapisan': 'Ref. Kemendagri 2025', 'Simpul': len(ref), 'Baris Sisi': 0, 'Satuan Bobot': '-'},\n"
        "    {'Lapisan': 'A. Perdagangan Kab/Kota', 'Simpul': len(nodes_a), 'Baris Sisi': len(edges_a), 'Satuan Bobot': 'Tonase (7 sisi eksplisit) / Frekuensi komoditas'},\n"
        "    {'Lapisan': 'B. Konektivitas Logistik', 'Simpul': len(nodes_b), 'Baris Sisi': len(edges_b), 'Satuan Bobot': 'Trip penyeberangan / Voyage perintis per tahun'},\n"
        "    {'Lapisan': 'C. Perdagangan Antarprovinsi', 'Simpul': len(nodes_c), 'Baris Sisi': len(edges_c), 'Satuan Bobot': 'Nilai transaksi (Miliar Rupiah, 2024)'},\n"
        "    {'Lapisan': 'D. Graf Dua Tingkat (A+C+part_of)', 'Simpul': len(nodes_d), 'Baris Sisi': len(edges_d), 'Satuan Bobot': 'Multi-lapisan tanpa pencampuran unit'},\n"
        "])\n"
        "display(summary_layers)\n"
        "print(f'Total Kabupaten/Kota unik teridentifikasi pada gabungan Lapisan A U B: {len(set(nodes_a.id) | set(nodes_b.id))} dari 514 kab/kota')"
    ),
    new_code_cell(
        "print('Potongan Edge List Lapisan C (province_edges.csv - 8 arus terbesar):')\n"
        "pname = nodes_c.set_index('id')['region_name'].to_dict()\n"
        "top_c = edges_c.sort_values('trade_value', ascending=False).head(8).copy()\n"
        "top_c['asal'] = top_c['source'].map(pname)\n"
        "top_c['tujuan'] = top_c['target'].map(pname)\n"
        "display(top_c[['edge_id', 'source', 'asal', 'target', 'tujuan', 'trade_value', 'value_currency', 'extraction_confidence']])\n\n"
        "adj_prov = pd.read_csv(METRICS / 'province_adjacency_value_idr_bn.csv', index_col=0)\n"
        "print(f'\\nDimensi Adjacency Matrix Lapisan C: {adj_prov.shape[0]} x {adj_prov.shape[1]} (Potongan 8 provinsi koridor Sumatera-Jawa):')\n"
        "sel = [c for c in adj_prov.columns if c[:2] in ('11','12','14','16','31','32','33','35')]\n"
        "display(adj_prov.loc[sel, sel].round(1))"
    ),
    new_markdown_cell(
        "---\n"
        "## 3. Deskripsi Awal Struktur Jaringan (Simpul, Sisi, Density, Diameter, Clustering, Path Length)\n"
        "Menampilkan ringkasan topologi seluruh lapisan jaringan yang dihitung oleh `scripts/analyze_sna_stage2.py`.\n"
        "* Pada **Lapisan C (Provinsi)**, jaringan terhubung kuat penuh dalam 1 komponen (*WCC = 1, SCC = 1* mencakup seluruh 38 provinsi), dengan *density* berarah `0,1302`, **diameter berarah = 4** (**diameter tak berarah = 3**), rata-rata panjang jalur berarah `2,1615`, *reciprocity* `0,5574`, dan *average clustering coefficient* tinggi sebesar `0,5207` (karakteristik *small-world* dengan inti pusat).\n"
        "* Pada **Lapisan B (Logistik)**, 137 kabupaten/kota terbagi menjadi 16 komponen kepulauan (*Giant Component* = 64 simpul atau 46,72%), *density* `0,0154`, dan **diameter LCC = 18** dengan rata-rata jalur `6,8824` langkah — mencerminkan struktur geografis maritim berantai antarpulau."
    ),
    new_code_cell(
        "df_struct = pd.read_csv(METRICS / 'structural_summary.csv')\n"
        "cols_show = [\n"
        "    'layer', 'nodes', 'edges_raw_rows', 'edges_distinct_pairs', 'density',\n"
        "    'wcc_or_cc_count', 'giant_component_nodes', 'scc_count', 'largest_scc_nodes',\n"
        "    'diameter_lcc_undirected', 'diameter_lscc_directed',\n"
        "    'avg_path_length_lcc_undirected', 'avg_clustering_undirected', 'reciprocity'\n"
        "]\n"
        "display(df_struct[cols_show])"
    ),
    new_markdown_cell(
        "---\n"
        "## 4. Perhitungan Metrik Sentralitas Awal & Deteksi Komunitas (Louvain vs Girvan–Newman)\n"
        "Menampilkan daftar **10 Simpul Teratas (Top-10)** untuk ukuran sentralitas utama (*Degree, Strength/Weighted Degree, Betweenness, Closeness, Eigenvector,* dan *PageRank*) serta partisi komunitas **Louvain** dan **Girvan–Newman**."
    ),
    new_code_cell(
        "df_prov = pd.read_csv(METRICS / 'province_centrality_communities.csv', dtype={'id': str})\n"
        "df_log  = pd.read_csv(METRICS / 'logistics_centrality_communities.csv', dtype={'id': str})\n"
        "df_kab  = pd.read_csv(METRICS / 'kab_trade_centrality_communities.csv', dtype={'id': str})\n"
        "sna_sum = json.loads((METRICS / 'sna_metrics_summary.json').read_text(encoding='utf-8'))\n\n"
        "print('=== TOP 10 PROVINSI (LAPISAN C) BERDASARKAN WEIGHTED DEGREE / TOTAL NILAI TRANSAKSI (MILIAR RP) ===')\n"
        "display(df_prov[['id', 'label', 'island_group', 'in_degree', 'out_degree', 'total_degree',\n"
        "                 'in_strength', 'out_strength', 'total_strength', 'net_balance_out_minus_in']].head(10))\n\n"
        "print('=== TOP 10 PROVINSI (LAPISAN C) BERDASARKAN SENTRALITAS TOPOLOGI & PAGERANK ===')\n"
        "display(df_prov.sort_values('betweenness_centrality', ascending=False)[\n"
        "    ['id', 'label', 'degree_centrality', 'betweenness_centrality', 'betweenness_weighted',\n"
        "     'closeness_undirected', 'eigenvector_undirected', 'pagerank_weighted', 'community_louvain_weighted']\n"
        "].head(10))"
    ),
    new_code_cell(
        "# Tabel Perbandingan Peringkat 1-10 untuk 5 Ukuran Sentralitas pada Lapisan C\n"
        "metrics_cols = [\n"
        "    ('Degree', 'degree_centrality'),\n"
        "    ('Betweenness', 'betweenness_centrality'),\n"
        "    ('Closeness', 'closeness_undirected'),\n"
        "    ('Eigenvector', 'eigenvector_undirected'),\n"
        "    ('PageRank (Weighted)', 'pagerank_weighted'),\n"
        "]\n"
        "rank_table = pd.DataFrame({'Rank': range(1, 11)})\n"
        "for title, col in metrics_cols:\n"
        "    sub = df_prov.sort_values([col, 'total_degree'], ascending=[False, False]).head(10)\n"
        "    rank_table[title] = [f\"{r.label} ({getattr(r, col):.4f})\" for r in sub.itertuples()]\n"
        "print('=== DAFTAR 10 SIMPUL TERATAS TIAP UKURAN SENTRALITAS (LAPISAN C - PROVINSI) ===')\n"
        "display(rank_table)"
    ),
    new_code_cell(
        "print('=== HASIL DETEKSI KOMUNITAS LAPISAN C (LOUVAIN VS GIRVAN-NEWMAN) ===')\n"
        "cp = sna_sum['communities']['province']\n"
        "print(f\"1. Louvain Berbobot Nilai (Rp) : {cp['louvain_weighted_n']} komunitas | Modularity Q = {cp['louvain_weighted_modularity']}\")\n"
        "print(f\"2. Louvain Tak Berbobot        : {cp['louvain_unweighted_n']} komunitas | Modularity Q = {cp['louvain_unweighted_modularity']}\")\n"
        "print(f\"3. Girvan-Newman               : {cp['girvan_newman_n']} komunitas | Modularity Q = {cp['girvan_newman_modularity']}\\n\")\n\n"
        "for cname, cinfo in cp['louvain_weighted_groups'].items():\n"
        "    print(f\"{cname} ({cinfo['size']} provinsi) -> {', '.join(cinfo['members'])}\")\n\n"
        "print('\\n=== TOP 10 BROKER KONEKTIVITAS LOGISTIK MARITIM (LAPISAN B - BETWEENNESS CENTRALITY) ===')\n"
        "display(df_log.sort_values('betweenness_centrality', ascending=False)[\n"
        "    ['id', 'label', 'island_group', 'total_degree', 'betweenness_centrality',\n"
        "     'closeness_undirected', 'eigenvector_undirected', 'pagerank_weighted', 'community_louvain_weighted']\n"
        "].head(10))\n\n"
        "print('\\n=== TOP 10 SIMPUL PERDAGANGAN KOMODITAS KAB/KOTA (LAPISAN A) ===')\n"
        "display(df_kab[['id', 'label', 'island_group', 'in_degree', 'out_degree', 'total_degree',\n"
        "                'total_strength', 'pagerank_weighted', 'community_louvain_weighted']].head(10))"
    ),
    new_markdown_cell(
        "---\n"
        "## 5. Visualisasi Awal Jaringan (Prinsip Lecture 12: Layout, Encoding Visual, & Hairball Makeover)\n"
        "Menampilkan hasil visualisasi NetworkX yang mengimplementasikan:\n"
        "1. **Layout Battle (6 Algoritma Layout)** pada Lapisan C (`random`, `circular` terurut komunitas, `shell` inti–pinggiran, `kamada_kawai`, `spring` dengan `seed=42`, dan `geographic`).\n"
        "2. **Peta Jaringan Geografis Berarah & Berbobot** pada Lapisan C (ukuran = *Weighted Degree*, warna = komunitas Louvain, tebal panah = log nilai transaksi).\n"
        "3. **Hairball Makeover** pada Lapisan B (137 simpul acak vs filter *Giant Component* 64 simpul + ukuran *Betweenness* + warna komunitas Louvain).\n"
        "4. **Bipartite & Multipartite Layout** pada Lapisan A & D.\n"
        "5. **Konfirmasi dengan Angka**: kurva distribusi derajat, skala semi-log kekuatan transaksi, regresi *log-log*, dan perbandingan sentralitas."
    ),
    new_code_cell(
        "from IPython.display import Image, display as ipy_display\n\n"
        "for fname in [\n"
        "    'fig1_province_layout_battle.png',\n"
        "    'fig2_province_geographic_network.png',\n"
        "    'fig3_logistics_hairball_makeover.png',\n"
        "    'fig4_bipartite_and_multilevel.png',\n"
        "    'fig5_topology_and_centrality_charts.png',\n"
        "]:\n"
        "    p = FIG_DIR / fname\n"
        "    print('Menampilkan:', p.relative_to(ROOT))\n"
        "    ipy_display(Image(filename=str(p), width=980))"
    ),
]


def main():
    nb = new_notebook(cells=CELLS)
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb.metadata["language_info"] = {"name": "python", "version": "3.13"}

    old_cwd = os.getcwd()
    os.chdir(NB_PATH.parent)
    try:
        ns: dict = {}

        def custom_display(*objs):
            for obj in objs:
                if isinstance(obj, pd.DataFrame):
                    ns["_cell_outputs"].append(new_output(
                        "execute_result",
                        data={"text/plain": obj.to_string(), "text/html": obj.to_html()},
                        execution_count=ns["_exec_count"],
                    ))
                elif hasattr(obj, "_repr_png_") or obj.__class__.__name__ == "Image":
                    data_bytes = getattr(obj, "data", None)
                    if isinstance(data_bytes, (bytes, bytearray)):
                        b64 = base64.b64encode(data_bytes).decode("ascii")
                        ns["_cell_outputs"].append(new_output(
                            "display_data",
                            data={"image/png": b64, "text/plain": "<IPython.core.display.Image object>"},
                        ))
                else:
                    ns["_cell_outputs"].append(new_output(
                        "display_data",
                        data={"text/plain": repr(obj)},
                    ))

        import pandas as pd
        ns["display"] = custom_display
        exec_count = 0
        for cell in nb.cells:
            if cell.cell_type != "code":
                continue
            exec_count += 1
            cell.execution_count = exec_count
            ns["_exec_count"] = exec_count
            ns["_cell_outputs"] = []
            buf = io.StringIO()
            src = cell.source.replace("from IPython.display import Image, display as ipy_display",
                                      "from IPython.display import Image\nipy_display = display")
            with contextlib.redirect_stdout(buf):
                exec(compile(src, f"<cell-{exec_count}>", "exec"), ns)
            stdout_val = buf.getvalue()
            outputs = []
            if stdout_val:
                outputs.append(new_output("stream", name="stdout", text=stdout_val))
            outputs.extend(ns["_cell_outputs"])
            cell.outputs = outputs
    finally:
        os.chdir(old_cwd)

    nbformat.validate(nb)
    nbformat.write(nb, NB_PATH)
    print("Successfully executed and saved:", NB_PATH)


if __name__ == "__main__":
    main()
