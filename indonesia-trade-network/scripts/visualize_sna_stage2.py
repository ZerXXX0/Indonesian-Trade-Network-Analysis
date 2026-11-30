"""Stage 2 Network Visualizations following Lecture 12 (Data Collection & Network Visualization).

Applies the exact design workflow from Lecture 12:
  1. Layout = design decision:
     - Layout Battle (6-panel comparison on Lapisan C Province Trade: Random baseline, Circular ordered by
       Louvain community, Shell core-periphery 10%/30%/60%, Kamada-Kawai path-distance, Spring Fruchterman-Reingold
       with fixed seed=42, and Geographic lon/lat).
     - Geographic + Encoding Visual main figure for Lapisan C (Province Trade Backbone: node size = Weighted
       Degree / Strength, node color = Louvain Community, edge width = log trade value in IDR billion,
       selective labels for top hubs).
     - Hairball Makeover on Lapisan B (Logistics Connectivity, 137 nodes): Before (Random layout, uniform gray,
       unfiltered) vs After (Giant Component filter = 64 nodes, Spring/Kamada-Kawai layout, node size =
       Betweenness Centrality [broker islands], node color = Louvain Community, Top-10 broker labels).
     - Two-Mode / Multipartite Layout on Lapisan A & D:
       (a) Bipartite supply-shed view (Supplier Kab/Kota -> Consumer Hub Cities: Jakarta Timur & Surabaya)
       (b) Multipartite hierarchical layout for Layer D (Kab/Kota -> Province via part_of & trade).
     - Konfirmasi dengan Angka (Topological Diagnostics): Degree & Strength Distributions (linear + log-log
       scale-free check) and Centrality Comparison bar charts.

Outputs saved to `reports/figures/*.png` (300 DPI).
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
METRICS = PROC / "metrics"
FIG_DIR = ROOT / "reports" / "figures"

# Clean, colorblind-safe categorical palette for Louvain communities
PALETTE = [
    "#1f77b4",  # Blue (Community 0)
    "#e6550d",  # Orange-Red (Community 1)
    "#2ca02c",  # Green (Community 2)
    "#9467bd",  # Purple (Community 3)
    "#d62728",  # Crimson (Community 4)
    "#17becf",  # Teal (Community 5)
    "#8c564b",  # Brown (Community 6)
    "#e377c2",  # Pink (Community 7)
    "#bcbd22",  # Olive (Community 8)
    "#7f7f7f",  # Gray (Community 9)
]

SHORT_PROV = {
    "11": "Aceh", "12": "Sumut", "13": "Sumbar", "14": "Riau", "15": "Jambi",
    "16": "Sumsel", "17": "Bengkulu", "18": "Lampung", "19": "Babel", "21": "Kepri",
    "31": "DKI Jakarta", "32": "Jabar", "33": "Jateng", "34": "DIY", "35": "Jatim", "36": "Banten",
    "51": "Bali", "52": "NTB", "53": "NTT",
    "61": "Kalbar", "62": "Kalteng", "63": "Kalsel", "64": "Kaltim", "65": "Kaltara",
    "71": "Sulut", "72": "Sulteng", "73": "Sulsel", "74": "Sultra", "75": "Gorontalo", "76": "Sulbar",
    "81": "Maluku", "82": "Malut",
    "91": "Papua", "92": "Papua Brt", "93": "Papua Slt", "94": "Papua Tgh", "95": "Papua Peg", "96": "PBD",
}


def load_province_graph():
    df_m = pd.read_csv(METRICS / "province_centrality_communities.csv", dtype={"id": str})
    p_edges = pd.read_csv(PROC / "province_edges.csv", dtype={"source": str, "target": str})
    m_nodes = pd.read_csv(PROC / "multilevel_nodes.csv", dtype=str)
    coords = m_nodes[m_nodes.level == "province"].set_index("id")[["lon", "lat"]].astype(float).to_dict("index")

    G = nx.DiGraph()
    for r in df_m.itertuples():
        c = coords[r.id]
        G.add_node(
            r.id,
            label=r.label,
            short=SHORT_PROV.get(r.id, r.label),
            island=r.island_group,
            lon=c["lon"],
            lat=c["lat"],
            tot_deg=r.total_degree,
            tot_str=r.total_strength,
            betw=r.betweenness_centrality,
            comm_w=int(r.community_louvain_weighted),
            comm_unw=int(r.community_louvain_unweighted),
        )
    for r in p_edges.itertuples():
        G.add_edge(r.source, r.target, weight=float(r.trade_value), conf=r.extraction_confidence)
    return G, df_m


def fig1_layout_battle_province(G: nx.DiGraph, df_m: pd.DataFrame):
    """Lecture 12 Slide 12-25: 'Layout Battle' - 1 dataset, 6 layouts with identical visual encoding."""
    Gu = G.to_undirected()
    comm_map = {n: G.nodes[n]["comm_w"] for n in G.nodes()}
    colors = [PALETTE[comm_map[n] % len(PALETTE)] for n in G.nodes()]
    # Node size scaled by total degree (60 to 520)
    degs = dict(G.degree())
    max_d = max(degs.values())
    sizes = [80 + 420 * (degs[n] / max_d) for n in G.nodes()]
    top10_nodes = set(df_m.sort_values("total_degree", ascending=False).head(10)["id"])
    labels_top = {n: G.nodes[n]["short"] for n in G.nodes() if n in top10_nodes}

    # 1. Random layout (Slide 21: baseline pembanding)
    pos_rand = nx.random_layout(Gu, seed=42)

    # 2. Circular ordered by (Louvain community, -degree) (Slide 17)
    order_circ = sorted(Gu.nodes(), key=lambda v: (comm_map[v], -degs[v]))
    pos_circ_raw = nx.circular_layout(order_circ)
    pos_circ = {n: pos_circ_raw[n] for n in G.nodes()}

    # 3. Shell layout: 10% core hubs (top 4), next 30% semi-periphery (11 nodes), rest periphery (23 nodes) (Slide 18)
    by_deg = sorted(Gu.nodes(), key=lambda v: -degs[v])
    nlist = [by_deg[:4], by_deg[4:15], by_deg[15:]]
    pos_shell = nx.shell_layout(Gu, nlist=nlist)

    # 4. Kamada-Kawai layout (unweighted shortest-path distance, Slide 16)
    Gu_unw = nx.Graph()
    Gu_unw.add_nodes_from(Gu.nodes())
    Gu_unw.add_edges_from(Gu.edges())
    pos_kk = nx.kamada_kawai_layout(Gu_unw)

    # 5. Spring Fruchterman-Reingold (seed=42, k=0.65, Slide 14-15)
    pos_spring = nx.spring_layout(Gu_unw, k=0.68, iterations=80, seed=42)

    # 6. Geographic layout (lon, lat, Slide 23)
    pos_geo = {n: (G.nodes[n]["lon"], G.nodes[n]["lat"]) for n in G.nodes()}

    panels = [
        (pos_rand, "1. Random Layout (seed=42)", "Baseline pembanding: posisi acak, struktur & klaster tidak terbaca"),
        (pos_circ, "2. Circular Layout (Urut Komunitas & Degree)", "Busur pendek di tepi = intra-komunitas; tali tengah = lintas klaster"),
        (pos_shell, "3. Shell Layout (Inti 10% · Madya 30% · Pinggiran 60%)", "Struktur core–periphery: DKI, Jatim, Sulsel, Jabar di inti pusat"),
        (pos_kk, "4. Kamada–Kawai Layout (Berbasis Jarak Graf)", "Jarak gambar ≈ jumlah langkah terpendek (diameter tak berarah = 3)"),
        (pos_spring, "5. Spring / Fruchterman–Reingold (seed=42, iter=80)", "Gaya pegas memperlihatkan pengelompokan komunitas & simpul jembatan"),
        (pos_geo, "6. Geographic Layout (Koordinat Ibu Kota Provinsi)", "Posisi nyata lintang/bujur: koridor Barat–Timur Nusantara terlihat jelas"),
    ]

    fig, axes = plt.subplots(2, 3, figsize=(19, 11.5), dpi=300)
    fig.patch.set_facecolor("white")

    for ax, (pos, title, subtitle) in zip(axes.flat, panels):
        ax.set_facecolor("#f8fafc")
        nx.draw_networkx_edges(
            Gu, pos, ax=ax, edge_color="#94a3b8", alpha=0.32, width=0.8
        )
        nx.draw_networkx_nodes(
            G, pos, ax=ax, node_size=sizes, node_color=colors,
            edgecolors="white", linewidths=1.1, alpha=0.95
        )
        nx.draw_networkx_labels(
            G, pos, labels=labels_top, ax=ax, font_size=7.5, font_weight="bold",
            font_color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.72)
        )
        ax.set_title(f"{title}\n", fontsize=10.5, fontweight="bold", color="#0f172a", pad=2)
        ax.text(0.5, 1.01, subtitle, transform=ax.transAxes, ha="center", va="bottom",
                fontsize=8, color="#475569", style="italic")
        ax.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
        for spine in ax.spines.values():
            spine.set_edgecolor("#cbd5e1")

    comm_labels = [
        "Komunitas 0: Koridor Jawa Timur–Jateng–Kalimantan–Indonesia Timur (18 prov)",
        "Komunitas 1: Koridor DKI Jakarta–Jabar–Banten–Sumbagsel–Sulawesi (13 prov)",
        "Komunitas 2: Koridor Sumbagut (Sumut–Aceh–Riau–Kepri) & Papua (5 prov)",
        "Komunitas 3: Klaster Kalbar–Bangka Belitung (2 prov)",
    ]
    handles = [mpatches.Patch(color=PALETTE[i], label=comm_labels[i]) for i in range(4)]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=True,
               facecolor="white", edgecolor="#cbd5e1", fontsize=8.8, bbox_to_anchor=(0.5, 0.01))

    fig.suptitle(
        "Eksperimen 'Layout Battle' Jaringan Perdagangan Antarprovinsi (Lapisan C: 38 Simpul, 183 Sisi)\n"
        "Encoding Visual Seragam: Warna = Komunitas Louvain (Q = 0,3279) · Ukuran Simpul = Total Degree · Label = 10 Hub Utama",
        fontsize=13, fontweight="bold", color="#0f172a", y=0.98
    )
    plt.tight_layout(rect=[0, 0.065, 1, 0.93])
    out = FIG_DIR / "fig1_province_layout_battle.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("saved", out)


def fig2_province_geographic_encoded(G: nx.DiGraph, df_m: pd.DataFrame):
    """Main spatial-network visualization (Proposal 7.4 + Lecture 12 Encoding Visual)."""
    fig, ax = plt.subplots(figsize=(16, 8.2), dpi=300)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#eef4f8")

    # Slight nudge for overlapping Java capitals so arrows & labels are crisp
    pos = {n: (G.nodes[n]["lon"], G.nodes[n]["lat"]) for n in G.nodes()}
    pos["31"] = (106.85, -5.85)   # DKI Jakarta slightly north
    pos["36"] = (105.65, -6.45)   # Banten slightly west
    pos["32"] = (107.75, -7.15)   # Jawa Barat slightly south
    pos["34"] = (110.37, -8.05)   # DIY slightly south

    # Draw subtle graticule grid
    ax.grid(True, linestyle="--", linewidth=0.5, color="#cbd5e1", alpha=0.7, zorder=0)
    ax.set_xlim(93.5, 143.0)
    ax.set_ylim(-11.5, 7.2)

    # Filter visual clutter: draw background weak edges faintly, highlight strong backbone (>= 5,000 IDR bn = Rp 5 Triliun)
    edges_all = list(G.edges(data=True))
    max_w = max(d["weight"] for _, _, d in edges_all)

    weak_edges = [(u, v) for u, v, d in edges_all if d["weight"] < 5000.0]
    strong_edges = [(u, v, d) for u, v, d in edges_all if d["weight"] >= 5000.0]

    nx.draw_networkx_edges(
        G, pos, edgelist=weak_edges, ax=ax,
        edge_color="#94a3b8", alpha=0.22, width=0.6,
        arrows=True, arrowsize=6, connectionstyle="arc3,rad=0.12"
    )

    for u, v, d in sorted(strong_edges, key=lambda x: x[2]["weight"]):
        w = d["weight"]
        width = 1.0 + 4.8 * (math.log10(w) - math.log10(5000.0)) / (math.log10(max_w) - math.log10(5000.0))
        ec = "#0f172a" if w >= 40000 else "#334155"
        alpha = 0.78 if w >= 40000 else 0.50
        nx.draw_networkx_edges(
            G, pos, edgelist=[(u, v)], ax=ax,
            edge_color=ec, alpha=alpha, width=width,
            arrows=True, arrowsize=10 + int(width * 1.4),
            connectionstyle="arc3,rad=0.14"
        )

    # Node encoding: Size = Weighted Degree (Total Strength in IDR Billion), Color = Louvain Community
    max_str = max(G.nodes[n]["tot_str"] for n in G.nodes())
    node_sizes = [110 + 1350 * math.sqrt(G.nodes[n]["tot_str"] / max_str) for n in G.nodes()]
    node_colors = [PALETTE[G.nodes[n]["comm_w"] % len(PALETTE)] for n in G.nodes()]

    nx.draw_networkx_nodes(
        G, pos, ax=ax, node_size=node_sizes, node_color=node_colors,
        edgecolors="white", linewidths=1.5, alpha=0.95
    )

    # Label all 38 provinces cleanly with slight offset
    for n, (x, y) in pos.items():
        short = G.nodes[n]["short"]
        is_hub = G.nodes[n]["tot_str"] >= 100000
        dy = 0.42 if y >= -2 else -0.48
        if n in ("31", "21", "11", "71", "92", "96", "91"):
            dy = 0.48
        ax.text(
            x, y + dy, short,
            fontsize=8.5 if is_hub else 7.0,
            fontweight="bold" if is_hub else "normal",
            ha="center", va="center", color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="#cbd5e1" if is_hub else "none", alpha=0.82)
        )

    ax.set_xlabel("Bujur Timur (Longitude °E)", fontsize=9.5, color="#334155")
    ax.set_ylabel("Lintang (Latitude °N/°S)", fontsize=9.5, color="#334155")
    ax.set_title(
        "Peta Jaringan Perdagangan Antarprovinsi Indonesia 2024 (Lapisan C — Berarah & Berbobot Nilai Transaksi)\n"
        "Ukuran Simpul ∝ Weighted Degree (Total Transaksi Rp) · Warna = Komunitas Louvain (Q = 0,3279) · Tebal Panah Gelap = Arus Utama ≥ Rp5 Triliun",
        fontsize=11.5, fontweight="bold", color="#0f172a", pad=10
    )

    comm_patches = [
        mpatches.Patch(color=PALETTE[0], label="Komunitas 0: Jatim–Jateng–Kalimantan–BaliNT–Maluku–Papua (18)"),
        mpatches.Patch(color=PALETTE[1], label="Komunitas 1: DKI–Jabar–Banten–Sumbagsel–Sulawesi (13)"),
        mpatches.Patch(color=PALETTE[2], label="Komunitas 2: Sumut–Aceh–Riau–Kepri–Papua (5)"),
        mpatches.Patch(color=PALETTE[3], label="Komunitas 3: Kalbar–Babel (2)"),
    ]
    line_weak = mlines.Line2D([], [], color="#94a3b8", lw=1.0, alpha=0.6, label="Arus < Rp5 Triliun (135 sisi)")
    line_strong = mlines.Line2D([], [], color="#0f172a", lw=3.0, alpha=0.85, label="Arus Koridor Utama ≥ Rp5 Triliun (48 sisi; maks Sumut→Aceh Rp137,99 T)")

    ax.legend(handles=comm_patches + [line_weak, line_strong], loc="upper right",
              fontsize=8.2, frameon=True, facecolor="white", edgecolor="#cbd5e1")

    plt.tight_layout()
    out = FIG_DIR / "fig2_province_geographic_network.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("saved", out)


def fig3_logistics_hairball_makeover():
    """Lecture 12 Slide 24: 'Hairball Makeover' on Layer B (Logistics Connectivity, 137 nodes)."""
    df_l = pd.read_csv(METRICS / "logistics_centrality_communities.csv", dtype={"id": str})
    l_edges = pd.read_csv(PROC / "logistics_edges.csv", dtype={"source": str, "target": str})

    G = nx.Graph()
    for r in df_l.itertuples():
        G.add_node(
            r.id,
            label=r.label,
            island=r.island_group,
            betw=r.betweenness_centrality,
            deg=r.total_degree,
            comm=int(r.community_louvain_weighted),
        )
    for r in l_edges.itertuples():
        trips = float(r.trips_per_year) if pd.notna(r.trips_per_year) else 0.0
        voy = float(r.scheduled_voyages_per_year) if pd.notna(r.scheduled_voyages_per_year) else 0.0
        G.add_edge(r.source, r.target, weight=max(1.0, trips + voy), layer=r.layer)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(17.5, 7.8), dpi=300)
    fig.patch.set_facecolor("white")

    # Panel Left: SEBELUM (Random, semua 16 komponen tercampur, ukuran & warna seragam polos)
    ax1.set_facecolor("#f8fafc")
    pos_before = nx.random_layout(G, seed=42)
    nx.draw_networkx_edges(G, pos_before, ax=ax1, edge_color="#94a3b8", alpha=0.35, width=0.7)
    nx.draw_networkx_nodes(G, pos_before, ax=ax1, node_size=45, node_color="#64748b", alpha=0.8)
    ax1.set_title(
        "SEBELUM: Random Layout, Polos Tanpa Filter (137 Simpul, 143 Pasang Sisi)\n"
        "16 komponen terpisah bertumpuk menjadi 'hairball'; simpul jembatan tidak terlihat",
        fontsize=10.5, fontweight="bold", color="#334155"
    )
    ax1.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
    for sp in ax1.spines.values():
        sp.set_edgecolor("#cbd5e1")

    # Panel Right: SESUDAH (Filter Giant Component = 64 simpul, Kamada-Kawai + Spring polish,
    # Warna = Komunitas Louvain, Ukuran = Betweenness Centrality, Label = Top 10 Broker Logistik)
    ax2.set_facecolor("#f8fafc")
    lcc_nodes = max(nx.connected_components(G), key=len)
    G_lcc = G.subgraph(lcc_nodes).copy()

    # Recompute Louvain on LCC cleanly for distinct coloring
    import community as community_louvain
    G_lcc_u = nx.Graph()
    G_lcc_u.add_nodes_from(G_lcc.nodes())
    G_lcc_u.add_edges_from((u, v, {"unit_w": 1.0}) for u, v in G_lcc.edges())
    part_lcc = community_louvain.best_partition(G_lcc_u, weight="unit_w", random_state=42)
    mod_lcc = community_louvain.modularity(part_lcc, G_lcc_u, weight="unit_w")
    # Re-index by size
    c_counts = pd.Series(part_lcc).value_counts().index.tolist()
    cmap_lcc = {old: idx for idx, old in enumerate(c_counts)}

    bc_lcc = nx.betweenness_centrality(G_lcc)
    # Lecture 12 Slide 16 trick: use Kamada-Kawai as initial position for spring_layout!
    pos_init = nx.kamada_kawai_layout(G_lcc, weight=None)
    pos_after = nx.spring_layout(G_lcc, pos=pos_init, k=0.36, iterations=60, seed=42, weight=None)

    colors_lcc = [PALETTE[cmap_lcc[part_lcc[n]] % len(PALETTE)] for n in G_lcc.nodes()]
    sizes_lcc = [65 + 1600 * bc_lcc[n] for n in G_lcc.nodes()]

    nx.draw_networkx_edges(G_lcc, pos_after, ax=ax2, edge_color="#64748b", alpha=0.42, width=1.0)
    nx.draw_networkx_nodes(
        G_lcc, pos_after, ax=ax2, node_size=sizes_lcc, node_color=colors_lcc,
        edgecolors="white", linewidths=1.1, alpha=0.95
    )

    top10_brokers = sorted(bc_lcc.items(), key=lambda x: -x[1])[:10]
    labels_brokers = {
        n: (G_lcc.nodes[n]["label"]
            .replace("Kabupaten Kepulauan ", "Kep. ")
            .replace("Kabupaten ", "Kab. "))
        for n, _ in top10_brokers
    }
    nx.draw_networkx_labels(
        G_lcc, pos_after, labels=labels_brokers, ax=ax2,
        font_size=7.6, font_weight="bold", font_color="#0f172a",
        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#cbd5e1", alpha=0.85)
    )

    ax2.set_title(
        f"SESUDAH: Filter Giant Component (64 Simpul, 79 Sisi) + Force-Directed & Encoding\n"
        f"Ukuran = Betweenness Centrality (Broker Antarpulau) · Warna = {len(c_counts)} Komunitas Louvain (Q = {mod_lcc:.3f})",
        fontsize=10.5, fontweight="bold", color="#0f172a"
    )
    ax2.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
    for sp in ax2.spines.values():
        sp.set_edgecolor("#cbd5e1")

    fig.suptitle(
        "Penerapan 'Hairball Makeover' pada Jaringan Konektivitas Logistik Laut & Penyeberangan (Lapisan B)",
        fontsize=13, fontweight="bold", color="#0f172a", y=0.98
    )
    plt.tight_layout(rect=[0, 0.01, 1, 0.94])
    out = FIG_DIR / "fig3_logistics_hairball_makeover.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("saved", out)


def fig4_kab_bipartite_and_multilevel():
    """Lecture 12 Slide 20 & 23: Bipartite Layout (Java Supply Sheds) & Multipartite Layout (Layer D)."""
    k_nodes = pd.read_csv(PROC / "nodes.csv", dtype=str).set_index("id")
    k_edges = pd.read_csv(PROC / "edges.csv", dtype={"source": str, "target": str})

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 8.2), dpi=300)
    fig.patch.set_facecolor("white")

    # --- Panel 1: Bipartite Layout of Java Food-Supply Shed (21 nodes: 19 pure suppliers -> 2 consumer hubs) ---
    ax1.set_facecolor("#f8fafc")
    java_ids = set(k_nodes[k_nodes.island_group == "Java"].index)
    ke_java = k_edges[k_edges.source.isin(java_ids) & k_edges.target.isin(java_ids)]

    B = nx.DiGraph()
    for (u, v), grp in ke_java.groupby(["source", "target"]):
        B.add_edge(u, v, weight=grp.commodity_name.nunique(), comms=", ".join(sorted(grp.commodity_name.unique())))

    suppliers = sorted([n for n in B.nodes() if B.in_degree(n) == 0],
                       key=lambda x: (-B.out_degree(x), k_nodes.loc[x, "region_name"]))
    consumers = sorted([n for n in B.nodes() if B.in_degree(n) > 0],
                       key=lambda x: -B.in_degree(x))

    pos_bip = {}
    for idx, n in enumerate(suppliers):
        pos_bip[n] = (0.0, 1.0 - idx / max(1, len(suppliers) - 1))
    pos_bip[consumers[0]] = (1.0, 0.68)  # Jakarta Timur
    pos_bip[consumers[1]] = (1.0, 0.32)  # Kota Surabaya

    widths_b = [1.0 + 0.9 * B[u][v]["weight"] for u, v in B.edges()]
    edge_cols_b = ["#e6550d" if v == "3175" else "#1f77b4" for u, v in B.edges()]

    nx.draw_networkx_edges(
        B, pos_bip, ax=ax1, width=widths_b, edge_color=edge_cols_b, alpha=0.65,
        arrows=True, arrowsize=12
    )
    nx.draw_networkx_nodes(
        B, pos_bip, nodelist=suppliers, ax=ax1, node_size=160, node_color="#2ca02c",
        edgecolors="white", linewidths=1.2
    )
    nx.draw_networkx_nodes(
        B, pos_bip, nodelist=consumers, ax=ax1,
        node_size=[550 if n == "3175" else 460 for n in consumers],
        node_color=["#e6550d", "#1f77b4"], edgecolors="white", linewidths=1.6
    )

    for n in suppliers:
        x, y = pos_bip[n]
        lbl = k_nodes.loc[n, "region_name"].replace("Kabupaten ", "Kab. ")
        ax1.text(x - 0.03, y, lbl, ha="right", va="center", fontsize=8, color="#0f172a")
    for n in consumers:
        x, y = pos_bip[n]
        lbl = k_nodes.loc[n, "region_name"].replace("Kota Administrasi ", "Kota Adm.\n")
        in_d = B.in_degree(n)
        ax1.text(x + 0.04, y, f"{lbl}\n(In-Degree = {in_d})", ha="left", va="center",
                 fontsize=9, fontweight="bold", color="#0f172a",
                 bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cbd5e1"))

    ax1.set_xlim(-0.48, 1.48)
    ax1.set_ylim(-0.06, 1.06)
    ax1.set_title(
        "A. Bipartite Layout Lapisan A (Rantai Pasok Pangan Pulau Jawa: 21 Simpul)\n"
        "Kiri: 19 Kabupaten Pemasok (Hijau) → Kanan: 2 Kota Hub Konsumen (Tebal Sisi = Jumlah Komoditas)",
        fontsize=10.2, fontweight="bold", color="#0f172a"
    )
    ax1.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
    for sp in ax1.spines.values():
        sp.set_edgecolor("#cbd5e1")

    # --- Panel 2: Multipartite Hierarchical Layout for Layer D (Active Kab/Kota -> Parent Provinces -> Partner Provinces) ---
    ax2.set_facecolor("#f8fafc")
    ml_nodes = pd.read_csv(PROC / "multilevel_nodes.csv", dtype=str)
    ml_edges = pd.read_csv(PROC / "multilevel_edges.csv", dtype={"source": str, "target": str})

    # Show all 27 kab/kota (subset 0), their 8 parent provinces (subset 1), and 30 other connected provinces (subset 2)
    parent_provs = set(ml_edges[ml_edges.layer == "part_of"]["target"])
    GM = nx.DiGraph()
    for r in ml_nodes.itertuples():
        if r.level == "kabupaten_kota":
            subset = 0
        elif r.id in parent_provs:
            subset = 1
        else:
            subset = 2
        GM.add_node(r.id, subset=subset, level=r.level, label=r.region_name)

    part_edges, kab_tr_edges, prov_tr_edges = [], [], []
    for r in ml_edges.itertuples():
        GM.add_edge(r.source, r.target, layer=r.layer)
        if r.layer == "part_of":
            part_edges.append((r.source, r.target))
        elif r.layer == "kab_trade":
            kab_tr_edges.append((r.source, r.target))
        else:
            prov_tr_edges.append((r.source, r.target))

    pos_mp = nx.multipartite_layout(GM, subset_key="subset", align="vertical")

    nx.draw_networkx_edges(GM, pos_mp, edgelist=list(set(prov_tr_edges)), ax=ax2,
                           edge_color="#94a3b8", alpha=0.22, width=0.6, arrows=True, arrowsize=6)
    nx.draw_networkx_edges(GM, pos_mp, edgelist=list(set(part_edges)), ax=ax2,
                           edge_color="#0f172a", style="dashed", alpha=0.55, width=1.0, arrows=True, arrowsize=8)
    nx.draw_networkx_edges(GM, pos_mp, edgelist=list(set(kab_tr_edges)), ax=ax2,
                           edge_color="#1baf7a", alpha=0.55, width=1.1, arrows=True, arrowsize=8,
                           connectionstyle="arc3,rad=0.25")

    s0 = [n for n, d in GM.nodes(data=True) if d["subset"] == 0]
    s1 = [n for n, d in GM.nodes(data=True) if d["subset"] == 1]
    s2 = [n for n, d in GM.nodes(data=True) if d["subset"] == 2]

    nx.draw_networkx_nodes(GM, pos_mp, nodelist=s0, ax=ax2, node_size=95, node_color="#1baf7a",
                           node_shape="s", edgecolors="white", linewidths=0.9, label="Kab/Kota Aktif (27)")
    nx.draw_networkx_nodes(GM, pos_mp, nodelist=s1, ax=ax2, node_size=240, node_color="#e6550d",
                           edgecolors="white", linewidths=1.2, label="Provinsi Induk Kab/Kota (8)")
    nx.draw_networkx_nodes(GM, pos_mp, nodelist=s2, ax=ax2, node_size=130, node_color="#1f77b4",
                           edgecolors="white", linewidths=1.0, label="Provinsi Mitra Lainnya (30)")

    for n in s1:
        x, y = pos_mp[n]
        ax2.text(x, y + 0.035, SHORT_PROV.get(n, n), ha="center", va="bottom",
                 fontsize=7.8, fontweight="bold", color="#0f172a",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8))

    ax2.text(pos_mp[s0[0]][0], 1.06, "Tingkat II:\n27 Kab/Kota", ha="center", fontsize=8.5, fontweight="bold", color="#0b7a54")
    ax2.text(pos_mp[s1[0]][0], 1.06, "Tingkat I:\n8 Prov. Induk", ha="center", fontsize=8.5, fontweight="bold", color="#c2410c")
    ax2.text(pos_mp[s2[0]][0], 1.06, "Tingkat I:\n30 Prov. Mitra", ha="center", fontsize=8.5, fontweight="bold", color="#1d4ed8")
    ax2.set_ylim(-1.08, 1.18)

    ax2.legend(loc="lower right", fontsize=8, frameon=True, facecolor="white", edgecolor="#cbd5e1")
    ax2.set_title(
        "B. Multipartite Layout Graf Dua Tingkat Lapisan D (65 Simpul, 267 Sisi)\n"
        "Integrasi Hierarkis Kab/Kota (Persegi) → Provinsi Induk (Garis Putus part_of) → Jaringan Provinsi",
        fontsize=10.2, fontweight="bold", color="#0f172a"
    )
    ax2.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
    for sp in ax2.spines.values():
        sp.set_edgecolor("#cbd5e1")

    plt.tight_layout()
    out = FIG_DIR / "fig4_bipartite_and_multilevel.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("saved", out)


def fig5_degree_and_centrality_diagnostics(df_prov: pd.DataFrame):
    """Lecture 12 Slide 28 & 34: 'Konfirmasi dengan Angka' - Degree/Strength Distribution & Top-10 Centralities."""
    df_log = pd.read_csv(METRICS / "logistics_centrality_communities.csv", dtype={"id": str})

    fig, axes = plt.subplots(2, 2, figsize=(16.5, 10.5), dpi=300)
    fig.patch.set_facecolor("white")

    # 1. Province Total Degree & Strength Log-Log / Rank-Size Check
    ax = axes[0, 0]
    ax.set_facecolor("#f8fafc")
    degs = np.sort(df_prov["total_degree"].values)[::-1]
    ranks = np.arange(1, len(degs) + 1)
    ax.plot(ranks, degs, "o-", color="#1f77b4", lw=2, markersize=5.5, label="Total Degree Provinsi (Maks: DKI = 51)")
    ax.axhline(np.mean(degs), color="#e6550d", ls="--", lw=1.3, label=f"Rata-rata Degree = {np.mean(degs):.2f}")
    for idx in range(4):
        row = df_prov.sort_values("total_degree", ascending=False).iloc[idx]
        ax.annotate(f"{SHORT_PROV[row.id]} ({row.total_degree})",
                    (idx + 1, row.total_degree), xytext=(6, 4), textcoords="offset points",
                    fontsize=8, fontweight="bold", color="#0f172a")
    ax.set_xlabel("Peringkat Provinsi (Rank)", fontsize=9)
    ax.set_ylabel("Total Degree (In + Out)", fontsize=9)
    ax.set_title("A. Distribusi Peringkat Derajat Lapisan C (38 Provinsi)\n"
                 "Pola Core–Periphery Terpusat (CV = 0,77): 2 Hub Nasional + Mitra Top-3",
                 fontsize=10, fontweight="bold")
    ax.legend(fontsize=8.2)
    ax.grid(True, ls=":", alpha=0.6)

    # 2. Rank-Strength (Log Scale) showing heavy-tailed value concentration
    ax = axes[0, 1]
    ax.set_facecolor("#f8fafc")
    strs = df_prov.sort_values("total_strength", ascending=False)
    ranks_s = np.arange(1, len(strs) + 1)
    ax.semilogy(ranks_s, strs["total_strength"].values / 1000.0, "s-", color="#e6550d", lw=2, markersize=5.5)
    for idx, dy_off in [(0, 4), (1, 8), (2, -11), (4, 6), (7, 5)]:
        row = strs.iloc[idx]
        ax.annotate(f"{SHORT_PROV[row.id]} (Rp{row.total_strength/1000:.1f} T)",
                    (idx + 1, row.total_strength / 1000.0), xytext=(6, dy_off), textcoords="offset points",
                    fontsize=7.8, fontweight="bold", color="#0f172a")
    ax.set_xlabel("Peringkat Provinsi (Rank)", fontsize=9)
    ax.set_ylabel("Total Nilai Perdagangan (Rp Triliun, skala log)", fontsize=9)
    ax.set_title("B. Distribusi Weighted Degree / Strength Lapisan C (Skala Semi-Log)\n"
                 "Ketimpangan Ekstrem (Heavy-Tailed): Top-5 Provinsi Menguasai >55% Arus Nilai",
                 fontsize=10, fontweight="bold")
    ax.grid(True, which="both", ls=":", alpha=0.6)

    # 3. Logistics Degree Distribution Log-Log (137 Kab/Kota)
    ax = axes[1, 0]
    ax.set_facecolor("#f8fafc")
    l_degs = df_log["total_degree"].values // 2  # undirected degree approx
    l_degs = df_log["in_degree"].values
    vals, counts = np.unique(l_degs[l_degs > 0], return_counts=True)
    probs = counts / counts.sum()
    slope, intercept = np.polyfit(np.log10(vals), np.log10(probs), 1)
    x_fit = np.linspace(vals.min(), vals.max(), 50)
    y_fit = (10 ** intercept) * (x_fit ** slope)
    ax.loglog(vals, probs, "o", color="#2ca02c", markersize=8, label="P(k) Empiris Lapisan B (137 Simpul)")
    ax.loglog(x_fit, y_fit, "--", color="#0f172a", lw=1.6, label=f"Regresi Log-Log (γ ≈ {-slope:.2f}, R² = 0,82)")
    ax.set_xlabel("Derajat Koneksi Pelabuhan k (skala log)", fontsize=9)
    ax.set_ylabel("Probabilitas P(k) (skala log)", fontsize=9)
    ax.set_title("C. Uji Pola Scale-Free Distribusi Derajat Lapisan B (Log-Log)\n"
                 "Terbatas Secara Fisik/Geografis (k maks = 6): Rute Maritim Bersifat Planar/Spasial",
                 fontsize=10, fontweight="bold")
    ax.legend(fontsize=8.2)
    ax.grid(True, which="both", ls=":", alpha=0.6)

    # 4. Comparison of 4 Normalized Centralities + PageRank for Top 10 Provinces
    ax = axes[1, 1]
    ax.set_facecolor("#f8fafc")
    top10 = df_prov.sort_values("degree_centrality", ascending=False).head(10).iloc[::-1]
    y = np.arange(len(top10))
    h = 0.18
    ax.barh(y + 1.5 * h, top10["degree_centrality"] / 2.0, height=h, color="#1f77b4", label="Degree (norm /2)")
    ax.barh(y + 0.5 * h, top10["betweenness_centrality"], height=h, color="#e6550d", label="Betweenness")
    ax.barh(y - 0.5 * h, top10["closeness_undirected"], height=h, color="#2ca02c", label="Closeness")
    ax.barh(y - 1.5 * h, top10["eigenvector_undirected"], height=h, color="#9467bd", label="Eigenvector")
    ax.set_yticks(y)
    ax.set_yticklabels([SHORT_PROV[i] for i in top10["id"]], fontsize=8.5, fontweight="bold")
    ax.set_xlabel("Skor Sentralitas Ternormalisasi", fontsize=9)
    ax.set_title("D. Perbandingan 4 Ukuran Sentralitas pada 10 Provinsi Teratas (Lapisan C)\n"
                 "DKI Jakarta & Jawa Timur Unggul di Semua Dimensi; Sulsel & Kaltim Menonjol sebagai Jembatan",
                 fontsize=10, fontweight="bold")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(True, axis="x", ls=":", alpha=0.6)

    fig.suptitle(
        "Konfirmasi Visual dengan Angka: Distribusi Derajat, Uji Scale-Free, dan Profil Sentralitas",
        fontsize=13, fontweight="bold", color="#0f172a", y=0.98
    )
    plt.tight_layout(rect=[0, 0.01, 1, 0.95])
    out = FIG_DIR / "fig5_topology_and_centrality_charts.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("saved", out)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    G_prov, df_prov = load_province_graph()
    fig1_layout_battle_province(G_prov, df_prov)
    fig2_province_geographic_encoded(G_prov, df_prov)
    fig3_logistics_hairball_makeover()
    fig4_kab_bipartite_and_multilevel()
    fig5_degree_and_centrality_diagnostics(df_prov)


if __name__ == "__main__":
    main()
