"""Tahap 2: baseline network metrics and figures for layers A, B, C and the two-level graph.

Outputs: reports/stage2/results.json, reports/stage2/*.png, reports/stage2/*_top10.csv
Run: python scripts/stage2_analysis.py
"""

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "stage2"
OUT.mkdir(parents=True, exist_ok=True)
SEED = 42

TEAL, ORANGE, NAVY, GREY = "#1F6F78", "#A0521A", "#13233A", "#9AA3AF"
PALETTE = ["#1F6F78", "#A0521A", "#4C6FA5", "#B8860B", "#7A5C8E", "#5B8C5A", "#C0504D", "#4A5568"]
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def pagerank(G, alpha=0.85, tol=1e-10, maxit=500):
    """Weighted PageRank by power iteration (no scipy needed)."""
    nodes = list(G.nodes())
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    M = np.zeros((n, n))
    for u, v, d in G.edges(data=True):
        M[idx[v], idx[u]] += d.get("weight", 1.0)
    out = M.sum(axis=0)
    dangling = out == 0
    out[dangling] = 1
    M = M / out
    r = np.full(n, 1 / n)
    for _ in range(maxit):
        new = alpha * (M @ r + r[dangling].sum() / n) + (1 - alpha) / n
        if np.abs(new - r).sum() < tol:
            r = new
            break
        r = new
    return dict(zip(nodes, r / r.sum()))


def top10(metric: dict, labels: dict):
    s = sorted(metric.items(), key=lambda kv: -kv[1])[:10]
    return [(labels.get(k, str(k)), float(v)) for k, v in s]


def powerlaw_fit(degs):
    """Discrete power-law MLE (Clauset approx.) with xmin = minimum degree >=1; returns alpha, xmin, n_tail."""
    d = np.array([x for x in degs if x >= 1])
    if len(d) < 10:
        return None
    best = None
    for xmin in sorted(set(d))[:-2]:
        tail = d[d >= xmin]
        if len(tail) < 8:
            continue
        a = 1 + len(tail) / np.sum(np.log(tail / (xmin - 0.5)))
        # KS distance
        xs = np.arange(xmin, tail.max() + 1)
        pdf = xs ** (-a)
        cdf_t = np.cumsum(pdf / pdf.sum())
        emp = np.array([(tail <= x).mean() for x in xs])
        ks = np.abs(cdf_t - emp).max()
        if best is None or ks < best[3]:
            best = (a, int(xmin), len(tail), ks)
    return best


def basic_stats(G_dir, G_und, name):
    comps = list(nx.connected_components(G_und))
    giant = G_und.subgraph(max(comps, key=len))
    res = {
        "layer": name,
        "nodes": G_und.number_of_nodes(),
        "edges_directed_pairs": G_dir.number_of_edges() if G_dir is not None else None,
        "edges_undirected_pairs": G_und.number_of_edges(),
        "density_directed": nx.density(G_dir) if G_dir is not None else None,
        "density_undirected": nx.density(G_und),
        "components": len(comps),
        "giant_nodes": giant.number_of_nodes(),
        "giant_share": giant.number_of_nodes() / G_und.number_of_nodes(),
        "diameter_giant": nx.diameter(giant) if giant.number_of_nodes() > 1 else 0,
        "avg_path_giant": nx.average_shortest_path_length(giant)
        if giant.number_of_nodes() > 1
        else 0,
        "avg_clustering": nx.average_clustering(G_und),
        "transitivity": nx.transitivity(G_und),
        "component_sizes": sorted([len(c) for c in comps], reverse=True)[:8],
    }
    if G_dir is not None:
        res["reciprocity"] = nx.reciprocity(G_dir)
        wcc = nx.number_weakly_connected_components(G_dir)
        scc = nx.number_strongly_connected_components(G_dir)
        res["weak_components"], res["strong_components"] = wcc, scc
    return res


def centralities(G_dir, G_und, labels, weight=None):
    out = {}
    deg = dict(G_und.degree())
    out["degree"] = top10(nx.degree_centrality(G_und), labels)
    out["closeness"] = top10(
        nx.closeness_centrality(G_und), labels
    )  # Wasserman-Faust (disconnected-safe)
    out["betweenness"] = top10(nx.betweenness_centrality(G_und, normalized=True), labels)
    try:
        ev = nx.eigenvector_centrality(G_und, max_iter=2000, tol=1e-8)
    except nx.PowerIterationFailedConvergence:
        ev = nx.eigenvector_centrality_numpy(G_und)
    out["eigenvector"] = top10(ev, labels)
    if G_dir is not None:
        out["pagerank"] = top10(pagerank(G_dir), labels)
        out["in_degree"] = top10(dict(G_dir.in_degree(weight=None)), labels)
        out["out_degree"] = top10(dict(G_dir.out_degree(weight=None)), labels)
        if weight:
            out["in_strength"] = top10(dict(G_dir.in_degree(weight=weight)), labels)
            out["out_strength"] = top10(dict(G_dir.out_degree(weight=weight)), labels)
    return out, deg


def communities(G_und, weight=None, gn=False):
    res = {}
    lv = nx.community.louvain_communities(G_und, weight=weight, seed=SEED, resolution=1.0)
    res["louvain"] = {
        "n": len(lv),
        "modularity": nx.community.modularity(G_und, lv, weight=weight),
        "sizes": sorted([len(c) for c in lv], reverse=True),
    }
    # stability across seeds
    mods = [
        nx.community.modularity(
            G_und, nx.community.louvain_communities(G_und, weight=weight, seed=s), weight=weight
        )
        for s in range(20)
    ]
    res["louvain"]["modularity_seed_mean"] = float(np.mean(mods))
    res["louvain"]["modularity_seed_sd"] = float(np.std(mods))
    res["louvain_sets"] = lv
    if gn:
        best, bestq = None, -1
        for part in nx.community.girvan_newman(G_und):
            q = nx.community.modularity(G_und, part)
            if q > bestq:
                best, bestq = part, q
            if len(part) >= min(20, G_und.number_of_nodes()):
                break
        res["girvan_newman"] = {
            "n": len(best),
            "modularity": bestq,
            "sizes": sorted([len(c) for c in best], reverse=True),
        }
        res["gn_sets"] = best
    return res


def node_color_map(sets):
    m = {}
    for i, c in enumerate(sorted(sets, key=len, reverse=True)):
        for n in c:
            m[n] = PALETTE[i % len(PALETTE)]
    return m


def draw(
    G,
    pos,
    colors,
    sizes,
    title,
    path,
    labels=None,
    edge_w=None,
    directed=True,
    figsize=(8, 6),
    label_top=12,
):
    fig, ax = plt.subplots(figsize=figsize)
    sizes = [x * 0.55 for x in sizes]
    nx.draw_networkx_edges(
        G,
        pos,
        ax=ax,
        edge_color="#B9C0CA",
        width=edge_w if edge_w is not None else 0.8,
        arrows=directed,
        arrowsize=8,
        alpha=0.7,
        node_size=sizes,
        connectionstyle="arc3,rad=0.08" if directed else "arc3",
        arrowstyle="-|>" if directed else "-",
    )
    nx.draw_networkx_nodes(
        G,
        pos,
        ax=ax,
        node_color=[colors[n] for n in G.nodes()],
        node_size=sizes,
        edgecolors="white",
        linewidths=0.6,
    )
    if labels:
        order = sorted(G.nodes(), key=lambda n: -sizes[list(G.nodes()).index(n)])[:label_top]
        nx.draw_networkx_labels(G, pos, {n: labels[n] for n in order}, ax=ax, font_size=6.5)
    ax.set_title(title, loc="left", fontsize=8, fontweight="bold")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def short(name):
    for p in ("Kabupaten ", "Kota Administrasi ", "Kota Adm. ", "Kota "):
        if name.startswith(p):
            return name[len(p) :] if p != "Kota " else name[len(p) :]
    return name


def main():
    results = {}
    # ---------------- Layer A ----------------
    nA = pd.read_csv(PROC / "nodes.csv", dtype=str)
    eA = pd.read_csv(PROC / "edges.csv", dtype=str)
    labA = {r.id: short(r.region_name) for r in nA.itertuples()}
    islA = dict(zip(nA.id, nA.island_group))
    pair = (
        eA.groupby(["source", "target"])
        .agg(n_comm=("commodity_code", "nunique"), n_edges=("edge_id", "count"))
        .reset_index()
    )
    GA = nx.DiGraph()
    GA.add_nodes_from(nA.id)
    for r in pair.itertuples():
        GA.add_edge(r.source, r.target, weight=float(r.n_comm))
    GAu = GA.to_undirected()
    for u, v in GAu.edges():
        GAu[u][v]["weight"] = (GA[u][v]["weight"] if GA.has_edge(u, v) else 0) + (
            GA[v][u]["weight"] if GA.has_edge(v, u) else 0
        )
    statsA = basic_stats(GA, GAu, "A")
    statsA["multigraph_edges"] = int(len(eA))
    statsA["commodities"] = int(eA.commodity_code.nunique())
    cenA, degA = centralities(GA, GAu, labA, weight="weight")
    comA = communities(GAu, weight="weight", gn=True)
    # Louvain vs island group / province: NMI-like check by purity
    prov = {r.id: r.id[:2] for r in nA.itertuples()}
    results["A"] = {
        "stats": statsA,
        "centrality": cenA,
        "louvain": comA["louvain"],
        "girvan_newman": comA["girvan_newman"],
        "degree_hist": dict(pd.Series(list(degA.values())).value_counts().sort_index()),
    }
    results["A"]["louvain_members"] = [
        [labA[n] for n in sorted(c)] for c in sorted(comA["louvain_sets"], key=len, reverse=True)
    ]
    results["A"]["powerlaw"] = None

    # ---------------- Layer B ----------------
    nB = pd.read_csv(PROC / "logistics_nodes.csv", dtype=str)
    eB = pd.read_csv(PROC / "logistics_edges.csv", dtype=str)
    labB = {r.id: short(r.region_name) for r in nB.itertuples()}
    islB = dict(zip(nB.id, nB.island_group))
    eB["w"] = (
        pd.to_numeric(eB.trips_per_year, errors="coerce")
        .fillna(pd.to_numeric(eB.scheduled_voyages_per_year, errors="coerce"))
        .fillna(1.0)
    )
    GB = nx.DiGraph()
    GB.add_nodes_from(nB.id)
    for r in eB.itertuples():
        w = float(r.w)
        if r.directed == "True":
            GB.add_edge(
                r.source,
                r.target,
                weight=w
                + (GB[r.source][r.target]["weight"] if GB.has_edge(r.source, r.target) else 0),
            )
        else:  # ferry: undirected -> both directions
            for a, b in ((r.source, r.target), (r.target, r.source)):
                GB.add_edge(a, b, weight=w + (GB[a][b]["weight"] if GB.has_edge(a, b) else 0))
    GBu = GB.to_undirected()
    for u, v in GBu.edges():
        GBu[u][v]["weight"] = 1.0 + 0 * 1
    statsB = basic_stats(GB, GBu, "B")
    statsB["edge_records"] = int(len(eB))
    cenB, degB = centralities(GB, GBu, labB)
    comB = communities(GBu, weight=None, gn=True if GBu.number_of_nodes() <= 200 else False)

    # island purity of Louvain communities
    def purity(sets, grp):
        tot = sum(max(pd.Series([grp[n] for n in c]).value_counts()) for c in sets)
        return tot / sum(len(c) for c in sets)

    results["B"] = {
        "stats": statsB,
        "centrality": cenB,
        "louvain": comB["louvain"],
        "girvan_newman": comB.get("girvan_newman"),
        "degree_hist": dict(pd.Series(list(degB.values())).value_counts().sort_index()),
        "louvain_island_purity": purity(comB["louvain_sets"], islB),
    }
    results["B"]["powerlaw"] = powerlaw_fit(list(degB.values()))
    results["B"]["louvain_members_top"] = [
        [labB[n] for n in sorted(c)][:8]
        for c in sorted(comB["louvain_sets"], key=len, reverse=True)[:8]
    ]
    results["B"]["cut_vertices"] = len(list(nx.articulation_points(GBu)))
    results["B"]["bridges"] = len(list(nx.bridges(GBu)))

    # ---------------- Layer C ----------------
    nC = pd.read_csv(PROC / "province_nodes.csv", dtype=str)
    eC = pd.read_csv(PROC / "province_edges.csv", dtype=str)
    labC = {
        k: v.replace("Daerah Khusus Ibukota Jakarta", "DKI Jakarta").replace(
            "Daerah Istimewa Yogyakarta", "DI Yogyakarta"
        )
        for k, v in zip(nC.id, nC.region_name)
    }
    islC = dict(zip(nC.id, nC.island_group))
    eC["v"] = pd.to_numeric(eC.trade_value)
    GC = nx.DiGraph()
    GC.add_nodes_from(nC.id)
    for r in eC.itertuples():
        GC.add_edge(r.source, r.target, weight=float(r.v))
    GCu = GC.to_undirected()
    for u, v in GCu.edges():
        GCu[u][v]["weight"] = (GC[u][v]["weight"] if GC.has_edge(u, v) else 0) + (
            GC[v][u]["weight"] if GC.has_edge(v, u) else 0
        )
    statsC = basic_stats(GC, GCu, "C")
    cenC, degC = centralities(GC, GCu, labC, weight="weight")
    comC = communities(GCu, weight="weight", gn=True)
    results["C"] = {
        "stats": statsC,
        "centrality": cenC,
        "louvain": comC["louvain"],
        "girvan_newman": comC["girvan_newman"],
        "degree_hist": dict(pd.Series(list(degC.values())).value_counts().sort_index()),
        "louvain_island_purity": purity(comC["louvain_sets"], islC),
    }
    results["C"]["louvain_members"] = [
        [labC[n] for n in sorted(c)] for c in sorted(comC["louvain_sets"], key=len, reverse=True)
    ]
    results["C"]["powerlaw"] = powerlaw_fit(list(degC.values()))
    # weighted-strength concentration
    str_in = dict(GC.in_degree(weight="weight"))
    tot = sum(str_in.values())
    results["C"]["top3_in_share"] = sum(sorted(str_in.values(), reverse=True)[:3]) / tot
    results["C"]["total_value_idr_bn"] = tot
    # Gini of in-strength
    arr = np.sort(np.array(list(str_in.values())))
    n = len(arr)
    results["C"]["gini_in_strength"] = float(
        (2 * np.arange(1, n + 1) - n - 1).dot(arr) / (n * arr.sum())
    )

    # ---------------- Layer D summary ----------------
    nD = pd.read_csv(PROC / "multilevel_nodes.csv", dtype=str)
    eD = pd.read_csv(PROC / "multilevel_edges.csv", dtype=str)
    GD = nx.Graph()
    GD.add_nodes_from(nD.id)
    GD.add_edges_from(zip(eD.source, eD.target))
    results["D"] = {
        "nodes": GD.number_of_nodes(),
        "edges_records": int(len(eD)),
        "components": nx.number_connected_components(GD),
        "diameter": nx.diameter(GD),
        "layers": eD.layer.value_counts().to_dict(),
    }

    # ---------------- Figures ----------------
    # 1. Degree distributions (log-log CCDF) for A, B, C
    fig, axs = plt.subplots(1, 3, figsize=(10, 3.2))
    for ax, (nm, dd, col) in zip(axs, (("A", degA, TEAL), ("B", degB, ORANGE), ("C", degC, NAVY))):
        d = np.array(sorted(dd.values()))
        d = d[d > 0]
        xs = np.unique(d)
        ccdf = np.array([(d >= x).mean() for x in xs])
        ax.loglog(xs, ccdf, "o-", color=col, ms=4, lw=1)
        ax.set_title(f"Lapisan {nm}", loc="left", fontsize=9, fontweight="bold")
        ax.set_xlabel("derajat k (log)")
        ax.set_ylabel("P(K ≥ k) (log)")
        ax.grid(alpha=0.25, which="both")
        from matplotlib.ticker import NullFormatter, ScalarFormatter

        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.xaxis.set_minor_formatter(NullFormatter())
    fig.tight_layout()
    fig.savefig(OUT / "fig_degree.png", dpi=170)
    plt.close(fig)

    # 2. Layer C geographic map
    coords = {r.id: (float(r.lon), float(r.lat)) for r in nD.itertuples() if pd.notna(r.lon)}
    posC = {n: coords[n] for n in GC.nodes() if n in coords}
    if len(posC) == GC.number_of_nodes():
        sizes = [60 + 1200 * v for v in nx.degree_centrality(GCu).values()]
        sizes = [60 + 2500 * nx.degree_centrality(GCu)[n] for n in GC.nodes()]
        colors = node_color_map(comC["louvain_sets"])
        wts = np.array([GC[u][v]["weight"] for u, v in GC.edges()])
        ew = 0.25 + 2.2 * (np.log10(wts + 1) / np.log10(wts.max() + 1))
        draw(
            GC,
            posC,
            colors,
            sizes,
            "Lapisan C: antarprovinsi 2024 (warna = komunitas Louvain, ukuran = degree)",
            OUT / "fig_network_C.png",
            labels=labC,
            edge_w=list(ew),
            figsize=(6.6, 3.5),
            label_top=7,
        )
    else:
        posC = nx.spring_layout(GCu, seed=SEED, weight="weight")
        draw(
            GC,
            posC,
            node_color_map(comC["louvain_sets"]),
            [60 + 2500 * nx.degree_centrality(GCu)[n] for n in GC.nodes()],
            "Lapisan C",
            OUT / "fig_network_C.png",
            labels=labC,
        )

    # 3. Layer A map
    posA, xoff = {}, 0.0
    for comp in sorted(nx.connected_components(GAu), key=len, reverse=True):
        sub = GAu.subgraph(comp)
        pc = nx.spring_layout(
            sub, seed=SEED, k=2.2 / math.sqrt(len(comp)), iterations=400, scale=1.0
        )
        for n_, (x_, y_) in pc.items():
            posA[n_] = (x_ + xoff, y_)
        xoff += 2.6
    if True:
        sizes = [60 + 1500 * nx.degree_centrality(GAu)[n] for n in GA.nodes()]
        colors = node_color_map(comA["louvain_sets"])
        draw(
            GA,
            posA,
            colors,
            sizes,
            "Lapisan A: komoditas kab/kota (warna = komunitas Louvain, ukuran = degree)",
            OUT / "fig_network_A.png",
            labels=labA,
            edge_w=[0.6 + 0.8 * GA[u][v]["weight"] for u, v in GA.edges()],
            figsize=(6.6, 3.4),
            label_top=10,
        )
        # zoomed Java-only inset-free version for readability
    # 4. Layer B spring layout
    posB = nx.spring_layout(GBu, seed=SEED, k=0.35, iterations=200)
    isl_col = {g: PALETTE[i] for i, g in enumerate(sorted(set(islB.values())))}
    comcol = node_color_map(comB["louvain_sets"])
    draw(
        GB,
        posB,
        comcol,
        [25 + 900 * nx.degree_centrality(GBu)[n] for n in GB.nodes()],
        "Lapisan B: logistik 2023 (warna = komunitas Louvain, ukuran = degree)",
        OUT / "fig_network_B.png",
        labels=labB,
        directed=False,
        figsize=(6.6, 4.0),
        label_top=10,
    )

    # 5. Layer B geographic using node coordinates if gazetteer has them
    gz = ROOT / "data" / "processed" / "interim" / "port_gazetteer.csv"
    results["meta"] = {
        "seed": SEED,
        "networkx": nx.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }

    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, tuple):
            return list(o)
        raise TypeError(type(o))

    (OUT / "results.json").write_text(
        json.dumps(results, default=conv, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    for L in "ABC":
        rows = []
        for metric, lst in results[L]["centrality"].items():
            for rank, (nm, v) in enumerate(lst, 1):
                rows.append({"layer": L, "metric": metric, "rank": rank, "node": nm, "value": v})
        pd.DataFrame(rows).to_csv(OUT / f"layer_{L}_top10.csv", index=False)
    print("ok")


if __name__ == "__main__":
    main()
