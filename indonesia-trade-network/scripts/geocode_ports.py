"""Port gazetteer: map port/place names from logistics tables to kab/kota.

Stage A – candidate search (OpenStreetMap Nominatim public API, <=1 req/s,
          every response cached in data/raw/S12_osm_nominatim/cache.json).
          Per name variant: "Pelabuhan <v>", "<v>" (and "Pulau <v>" for islands);
          "<v>, <province hint>" only if no candidate falls in the hinted province.
Stage B – selection by distance consistency.  Each port occurrence key
          (name + route province section, or name + 'FERRY') picks the candidate
          that satisfies the most incident legs, where a leg is satisfied when
          straight-line distance <= 1.15 * officially stated sailing distance + 15 nm.
          Iterated to convergence.  Hint province only breaks ties.
Stage C – kab/kota resolution from the OSM address (county/city/state) using
          normalize_regions.resolve() (never guesses Kabupaten vs Kota).

Outputs: data/processed/interim/port_gazetteer.csv  (one row per port key)
         data/processed/interim/logistics_legs_resolved.csv (legs with validation)
"""

import json
import math
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from normalize_regions import norm, reference, resolve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "processed" / "interim"
CACHE_DIR = ROOT / "data" / "raw" / "S12_osm_nominatim"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
CACHE = CACHE_DIR / "cache.json"
UA = {"User-Agent": "academic-trade-network-research/1.0"}
URL = "https://nominatim.openstreetmap.org/search"
TOL_MULT, TOL_ADD = 1.15, 15.0
FERRY_NODIST_MAX = 120.0  # nm, for ferry crossings without a stated distance

PROV_FIX = {
    "SULA~ITENGGARA": "Sulawesi Tenggara",
    "PAPUABARAT": "Papua Barat",
    "SULAWESITENGAH": "Sulawesi Tengah",
    "JAWATIMUR": "Jawa Timur",
    "SULAWESISELATAN": "Sulawesi Selatan",
    "SULAWESIBARAT": "Sulawesi Barat",
    "JAWATENGAH": "Jawa Tengah",
}

_cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
_last = [0.0]
_new = [0]


def _slim(x):
    if "osm" in x:
        return x
    return {
        "lat": x["lat"],
        "lon": x["lon"],
        "osm": f"{x.get('osm_type')}/{x.get('osm_id')}",
        "display": x.get("display_name", "")[:200],
        "address": x.get("address", {}),
        "category": x.get("category"),
        "type": x.get("type"),
    }


def nominatim(q):
    if q in _cache:
        _cache[q] = [_slim(x) for x in _cache[q]]
        return _cache[q]
    res = None
    for attempt in range(3):
        wait = 1.2 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(
                URL,
                params={
                    "q": q,
                    "countrycodes": "id",
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "limit": 5,
                },
                headers=UA,
                timeout=60,
            )
            _last[0] = time.time()
            if r.status_code in (429, 503, 502, 504):
                print("HTTP", r.status_code, q, "- backing off 60s", flush=True)
                time.sleep(60)
                continue
            if r.status_code != 200:
                print("HTTP", r.status_code, q)
                return []  # not cached -> retried on next run
            res = r.json()
            break
        except Exception as e:  # noqa: BLE001
            print("ERR", q, e)
            time.sleep(10)
    if res is None:
        return []  # not cached
    _cache[q] = [
        {
            "lat": x["lat"],
            "lon": x["lon"],
            "osm": f"{x.get('osm_type')}/{x.get('osm_id')}",
            "display": x.get("display_name", "")[:200],
            "address": x.get("address", {}),
            "category": x.get("category"),
            "type": x.get("type"),
        }
        for x in res
    ]
    _new[0] += 1
    if _new[0] % 25 == 0:
        CACHE.write_text(json.dumps(_cache, ensure_ascii=False), encoding="utf-8")
    return _cache[q]


_provs = None


def province_code(state):
    global _provs
    if not state:
        return None
    if _provs is None:
        ref = reference()
        _provs = [
            (r.province_code, norm(r.province_name))
            for r in ref.drop_duplicates("province_code").itertuples()
        ]

    def strip(s):
        for w in ("daerah khusus ibukota ", "daerah istimewa ", "provinsi ", "dki ", "di "):
            s = s.replace(w, "")
        return s.strip()

    s = strip(norm(state))
    for pc, pn in _provs:
        p = strip(pn)
        if p == s:
            return pc
    return None


def admin_from_address(addr, display=None):
    pc = province_code(addr.get("state") or addr.get("province"))
    tries = []
    for f, t in (
        ("county", "Regency"),
        ("regency", "Regency"),
        ("city", "City"),
        ("municipality", None),
        ("state_district", None),
        ("county", None),
        ("city", None),
    ):
        if addr.get(f):
            tries.append((addr[f], t))
    for name, t in tries:
        rid, st = resolve(name, province_code=pc, rtype=t)
        if rid:
            return rid, pc, f"{name}|{t or 'any'}|{st}"
    # fallback (added with the TA2024/2025 decrees): OSM often omits the county field for island ports, but the
    # regency name is still in display_name ("..., Sumba Timur, Nusa Tenggara Timur, Indonesia"). Accept a token
    # only when the province is known and the name resolves uniquely INSIDE that province.
    if display:
        toks = [x.strip() for x in str(display).split(",")]
        pc2 = pc or next((province_code(x) for x in reversed(toks) if province_code(x)), None)
        if pc2:
            for tok in toks:
                if province_code(tok):
                    continue
                rid, st = resolve(tok, province_code=pc2)
                if rid and rid[:2] == pc2:
                    return rid, pc2, f"display:{tok}|{st}"
    return None, pc, "unresolved"


def variants(name):
    name = re.sub(r"\s+", " ", str(name)).strip(" ,.()")
    alts = [a.strip() for a in re.split(r"/|\bdan\b|\(|\)", name) if a.strip(" ,.")]
    out = []
    for a in alts:
        isl = bool(re.match(r"^(P\.|P,|Pulau)\s*", a, re.I))
        a2 = re.sub(r"^(P\.|P,|Pulau)\s*", "", a, flags=re.I).strip()
        a2 = re.sub(r"^(Tg\.|Tj\.)\s*", "Tanjung ", a2)
        a2 = re.sub(r"^(Pel\.|Pelabuhan)\s*", "", a2, flags=re.I).strip(" ,.")
        if len(a2) >= 3:
            out.append((a2, isl))
    return out or [(name, False)]


def candidates(name, hint):
    pc_hint = province_code(hint) if hint else None
    cands, seen = [], set()

    def add(q):
        for x in nominatim(q):
            if x["osm"] in seen:
                continue
            seen.add(x["osm"])
            rid, pc, ev = admin_from_address(x["address"], x.get("display"))
            cands.append(
                {
                    "query": q,
                    "lat": float(x["lat"]),
                    "lon": float(x["lon"]),
                    "osm": x["osm"],
                    "display": x["display"],
                    "kab_id": rid,
                    "prov": pc,
                    "resolve_note": ev,
                    "osm_class": f"{x['category']}/{x['type']}",
                }
            )

    for v, isl in variants(name):
        add(f"Pelabuhan {v}")
        add(f"Pulau {v}" if isl else v)
        if hint and not any(c["prov"] == pc_hint for c in cands):
            add(f"{'Pulau ' if isl else ''}{v}, {hint}")
    return cands


def hav(a, b):
    R = 3440.065
    la1, lo1, la2, lo2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = (
        math.sin((la2 - la1) / 2) ** 2
        + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    )
    return 2 * R * math.asin(math.sqrt(h))


def ok_leg(ca, cb, d):
    s = hav((ca["lat"], ca["lon"]), (cb["lat"], cb["lon"]))
    lim = TOL_MULT * d + TOL_ADD if d and d > 0 else FERRY_NODIST_MAX
    return s <= lim, s


def main():
    ferry = pd.read_csv(INTERIM / "ferry_crossings_2023.csv")
    per = pd.read_csv(INTERIM / "perintis_legs_2023.csv")
    per["prov_hint"] = per["province_section"].map(lambda s: PROV_FIX.get(str(s), str(s).title()))
    legs = []
    for r in per.itertuples():
        legs.append(
            {
                "layer": "pioneer_sea_route",
                "ka": (r.port_a_raw, r.prov_hint),
                "kb": (r.port_b_raw, r.prov_hint),
                "d": r.distance_nm,
                "ref": f"{r.route_code}#{r.leg_seq}",
                "page": r.source_page,
            }
        )
    # later-added sources (see extract_tables_2425.py): pioneer TA2025 (province-hinted) and toll-sea TA2024 (no hint)
    p25 = INTERIM / "perintis_legs_2025.csv"
    if p25.exists():
        per25 = pd.read_csv(p25)
        for r in per25.itertuples():
            h = PROV_FIX.get(str(r.province_section), str(r.province_section).title())
            legs.append(
                {
                    "layer": "pioneer_sea_route",
                    "ka": (r.port_a_raw, h),
                    "kb": (r.port_b_raw, h),
                    "d": r.distance_nm,
                    "ref": f"{r.route_code}#{r.leg_seq}",
                    "page": r.source_page,
                }
            )
    tl = INTERIM / "tollaut_legs_2024.csv"
    if tl.exists():
        for r in pd.read_csv(tl).itertuples():
            legs.append(
                {
                    "layer": "toll_sea_route",
                    "ka": (r.port_a_raw, "FERRY"),
                    "kb": (r.port_b_raw, "FERRY"),
                    "d": r.distance_nm,
                    "ref": f"{r.route_code}#{r.leg_seq}",
                    "page": r.source_page,
                }
            )
    for r in ferry.itertuples():
        legs.append(
            {
                "layer": "ferry_crossing",
                "ka": (r.port_a_raw, "FERRY"),
                "kb": (r.port_b_raw, "FERRY"),
                "d": r.distance_nm,
                "ref": f"{r.table.split()[0]}#{r.row_no}",
                "page": r.source_page,
            }
        )
    keys = sorted(
        {k for l in legs for k in (l["ka"], l["kb"])}, key=lambda x: (str(x[0]), str(x[1]))
    )
    print("port keys:", len(keys), flush=True)
    C = {}
    for i, k in enumerate(keys):
        hint = None if k[1] == "FERRY" else k[1]
        C[k] = candidates(k[0], hint)
        if i % 50 == 0:
            print(i, k, len(C[k]), "cands; queries so far:", _new[0], flush=True)
    CACHE.write_text(json.dumps(_cache, ensure_ascii=False), encoding="utf-8")

    # ---- Stage B: iterative selection by leg-distance consistency
    inc = defaultdict(list)
    for li, l in enumerate(legs):
        inc[l["ka"]].append((li, l["kb"]))
        inc[l["kb"]].append((li, l["ka"]))
    choice = {}
    for k, cs in C.items():
        hint_pc = province_code(k[1]) if k[1] != "FERRY" else None
        pref = [
            j for j, c in enumerate(cs) if c["kab_id"] and (hint_pc is None or c["prov"] == hint_pc)
        ]
        choice[k] = pref[0] if pref else (0 if cs else None)
    for it in range(6):
        changed = 0
        for k, cs in C.items():
            if not cs:
                continue
            hint_pc = province_code(k[1]) if k[1] != "FERRY" else None
            best, best_sc = choice[k], None
            for j, c in enumerate(cs):
                sat = 0
                for li, other in inc[k]:
                    oj = choice.get(other)
                    if oj is None or not C[other]:
                        continue
                    ok, _ = ok_leg(c, C[other][oj], legs[li]["d"])
                    sat += ok
                sc = (sat, bool(c["kab_id"]), hint_pc is not None and c["prov"] == hint_pc, -j)
                if best_sc is None or sc > best_sc:
                    best, best_sc = j, sc
            if best != choice[k]:
                choice[k] = best
                changed += 1
        print("iteration", it, "changed", changed)
        if not changed:
            break

    # ---- per-leg validation + per-port summary
    rows = []
    port_stats = defaultdict(lambda: [0, 0])
    for l in legs:
        ca = C[l["ka"]][choice[l["ka"]]] if C[l["ka"]] else None
        cb = C[l["kb"]][choice[l["kb"]]] if C[l["kb"]] else None
        ok, s = ok_leg(ca, cb, l["d"]) if ca and cb else (False, None)
        for k in (l["ka"], l["kb"]):
            port_stats[k][0] += 1
            port_stats[k][1] += bool(ok)
        rows.append(
            {
                "layer": l["layer"],
                "ref": l["ref"],
                "source_page": l["page"],
                "port_a_raw": l["ka"][0],
                "port_a_ctx": l["ka"][1],
                "port_b_raw": l["kb"][0],
                "port_b_ctx": l["kb"][1],
                "stated_nm": l["d"],
                "straight_nm": round(s, 1) if s is not None else None,
                "distance_ok": ok,
                "kab_a": ca["kab_id"] if ca else None,
                "kab_b": cb["kab_id"] if cb else None,
            }
        )
    gaz = []
    for k in keys:
        cs = C[k]
        c = cs[choice[k]] if cs else None
        n, nok = port_stats[k]
        gaz.append(
            {
                "port_raw": k[0],
                "context": k[1],
                "kab_id": c["kab_id"] if c else None,
                "lat": c["lat"] if c else None,
                "lon": c["lon"] if c else None,
                "osm": c["osm"] if c else None,
                "osm_display": c["display"] if c else None,
                "osm_class": c["osm_class"] if c else None,
                "query": c["query"] if c else None,
                "resolve_note": c["resolve_note"] if c else "no_candidates",
                "n_candidates": len(cs),
                "legs": n,
                "legs_distance_ok": nok,
                "port_confidence": (
                    "Medium"
                    if c and c["kab_id"] and n and nok == n
                    else "Low"
                    if c and c["kab_id"]
                    else "Unresolved"
                ),
            }
        )
    pd.DataFrame(gaz).to_csv(INTERIM / "port_gazetteer.csv", index=False)
    pd.DataFrame(rows).to_csv(INTERIM / "logistics_legs_resolved.csv", index=False)
    g = pd.DataFrame(gaz)
    print(g.port_confidence.value_counts().to_string())
    lr = pd.DataFrame(rows)
    print("legs:", len(lr), "distance_ok:", lr.distance_ok.sum())


if __name__ == "__main__":
    main()
