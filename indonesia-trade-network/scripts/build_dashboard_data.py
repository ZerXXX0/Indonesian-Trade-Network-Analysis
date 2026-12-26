"""Export tidy CSVs for the interactive Tahap 3 dashboard (reports/dashboard/).

Every value comes from reports/stage3 (results3.json, nodes_analysis_*.csv, single_node_removal_*.csv,
diffusion_C_expected_spread.csv) or is recomputed with the same functions and seed as stage3_analysis.py
(the layer graphs from load_layers(), the robustness curves from robustness()).

Run after stage3_analysis.py:  python scripts/build_dashboard_data.py
"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage3_analysis as s3  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
S3 = ROOT / "reports" / "stage3"
OUT = ROOT / "reports" / "dashboard"
OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((S3 / "results3.json").read_text(encoding="utf-8"))
FN = pd.read_csv(ROOT / "final_dataset" / "nodes.csv", dtype={"id": str})
COORD = FN.set_index("id")[["lon", "lat"]]
NAMES = {
    "A": "A · Kab/kota commodity trade",
    "B": "B · Kab/kota sea & ferry logistics",
    "C": "C · Province trade 2024 (BPS)",
}
L = s3.load_layers()


def r(x, d=6):
    return None if x is None else round(float(x), d)


# ---------------------------------------------------------------- layer summary (baseline metrics)
rows = []
for k in "ABC":
    st, ex, cm = R[k]["stats"], R[k]["extra"], R[k]["communities"]
    ht = R[k].get("heavy_tail") or {}
    nu = cm["null"]
    rows.append(
        dict(
            layer=k,
            layer_name=NAMES[k],
            nodes=st["nodes"],
            edges=st["edges_undirected_pairs"],
            edges_directed=st["edges_directed_pairs"],
            density=r(st["density_undirected"]),
            diameter=st["diameter_giant"],
            avg_path=r(st["avg_path_giant"], 4),
            avg_clustering=r(st["avg_clustering"], 4),
            transitivity=r(st["transitivity"], 4),
            components=st["components"],
            giant_share=r(st["giant_share"], 4),
            reciprocity=r(st["reciprocity"], 4),
            degree_assortativity=r(ex["degree_assortativity"], 4),
            mean_degree=r(ex["mean_degree"], 3),
            max_degree=ex["max_degree"],
            max_core=ex["max_core"],
            bridges=ex["bridges"],
            cut_vertices=ex["cut_vertices"],
            same_island_share=r(ex["edges_same_island_share"], 4),
            louvain_communities=cm["algos"]["Louvain"]["communities"],
            louvain_Q=r(cm["algos"]["Louvain"]["modularity"], 4),
            gn_communities=cm["algos"]["Girvan-Newman"]["communities"],
            gn_Q=r(cm["algos"]["Girvan-Newman"]["modularity"], 4),
            null_Q_observed=r(nu["Q_observed_unweighted"], 4),
            null_Q_mean=r(nu["null_mean"], 4),
            null_z=r(nu["z"], 2),
            null_p=r(nu["p_empirical"], 4),
            pl_alpha=r(ht.get("alpha"), 2) if ht else None,
            pl_xmin=ht.get("xmin") if ht else None,
            pl_vs_lognormal_LLR=r(ht["PL_vs_lognormal"]["LLR"], 3) if ht else None,
            pl_vs_lognormal_p=r(ht["PL_vs_lognormal"]["p"], 3) if ht else None,
            pl_vs_exponential_LLR=r(ht["PL_vs_exponential"]["LLR"], 3) if ht else None,
            pl_vs_exponential_p=r(ht["PL_vs_exponential"]["p"], 3) if ht else None,
            robustness_R_random=r(R["robustness"][k]["random"]["R"], 4),
            robustness_R_degree=r(R["robustness"][k]["degree (adaptive)"]["R"], 4),
            robustness_R_betweenness=r(R["robustness"][k]["betweenness (static)"]["R"], 4),
        )
    )
pd.DataFrame(rows).to_csv(OUT / "layer_summary.csv", index=False)

# ---------------------------------------------------------------- community algorithms + baselines
rows = []
for k in "ABC":
    cm = R[k]["communities"]
    for a, v in cm["algos"].items():
        rows.append(dict(layer=k, method=a, kind="algorithm", groups=v["communities"],
                         modularity=r(v["modularity"], 4)))
    for b, v in cm["baselines"].items():
        rows.append(dict(layer=k, method=f"{b.capitalize()} partition", kind="baseline",
                         groups=v["groups"], modularity=r(v["modularity"], 4)))
pd.DataFrame(rows).to_csv(OUT / "community_methods.csv", index=False)

# ---------------------------------------------------------------- nodes (centrality, community, coords)
frames = []
for k in "ABC":
    df = pd.read_csv(S3 / f"nodes_analysis_{k}.csv", dtype={"id": str})
    U = L[k]["U"]
    df["degree_k"] = df.id.map(dict(U.degree())).astype(int)
    # communities ranked by size (0 = largest) so the page can colour the biggest ones consistently
    size = df.community_louvain.value_counts()
    rank = {c: i for i, c in enumerate(sorted(size.index, key=lambda c: (-size[c], c)))}
    df["community_rank"] = df.community_louvain.map(rank)
    df["community_size"] = df.community_louvain.map(size)
    df["lon"] = df.id.map(COORD.lon)
    df["lat"] = df.id.map(COORD.lat)
    df.insert(0, "layer", k)
    frames.append(df)
nodes = pd.concat(frames, ignore_index=True)
assert nodes.lon.notna().all() and nodes.lat.notna().all(), "missing coordinates"
keep = ["layer", "id", "label", "island_group", "lon", "lat", "degree_k", "degree", "closeness",
        "betweenness", "eigenvector", "pagerank", "in_degree", "out_degree", "core_number",
        "community_louvain", "community_rank", "community_size"]
for c in ["degree", "closeness", "betweenness", "eigenvector", "pagerank"]:
    nodes[c] = nodes[c].round(6)
nodes[keep].to_csv(OUT / "nodes.csv", index=False)

# ---------------------------------------------------------------- edges (undirected pairs per layer)
rows = []
for k in "ABC":
    U = L[k]["U"]
    for u, v in U.edges():
        rows.append(dict(layer=k, source=u, target=v))
edges = pd.DataFrame(rows)
for k, want in zip("ABC", (R["A"]["stats"]["edges_undirected_pairs"],
                           R["B"]["stats"]["edges_undirected_pairs"],
                           R["C"]["stats"]["edges_undirected_pairs"])):
    got = (edges.layer == k).sum()
    assert got == want, f"layer {k}: {got} pairs, analysis reports {want}"
edges.to_csv(OUT / "edges.csv", index=False)

# ---------------------------------------------------------------- robustness curves (same seed/runs)
rows = []
for k in "ABC":
    rob, curves = s3.robustness(L[k]["U"])
    for strat, ys in curves.items():
        assert abs(rob[strat]["R"] - R["robustness"][k][strat]["R"]) < 1e-9, (k, strat)
        n = len(ys) - 1
        for i, y in enumerate(ys):
            rows.append(dict(layer=k, strategy=strat, removed_share=round(i / n, 5),
                             lcc_share=round(float(y), 5)))
pd.DataFrame(rows).to_csv(OUT / "robustness_curves.csv", index=False)

# ---------------------------------------------------------------- single-node criticality
frames = []
for k in "BC":
    df = pd.read_csv(S3 / f"single_node_removal_{k}.csv")
    df.insert(0, "layer", k)
    frames.append(df)
pd.concat(frames).to_csv(OUT / "critical_nodes.csv", index=False)

# ---------------------------------------------------------------- diffusion (layer C, independent cascade)
df = pd.read_csv(S3 / "diffusion_C_expected_spread.csv").rename(
    columns={"Unnamed: 0": "province", "uniform p=0.1": "spread_p01",
             "uniform p=0.2": "spread_p02", "dependency share p=w/in-strength": "spread_dependency"})
df.to_csv(OUT / "diffusion_C.csv", index=False)

print("wrote", sorted(p.name for p in OUT.glob("*.csv")))
