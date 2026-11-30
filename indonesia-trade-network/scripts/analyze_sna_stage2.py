"""Stage 2 Social Network Analysis (SNA) metrics, adjacency matrices, and community detection.

Computes for Layer C (Province Trade, primary SNA focus), Layer B (Logistics Connectivity),
Layer A (Kab/Kota Commodity Trade), and Layer D (Two-level Hierarchy):
  1. Adjacency matrices (weighted & unweighted) exported to data/processed/metrics/
  2. Structural baseline metrics: nodes, edges, density, connected components (WCC/SCC),
     giant component size, diameter (directed SCC & undirected LCC), average path length,
     average clustering coefficient, reciprocity, and degree distribution power-law diagnostics.
  3. Centrality measures: In-Degree, Out-Degree, Total Degree, Weighted In/Out/Total Strength,
     Betweenness Centrality (unweighted & inverse-weight distance), Closeness Centrality,
     Eigenvector Centrality, and PageRank (unweighted & weighted) + Top-10 tables.
  4. Community detection: Louvain method (python-louvain + NetworkX Louvain) with Modularity Q,
     and Girvan-Newman hierarchical comparison with Modularity Q.

Outputs:
  data/processed/metrics/structural_summary.csv
  data/processed/metrics/province_adjacency_value_idr_bn.csv
  data/processed/metrics/province_adjacency_binary.csv
  data/processed/metrics/kab_trade_adjacency_commodities.csv
  data/processed/metrics/province_centrality_communities.csv
  data/processed/metrics/logistics_centrality_communities.csv
  data/processed/metrics/kab_trade_centrality_communities.csv
  data/processed/metrics/sna_metrics_summary.json
  data/processed/graphs/province_sna_annotated.gexf
  data/processed/graphs/logistics_sna_annotated.gexf
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import community as community_louvain  # python-louvain
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
METRICS_DIR = PROC / "metrics"
GRAPHS_DIR = PROC / "graphs"


def build_graphs():
    # --- Layer C: Province Trade (Directed, Weighted in IDR billion) ---
    p_nodes = pd.read_csv(PROC / "province_nodes.csv", dtype=str)
    p_edges = pd.read_csv(PROC / "province_edges.csv", dtype={"source": str, "target": str})
    m_nodes = pd.read_csv(PROC / "multilevel_nodes.csv", dtype=str)
    prov_coords = m_nodes[m_nodes.level == "province"].set_index("id")[["lon", "lat"]].astype(float).to_dict("index")

    G_prov = nx.DiGraph()
    for r in p_nodes.itertuples():
        c = prov_coords.get(r.id, {"lon": 0.0, "lat": 0.0})
        short_name = (r.region_name
                      .replace("Daerah Khusus Ibukota Jakarta", "DKI Jakarta")
                      .replace("Daerah Istimewa Yogyakarta", "DI Yogyakarta"))
        G_prov.add_node(
            r.id,
            label=short_name,
            region_name=r.region_name,
            island_group=r.island_group,
            lon=float(c["lon"]),
            lat=float(c["lat"]),
        )
    for r in p_edges.itertuples():
        w = float(r.trade_value)
        # Inverse weight as distance for shortest-path centrality (stronger trade = closer economic proximity)
        dist = 1.0 / math.log1p(w) if w > 0 else 1.0
        G_prov.add_edge(
            r.source,
            r.target,
            weight=w,
            distance=dist,
            confidence=str(r.extraction_confidence),
            edge_id=str(r.edge_id),
        )

    # --- Layer B: Logistics Connectivity ---
    l_nodes = pd.read_csv(PROC / "logistics_nodes.csv", dtype=str)
    l_edges = pd.read_csv(PROC / "logistics_edges.csv", dtype={"source": str, "target": str})

    # Directed representation (ferry = bidirectional, pioneer = directed leg)
    G_log_dir = nx.DiGraph()
    G_log_und = nx.Graph()
    for r in l_nodes.itertuples():
        G_log_dir.add_node(r.id, label=r.region_name, region_name=r.region_name,
                           region_type=r.region_type, island_group=r.island_group)
        G_log_und.add_node(r.id, label=r.region_name, region_name=r.region_name,
                           region_type=r.region_type, island_group=r.island_group)

    for r in l_edges.itertuples():
        trips = float(r.trips_per_year) if pd.notna(r.trips_per_year) else 0.0
        voyages = float(r.scheduled_voyages_per_year) if pd.notna(r.scheduled_voyages_per_year) else 0.0
        vehicles = float(r.vehicles_per_year) if pd.notna(r.vehicles_per_year) else 0.0
        freq = trips + voyages  # combined annual service frequency (trips/voyages per year)
        freq_w = freq if freq > 0 else 1.0

        pairs = [(r.source, r.target)] if bool(r.directed) else [(r.source, r.target), (r.target, r.source)]
        for u, v in pairs:
            if G_log_dir.has_edge(u, v):
                G_log_dir[u][v]["weight"] += freq_w
                G_log_dir[u][v]["vehicles"] += vehicles
                G_log_dir[u][v]["n_links"] += 1
            else:
                G_log_dir.add_edge(u, v, weight=freq_w, vehicles=vehicles, n_links=1, layer=str(r.layer))

        if G_log_und.has_edge(r.source, r.target):
            G_log_und[r.source][r.target]["weight"] += freq_w
            G_log_und[r.source][r.target]["vehicles"] += vehicles
            G_log_und[r.source][r.target]["n_links"] += 1
        else:
            G_log_und.add_edge(r.source, r.target, weight=freq_w, vehicles=vehicles, n_links=1, layer=str(r.layer))

    # --- Layer A: Kab/Kota Commodity Trade ---
    k_nodes = pd.read_csv(PROC / "nodes.csv", dtype=str)
    k_edges = pd.read_csv(PROC / "edges.csv", dtype={"source": str, "target": str})
    kab_coords = m_nodes[m_nodes.level == "kabupaten_kota"].set_index("id")[["lon", "lat"]].astype(float).to_dict("index")

    G_kab_multi = nx.MultiDiGraph()
    G_kab = nx.DiGraph()
    for r in k_nodes.itertuples():
        c = kab_coords.get(r.id, {"lon": 0.0, "lat": 0.0})
        G_kab_multi.add_node(r.id, label=r.region_name, region_name=r.region_name,
                             region_type=r.region_type, island_group=r.island_group,
                             lon=float(c["lon"]), lat=float(c["lat"]))
        G_kab.add_node(r.id, label=r.region_name, region_name=r.region_name,
                       region_type=r.region_type, island_group=r.island_group,
                       lon=float(c["lon"]), lat=float(c["lat"]))

    for r in k_edges.itertuples():
        vol = float(r.trade_volume) if pd.notna(r.trade_volume) else 0.0
        G_kab_multi.add_edge(r.source, r.target, key=r.edge_id, commodity=r.commodity_name,
                             year=int(r.year), volume=vol)

    for (u, v), grp in k_edges.groupby(["source", "target"]):
        vols = pd.to_numeric(grp.trade_volume, errors="coerce")
        G_kab.add_edge(
            u,
            v,
            weight=float(grp.commodity_name.nunique()),  # number of distinct commodities traded
            n_records=int(len(grp)),
            volume_tonnes=float(vols.sum()) if vols.notna().any() else 0.0,
            commodities="; ".join(sorted(grp.commodity_name.unique())),
        )

    # --- Layer D: Two-level Multilevel Graph ---
    ml_edges = pd.read_csv(PROC / "multilevel_edges.csv", dtype={"source": str, "target": str})
    G_ml = nx.MultiDiGraph()
    for r in m_nodes.itertuples():
        G_ml.add_node(r.id, label=r.region_name, level=r.level, island_group=r.island_group,
                      lon=float(r.lon), lat=float(r.lat))
    for r in ml_edges.itertuples():
        G_ml.add_edge(r.source, r.target, key=r.edge_id, layer=r.layer)

    return {
        "prov": G_prov,
        "log_dir": G_log_dir,
        "log_und": G_log_und,
        "kab": G_kab,
        "kab_multi": G_kab_multi,
        "multilevel": G_ml,
    }


def structural_metrics(G, name: str, raw_edge_rows: int | None = None) -> dict:
    is_dir = G.is_directed()
    is_multi = G.is_multigraph()

    # Collapse multigraph to simple graph for topological distance/clustering
    if is_multi:
        Gs = nx.DiGraph() if is_dir else nx.Graph()
        Gs.add_nodes_from(G.nodes(data=True))
        for u, v in G.edges():
            Gs.add_edge(u, v)
    else:
        Gs = G

    Gu = Gs.to_undirected()
    n = Gs.number_of_nodes()
    m_simple = Gs.number_of_edges()
    m_total = raw_edge_rows if raw_edge_rows is not None else G.number_of_edges()
    density = nx.density(Gs)

    if is_dir:
        wccs = sorted(nx.weakly_connected_components(Gs), key=len, reverse=True)
        sccs = sorted(nx.strongly_connected_components(Gs), key=len, reverse=True)
        n_comp = len(wccs)
        lcc_nodes = wccs[0] if wccs else set()
        lscc_nodes = sccs[0] if sccs else set()
        n_scc = len(sccs)
        lscc_size = len(lscc_nodes)
        reciprocity = nx.reciprocity(Gs) if m_simple > 0 else 0.0
    else:
        ccs = sorted(nx.connected_components(Gu), key=len, reverse=True)
        n_comp = len(ccs)
        lcc_nodes = ccs[0] if ccs else set()
        n_scc = None
        lscc_size = None
        lscc_nodes = set()
        reciprocity = None

    Gu_lcc = Gu.subgraph(lcc_nodes).copy()
    if Gu_lcc.number_of_nodes() > 1:
        diam_und = nx.diameter(Gu_lcc)
        apl_und = nx.average_shortest_path_length(Gu_lcc)
    else:
        diam_und = 0
        apl_und = 0.0

    diam_dir = None
    apl_dir = None
    if is_dir and len(lscc_nodes) > 1:
        Gs_lscc = Gs.subgraph(lscc_nodes).copy()
        diam_dir = nx.diameter(Gs_lscc)
        apl_dir = nx.average_shortest_path_length(Gs_lscc)

    avg_clust_und = nx.average_clustering(Gu) if n > 0 else 0.0
    avg_clust_dir = nx.average_clustering(Gs) if (is_dir and n > 0) else None

    degs = [d for _, d in Gu.degree()]
    avg_deg_und = float(np.mean(degs)) if degs else 0.0
    max_deg_und = int(np.max(degs)) if degs else 0
    avg_in_deg = float(np.mean([d for _, d in Gs.in_degree()])) if is_dir and n > 0 else None

    # Scale-free / degree heterogeneity check (Coefficient of Variation & skewness + log-log slope)
    deg_arr = np.array(degs, dtype=float)
    deg_std = float(np.std(deg_arr)) if len(deg_arr) else 0.0
    deg_cv = deg_std / avg_deg_und if avg_deg_und > 0 else 0.0
    pos_degs = deg_arr[deg_arr > 0]
    if len(set(pos_degs)) >= 3:
        vals, counts = np.unique(pos_degs, return_counts=True)
        probs = counts / counts.sum()
        slope, intercept = np.polyfit(np.log10(vals), np.log10(probs), 1)
        gamma_est = float(-slope)
        r2 = float(np.corrcoef(np.log10(vals), np.log10(probs))[0, 1] ** 2)
    else:
        gamma_est = None
        r2 = None

    return {
        "layer": name,
        "directed": is_dir,
        "nodes": n,
        "edges_raw_rows": m_total,
        "edges_distinct_pairs": m_simple,
        "edges_undirected_pairs": Gu.number_of_edges(),
        "density": round(density, 6),
        "density_undirected": round(nx.density(Gu), 6),
        "wcc_or_cc_count": n_comp,
        "giant_component_nodes": len(lcc_nodes),
        "giant_component_pct": round(100.0 * len(lcc_nodes) / n, 2) if n else 0.0,
        "scc_count": n_scc,
        "largest_scc_nodes": lscc_size,
        "diameter_lcc_undirected": diam_und,
        "avg_path_length_lcc_undirected": round(apl_und, 4),
        "diameter_lscc_directed": diam_dir,
        "avg_path_length_lscc_directed": round(apl_dir, 4) if apl_dir is not None else None,
        "avg_clustering_undirected": round(avg_clust_und, 4),
        "avg_clustering_directed": round(avg_clust_dir, 4) if avg_clust_dir is not None else None,
        "reciprocity": round(reciprocity, 4) if reciprocity is not None else None,
        "avg_degree_undirected": round(avg_deg_und, 4),
        "avg_in_out_degree": round(avg_in_deg, 4) if avg_in_deg is not None else None,
        "max_degree_undirected": max_deg_und,
        "degree_std": round(deg_std, 4),
        "degree_cv": round(deg_cv, 4),
        "powerlaw_gamma_ols": round(gamma_est, 4) if gamma_est is not None else None,
        "powerlaw_loglog_r2": round(r2, 4) if r2 is not None else None,
    }


def detect_communities(G, weight_attr: str = "weight", seed: int = 42):
    """Run Louvain (python-louvain on undirected weighted projection) and Girvan-Newman."""
    # Collapse directed edges into undirected summed weights
    Gu = nx.Graph()
    Gu.add_nodes_from(G.nodes(data=True))
    for u, v, d in G.edges(data=True):
        w = float(d.get(weight_attr, 1.0)) if d.get(weight_attr) is not None else 1.0
        if w <= 0:
            w = 1.0
        if Gu.has_edge(u, v):
            Gu[u][v]["weight"] += w
        else:
            Gu.add_edge(u, v, weight=w)

    # 1. Louvain via python-louvain (deterministic with random_state)
    part_louvain = community_louvain.best_partition(Gu, weight="weight", random_state=seed)
    mod_louvain_w = community_louvain.modularity(part_louvain, Gu, weight="weight")

    # Relabel community IDs by descending size (0 = largest community)
    comm_groups = {}
    for node, cid in part_louvain.items():
        comm_groups.setdefault(cid, []).append(node)
    ordered_cids = sorted(comm_groups.keys(), key=lambda c: (-len(comm_groups[c]), sorted(comm_groups[c])[0]))
    remap = {old: new for new, old in enumerate(ordered_cids)}
    part_louvain = {n: remap[c] for n, c in part_louvain.items()}

    # Unweighted Louvain as well (useful when 1 edge dominates by trillions or for topological comparison)
    Gu_unw = nx.Graph()
    Gu_unw.add_nodes_from(Gu.nodes())
    Gu_unw.add_edges_from((u, v, {"unit_w": 1.0}) for u, v in Gu.edges())
    part_louvain_unw = community_louvain.best_partition(Gu_unw, weight="unit_w", random_state=seed)
    mod_louvain_unw = community_louvain.modularity(part_louvain_unw, Gu_unw, weight="unit_w")
    ugroups = {}
    for node, cid in part_louvain_unw.items():
        ugroups.setdefault(cid, []).append(node)
    uorder = sorted(ugroups.keys(), key=lambda c: (-len(ugroups[c]), sorted(ugroups[c])[0]))
    uremap = {old: new for new, old in enumerate(uorder)}
    part_louvain_unw = {n: uremap[c] for n, c in part_louvain_unw.items()}

    # 2. Girvan-Newman (pick split up to 10 levels that maximizes unweighted modularity)
    gn_gen = nx.community.girvan_newman(Gu)
    best_gn_comms = None
    best_gn_mod = -1.0
    for _ in range(min(12, max(1, Gu.number_of_nodes() - 1))):
        try:
            comms = next(gn_gen)
        except StopIteration:
            break
        q = nx.community.modularity(Gu, comms, weight=None)
        if q > best_gn_mod:
            best_gn_mod = q
            best_gn_comms = [ sorted(list(c)) for c in comms ]

    if best_gn_comms is None:
        best_gn_comms = [sorted(list(c)) for c in nx.connected_components(Gu)]
        best_gn_mod = 0.0

    best_gn_comms = sorted(best_gn_comms, key=lambda c: (-len(c), c[0]))
    part_gn = {}
    for idx, cset in enumerate(best_gn_comms):
        for n in cset:
            part_gn[n] = idx

    return {
        "undirected_graph": Gu,
        "louvain_weighted_partition": part_louvain,
        "louvain_weighted_modularity": round(float(mod_louvain_w), 4),
        "louvain_weighted_n_communities": len(ordered_cids),
        "louvain_unweighted_partition": part_louvain_unw,
        "louvain_unweighted_modularity": round(float(mod_louvain_unw), 4),
        "louvain_unweighted_n_communities": len(uorder),
        "girvan_newman_partition": part_gn,
        "girvan_newman_modularity": round(float(best_gn_mod), 4),
        "girvan_newman_n_communities": len(best_gn_comms),
    }


def compute_node_table(G, comm_info: dict, weight_attr: str = "weight") -> pd.DataFrame:
    is_dir = G.is_directed()
    Gu = comm_info["undirected_graph"]

    deg_cent = nx.degree_centrality(G)
    if is_dir:
        in_deg = dict(G.in_degree())
        out_deg = dict(G.out_degree())
        tot_deg = dict(G.degree())
        in_deg_cent = nx.in_degree_centrality(G)
        out_deg_cent = nx.out_degree_centrality(G)
        in_str = dict(G.in_degree(weight=weight_attr))
        out_str = dict(G.out_degree(weight=weight_attr))
        tot_str = {n: in_str[n] + out_str[n] for n in G.nodes()}
    else:
        tot_deg = dict(G.degree())
        in_deg = tot_deg
        out_deg = tot_deg
        in_deg_cent = deg_cent
        out_deg_cent = deg_cent
        tot_str = dict(G.degree(weight=weight_attr))
        in_str = tot_str
        out_str = tot_str

    betw_unw = nx.betweenness_centrality(G, normalized=True, weight=None)
    if is_dir and any("distance" in d for _, _, d in G.edges(data=True)):
        betw_w = nx.betweenness_centrality(G, normalized=True, weight="distance")
    else:
        betw_w = betw_unw

    # Closeness: in NetworkX, closeness_centrality(G) on DiGraph computes incoming closeness;
    # we also compute outgoing closeness (on G.reverse()) and undirected closeness on Gu.
    close_in = nx.closeness_centrality(G)
    close_out = nx.closeness_centrality(G.reverse()) if is_dir else close_in
    close_und = nx.closeness_centrality(Gu)

    # Eigenvector centrality (computed on undirected graph + directed graph with max_iter=1000)
    try:
        eig_und = nx.eigenvector_centrality_numpy(Gu)
    except Exception:
        eig_und = nx.eigenvector_centrality(Gu, max_iter=2000, tol=1e-6)

    try:
        eig_dir = nx.eigenvector_centrality(G, max_iter=2000, tol=1e-6) if is_dir else eig_und
    except Exception:
        eig_dir = eig_und

    try:
        eig_w = nx.eigenvector_centrality_numpy(Gu, weight="weight")
    except Exception:
        eig_w = eig_und

    pr_unw = nx.pagerank(G, alpha=0.85, weight=None)
    pr_w = nx.pagerank(G, alpha=0.85, weight=weight_attr)
    clust = nx.clustering(Gu)

    rows = []
    for n, d in G.nodes(data=True):
        net_bal = out_str[n] - in_str[n] if is_dir else 0.0
        rows.append({
            "id": n,
            "label": d.get("label", d.get("region_name", n)),
            "region_name": d.get("region_name", n),
            "island_group": d.get("island_group", ""),
            "in_degree": int(in_deg[n]),
            "out_degree": int(out_deg[n]),
            "total_degree": int(tot_deg[n]),
            "in_degree_centrality": round(in_deg_cent[n], 4),
            "out_degree_centrality": round(out_deg_cent[n], 4),
            "degree_centrality": round(deg_cent[n], 4),
            "in_strength": round(float(in_str[n]), 3),
            "out_strength": round(float(out_str[n]), 3),
            "total_strength": round(float(tot_str[n]), 3),
            "net_balance_out_minus_in": round(float(net_bal), 3),
            "betweenness_centrality": round(float(betw_unw[n]), 4),
            "betweenness_weighted": round(float(betw_w[n]), 4),
            "closeness_in": round(float(close_in[n]), 4),
            "closeness_out": round(float(close_out[n]), 4),
            "closeness_undirected": round(float(close_und[n]), 4),
            "eigenvector_undirected": round(float(eig_und[n]), 4),
            "eigenvector_directed": round(float(eig_dir[n]), 4),
            "eigenvector_weighted": round(float(eig_w[n]), 4),
            "pagerank_unweighted": round(float(pr_unw[n]), 4),
            "pagerank_weighted": round(float(pr_w[n]), 4),
            "clustering_coeff": round(float(clust[n]), 4),
            "community_louvain_weighted": int(comm_info["louvain_weighted_partition"][n]),
            "community_louvain_unweighted": int(comm_info["louvain_unweighted_partition"][n]),
            "community_girvan_newman": int(comm_info["girvan_newman_partition"][n]),
        })
    df = pd.DataFrame(rows).sort_values(["total_strength", "total_degree"], ascending=[False, False]).reset_index(drop=True)
    return df


def export_adjacency_matrices(G_prov: nx.DiGraph, G_kab: nx.DiGraph):
    p_order = sorted(G_prov.nodes())
    p_labels = [f"{n}_{G_prov.nodes[n]['label']}" for n in p_order]

    adj_val = nx.to_pandas_adjacency(G_prov, nodelist=p_order, weight="weight", dtype=float)
    adj_val.index = p_labels
    adj_val.columns = p_labels
    adj_val.to_csv(METRICS_DIR / "province_adjacency_value_idr_bn.csv")

    adj_bin = nx.to_pandas_adjacency(G_prov, nodelist=p_order, weight=None, dtype=int)
    adj_bin.index = p_labels
    adj_bin.columns = p_labels
    adj_bin.to_csv(METRICS_DIR / "province_adjacency_binary.csv")

    k_order = sorted(G_kab.nodes())
    k_labels = [f"{n}_{G_kab.nodes[n]['label']}" for n in k_order]
    adj_kab = nx.to_pandas_adjacency(G_kab, nodelist=k_order, weight="weight", dtype=int)
    adj_kab.index = k_labels
    adj_kab.columns = k_labels
    adj_kab.to_csv(METRICS_DIR / "kab_trade_adjacency_commodities.csv")


def annotate_and_export_gexf(G: nx.Graph, df_metrics: pd.DataFrame, out_path: Path):
    G_out = G.copy()
    m_map = df_metrics.set_index("id").to_dict("index")
    for n in G_out.nodes():
        if n in m_map:
            for col in (
                "in_degree", "out_degree", "total_degree", "in_strength", "out_strength",
                "total_strength", "betweenness_centrality", "closeness_undirected",
                "eigenvector_undirected", "pagerank_weighted",
                "community_louvain_weighted", "community_louvain_unweighted", "community_girvan_newman"
            ):
                G_out.nodes[n][col] = m_map[n][col]
    nx.write_gexf(G_out, out_path)


def top10(df: pd.DataFrame, col: str) -> list[dict]:
    sub = df.sort_values([col, "total_degree"], ascending=[False, False]).head(10)
    return [
        {"rank": idx + 1, "id": r.id, "label": r.label, "island_group": r.island_group, "value": getattr(r, col)}
        for idx, r in enumerate(sub.itertuples())
    ]


def main():
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)

    graphs = build_graphs()
    export_adjacency_matrices(graphs["prov"], graphs["kab"])

    # 1. Structural summaries across all layers
    s_prov = structural_metrics(graphs["prov"], "Layer C: Perdagangan Antarprovinsi (BPS 2024)", raw_edge_rows=183)
    s_log_dir = structural_metrics(graphs["log_dir"], "Layer B: Konektivitas Logistik (Berarah)", raw_edge_rows=233)
    s_log_und = structural_metrics(graphs["log_und"], "Layer B: Konektivitas Logistik (Tak Berarah)", raw_edge_rows=233)
    s_kab = structural_metrics(graphs["kab"], "Layer A: Perdagangan Komoditas Kab/Kota", raw_edge_rows=57)
    s_ml = structural_metrics(graphs["multilevel"], "Layer D: Graf Dua Tingkat (Kab/Kota + Provinsi)", raw_edge_rows=267)

    df_struct = pd.DataFrame([s_prov, s_log_dir, s_log_und, s_kab, s_ml])
    df_struct.to_csv(METRICS_DIR / "structural_summary.csv", index=False)

    # 2. Communities + Node Centralities
    comm_prov = detect_communities(graphs["prov"], weight_attr="weight", seed=42)
    df_prov = compute_node_table(graphs["prov"], comm_prov, weight_attr="weight")
    df_prov.to_csv(METRICS_DIR / "province_centrality_communities.csv", index=False)

    comm_log = detect_communities(graphs["log_und"], weight_attr="weight", seed=42)
    df_log = compute_node_table(graphs["log_dir"], comm_log, weight_attr="weight")
    df_log.to_csv(METRICS_DIR / "logistics_centrality_communities.csv", index=False)

    comm_kab = detect_communities(graphs["kab"], weight_attr="weight", seed=42)
    df_kab = compute_node_table(graphs["kab"], comm_kab, weight_attr="weight")
    df_kab.to_csv(METRICS_DIR / "kab_trade_centrality_communities.csv", index=False)

    # 3. Export SNA-annotated GEXF files for Gephi (with Louvain communities & centralities pre-attached!)
    annotate_and_export_gexf(graphs["prov"], df_prov, GRAPHS_DIR / "province_sna_annotated.gexf")
    annotate_and_export_gexf(graphs["log_dir"], df_log, GRAPHS_DIR / "logistics_sna_annotated.gexf")

    # 4. Community membership details for Province & Logistics
    prov_comm_members_w = {}
    for cid, grp in df_prov.groupby("community_louvain_weighted"):
        prov_comm_members_w[f"Community_{cid}"] = {
            "size": int(len(grp)),
            "islands": grp.island_group.value_counts().to_dict(),
            "members": grp.sort_values("total_strength", ascending=False)["label"].tolist(),
        }

    prov_comm_members_unw = {}
    for cid, grp in df_prov.groupby("community_louvain_unweighted"):
        prov_comm_members_unw[f"Community_{cid}"] = {
            "size": int(len(grp)),
            "islands": grp.island_group.value_counts().to_dict(),
            "members": grp.sort_values("total_degree", ascending=False)["label"].tolist(),
        }

    prov_gn_members = {}
    for cid, grp in df_prov.groupby("community_girvan_newman"):
        prov_gn_members[f"Community_{cid}"] = {
            "size": int(len(grp)),
            "members": grp.sort_values("total_degree", ascending=False)["label"].tolist(),
        }

    summary = {
        "structural": [s_prov, s_log_dir, s_log_und, s_kab, s_ml],
        "communities": {
            "province": {
                "louvain_weighted_modularity": comm_prov["louvain_weighted_modularity"],
                "louvain_weighted_n": comm_prov["louvain_weighted_n_communities"],
                "louvain_weighted_groups": prov_comm_members_w,
                "louvain_unweighted_modularity": comm_prov["louvain_unweighted_modularity"],
                "louvain_unweighted_n": comm_prov["louvain_unweighted_n_communities"],
                "louvain_unweighted_groups": prov_comm_members_unw,
                "girvan_newman_modularity": comm_prov["girvan_newman_modularity"],
                "girvan_newman_n": comm_prov["girvan_newman_n_communities"],
                "girvan_newman_groups": prov_gn_members,
            },
            "logistics": {
                "louvain_weighted_modularity": comm_log["louvain_weighted_modularity"],
                "louvain_weighted_n": comm_log["louvain_weighted_n_communities"],
                "louvain_unweighted_modularity": comm_log["louvain_unweighted_modularity"],
                "louvain_unweighted_n": comm_log["louvain_unweighted_n_communities"],
                "girvan_newman_modularity": comm_log["girvan_newman_modularity"],
                "girvan_newman_n": comm_log["girvan_newman_n_communities"],
            },
            "kab_trade": {
                "louvain_weighted_modularity": comm_kab["louvain_weighted_modularity"],
                "louvain_weighted_n": comm_kab["louvain_weighted_n_communities"],
                "louvain_unweighted_modularity": comm_kab["louvain_unweighted_modularity"],
                "louvain_unweighted_n": comm_kab["louvain_unweighted_n_communities"],
            },
        },
        "province_top10": {
            "degree_centrality": top10(df_prov, "degree_centrality"),
            "in_degree": top10(df_prov, "in_degree"),
            "out_degree": top10(df_prov, "out_degree"),
            "total_strength_idr_bn": top10(df_prov, "total_strength"),
            "out_strength_idr_bn": top10(df_prov, "out_strength"),
            "in_strength_idr_bn": top10(df_prov, "in_strength"),
            "betweenness_centrality": top10(df_prov, "betweenness_centrality"),
            "betweenness_weighted": top10(df_prov, "betweenness_weighted"),
            "closeness_undirected": top10(df_prov, "closeness_undirected"),
            "closeness_out": top10(df_prov, "closeness_out"),
            "eigenvector_undirected": top10(df_prov, "eigenvector_undirected"),
            "eigenvector_weighted": top10(df_prov, "eigenvector_weighted"),
            "pagerank_weighted": top10(df_prov, "pagerank_weighted"),
            "pagerank_unweighted": top10(df_prov, "pagerank_unweighted"),
        },
        "logistics_top10": {
            "degree_centrality": top10(df_log, "degree_centrality"),
            "betweenness_centrality": top10(df_log, "betweenness_centrality"),
            "closeness_undirected": top10(df_log, "closeness_undirected"),
            "eigenvector_undirected": top10(df_log, "eigenvector_undirected"),
            "pagerank_weighted": top10(df_log, "pagerank_weighted"),
        },
        "kab_trade_top10": {
            "degree_centrality": top10(df_kab, "degree_centrality"),
            "in_degree": top10(df_kab, "in_degree"),
            "out_degree": top10(df_kab, "out_degree"),
            "pagerank_weighted": top10(df_kab, "pagerank_weighted"),
        },
    }

    (METRICS_DIR / "sna_metrics_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("=== STRUCTURAL SUMMARY ===")
    print(df_struct.to_string(index=False))
    print("\n=== PROVINCE COMMUNITIES ===")
    print("Louvain (weighted): Q =", comm_prov["louvain_weighted_modularity"], "N =", comm_prov["louvain_weighted_n_communities"])
    print("Louvain (unweighted): Q =", comm_prov["louvain_unweighted_modularity"], "N =", comm_prov["louvain_unweighted_n_communities"])
    print("Girvan-Newman: Q =", comm_prov["girvan_newman_modularity"], "N =", comm_prov["girvan_newman_n_communities"])
    print("\n=== PROVINCE TOP 10 BY TOTAL STRENGTH ===")
    print(df_prov[["id", "label", "in_degree", "out_degree", "total_strength", "betweenness_centrality",
                   "closeness_undirected", "eigenvector_undirected", "pagerank_weighted",
                   "community_louvain_weighted"]].head(12).to_string(index=False))


if __name__ == "__main__":
    main()
