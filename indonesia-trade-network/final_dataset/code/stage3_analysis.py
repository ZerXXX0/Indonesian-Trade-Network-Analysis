"""Tahap 3: complete structural, community, robustness and diffusion analysis plus final figures.

Builds on scripts/stage2_analysis.py (same graph construction, same weights, same seed) and adds:
  * extended structure (assortativity, k-core, cut vertices, sub-layers, sensitivity of layer C)
  * community detection with Louvain, Girvan-Newman (full dendrogram), greedy modularity, label propagation
    and Leiden (python-igraph, if installed); partition comparison (NMI/ARI), geography baselines,
    resolution sweep, seed stability and a configuration-model null for modularity
  * heavy-tail test (power law vs log-normal vs exponential, same discrete likelihood)
  * network dynamics: node-removal robustness, single-node criticality, per-period view of layer A
  * information/shock diffusion: independent-cascade simulation on layers B and C
  * cross-layer comparison (B rolled up to provinces vs C; island-to-island value flows)
  * final figures, Gephi-ready GEXF with positions/colours, tables

Outputs: reports/stage3/*.png|csv|json and final_dataset/analysis/*
Run: python scripts/stage3_analysis.py
"""

import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage2_analysis import SEED, basic_stats, centralities, pagerank, short  # noqa: E402

try:
    import igraph as ig
except Exception:  # pragma: no cover
    ig = None

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "stage3"
OUT.mkdir(parents=True, exist_ok=True)
FINAL = ROOT / "final_dataset"
(FINAL / "analysis").mkdir(parents=True, exist_ok=True)
(FINAL / "graphs").mkdir(parents=True, exist_ok=True)

# Okabe-Ito based categorical palette (colour-blind safe) + neutral for "other"
CAT = [
    "#0072B2",
    "#D55E00",
    "#009E73",
    "#CC79A7",
    "#E69F00",
    "#56B4E9",
    "#7A5C8E",
    "#8C564B",
    "#17BECF",
    "#BCBD22",
]
OTHER = "#C9CED6"
INK, MUTED, EDGE = "#13233A", "#6B7280", "#9AA3AF"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#888",
        "axes.titleweight": "bold",
    }
)


# ------------------------------------------------------------------ loading
def load_layers():
    L = {}
    # ---- A
    nA = (
        pd.read_csv(PROC / "nodes.csv", dtype=str).sort_values("id").reset_index(drop=True)
    )  # canonical order (reproducible Louvain)
    eA = pd.read_csv(PROC / "edges.csv", dtype=str)
    pair = eA.groupby(["source", "target"]).agg(n_comm=("commodity_code", "nunique")).reset_index()
    GA = nx.DiGraph()
    GA.add_nodes_from(nA.id)
    for r in pair.itertuples():
        GA.add_edge(r.source, r.target, weight=float(r.n_comm))
    GAu = GA.to_undirected()
    for u, v in GAu.edges():
        GAu[u][v]["weight"] = (GA[u][v]["weight"] if GA.has_edge(u, v) else 0) + (
            GA[v][u]["weight"] if GA.has_edge(v, u) else 0
        )
    L["A"] = dict(
        D=GA,
        U=GAu,
        lab={r.id: short(r.region_name) for r in nA.itertuples()},
        isl=dict(zip(nA.id, nA.island_group)),
        prov={i: i[:2] for i in nA.id},
        weight="weight",
        edges=eA,
        nodes=nA,
    )
    # ---- B
    nB = (
        pd.read_csv(PROC / "logistics_nodes.csv", dtype=str)
        .sort_values("id")
        .reset_index(drop=True)
    )
    eB = (
        pd.read_csv(PROC / "logistics_edges.csv", dtype=str)
        .sort_values(["source", "target", "edge_id"])
        .reset_index(drop=True)
    )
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
        else:
            for a, b in ((r.source, r.target), (r.target, r.source)):
                GB.add_edge(a, b, weight=w + (GB[a][b]["weight"] if GB.has_edge(a, b) else 0))
    GBu = GB.to_undirected()
    for u, v in GBu.edges():
        GBu[u][v]["weight"] = 1.0
    L["B"] = dict(
        D=GB,
        U=GBu,
        lab={r.id: short(r.region_name) for r in nB.itertuples()},
        isl=dict(zip(nB.id, nB.island_group)),
        prov={i: i[:2] for i in nB.id},
        weight=None,
        edges=eB,
        nodes=nB,
    )
    # ---- C
    nC = (
        pd.read_csv(PROC / "province_nodes.csv", dtype=str).sort_values("id").reset_index(drop=True)
    )
    eC = (
        pd.read_csv(PROC / "province_edges.csv", dtype=str)
        .sort_values(["source", "target", "edge_id"])
        .reset_index(drop=True)
    )
    eC["v"] = pd.to_numeric(eC.trade_value)
    labC = {
        k: v.replace("Daerah Khusus Ibukota Jakarta", "DKI Jakarta").replace(
            "Daerah Istimewa Yogyakarta", "DI Yogyakarta"
        )
        for k, v in zip(nC.id, nC.region_name)
    }
    GC = nx.DiGraph()
    GC.add_nodes_from(nC.id)
    for r in eC.itertuples():
        GC.add_edge(r.source, r.target, weight=float(r.v))
    GCu = GC.to_undirected()
    for u, v in GCu.edges():
        GCu[u][v]["weight"] = (GC[u][v]["weight"] if GC.has_edge(u, v) else 0) + (
            GC[v][u]["weight"] if GC.has_edge(v, u) else 0
        )
    L["C"] = dict(
        D=GC,
        U=GCu,
        lab=labC,
        isl=dict(zip(nC.id, nC.island_group)),
        prov=None,
        weight="weight",
        edges=eC,
        nodes=nC,
    )

    # ---- coordinates (lon, lat)
    ml = pd.read_csv(PROC / "multilevel_nodes.csv", dtype=str)
    coords = {r.id: (float(r.lon), float(r.lat)) for r in ml.itertuples() if pd.notna(r.lon)}
    gz = pd.read_csv(PROC / "interim" / "port_gazetteer.csv", dtype=str)
    gz = gz[gz.lat.notna() & gz.kab_id.notna()].copy()
    gz["lat"], gz["lon"] = gz.lat.astype(float), gz.lon.astype(float)
    src = {}
    for kid, g in gz.groupby("kab_id"):
        gm = g[g.port_confidence == "Medium"]
        use = gm if len(gm) else g
        coords.setdefault(kid, (float(use.lon.mean()), float(use.lat.mean())))
    L["coords"] = coords
    return L


# ------------------------------------------------------------------ partitions & comparison
def to_labels(sets):
    return {n: i for i, c in enumerate(sets) for n in c}


def _contingency(a, b):
    nodes = [n for n in a if n in b]
    ca, cb = {}, {}
    tab = Counter()
    for n in nodes:
        tab[(a[n], b[n])] += 1
        ca[a[n]] = ca.get(a[n], 0) + 1
        cb[b[n]] = cb.get(b[n], 0) + 1
    return tab, ca, cb, len(nodes)


def nmi(a, b):
    tab, ca, cb, n = _contingency(a, b)
    if n == 0:
        return float("nan")
    mi = sum(c / n * math.log((c * n) / (ca[i] * cb[j])) for (i, j), c in tab.items())
    ha = -sum(c / n * math.log(c / n) for c in ca.values())
    hb = -sum(c / n * math.log(c / n) for c in cb.values())
    return 1.0 if ha == hb == 0 else mi / ((ha + hb) / 2)


def ari(a, b):
    tab, ca, cb, n = _contingency(a, b)
    c2 = lambda x: x * (x - 1) / 2  # noqa: E731
    s = sum(c2(c) for c in tab.values())
    sa, sb = sum(c2(c) for c in ca.values()), sum(c2(c) for c in cb.values())
    exp = sa * sb / c2(n) if n > 1 else 0
    mx = (sa + sb) / 2
    return 1.0 if mx == exp else (s - exp) / (mx - exp)


def Q(G, sets, weight):
    return float(nx.community.modularity(G, [set(s) for s in sets], weight=weight))


def girvan_newman_full(G, weight):
    """Walk the full GN dendrogram; return best partition by modularity (and the Q curve)."""
    best, bestq, curve = None, -9, []
    for part in nx.community.girvan_newman(G):
        q = Q(G, part, weight)
        curve.append((len(part), q))
        if q > bestq:
            best, bestq = [set(c) for c in part], q
    return best, bestq, curve


def leiden(G, weight, seed=SEED):
    if ig is None:
        return None
    nodes = list(G.nodes())
    idx = {n: i for i, n in enumerate(nodes)}
    g = ig.Graph(n=len(nodes), edges=[(idx[u], idx[v]) for u, v in G.edges()])
    w = [G[u][v].get(weight, 1.0) if weight else 1.0 for u, v in G.edges()]
    random.seed(seed)
    ig.set_random_number_generator(random)
    p = g.community_leiden(objective_function="modularity", weights=w, n_iterations=-1)
    return [{nodes[i] for i in c} for c in p]


def community_suite(L, key):
    G, w = L[key]["U"], L[key]["weight"]
    isl, prov = L[key]["isl"], L[key]["prov"]
    algos = {}
    algos["Louvain"] = nx.community.louvain_communities(G, weight=w, seed=SEED)
    gn_best, gn_q, gn_curve = girvan_newman_full(G, w)
    algos["Girvan-Newman"] = gn_best
    algos["Greedy modularity"] = nx.community.greedy_modularity_communities(G, weight=w)
    algos["Label propagation"] = [
        set(c) for c in nx.community.asyn_lpa_communities(G, weight=w, seed=SEED)
    ]
    ld = leiden(G, w)
    if ld is not None:
        algos["Leiden"] = ld
    table = {}
    for name, sets in algos.items():
        table[name] = {
            "communities": len(sets),
            "modularity": Q(G, sets, w),
            "sizes": sorted([len(c) for c in sets], reverse=True)[:12],
            "singletons": int(sum(1 for c in sets if len(c) == 1)),
        }
    # baselines from geography
    base = {}
    isl_sets = [{n for n in G if isl[n] == g} for g in sorted(set(isl.values()))]
    base["island"] = {"groups": len(isl_sets), "modularity": Q(G, isl_sets, w)}
    if prov:
        pv = [{n for n in G if prov[n] == g} for g in sorted(set(prov.values()))]
        base["province"] = {"groups": len(pv), "modularity": Q(G, pv, w)}
    # agreement between algorithms and with geography
    labs = {n: to_labels(s) for n, s in algos.items()}
    names = list(algos)
    agree = {a: {b: nmi(labs[a], labs[b]) for b in names} for a in names}
    geo = {}
    for n in names:
        geo[n] = {"NMI_island": nmi(labs[n], isl), "ARI_island": ari(labs[n], isl)}
        if prov:
            geo[n]["NMI_province"] = nmi(labs[n], prov)
    # resolution sweep + seed stability (Louvain)
    sweep = []
    for r in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
        s = nx.community.louvain_communities(G, weight=w, seed=SEED, resolution=r)
        sweep.append({"resolution": r, "communities": len(s), "modularity_at_res1": Q(G, s, w)})
    runs = [nx.community.louvain_communities(G, weight=w, seed=s) for s in range(30)]
    qs = [Q(G, r, w) for r in runs]
    ref = to_labels(runs[0])
    nm = [nmi(ref, to_labels(r)) for r in runs[1:]]
    stab = {
        "Q_mean": float(np.mean(qs)),
        "Q_sd": float(np.std(qs)),
        "Q_max": float(max(qs)),
        "Q_min": float(min(qs)),
        "NMI_vs_seed0_mean": float(np.mean(nm)),
        "NMI_vs_seed0_min": float(np.min(nm)),
        "communities_range": [min(len(r) for r in runs), max(len(r) for r in runs)],
    }
    # configuration-model null (topology only, double edge swap)
    Gp = nx.Graph(G.edges())
    Gp.add_nodes_from(G.nodes())
    obs = Q(Gp, nx.community.louvain_communities(Gp, seed=SEED), None)
    null = []
    rng = random.Random(SEED)
    for i in range(100):
        H = Gp.copy()
        try:
            nx.double_edge_swap(
                H,
                nswap=max(10, 5 * H.number_of_edges()),
                max_tries=50000,
                seed=rng.randint(0, 10**6),
            )
        except nx.NetworkXError:
            pass
        null.append(Q(H, nx.community.louvain_communities(H, seed=SEED), None))
    null = np.array(null)
    nulld = {
        "Q_observed_unweighted": obs,
        "null_mean": float(null.mean()),
        "null_sd": float(null.std()),
        "z": float((obs - null.mean()) / null.std()) if null.std() > 0 else None,
        "p_empirical": float((1 + (null >= obs).sum()) / (1 + len(null))),
        "null_samples": null.tolist(),
    }
    return {
        "algos": table,
        "baselines": base,
        "agreement_NMI": agree,
        "geography": geo,
        "sweep": sweep,
        "stability": stab,
        "null": nulld,
        "gn_curve": gn_curve,
        "sets": algos,
    }


# ------------------------------------------------------------------ heavy tail comparison
def heavy_tail(degs, xmin_candidates=None, xmax=2000):
    d = np.array([x for x in degs if x >= 1])
    xs_all = np.arange(1, xmax + 1, dtype=float)
    best = None
    for xmin in xmin_candidates or sorted(set(d.astype(int)))[:-2]:
        tail = d[d >= xmin]
        if len(tail) < 8:
            continue
        xs = xs_all[xs_all >= xmin]
        # power law
        best_pl = (None, -1e18)
        for a in np.arange(1.2, 5.0001, 0.02):
            lp = -a * np.log(xs)
            z = lp.max() + np.log(np.exp(lp - lp.max()).sum())
            ll = -a * np.log(tail).sum() - len(tail) * z
            if ll > best_pl[1]:
                best_pl = (a, ll)
        a = best_pl[0]
        pdf = xs ** (-a)
        cdf = np.cumsum(pdf / pdf.sum())
        emp = np.array([(tail <= x).mean() for x in xs[: int(tail.max() - xmin + 1)]])
        ks = np.abs(cdf[: len(emp)] - emp).max()
        if best is None or ks < best[0]:
            best = (ks, int(xmin), tail, xs, a, best_pl[1])
    if best is None:
        return None
    ks, xmin, tail, xs, a, ll_pl = best
    n = len(tail)
    lx = np.log(tail)

    def ll_pointwise(logpdf_fn):
        lp = logpdf_fn(np.log(xs))
        m_ = lp.max()
        z = m_ + np.log(np.exp(lp - m_).sum())
        return logpdf_fn(lx) - z

    # exponential
    bl, be = -1e18, None
    for lam in np.arange(0.02, 3.0, 0.01):
        ll = ll_pointwise(lambda L, lam=lam: -lam * np.exp(L)).sum()
        if ll > bl:
            bl, be = ll, lam
    ll_exp_pt = ll_pointwise(lambda L, lam=be: -lam * np.exp(L))
    # lognormal
    bl2, bp = -1e18, None
    for mu in np.arange(-8, 4.01, 0.1):
        for sg in np.arange(0.2, 4.01, 0.1):
            ll = ll_pointwise(lambda L, mu=mu, sg=sg: -L - (L - mu) ** 2 / (2 * sg**2)).sum()
            if ll > bl2:
                bl2, bp = ll, (mu, sg)
    ll_ln_pt = ll_pointwise(lambda L, mu=bp[0], sg=bp[1]: -L - (L - mu) ** 2 / (2 * sg**2))
    ll_pl_pt = ll_pointwise(lambda L, a=a: -a * L)

    def vuong(p1, p2):
        diff = p1 - p2
        sd = diff.std(ddof=0)
        llr = diff.sum()
        z = llr / (sd * math.sqrt(len(diff))) if sd > 0 else 0.0
        return float(llr), float(z), float(math.erfc(abs(z) / math.sqrt(2)))

    return {
        "n_tail": int(n),
        "xmin": xmin,
        "alpha": float(a),
        "KS": float(ks),
        "exp_lambda": float(be),
        "lognormal_mu": float(bp[0]),
        "lognormal_sigma": float(bp[1]),
        "ll_powerlaw": float(ll_pl_pt.sum()),
        "ll_exponential": float(ll_exp_pt.sum()),
        "ll_lognormal": float(ll_ln_pt.sum()),
        "PL_vs_lognormal": dict(zip(("LLR", "z", "p"), vuong(ll_pl_pt, ll_ln_pt))),
        "PL_vs_exponential": dict(zip(("LLR", "z", "p"), vuong(ll_pl_pt, ll_exp_pt))),
    }


# ------------------------------------------------------------------ robustness
def lcc_frac(G, nodes_removed, N):
    H = G.subgraph([n for n in G if n not in nodes_removed])
    return max((len(c) for c in nx.connected_components(H)), default=0) / N


def removal_curve(G, order):
    N = G.number_of_nodes()
    rem = set()
    ys = [lcc_frac(G, rem, N)]
    for n in order:
        rem.add(n)
        ys.append(lcc_frac(G, rem, N))
    return np.array(ys)


def adaptive_degree_order(G):
    H = G.copy()
    order = []
    while H.number_of_nodes():
        n = max(H.degree, key=lambda kv: (kv[1], kv[0]))[0]
        order.append(n)
        H.remove_node(n)
    return order


def robustness(G, runs=50):
    nodes = list(G.nodes())
    rng = random.Random(SEED)
    rnd = np.mean([removal_curve(G, rng.sample(nodes, len(nodes))) for _ in range(runs)], axis=0)
    bet = nx.betweenness_centrality(G)
    curves = {
        "random": rnd,
        "degree (adaptive)": removal_curve(G, adaptive_degree_order(G)),
        "betweenness (static)": removal_curve(G, sorted(nodes, key=lambda n: (-bet[n], n))),
    }
    out = {}
    for k, y in curves.items():
        N = len(y) - 1
        x = np.arange(N + 1) / N
        half = y[0] / 2
        f50 = next((float(x[i]) for i in range(len(y)) if y[i] <= half), 1.0)
        out[k] = {
            "R": float(y.mean()),
            "f_half_of_initial_LCC": f50,
            "LCC_initial": float(y[0]),
            "LCC_at_5pct": float(y[max(1, round(0.05 * N))]),
            "LCC_at_10pct": float(y[max(1, round(0.10 * N))]),
        }
    return out, curves


def single_node_criticality(G, lab, top=10):
    N = G.number_of_nodes()
    base = max(len(c) for c in nx.connected_components(G))
    base_cc = nx.number_connected_components(G)
    rows = []
    for n in G:
        H = G.copy()
        H.remove_node(n)
        cc = list(nx.connected_components(H))
        lcc = max((len(c) for c in cc), default=0)
        rows.append(
            {
                "node": lab[n],
                "deg": G.degree(n),
                "LCC_after": lcc,
                "LCC_drop": base - lcc,
                "components_after": len(cc),
                "delta_components": len(cc) - base_cc,
            }
        )
    df = pd.DataFrame(rows).sort_values(["LCC_drop", "delta_components", "deg"], ascending=False)
    return df.head(top).to_dict("records"), df


# ------------------------------------------------------------------ diffusion (independent cascade)
def ic_spread(adj, seeds_all, runs, rng):
    """adj[u] = list of (v, p). Return expected number of activated nodes (incl. seed) per seed node."""
    res = {}
    for s in seeds_all:
        tot = 0
        for _ in range(runs):
            active, frontier = {s}, [s]
            while frontier:
                nxt = []
                for u in frontier:
                    for v, p in adj[u]:
                        if v not in active and rng.random() < p:
                            active.add(v)
                            nxt.append(v)
                frontier = nxt
            tot += len(active)
        res[s] = tot / runs
    return res


def spearman(a, b):
    ra, rb = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    return float(np.corrcoef(ra, rb)[0, 1])


def diffusion_C(L, runs=400):
    GC = L["C"]["D"]
    lab = L["C"]["lab"]
    inS = dict(GC.in_degree(weight="weight"))
    out = {}
    rng = random.Random(SEED)
    pr, bet = pagerank(GC), nx.betweenness_centrality(L["C"]["U"])
    deg = dict(L["C"]["U"].degree())
    nodes = list(GC.nodes())
    variants = {}
    # direction: supplier -> buyer (the edge direction source -> target is seller -> buyer)
    for beta in (0.1, 0.2):
        variants[f"uniform p={beta}"] = {u: [(v, beta) for v in GC.successors(u)] for u in nodes}
    variants["dependency share p=w/in-strength"] = {
        u: [(v, min(1.0, GC[u][v]["weight"] / inS[v])) for v in GC.successors(u)] for u in nodes
    }
    for name, adj in variants.items():
        sp = ic_spread(adj, nodes, runs, rng)
        top = sorted(sp.items(), key=lambda kv: -kv[1])[:10]
        out[name] = {
            "top10": [(lab[k], float(v)) for k, v in top],
            "mean_spread": float(np.mean(list(sp.values()))),
            "spearman_degree": spearman([sp[n] for n in nodes], [deg[n] for n in nodes]),
            "spearman_pagerank": spearman([sp[n] for n in nodes], [pr[n] for n in nodes]),
            "spearman_betweenness": spearman([sp[n] for n in nodes], [bet[n] for n in nodes]),
            "all": {lab[k]: float(v) for k, v in sp.items()},
        }
    return out


def diffusion_B(L, runs=300):
    GBu = L["B"]["U"]
    lab = L["B"]["lab"]
    rng = random.Random(SEED)
    nodes = list(GBu.nodes())
    out = {}
    pr, bet, deg = pagerank(L["B"]["D"]), nx.betweenness_centrality(GBu), dict(GBu.degree())
    for beta in (0.3, 0.6):
        adj = {u: [(v, beta) for v in GBu.neighbors(u)] for u in nodes}
        sp = ic_spread(adj, nodes, runs, rng)
        top = sorted(sp.items(), key=lambda kv: -kv[1])[:10]
        out[f"uniform p={beta}"] = {
            "top10": [(lab[k], float(v)) for k, v in top],
            "mean_spread": float(np.mean(list(sp.values()))),
            "max_spread": float(max(sp.values())),
            "spearman_degree": spearman([sp[n] for n in nodes], [deg[n] for n in nodes]),
            "spearman_betweenness": spearman([sp[n] for n in nodes], [bet[n] for n in nodes]),
        }
    return out


# ------------------------------------------------------------------ layer-specific analyses
def layer_A_periods(L):
    e = L["A"]["edges"].copy()
    lab = L["A"]["lab"]
    e["year"] = e.year.astype(int)
    rows = []
    for y, g in e.groupby("year"):
        dst = g.target.map(lab).value_counts()
        rows.append(
            {
                "year": int(y),
                "edges": int(len(g)),
                "pairs": int(g[["source", "target"]].drop_duplicates().shape[0]),
                "nodes": int(len(set(g.source) | set(g.target))),
                "commodities": int(g.commodity_code.nunique()),
                "top_destination": f"{dst.index[0]} ({dst.iloc[0]})",
            }
        )
    periods = {"2021": e[e.year == 2021], "2025-2026": e[e.year.isin([2025, 2026])]}
    pr = {
        k: set(map(tuple, v[["source", "target"]].drop_duplicates().to_numpy()))
        for k, v in periods.items()
    }
    nd = {k: set(v.source) | set(v.target) for k, v in periods.items()}
    cm = {k: set(v.commodity_code) for k, v in periods.items()}
    j = lambda a, b: len(a & b) / len(a | b) if a | b else 0.0  # noqa: E731
    return {
        "by_year": rows,
        "jaccard_pairs_2021_vs_2025_26": j(pr["2021"], pr["2025-2026"]),
        "jaccard_nodes": j(nd["2021"], nd["2025-2026"]),
        "shared_nodes": len(nd["2021"] & nd["2025-2026"]),
        "jaccard_commodities": j(cm["2021"], cm["2025-2026"]),
    }


def layer_C_sensitivity(L, comm):
    GC, GCu, lab = L["C"]["D"], L["C"]["U"], L["C"]["lab"]
    eC = L["C"]["edges"]
    res = {}

    def summarize(Gu, name, weight):
        comps = list(nx.connected_components(Gu))
        lc = Gu.subgraph(max(comps, key=len))
        s = nx.community.louvain_communities(Gu, weight=weight, seed=SEED)
        return {
            "nodes": Gu.number_of_nodes(),
            "edges": Gu.number_of_edges(),
            "density": nx.density(Gu),
            "components": len(comps),
            "lcc_share": len(lc) / Gu.number_of_nodes(),
            "diameter_lcc": nx.diameter(lc),
            "avg_path_lcc": nx.average_shortest_path_length(lc),
            "avg_clustering": nx.average_clustering(Gu),
            "louvain_communities": len(s),
            "louvain_Q": Q(Gu, s, weight),
        }

    res["baseline_weighted"] = summarize(GCu, "base", "weight")
    res["baseline_unweighted_louvain"] = summarize(GCu, "base", None)
    labw = to_labels(nx.community.louvain_communities(GCu, weight="weight", seed=SEED))
    labu = to_labels(nx.community.louvain_communities(GCu, weight=None, seed=SEED))
    res["NMI_weighted_vs_unweighted_louvain"] = nmi(labw, labu)
    deg = dict(GCu.degree())
    ranked = sorted(deg, key=lambda n: -deg[n])
    for k in (1, 2):
        H = GCu.copy()
        H.remove_nodes_from(ranked[:k])
        res[f"remove_top{k}"] = {
            "removed": [lab[n] for n in ranked[:k]],
            **summarize(H, f"top{k}", "weight"),
        }
    high = eC[eC.extraction_confidence == "High"]
    H = nx.Graph()
    for r in high.itertuples():
        H.add_edge(r.source, r.target, weight=float(r.v))
    comps = list(nx.connected_components(H))
    res["high_confidence_only"] = {
        "nodes": H.number_of_nodes(),
        "edges": H.number_of_edges(),
        "components": len(comps),
        "lcc": max(len(c) for c in comps),
    }
    mutual = nx.Graph()
    for u, v in GC.edges():
        if GC.has_edge(v, u) and not mutual.has_edge(u, v):
            mutual.add_edge(u, v, weight=GC[u][v]["weight"] + GC[v][u]["weight"])
    comps = list(nx.connected_components(mutual))
    res["reciprocal_pairs_only"] = {
        "nodes": mutual.number_of_nodes(),
        "edges": mutual.number_of_edges(),
        "components": len(comps),
        "lcc": max(len(c) for c in comps),
    }
    # concentration with and without Jakarta
    inS = dict(GC.in_degree(weight="weight"))
    outS = dict(GC.out_degree(weight="weight"))
    tot = sum(inS.values())
    res["top3_in_share"] = sum(sorted(inS.values(), reverse=True)[:3]) / tot
    res["top3_out_share"] = sum(sorted(outS.values(), reverse=True)[:3]) / tot
    res["total_idr_bn"] = tot
    res["max_out_degree_directed"] = int(max(d for _, d in GC.out_degree()))
    res["max_in_degree_directed"] = int(max(d for _, d in GC.in_degree()))
    return res


def island_flow_C(L):
    eC, isl = L["C"]["edges"], L["C"]["isl"]
    df = pd.DataFrame({"from": eC.source.map(isl), "to": eC.target.map(isl), "v": eC.v})
    m = df.pivot_table(index="from", columns="to", values="v", aggfunc="sum", fill_value=0.0)
    order = ["Sumatra", "Java", "Bali-Nusa Tenggara", "Kalimantan", "Sulawesi", "Maluku", "Papua"]
    order = [o for o in order if o in m.index or o in m.columns]
    m = m.reindex(index=order, columns=order, fill_value=0.0)
    intra = float(np.trace(m.to_numpy()) / m.to_numpy().sum())
    return m, intra


def cross_layer(L):
    B, C = L["B"], L["C"]
    pairsB = {tuple(sorted((u[:2], v[:2]))) for u, v in B["U"].edges() if u[:2] != v[:2]}
    pairsC = {tuple(sorted((u, v))) for u, v in C["U"].edges()}
    inter_prov_B = len(pairsB)
    degB = Counter()
    for a, b in pairsB:
        degB[a] += 1
        degB[b] += 1
    provs = list(C["D"].nodes())
    degC = dict(C["U"].degree())
    A_nodes, B_nodes = set(L["A"]["D"]), set(B["D"])
    sh = sorted(A_nodes & B_nodes)
    return {
        "B_interprovince_pairs": inter_prov_B,
        "B_pairs_also_in_C": len(pairsB & pairsC),
        "C_pairs": len(pairsC),
        "jaccard_B_C": len(pairsB & pairsC) / len(pairsB | pairsC),
        "share_of_B_pairs_in_C": len(pairsB & pairsC) / inter_prov_B if inter_prov_B else None,
        "spearman_degree_Brollup_vs_C": spearman(
            [degB.get(p, 0) for p in provs], [degC[p] for p in provs]
        ),
        "B_intra_province_edges": int(sum(1 for u, v in B["U"].edges() if u[:2] == v[:2])),
        "A_B_shared_nodes": [L["A"]["lab"][n] for n in sh],
        "A_B_shared_count": len(sh),
        "union_kab_nodes": len(A_nodes | B_nodes),
    }


# ------------------------------------------------------------------ figures
def top_comm_colors(sets, k=len(CAT)):
    sets = sorted(sets, key=len, reverse=True)
    m = {}
    for i, c in enumerate(sets):
        for n in c:
            m[n] = CAT[i] if i < k else OTHER
    return m


def legend_for(sets, ax, loc, k=6, labfn=None, title=None):
    sets = sorted(sets, key=len, reverse=True)[:k]
    h = [
        Line2D(
            [0],
            [0],
            marker="o",
            ls="",
            color=CAT[i],
            markersize=7,
            label=(labfn(c) if labfn else f"K{i + 1} ({len(c)})"),
        )
        for i, c in enumerate(sets)
    ]
    leg = ax.legend(
        handles=h,
        loc=loc,
        fontsize=7,
        frameon=True,
        framealpha=0.9,
        title=title,
        title_fontsize=7.5,
        borderpad=0.5,
    )
    leg.get_frame().set_edgecolor("#DDD")


def style_geo(ax):
    ax.set_aspect("equal")
    ax.grid(color="#EEF0F3", lw=0.6)
    ax.set_xlabel("Bujur (°BT)", fontsize=8, color=MUTED)
    ax.set_ylabel("Lintang (°)", fontsize=8, color=MUTED)
    ax.tick_params(labelsize=7, colors=MUTED)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#CCC")


def fig_C(L, comm, cen, path):
    GCu, GC, lab, coords = L["C"]["U"], L["C"]["D"], L["C"]["lab"], L["coords"]
    pos = {n: coords[n] for n in GCu}
    col = top_comm_colors(comm["sets"]["Louvain"])
    pr = pagerank(GC)
    fig, ax = plt.subplots(figsize=(10.2, 4.3))
    wts = np.array([GCu[u][v]["weight"] for u, v in GCu.edges()])
    order = np.argsort(wts)
    for i in order:
        u, v = list(GCu.edges())[i]
        w = wts[i]
        lw = 0.3 + 3.2 * (math.log10(w + 1) / math.log10(wts.max() + 1)) ** 1.6
        same = col[u] == col[v]
        (x1, y1), (x2, y2) = pos[u], pos[v]
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(
                arrowstyle="-",
                lw=lw,
                color=col[u] if same else EDGE,
                alpha=0.55 if same else 0.28,
                connectionstyle="arc3,rad=0.12",
                shrinkA=0,
                shrinkB=0,
            ),
            zorder=1,
        )
    sz = {n: 30 + 2600 * pr[n] for n in GCu}
    ax.scatter(
        [pos[n][0] for n in GCu],
        [pos[n][1] for n in GCu],
        s=[sz[n] for n in GCu],
        c=[col[n] for n in GCu],
        edgecolors="white",
        linewidths=0.8,
        zorder=3,
    )
    top = sorted(GCu, key=lambda n: -pr[n])[:9] + [
        n
        for n in GCu
        if lab[n] in ("Papua Selatan", "Sumatera Utara", "Kalimantan Timur", "Sulawesi Selatan")
    ]
    offs = {
        "DKI Jakarta": (-8, 11),
        "Jawa Barat": (2, -16),
        "Banten": (-38, -2),
        "Jawa Timur": (6, -15),
        "Jawa Tengah": (-12, 11),
        "Lampung": (-44, -4),
        "Kalimantan Timur": (-20, 9),
    }
    for n in dict.fromkeys(top):
        dx, dy = offs.get(lab[n], (7, 5))
        ax.annotate(
            lab[n],
            pos[n],
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7,
            color=INK,
            zorder=4,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75),
        )
    legend_for(
        comm["sets"]["Louvain"], ax, "upper right", k=4, title="Komunitas Louvain (jumlah provinsi)"
    )
    ax.set_title(
        "Lapisan C: perdagangan antarprovinsi 2024 (posisi = ibu kota provinsi; ukuran = PageRank; "
        "tebal sisi = log nilai)",
        loc="left",
        fontsize=8.5,
    )
    style_geo(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_B(L, comm, path):
    GBu, lab, coords = L["B"]["U"], L["B"]["lab"], L["coords"]
    pos = {n: coords[n] for n in GBu}
    col = top_comm_colors(comm["sets"]["Louvain"])
    bet = nx.betweenness_centrality(GBu)
    eB = L["B"]["edges"]
    kind = {}
    for r in eB.itertuples():
        kind[frozenset((r.source, r.target))] = r.layer
    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    for u, v in GBu.edges():
        k = kind.get(frozenset((u, v)), "pioneer_sea_route")
        (x1, y1), (x2, y2) = pos[u], pos[v]
        same = col[u] == col[v]
        lw, ls = {
            "ferry_crossing": (1.3, "-"),
            "pioneer_sea_route": (0.7, (0, (3, 1.5))),
            "toll_sea_route": (0.9, (0, (1, 1.5))),
        }[k]
        ax.plot(
            [x1, x2],
            [y1, y2],
            color=col[u] if same else EDGE,
            lw=lw,
            ls=ls,
            alpha=0.75 if same else 0.4,
            zorder=1,
            solid_capstyle="round",
        )
    ax.scatter(
        [pos[n][0] for n in GBu],
        [pos[n][1] for n in GBu],
        s=[22 + 1100 * bet[n] for n in GBu],
        c=[col[n] for n in GBu],
        edgecolors="white",
        linewidths=0.6,
        zorder=3,
    )
    for n in sorted(GBu, key=lambda n: -bet[n])[:9]:
        ax.annotate(
            lab[n],
            pos[n],
            xytext=(6, 5),
            textcoords="offset points",
            fontsize=7,
            color=INK,
            zorder=4,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75),
        )
    legend_for(
        comm["sets"]["Louvain"],
        ax,
        "upper left",
        k=8,
        title="8 komunitas terbesar (warna); abu = lainnya",
    )
    h = [
        Line2D([0], [0], color=INK, lw=1.3, label="penyeberangan (tak berarah)"),
        Line2D([0], [0], color=INK, lw=0.7, ls=(0, (3, 1.5)), label="trayek perintis"),
        Line2D([0], [0], color=INK, lw=0.9, ls=(0, (1, 1.5)), label="trayek tol laut"),
    ]
    ax.add_artist(ax.legend(handles=h, loc="lower left", fontsize=7, frameon=True, framealpha=0.9))
    ax.set_title(
        "Lapisan B: konektivitas logistik 2023–2025 (posisi = rerata koordinat pelabuhan; ukuran = betweenness; "
        f"{len(comm['sets']['Louvain'])} komunitas Louvain)",
        loc="left",
        fontsize=8.5,
    )
    style_geo(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_A(L, comm, path):
    GA, GAu = L["A"]["D"], L["A"]["U"]
    lab = {
        k: v.replace("Kep. Siau Tagulandang Biaro", "Siau Tagulandang Biaro")
        for k, v in L["A"]["lab"].items()
    }
    col = top_comm_colors(comm["sets"]["Louvain"])
    pos, xoff = {}, 0.0
    comps = sorted(nx.connected_components(GAu), key=len, reverse=True)
    for comp in comps:
        sub = GAu.subgraph(comp)
        if len(comp) > 8:
            pc = nx.spring_layout(
                sub, seed=SEED, k=1.4 / math.sqrt(len(comp)), iterations=500, scale=1.6
            )
            w_ = 2.3
        elif len(comp) > 2:
            pc = nx.spring_layout(sub, seed=SEED, scale=0.9)
            w_ = 1.2
        else:
            pc = nx.spring_layout(sub, seed=SEED, scale=0.5)
            w_ = 0.7
        for n_, (x_, y_) in pc.items():
            pos[n_] = (x_ + xoff + w_, y_)
        xoff += 2 * w_ + 0.25
    inS = dict(GA.in_degree(weight="weight"))
    outS = dict(GA.out_degree(weight="weight"))
    fig, ax = plt.subplots(figsize=(10.2, 4.3))
    nx.draw_networkx_edges(
        GA,
        pos,
        ax=ax,
        edge_color="#8A94A3",
        width=[0.7 + 0.9 * GA[u][v]["weight"] for u, v in GA.edges()],
        arrows=True,
        arrowsize=9,
        alpha=0.65,
        node_size=[80 + 55 * (inS[n] + outS[n]) for n in GA],
        connectionstyle="arc3,rad=0.06",
    )
    nx.draw_networkx_nodes(
        GA,
        pos,
        ax=ax,
        node_color=[col[n] for n in GA],
        node_size=[80 + 55 * (inS[n] + outS[n]) for n in GA],
        edgecolors="white",
        linewidths=0.7,
    )
    for n in GA:
        big = inS[n] + outS[n] >= 6
        ax.annotate(
            lab[n],
            pos[n],
            xytext=(0, 0.5 * math.sqrt(80 + 55 * (inS[n] + outS[n])) + 3),
            textcoords="offset points",
            ha="center",
            fontsize=6.4 if not big else 7.5,
            color=INK,
            fontweight="bold" if big else "normal",
        )
    legend_for(comm["sets"]["Louvain"], ax, "upper right", k=4, title="Komunitas Louvain")
    ax.set_title(
        "Lapisan A: perdagangan komoditas kabupaten/kota (panah = asal → tujuan; ukuran = strength total; "
        "tebal = jumlah komoditas)",
        loc="left",
        fontsize=8.5,
    )
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_comm_island(L, comm, path):
    fig, axs = plt.subplots(1, 2, figsize=(10.2, 4.0), gridspec_kw={"width_ratios": [1.5, 1]})
    for ax, key, k in ((axs[0], "B", 12), (axs[1], "C", 4)):
        sets = sorted(comm[key]["sets"]["Louvain"], key=len, reverse=True)[:k]
        isls = [
            "Sumatra",
            "Java",
            "Bali-Nusa Tenggara",
            "Kalimantan",
            "Sulawesi",
            "Maluku",
            "Papua",
        ]
        isl = L[key]["isl"]
        M = np.array([[sum(1 for n in c if isl[n] == g) for g in isls] for c in sets], dtype=float)
        im = ax.imshow(M, cmap="Blues", aspect="auto", vmin=0)
        ax.set_xticks(range(len(isls)))
        ax.set_xticklabels(
            ["Sumatra", "Jawa", "Bali-NT", "Kalimantan", "Sulawesi", "Maluku", "Papua"],
            rotation=35,
            ha="right",
            fontsize=7.5,
        )
        ax.set_yticks(range(len(sets)))
        ax.set_yticklabels([f"K{i + 1} (n={len(c)})" for i, c in enumerate(sets)], fontsize=7.5)
        for i in range(M.shape[0]):
            for j in range(M.shape[1]):
                if M[i, j]:
                    ax.text(
                        j,
                        i,
                        int(M[i, j]),
                        ha="center",
                        va="center",
                        fontsize=7.5,
                        color="white" if M[i, j] > M.max() * 0.55 else INK,
                    )
        ax.set_title(
            f"Lapisan {key}: komunitas Louvain × kelompok pulau"
            + (" (12 terbesar)" if key == "B" else ""),
            loc="left",
            fontsize=8.5,
        )
        for s in ax.spines.values():
            s.set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_robust(curves, path):
    fig, axs = plt.subplots(1, 3, figsize=(10.2, 3.2), sharey=True)
    sty = {
        "random": (MUTED, "-"),
        "degree (adaptive)": ("#D55E00", "-"),
        "betweenness (static)": ("#0072B2", "--"),
    }
    names = {
        "random": "acak (rerata 50×)",
        "degree (adaptive)": "degree tertinggi (adaptif)",
        "betweenness (static)": "betweenness tertinggi",
    }
    for ax, key, nm in zip(
        axs, "ABC", ("A: perdagangan kab/kota", "B: logistik", "C: antarprovinsi")
    ):
        for k, y in curves[key].items():
            x = np.arange(len(y)) / (len(y) - 1)
            ax.plot(x, y, color=sty[k][0], ls=sty[k][1], lw=1.6, label=names[k])
        ax.set_title(nm, loc="left", fontsize=9)
        ax.set_xlabel("proporsi simpul dihapus", fontsize=8)
        ax.grid(alpha=0.25)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
    axs[0].set_ylabel("komponen terbesar / N awal", fontsize=8)
    axs[0].legend(fontsize=7, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_island_flow(m, intra, path):
    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    v = m.to_numpy() / 1000.0
    names = {
        "Sumatra": "Sumatra",
        "Java": "Jawa",
        "Bali-Nusa Tenggara": "Bali-NT",
        "Kalimantan": "Kalimantan",
        "Sulawesi": "Sulawesi",
        "Maluku": "Maluku",
        "Papua": "Papua",
    }
    im = ax.imshow(np.log10(v + 1), cmap="YlGnBu")
    ax.set_xticks(range(len(m.columns)))
    ax.set_xticklabels([names[c] for c in m.columns], rotation=35, ha="right", fontsize=8)
    ax.set_yticks(range(len(m.index)))
    ax.set_yticklabels([names[c] for c in m.index], fontsize=8)
    for i in range(v.shape[0]):
        for j in range(v.shape[1]):
            if v[i, j] > 0.05:
                ax.text(
                    j,
                    i,
                    f"{v[i, j]:.0f}" if v[i, j] >= 10 else f"{v[i, j]:.1f}",
                    ha="center",
                    va="center",
                    fontsize=7.5,
                    color="white" if np.log10(v[i, j] + 1) > 1.7 else INK,
                )
    ax.set_xlabel("pulau tujuan (pembeli)", fontsize=8)
    ax.set_ylabel("pulau asal (penjual)", fontsize=8)
    ax.set_title(
        f"Nilai arus antarpulau, Rp triliun (warna log); {intra * 100:.0f}% di dalam pulau",
        loc="left",
        fontsize=8.5,
    )
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_degree(L, tails, path):
    fig, axs = plt.subplots(1, 2, figsize=(8.6, 3.3))
    for ax, key, col in zip(axs, "BC", ("#D55E00", "#0072B2")):
        d = np.array(sorted(dict(L[key]["U"].degree()).values()))
        d = d[d > 0]
        xs = np.unique(d)
        ccdf = np.array([(d >= x).mean() for x in xs])
        ax.loglog(xs, ccdf, "o", color=col, ms=5, label="data (CCDF)")
        t = tails[key]
        x0 = t["xmin"]
        xx = np.arange(x0, d.max() + 1)
        sup = np.arange(x0, 2001)

        def ccdf_model(logpdf):
            lp_ = logpdf(np.log(sup))
            p = np.exp(lp_ - lp_.max())
            p /= p.sum()
            c = p[::-1].cumsum()[::-1]
            return np.array([c[int(x - x0)] for x in xx]) * (d >= x0).mean()

        ax.loglog(
            xx,
            ccdf_model(lambda L_, a=t["alpha"]: -a * L_),
            "-",
            color=INK,
            lw=1.4,
            label=f"hukum pangkat α={t['alpha']:.2f}",
        )
        ax.loglog(
            xx,
            ccdf_model(
                lambda L_, m=t["lognormal_mu"], s=t["lognormal_sigma"]: (
                    -L_ - (L_ - m) ** 2 / (2 * s**2)
                )
            ),
            "--",
            color="#009E73",
            lw=1.4,
            label="log-normal",
        )
        ax.loglog(
            xx,
            ccdf_model(lambda L_, lam=t["exp_lambda"]: -lam * np.exp(L_)),
            ":",
            color="#CC79A7",
            lw=1.6,
            label="eksponensial",
        )
        ax.set_title(
            f"Lapisan {key}: distribusi derajat dan tiga model ekor (x ≥ {x0})",
            loc="left",
            fontsize=8.5,
        )
        ax.set_xlabel("derajat k (log)", fontsize=8)
        ax.set_ylabel("P(K ≥ k) (log)", fontsize=8)
        ax.grid(alpha=0.25, which="both")
        ax.legend(fontsize=7, frameon=False, loc="lower left")
        from matplotlib.ticker import NullFormatter

        tk = [t_ for t_ in (1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30) if t_ <= d.max()]
        ax.set_xticks(tk)
        ax.set_xticklabels([str(t_) for t_ in tk], fontsize=7.5)
        ax.xaxis.set_minor_formatter(NullFormatter())
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_null(comm, path):
    fig, axs = plt.subplots(1, 3, figsize=(10.2, 2.9))
    for ax, key, nm in zip(axs, "ABC", ("A", "B", "C")):
        n = comm[key]["null"]
        ax.hist(n["null_samples"], bins=18, color="#C9CED6", edgecolor="white")
        ax.axvline(n["Q_observed_unweighted"], color="#D55E00", lw=2)
        ax.set_title(
            f"Lapisan {nm}: Q teramati {n['Q_observed_unweighted']:.3f}; z = {n['z']:.1f}",
            loc="left",
            fontsize=8.5,
        )
        ax.set_xlabel("modularity Louvain, 100 graf acak (derajat tetap)", fontsize=7.5)
        ax.grid(alpha=0.25)
    axs[0].set_ylabel("jumlah graf", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def fig_diffusion(L, dC, path):
    fig, axs = plt.subplots(1, 2, figsize=(10.2, 3.6))
    key = "dependency share p=w/in-strength"
    top = dC[key]["top10"]
    ax = axs[0]
    ax.barh([t[0] for t in top][::-1], [t[1] for t in top][::-1], color="#0072B2")
    for i, (nm, v) in enumerate(top[::-1]):
        ax.text(v + 0.1, i, f"{v:.1f}", va="center", fontsize=7.5)
    ax.set_title(
        "Lapisan C: 10 provinsi penyebar guncangan terbesar\n(model kaskade bebas, p = pangsa ketergantungan)",
        loc="left",
        fontsize=8.5,
    )
    ax.set_xlabel("rerata jumlah provinsi terdampak (termasuk asal)", fontsize=8)
    ax.tick_params(labelsize=8)
    ax = axs[1]
    labC = L["C"]["lab"]
    pr = pagerank(L["C"]["D"])
    xs = [pr[n] for n in L["C"]["D"]]
    ys = [dC[key]["all"][labC[n]] for n in L["C"]["D"]]
    ax.scatter(xs, ys, s=28, color="#0072B2", alpha=0.8)
    for n in L["C"]["D"]:
        if dC[key]["all"][labC[n]] > sorted(ys)[-6]:
            ax.annotate(
                labC[n],
                (pr[n], dC[key]["all"][labC[n]]),
                xytext=(4, 3),
                textcoords="offset points",
                fontsize=7,
            )
    ax.set_xlabel("PageRank", fontsize=8)
    ax.set_ylabel("rerata penyebaran", fontsize=8)
    ax.set_title(
        f"Penyebaran vs PageRank (Spearman ρ = {dC[key]['spearman_pagerank']:.2f})",
        loc="left",
        fontsize=8.5,
    )
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


# ------------------------------------------------------------------ gephi export
def export_gephi(L, comm, key, cen_df, layout, path):
    G = L[key]["D"].copy()
    lab = L[key]["lab"]
    col = top_comm_colors(comm[key]["sets"]["Louvain"])
    com_id = {
        n: i
        for i, c in enumerate(sorted(comm[key]["sets"]["Louvain"], key=len, reverse=True))
        for n in c
    }
    scale = 1.0
    for n in G.nodes():
        r = cen_df.loc[n]
        hexc = col[n].lstrip("#")
        rgb = tuple(int(hexc[i : i + 2], 16) for i in (0, 2, 4))
        x, y = layout[n]
        G.nodes[n].update(
            {
                "label": lab[n],
                "island": L[key]["isl"][n],
                "community_louvain": int(com_id[n]),
                "degree": float(r.degree),
                "betweenness": float(r.betweenness),
                "pagerank": float(r.pagerank),
                "viz": {
                    "color": {"r": rgb[0], "g": rgb[1], "b": rgb[2], "a": 1.0},
                    "size": float(8 + 120 * r.pagerank / cen_df.pagerank.max() ** 1 * 0.2),
                    "position": {"x": float(x * scale), "y": float(y * scale), "z": 0.0},
                },
            }
        )
    for u, v, d in G.edges(data=True):
        d["weight"] = float(d.get("weight", 1.0))
    nx.write_gexf(G, path)


def centrality_table(L, key):
    GU, GD, lab = L[key]["U"], L[key]["D"], L[key]["lab"]
    try:
        ev = nx.eigenvector_centrality(GU, max_iter=3000, tol=1e-8)
    except nx.PowerIterationFailedConvergence:
        ev = nx.eigenvector_centrality_numpy(GU)
    df = pd.DataFrame({"id": list(GU.nodes())})
    df["label"] = df.id.map(lab)
    df["island_group"] = df.id.map(L[key]["isl"])
    df["degree"] = df.id.map(nx.degree_centrality(GU))
    df["closeness"] = df.id.map(nx.closeness_centrality(GU))
    df["betweenness"] = df.id.map(nx.betweenness_centrality(GU))
    df["eigenvector"] = df.id.map(ev)
    df["pagerank"] = df.id.map(pagerank(GD))
    df["in_degree"] = df.id.map(dict(GD.in_degree()))
    df["out_degree"] = df.id.map(dict(GD.out_degree()))
    df["in_strength"] = df.id.map(dict(GD.in_degree(weight="weight")))
    df["out_strength"] = df.id.map(dict(GD.out_degree(weight="weight")))
    df["core_number"] = df.id.map(nx.core_number(GU))
    return df.set_index("id", drop=False)


def structure_extra(L, key):
    GU, GD = L[key]["U"], L[key]["D"]
    isl = L[key]["isl"]
    comps = sorted(nx.connected_components(GU), key=len, reverse=True)
    lcc = GU.subgraph(comps[0])
    out = {
        "degree_assortativity": float(nx.degree_assortativity_coefficient(GU))
        if GU.number_of_edges() > 1
        else None,
        "max_core": int(max(nx.core_number(GU).values())),
        "cut_vertices": len(list(nx.articulation_points(GU))),
        "bridges": len(list(nx.bridges(GU))),
        "mean_degree": float(np.mean([d for _, d in GU.degree()])),
        "max_degree": int(max(d for _, d in GU.degree())),
        "median_degree": float(np.median([d for _, d in GU.degree()])),
        "degree_sd": float(np.std([d for _, d in GU.degree()])),
        "isolates_in_undirected": int(sum(1 for _, d in GU.degree() if d == 0)),
        "lcc_nodes": lcc.number_of_nodes(),
        "lcc_edges": lcc.number_of_edges(),
        "edges_same_island_share": float(np.mean([isl[u] == isl[v] for u, v in GU.edges()])),
    }
    H = GU.copy()
    nx.set_node_attributes(H, isl, "island")
    try:
        out["island_assortativity"] = float(nx.attribute_assortativity_coefficient(H, "island"))
    except Exception:
        out["island_assortativity"] = None
    return out


def b_sublayers(L):
    eB, lab = L["B"]["edges"], L["B"]["lab"]
    res = {}
    for name, g in eB.groupby("layer"):
        H = nx.Graph()
        H.add_edges_from(zip(g.source, g.target))
        comps = sorted(nx.connected_components(H), key=len, reverse=True)
        res[name] = {
            "edge_records": int(len(g)),
            "nodes": H.number_of_nodes(),
            "pairs": H.number_of_edges(),
            "components": len(comps),
            "lcc": len(comps[0]),
            "density": nx.density(H),
            "max_degree": int(max(d for _, d in H.degree())),
        }
    both = set(
        map(
            frozenset,
            zip(eB[eB.layer == "ferry_crossing"].source, eB[eB.layer == "ferry_crossing"].target),
        )
    ) & set(
        map(
            frozenset,
            zip(eB[eB.layer != "ferry_crossing"].source, eB[eB.layer != "ferry_crossing"].target),
        )
    )
    res["pairs_in_both_sublayers"] = len(both)
    nf = set(eB[eB.layer == "ferry_crossing"].source) | set(eB[eB.layer == "ferry_crossing"].target)
    npio = set(eB[eB.layer != "ferry_crossing"].source) | set(
        eB[eB.layer != "ferry_crossing"].target
    )
    res["nodes_in_both_sublayers"] = len(nf & npio)
    res["nodes_only_ferry"] = len(nf - npio)
    res["nodes_only_pioneer"] = len(npio - nf)
    return res


def conv(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.ndarray,)):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o))


def main():
    L = load_layers()
    R = {
        "meta": {
            "seed": SEED,
            "networkx": nx.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "igraph": getattr(ig, "__version__", None),
            "leiden_available": ig is not None,
        }
    }
    comm, cen_tables = {}, {}
    for key in "ABC":
        print("layer", key, flush=True)
        stats = basic_stats(L[key]["D"], L[key]["U"], key)
        cen, _ = centralities(
            L[key]["D"], L[key]["U"], L[key]["lab"], weight="weight" if key != "B" else None
        )
        cen_tables[key] = centrality_table(L, key)
        comm[key] = community_suite(L, key)
        R[key] = {
            "stats": stats,
            "extra": structure_extra(L, key),
            "communities": {k: v for k, v in comm[key].items() if k not in ("sets", "gn_curve")},
            "gn_curve": comm[key]["gn_curve"],
        }
        # membership table
        louv = {
            n: i
            for i, c in enumerate(sorted(comm[key]["sets"]["Louvain"], key=len, reverse=True))
            for n in c
        }
        gnl = {
            n: i
            for i, c in enumerate(sorted(comm[key]["sets"]["Girvan-Newman"], key=len, reverse=True))
            for n in c
        }
        t = cen_tables[key].copy()
        t["community_louvain"] = t.id.map(louv)
        t["community_girvan_newman"] = t.id.map(gnl)
        t.to_csv(OUT / f"nodes_analysis_{key}.csv", index=False)
        t.to_csv(FINAL / "analysis" / f"node_metrics_layer_{key}.csv", index=False)
        cen_tables[key] = t.set_index("id", drop=False)

    # heavy tails
    tails = {}
    for key in "BC":
        tails[key] = heavy_tail(list(dict(L[key]["U"].degree()).values()))
        R[key]["heavy_tail"] = tails[key]

    # B sublayers, A periods, C sensitivity, cross layer, island flows
    R["B"]["sublayers"] = b_sublayers(L)
    R["A"]["periods"] = layer_A_periods(L)
    R["C"]["sensitivity"] = layer_C_sensitivity(L, comm["C"])
    m, intra = island_flow_C(L)
    R["C"]["island_flow_idr_bn"] = m.round(1).to_dict()
    R["C"]["intra_island_share"] = intra
    R["cross_layer"] = cross_layer(L)

    # robustness
    rob, curves = {}, {}
    for key in "ABC":
        print("robustness", key, flush=True)
        rob[key], curves[key] = robustness(L[key]["U"])
    R["robustness"] = rob
    crit = {}
    for key in "BC":
        top, df = single_node_criticality(L[key]["U"], L[key]["lab"])
        crit[key] = top
        df.to_csv(OUT / f"single_node_removal_{key}.csv", index=False)
    R["critical_nodes"] = crit
    # diffusion
    print("diffusion", flush=True)
    dC = diffusion_C(L)
    dB = diffusion_B(L)
    R["diffusion"] = {
        "C": {k: {kk: vv for kk, vv in v.items() if kk != "all"} for k, v in dC.items()},
        "B": dB,
    }
    pd.DataFrame({k: v["all"] for k, v in dC.items()}).to_csv(
        OUT / "diffusion_C_expected_spread.csv"
    )

    # figures
    print("figures", flush=True)
    fig_C(L, comm["C"], None, OUT / "fig3_C_map.png")
    fig_B(L, comm["B"], OUT / "fig3_B_map.png")
    fig_A(L, comm["A"], OUT / "fig3_A_network.png")
    fig_comm_island(L, comm, OUT / "fig3_comm_vs_island.png")
    fig_robust(curves, OUT / "fig3_robustness.png")
    fig_island_flow(m, intra, OUT / "fig3_island_flow.png")
    fig_degree(L, tails, OUT / "fig3_degree_tail.png")
    fig_null(comm, OUT / "fig3_modularity_null.png")
    fig_diffusion(L, dC, OUT / "fig3_diffusion.png")

    # gephi-ready exports (geographic layout for B/C; spring per-component for A)
    for key in "BC":
        layout = {n: (L["coords"][n][0], L["coords"][n][1]) for n in L[key]["D"]}
        export_gephi(
            L, comm, key, cen_tables[key], layout, FINAL / "graphs" / f"layer_{key}_analysis.gexf"
        )
    lay = nx.spring_layout(L["A"]["U"], seed=SEED, k=0.6, iterations=400, scale=300)
    export_gephi(L, comm, "A", cen_tables["A"], lay, FINAL / "graphs" / "layer_A_analysis.gexf")

    # save
    (OUT / "results3.json").write_text(
        json.dumps(R, default=conv, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    for key in "ABC":
        rows = []
        for a, v in comm[key]["algos"].items():
            rows.append(
                {
                    "layer": key,
                    "algorithm": a,
                    "communities": v["communities"],
                    "modularity": round(v["modularity"], 4),
                }
            )
        pd.DataFrame(rows).to_csv(OUT / f"communities_{key}.csv", index=False)
    print("ok")


if __name__ == "__main__":
    main()
