"""Stage 1 – structured source discovery over Indonesian CKAN open-data portals.

Queries each portal's public CKAN `package_search` API with origin/destination
keywords and stores every hit (title, org, resources, fields) so candidate
datasets can be screened for genuine origin->destination content.

Output: data/raw/discovery/ckan_hits.csv  (+ raw JSON per portal/query)
Web-search discovery (search-engine queries) was done interactively; its
results are recorded in data/processed/source_inventory.csv.
"""

import csv
import re
import time
from pathlib import Path

import requests

try:
    import truststore  # use OS certificate store (some .go.id hosts ship incomplete chains)

    truststore.inject_into_ssl()
except Exception:  # noqa: BLE001
    pass

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "discovery"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (academic research; interregional trade network dataset)"}

PORTALS = [
    "https://ckan.surabaya.go.id",
    "https://data.jatengprov.go.id",
    "https://opendata.sumselprov.go.id",
    "https://data.purbalinggakab.go.id",
    "https://data.beraukab.go.id",
    "https://satudata.asahankab.go.id",
    "https://data.semarangkota.go.id",
    "https://data.jogjaprov.go.id",
    "https://data.ntbprov.go.id",
    "https://data.kalbarprov.go.id",
    "https://opendata.bantenprov.go.id",
    "https://data.kaltimprov.go.id",
    "https://data.bandung.go.id",
    "https://opendata.jatimprov.go.id",
    "https://data.sumbarprov.go.id",
    "https://data.sulselprov.go.id",
    "https://data.riau.go.id",
    "https://data.lampungprov.go.id",
    "https://opendata.bogorkab.go.id",
    "https://data.kebumenkab.go.id",
    "https://data.banyumaskab.go.id",
    "https://data.magelangkab.go.id",
    "https://data.bojonegorokab.go.id",
    "https://data.malangkota.go.id",
    "https://data.kotabogor.go.id",
    "https://data.tegalkab.go.id",
    "https://data.brebeskab.go.id",
    "https://data.batangkab.go.id",
    "https://data.wonosobokab.go.id",
    "https://data.kendalkab.go.id",
    "https://data.temanggungkab.go.id",
    "https://data.karanganyarkab.go.id",
    "https://data.sragenkab.go.id",
    "https://data.klatenkab.go.id",
    "https://data.pemalangkab.go.id",
    "https://data.cilacapkab.go.id",
    "https://data.demakkab.go.id",
    "https://data.kuduskab.go.id",
    "https://data.patikab.go.id",
    "https://data.grobogan.go.id",
    "https://data.blorakab.go.id",
    "https://data.rembangkab.go.id",
    "https://data.jeparakab.go.id",
    "https://data.surakarta.go.id",
    "https://data.pekalongankab.go.id",
    "https://data.banjarnegarakab.go.id",
    "https://data.boyolali.go.id",
    "https://data.wonogirikab.go.id",
    "https://data.sukoharjokab.go.id",
    "https://data.semarangkab.go.id",
    "https://data.purworejokab.go.id",
]

QUERIES = [
    "asal",
    "daerah asal",
    "tujuan",
    "pemasaran",
    "pengiriman",
    "pasokan",
    "distribusi",
    "antar daerah",
    "antar pulau",
    "lalu lintas ternak",
    "pemasukan ternak",
    "pengeluaran ternak",
    "perdagangan antar",
]
OD_PATTERN = re.compile(
    r"(asal|tujuan|pemasaran|pengiriman|pasokan|antar ?pulau|antar ?daerah|pemasukan|pengeluaran|distribusi)",
    re.I,
)


def search(portal, q, rows=100):
    url = f"{portal}/api/3/action/package_search"
    r = requests.get(url, params={"q": q, "rows": rows}, headers=UA, timeout=40)
    r.raise_for_status()
    return r.json()["result"]


def main():
    hits = {}
    status = []
    for portal in PORTALS:
        ok = True
        for q in QUERIES:
            try:
                res = search(portal, q)
            except Exception as e:  # noqa: BLE001
                status.append((portal, q, f"ERR {type(e).__name__}"))
                ok = False
                break
            status.append((portal, q, res.get("count")))
            for p in res.get("results", []):
                title = p.get("title") or ""
                if not OD_PATTERN.search(title):
                    continue
                key = (portal, p["name"])
                if key in hits:
                    continue
                hits[key] = {
                    "portal": portal,
                    "name": p["name"],
                    "title": title,
                    "organization": (p.get("organization") or {}).get("title", ""),
                    "modified": p.get("metadata_modified", ""),
                    "n_resources": p.get("num_resources"),
                    "resource_ids": ";".join(r["id"] for r in p.get("resources", [])),
                    "resource_formats": ";".join(
                        (r.get("format") or "") for r in p.get("resources", [])
                    ),
                    "datastore_active": ";".join(
                        str(r.get("datastore_active")) for r in p.get("resources", [])
                    ),
                    "query": q,
                }
            time.sleep(0.4)
        print(portal, "OK" if ok else "unreachable/non-CKAN")
    with open(OUT / "ckan_hits.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=list(next(iter(hits.values())).keys()) if hits else ["portal"]
        )
        w.writeheader()
        for v in hits.values():
            w.writerow(v)
    with open(OUT / "ckan_portal_status.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["portal", "query", "count_or_error"])
        w.writerows(status)
    print("hits:", len(hits))


if __name__ == "__main__":
    main()
