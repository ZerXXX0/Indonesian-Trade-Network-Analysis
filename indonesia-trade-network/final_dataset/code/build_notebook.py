"""Generate and execute final_dataset/notebook.ipynb (analysis reproducible from nodes.csv + edges.csv only).

Run: python scripts/build_notebook.py   (needs ipykernel, nbformat, nbclient; python-igraph optional)
"""

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "final_dataset"

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s))  # noqa: E731
code = lambda s: cells.append(nbf.v4.new_code_cell(s))  # noqa: E731

md("""# Indonesia Interregional Trade & Logistics Network: analysis notebook
**ID.** Notebook ini menjalankan ulang seluruh analisis Tahap 3 hanya dari `nodes.csv` dan `edges.csv` (berkas standar korpus).
Pengumpulan dan pembersihan data dijalankan oleh `code/run_all.py` (lihat sel terakhir); hasil keduanya sudah ada di `layers/`.

**EN.** This notebook re-runs the Stage-3 analysis from `nodes.csv` and `edges.csv` only. Collection and cleaning are done by `code/run_all.py` (last cell).

Layers in `edges.csv` (column `layer`): `trade_kabkota` (A), `logistics_ferry` + `logistics_pioneer` + `logistics_tollsea` (B), `trade_province` (C), `part_of` (hierarchy).
**Weights are not comparable across layers**, so every metric is computed per layer.""")

code("""import sys, platform, math, random, json
from collections import Counter
import numpy as np, pandas as pd, networkx as nx
import matplotlib
import matplotlib.pyplot as plt
try:
    import igraph as ig
except ImportError:
    ig = None
print("python", platform.python_version(), "| networkx", nx.__version__, "| pandas", pd.__version__, "| numpy", np.__version__,
      "| matplotlib", matplotlib.__version__, "| igraph", getattr(ig, "__version__", "not installed"))
SEED = 42
nodes = pd.read_csv("nodes.csv", dtype={"id": str, "parent_province": str, "region_code": str})
edges = pd.read_csv("edges.csv", dtype={"source": str, "target": str})
meta = json.load(open("metadata.json", encoding="utf-8"))""")

md("## 1. Integrity checks / Pemeriksaan integritas")
code("""assert nodes.id.is_unique and edges.edge_id.is_unique
assert edges.source.isin(nodes.id).all() and edges.target.isin(nodes.id).all()
assert (edges.source != edges.target).all()
print("nodes:", len(nodes), "| edges:", len(edges))
print(edges.layer.value_counts().to_string())
assert len(nodes) == meta["counts"]["nodes"] and len(edges) == meta["counts"]["edges_total"]
print("missing values per column (edges):"); print(edges.isna().sum()[lambda s: s > 0].to_string())""")

md("""## 2. Build one graph per layer / Bangun graf per lapisan
Rules (same as the report): layer A is a multigraph (57 records, 25 pairs), collapsed to one arc per pair with weight = number of distinct commodities; ferry crossings are undirected (two opposite arcs); the undirected projection of A and C sums opposite weights, B is unweighted. Nodes are inserted in sorted-id order so Louvain is reproducible.""")
code("""lab = dict(zip(nodes.id, nodes.label.str.replace(r"^(Kabupaten|Kota Administrasi|Kota Adm\\.|Kota) ", "", regex=True)))
isl = dict(zip(nodes.id, nodes.island_group))
def graphs(layers, kind):
    e = edges[edges.layer.isin(layers)].sort_values(["source", "target", "edge_id"])
    D = nx.DiGraph(); D.add_nodes_from(sorted(set(e.source) | set(e.target)))
    if kind == "A":
        for (s, t), g in e.groupby(["source", "target"]): D.add_edge(s, t, weight=float(g.commodity_code.nunique()))
    elif kind == "B":
        for r in e.itertuples():
            w = float(r.weight)
            arcs = [(r.source, r.target)] if r.directed else [(r.source, r.target), (r.target, r.source)]
            for a, b in arcs: D.add_edge(a, b, weight=w + (D[a][b]["weight"] if D.has_edge(a, b) else 0))
    else:
        for r in e.itertuples(): D.add_edge(r.source, r.target, weight=float(r.weight))
    U = D.to_undirected()
    for u, v in U.edges():
        U[u][v]["weight"] = 1.0 if kind == "B" else (D[u][v]["weight"] if D.has_edge(u, v) else 0) + (D[v][u]["weight"] if D.has_edge(v, u) else 0)
    return D, U
L = {"A": graphs(["trade_kabkota"], "A"), "B": graphs(["logistics_ferry", "logistics_pioneer", "logistics_tollsea"], "B"), "C": graphs(["trade_province"], "C")}
W = {"A": "weight", "B": None, "C": "weight"}
for k, (D, U) in L.items(): print(k, D.number_of_nodes(), "nodes;", D.number_of_edges(), "arcs;", U.number_of_edges(), "undirected pairs")""")

md("## 3. Baseline statistics / Statistik dasar")
code("""def stats(D, U):
    comps = sorted(nx.connected_components(U), key=len, reverse=True); g = U.subgraph(comps[0])
    return {"nodes": U.number_of_nodes(), "pairs": U.number_of_edges(), "density(undirected)": nx.density(U), "components": len(comps),
            "giant share": len(g) / U.number_of_nodes(), "diameter(giant)": nx.diameter(g), "avg path(giant)": nx.average_shortest_path_length(g),
            "avg clustering": nx.average_clustering(U), "transitivity": nx.transitivity(U), "reciprocity": nx.reciprocity(D)}
base = pd.DataFrame({k: stats(*L[k]) for k in L}).round(4); base""")

md("## 4. Degree distribution / Distribusi derajat")
code("""fig, axs = plt.subplots(1, 3, figsize=(10, 3))
for ax, k in zip(axs, "ABC"):
    d = np.array(sorted(x for _, x in L[k][1].degree() if x > 0)); xs = np.unique(d)
    ax.loglog(xs, [(d >= x).mean() for x in xs], "o-", ms=4); ax.set_title(f"Layer {k}: CCDF"); ax.set_xlabel("degree k"); ax.grid(alpha=.3, which="both")
plt.tight_layout(); plt.show()
for k in "ABC":
    dg = [x for _, x in L[k][1].degree()]; print(k, "mean degree %.2f, max %d, median %.1f" % (np.mean(dg), max(dg), np.median(dg)))""")

md("## 5. Centrality (top 10) / Sentralitas")
code("""def pagerank(G, alpha=.85, it=500):
    n = list(G); ix = {x: i for i, x in enumerate(n)}; M = np.zeros((len(n), len(n)))
    for u, v, d in G.edges(data=True): M[ix[v], ix[u]] += d.get("weight", 1.0)
    o = M.sum(0); dang = o == 0; o[dang] = 1; M /= o; r = np.full(len(n), 1 / len(n))
    for _ in range(it):
        new = alpha * (M @ r + r[dang].sum() / len(n)) + (1 - alpha) / len(n)
        if np.abs(new - r).sum() < 1e-10: r = new; break
        r = new
    return dict(zip(n, r / r.sum()))
cent = {}
for k in "ABC":
    D, U = L[k]
    try: ev = nx.eigenvector_centrality(U, max_iter=3000, tol=1e-8)
    except nx.PowerIterationFailedConvergence: ev = nx.eigenvector_centrality_numpy(U)
    cent[k] = pd.DataFrame({"degree": nx.degree_centrality(U), "closeness": nx.closeness_centrality(U), "betweenness": nx.betweenness_centrality(U),
                            "eigenvector": ev, "pagerank": pagerank(D)})
    cent[k].insert(0, "label", [lab[i] for i in cent[k].index])
    print(f"\\n=== Layer {k}: top 10 per measure ===")
    print(pd.DataFrame({m: [f"{cent[k].sort_values(m, ascending=False).label.iloc[i]} ({cent[k].sort_values(m, ascending=False)[m].iloc[i]:.3f})" for i in range(10)]
                        for m in ["degree", "closeness", "betweenness", "eigenvector"]}, index=range(1, 11)).to_string())""")

md("## 6. Community detection / Deteksi komunitas (Louvain, Girvan-Newman, Leiden, greedy, LPA)")
code("""def Q(U, sets, w): return nx.community.modularity(U, [set(s) for s in sets], weight=w)
def gn_best(U, w):
    best, bq = None, -9
    for part in nx.community.girvan_newman(U):
        q = Q(U, part, w)
        if q > bq: best, bq = [set(c) for c in part], q
    return best
def leiden(U, w):
    n = list(U); ix = {x: i for i, x in enumerate(n)}
    g = ig.Graph(n=len(n), edges=[(ix[a], ix[b]) for a, b in U.edges()])
    random.seed(SEED); ig.set_random_number_generator(random)
    p = g.community_leiden("modularity", weights=[U[a][b].get(w, 1.0) if w else 1.0 for a, b in U.edges()], n_iterations=-1)
    return [{n[i] for i in c} for c in p]
parts, rows = {}, []
for k in "ABC":
    U, w = L[k][1], W[k]
    algos = {"Louvain": nx.community.louvain_communities(U, weight=w, seed=SEED), "Girvan-Newman": gn_best(U, w),
             "Greedy modularity": nx.community.greedy_modularity_communities(U, weight=w),
             "Label propagation": [set(c) for c in nx.community.asyn_lpa_communities(U, weight=w, seed=SEED)]}
    if ig: algos["Leiden"] = leiden(U, w)
    parts[k] = algos
    for a, s in algos.items(): rows.append({"layer": k, "algorithm": a, "communities": len(s), "modularity": round(Q(U, s, w), 4), "largest sizes": sorted(map(len, s), reverse=True)[:5]})
comm_table = pd.DataFrame(rows); comm_table""")
code("""# stability over 30 Louvain seeds, and island baseline
for k in "ABC":
    U, w = L[k][1], W[k]
    qs = [Q(U, nx.community.louvain_communities(U, weight=w, seed=s), w) for s in range(30)]
    isl_sets = [{n for n in U if isl[n] == g} for g in set(isl[n] for n in U)]
    print(k, "Louvain Q over 30 seeds: mean %.4f sd %.4f | modularity of island partition: %.4f" % (np.mean(qs), np.std(qs), Q(U, isl_sets, w)))""")

md(
    "## 7. Visualization / Visualisasi (colour = Louvain community, size = centrality, geographic layout)"
)
code("""PAL = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#7A5C8E", "#8C564B", "#17BECF", "#BCBD22"]
pos = {r.id: (r.lon, r.lat) for r in nodes.itertuples() if pd.notna(r.lon)}
fig, axs = plt.subplots(2, 1, figsize=(10, 9))
for ax, k, size_m in zip(axs, "CB", ("pagerank", "betweenness")):
    D, U = L[k]; sets = sorted(parts[k]["Louvain"], key=len, reverse=True)
    col = {n: (PAL[i] if i < 10 else "#C9CED6") for i, c in enumerate(sets) for n in c}
    nx.draw_networkx_edges(U, pos, ax=ax, edge_color="#9AA3AF", alpha=.45, width=.8)
    s = cent[k][size_m]; nx.draw_networkx_nodes(U, pos, ax=ax, node_color=[col[n] for n in U], node_size=[25 + 1500 * s[n] / s.max() * .4 for n in U], edgecolors="white", linewidths=.6)
    nx.draw_networkx_labels(U, pos, {n: lab[n] for n in s.sort_values(ascending=False).index[:8]}, ax=ax, font_size=7)
    ax.set_title(f"Layer {k}: {len(sets)} Louvain communities (size = {size_m})", loc="left"); ax.set_aspect("equal")
plt.tight_layout(); plt.show()""")

md("## 8. Robustness (network dynamics) / Ketahanan terhadap penghapusan simpul")
code("""def lcc_curve(U, order):
    N = U.number_of_nodes(); rem = set(); ys = [max(map(len, nx.connected_components(U))) / N]
    for n in order:
        rem.add(n); H = U.subgraph([x for x in U if x not in rem]); ys.append(max((len(c) for c in nx.connected_components(H)), default=0) / N)
    return np.array(ys)
def adaptive_degree(U):
    H = U.copy(); o = []
    while H.number_of_nodes():
        n = max(H.degree, key=lambda kv: (kv[1], kv[0]))[0]; o.append(n); H.remove_node(n)
    return o
res = {}
for k in "ABC":
    U = L[k][1]; nn = sorted(U); rng = random.Random(SEED); bt = nx.betweenness_centrality(U)
    rnd = np.mean([lcc_curve(U, rng.sample(nn, len(nn))) for _ in range(50)], axis=0)
    res[k] = {"R random": rnd.mean(), "R degree (adaptive)": lcc_curve(U, adaptive_degree(U)).mean(), "R betweenness": lcc_curve(U, sorted(nn, key=lambda n: (-bt[n], n))).mean()}
pd.DataFrame(res).round(3)""")

md("## 9. Diffusion of a shock / Difusi guncangan (independent cascade on layer C)")
code("""GC = L["C"][0]; inS = dict(GC.in_degree(weight="weight")); rng = random.Random(SEED)
adj = {u: [(v, min(1.0, GC[u][v]["weight"] / inS[v])) for v in GC.successors(u)] for u in GC}
def spread(s, runs=400):
    tot = 0
    for _ in range(runs):
        act, fr = {s}, [s]
        while fr:
            nx_ = []
            for u in fr:
                for v, p in adj[u]:
                    if v not in act and rng.random() < p: act.add(v); nx_.append(v)
            fr = nx_
        tot += len(act)
    return tot / runs
sp = pd.Series({lab[n]: spread(n) for n in GC}).sort_values(ascending=False)
print("p(u->v) = w_uv / in-strength(v): chance that a disruption at supplier u reaches buyer v"); sp.head(10).round(2)""")

md("## 10. Consistency with the report / Kesesuaian dengan laporan")
code("""R = json.load(open("analysis/results.json", encoding="utf-8"))
for k in "ABC":
    q_nb = comm_table[(comm_table.layer == k) & (comm_table.algorithm == "Louvain")].modularity.iloc[0]
    q_rep = R[k]["communities"]["algos"]["Louvain"]["modularity"]
    assert abs(q_nb - q_rep) < 5e-4, (k, q_nb, q_rep)
print("Louvain modularity reproduced from nodes.csv/edges.csv for layers A, B, C (tolerance 5e-4).")""")

md("""## 11. Re-run collection and cleaning / Jalankan ulang pengumpulan (optional)
Set `RUN_PIPELINE = True` to rebuild `layers/` from the cached raw files (needs the repository's `data/raw/`, not shipped in this folder; see README).""")
code("""RUN_PIPELINE = False
if RUN_PIPELINE:
    import subprocess
    subprocess.run([sys.executable, "code/run_all.py", "--offline"], check=True)
else:
    print("RUN_PIPELINE=False: skipped. Collection logs with SHA-256 and URLs: layers/ and reference/source_inventory.csv")""")

nb = nbf.v4.new_notebook()
nb.cells = cells
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
path = FINAL / "notebook.ipynb"
client = NotebookClient(
    nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(FINAL)}}
)
client.execute()
nbf.write(nb, path)
print("executed ->", path)
