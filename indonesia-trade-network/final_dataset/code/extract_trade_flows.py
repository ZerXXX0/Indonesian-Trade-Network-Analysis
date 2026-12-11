"""Build commodity trade-flow records (Category 1 & 2) from raw sources.

Inputs
  data/raw/S01_surabaya_ckan/*.json     structured origin->Surabaya supply tables (Category 1)
  data/raw/narrative/claims.json        LLM-extracted claims from official pages (Category 2)
  data/raw/narrative/<doc_id>.txt       saved page text used to VERIFY each claim

Output
  data/processed/interim/trade_records.csv   one row per (origin, destination, commodity, source record)
  with resolution status; nothing is dropped here – exclusion happens in deduplicate/export.
"""

import csv
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from normalize_commodities import normalize_commodity  # noqa: E402
from normalize_regions import resolve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "processed" / "interim"
INTERIM.mkdir(parents=True, exist_ok=True)

SURABAYA_ID = "3578"
# Sub-kab place names that appear in the Surabaya origin lists (documented mapping)
SBY_PLACE_MAP = {
    "puger": ("3509", "Puger is a kecamatan (fishing port) of Kabupaten Jember"),
    "sidoardjo": (
        "3515",
        "Spelling variant of Sidoarjo (Kabupaten Sidoarjo; no Kota Sidoarjo exists)",
    ),
}
SBY_EXCLUDE = {
    "import (cina)": "international origin (China) - not a domestic kab/kota",
    "madura": "island comprising 4 kabupaten (Bangkalan, Sampang, Pamekasan, Sumenep) - cannot be assigned",
}


def base_record(**kw):
    r = {
        k: None
        for k in [
            "record_id",
            "layer",
            "evidence_category",
            "evidence_type",
            "source_id",
            "origin_raw",
            "destination_raw",
            "source",
            "target",
            "origin_resolution",
            "destination_resolution",
            "commodity_raw",
            "commodity_name",
            "commodity_code",
            "trade_volume",
            "volume_unit",
            "trade_value",
            "value_currency",
            "year",
            "trade_direction",
            "source_page",
            "source_type",
            "extraction_confidence",
            "source_url",
            "source_title",
            "publisher",
            "publication_year",
            "observation_year",
            "evidence_excerpt",
            "retrieval_date",
            "verification_status",
            "notes",
            "exclusion_reason",
        ]
    }
    r.update(kw)
    return r


# ------------------------------------------------------------------ Surabaya
def surabaya():
    out = []
    for f in sorted((RAW / "S01_surabaya_ckan").glob("*.json")):
        js = json.loads(f.read_text(encoding="utf-8"))
        pkg = js["package"]
        extras = {e["key"]: e["value"] for e in pkg.get("extras", [])}
        year = int(extras.get("Tahun Realisasi", 0) or 0) or None
        for rec in js["datastore"]["records"]:
            # NOTE: columns in this resource are shifted by one position. Verified by content:
            # 'Jenis komoditas bahan pangan'  -> holds the ORIGIN list (e.g. "Probolinggo, Malang")
            # 'Kebutuhan per kapita per tahun'-> holds the DESTINATION markets in Surabaya
            # 'Lokasi tujuan pasar ... (destination)' -> holds the COMMODITY
            # 'Jumlah pasokan rata-rata per bulan (kg)' -> monthly supply (kg), all origins combined
            origins_txt = rec["Jenis komoditas bahan pangan"]
            markets = rec["Kebutuhan per kapita per tahun"]
            commodity_raw = rec["Lokasi tujuan pasar di Surabaya (destination)"]
            vol = rec["Jumlah pasokan rata-rata per bulan (kg)"]
            cname, ccode = normalize_commodity(commodity_raw)
            excerpt = (
                f"origin list='{origins_txt}'; commodity='{commodity_raw}'; Surabaya markets='{markets}'; "
                f"avg monthly supply (all origins) = {vol:,.0f} kg"
            )
            for o in [x.strip() for x in origins_txt.split(",") if x.strip()]:
                key = o.lower()
                rid, status, note, excl = None, None, "", None
                if key in SBY_EXCLUDE:
                    status, excl = "excluded", SBY_EXCLUDE[key]
                elif key in SBY_PLACE_MAP:
                    rid, note = SBY_PLACE_MAP[key]
                    status = "manual_map"
                else:
                    o2 = "Blitar" if key == "bitar" else o
                    if key == "bitar":
                        note = "'Bitar' read as typo of 'Blitar'"
                    rid, status = resolve(o2, province_code="35")
                    if not rid and status.startswith("ambiguous"):
                        excl = f"name '{o2}' matches both Kabupaten and Kota ({status.split(':')[1]}) - not guessed"
                    elif not rid:
                        excl = f"origin '{o}' not resolvable"
                out.append(
                    base_record(
                        layer="trade",
                        evidence_category=1,
                        evidence_type="official_dataset_origin_destination",
                        source_id="S01",
                        origin_raw=o,
                        destination_raw="Kota Surabaya (markets: " + markets[:120] + ")",
                        source=rid,
                        target=SURABAYA_ID,
                        origin_resolution=status,
                        destination_resolution="exact",
                        commodity_raw=commodity_raw,
                        commodity_name=cname,
                        commodity_code=ccode,
                        trade_volume=None,
                        volume_unit=None,
                        year=year,
                        trade_direction="",
                        source_page=None,
                        source_type="Table",
                        extraction_confidence="High"
                        if rid and status in ("exact", "typed", "province_disambiguated")
                        else ("Medium" if rid else "Low"),
                        source_url=js["package_url"],
                        source_title=pkg["title"],
                        publisher="Pemerintah Kota Surabaya - Dinas Ketahanan Pangan dan Pertanian (DKPP), Open Data Surabaya",
                        publication_year=int(pkg.get("metadata_created", "0000")[:4])
                        if pkg.get("metadata_created")
                        else None,
                        observation_year=year,
                        evidence_excerpt=excerpt,
                        retrieval_date=js["retrieval_date"],
                        verification_status="verified_against_api_record",
                        notes=(
                            "Monthly supply volume in source is the combined total of all listed origins "
                            f"({vol:,.0f} kg/month) and is NOT split per origin. Source columns are shifted by one "
                            "position (documented in extract_trade_flows.py). " + note
                        ).strip(),
                        exclusion_reason=excl,
                    )
                )
    return out


# ------------------------------------------------------------------ narrative
def wsnorm(s):
    return re.sub(r"\s+", " ", s).strip()


def narrative():
    cj = json.loads((RAW / "narrative" / "claims.json").read_text(encoding="utf-8"))
    pmap = cj["place_map"]
    log = {
        r["doc_id"]: r
        for r in csv.DictReader(open(RAW / "narrative" / "fetch_log.csv", encoding="utf-8-sig"))
    }
    urls = {
        r["url"]: r for r in csv.DictReader(open(RAW / "narrative" / "urls.csv", encoding="utf-8"))
    }
    out = []

    def place(p):
        if p in pmap:
            rid, st = resolve(pmap[p]["region"])
            return rid, "manual_map" if rid else st, pmap[p]["why"]
        rid, st = resolve(p)
        return rid, st, ""

    for c in cj["claims"]:
        doc = log[c["doc_id"]]
        text = wsnorm((RAW / "narrative" / f"{c['doc_id']}.txt").read_text(encoding="utf-8"))
        excerpt_ok = wsnorm(c["excerpt"]) in text
        names_in_excerpt = all(
            (
                o.split(",")[0].replace("Pelabuhan ", "") in c["excerpt"]
                or o in c["excerpt"]
                or o.replace("Kota ", "") in c["excerpt"]
                or c.get("excerpt_origin_context") == o
            )
            for o in c["origins"]
        )
        verification = (
            "excerpt_verified" if (excerpt_ok and names_in_excerpt) else "EXCERPT_NOT_FOUND"
        )
        dests = c.get("destination_list") or [c["destination"]]
        if "commodity_volumes" in c:
            items = [(n, v, u) for n, v, u in c["commodity_volumes"]]
        elif "commodities" in c:
            items = [(n, None, None) for n in c["commodities"]]
        else:
            items = [
                (
                    c["commodity"],
                    c.get("volume") if len(c["origins"]) == 1 else None,
                    c.get("volume_unit"),
                )
            ]
        publisher = urls.get(doc["url"], {}).get("publisher", "")
        for o in c["origins"]:
            orid, ost, owhy = place(o)
            if "commodity_by_origin" in c:
                items = [(c["commodity_by_origin"][o], None, None)]
            for d in dests:
                drid, dst, dwhy = place(d)
                for cname_raw, vol, unit in items:
                    cname, ccode = normalize_commodity(cname_raw)
                    excl = None
                    if verification != "excerpt_verified":
                        excl = "excerpt not found verbatim in saved source text"
                    elif c["status"] == "planned":
                        excl = "planned/announced movement, not an observed flow"
                    elif c["status"] == "ambiguous":
                        excl = "commodity/quantity ambiguous in source"
                    elif not orid:
                        excl = f"origin '{o}' unresolved ({ost})"
                    elif not drid:
                        excl = f"destination '{d}' unresolved ({dst})"
                    agg = ""
                    if c.get("volume") and len(c["origins"]) > 1:
                        agg = f"Source gives {c['volume']} {c.get('volume_unit')} combined for all origins (not split). "
                    if c.get("aggregate_note"):
                        agg += c["aggregate_note"] + " "
                    out.append(
                        base_record(
                            layer="trade",
                            evidence_category=2 if not c.get("commodity_volumes") else 1,
                            evidence_type=(
                                "official_narrative_shipment_with_volume"
                                if vol is not None
                                else "official_narrative_relationship"
                            ),
                            source_id="S11",
                            origin_raw=o,
                            destination_raw=d,
                            source=orid,
                            target=drid,
                            origin_resolution=ost,
                            destination_resolution=dst,
                            commodity_raw=cname_raw,
                            commodity_name=cname,
                            commodity_code=ccode,
                            trade_volume=vol,
                            volume_unit=("tonnes" if vol is not None else None),
                            year=c["observation_year"],
                            trade_direction="",
                            source_page=None,
                            source_type="Narrative text",
                            extraction_confidence=("Medium" if not excl else "Low"),
                            source_url=doc["url"],
                            source_title=doc["title"],
                            publisher=publisher,
                            publication_year=int(c["publication_date"][:4]),
                            observation_year=c["observation_year"],
                            evidence_excerpt=c["excerpt"],
                            retrieval_date=doc["retrieval_date"],
                            verification_status=verification,
                            notes=(
                                agg
                                + c.get("note", "")
                                + (" Origin mapping: " + owhy if owhy else "")
                                + (" Destination mapping: " + dwhy if dwhy else "")
                            ).strip(),
                            exclusion_reason=excl,
                        )
                    )
    return out


def main():
    recs = surabaya() + narrative()
    df = pd.DataFrame(recs)
    df["record_id"] = [f"R{i:05d}" for i in range(1, len(df) + 1)]
    df.to_csv(INTERIM / "trade_records.csv", index=False)
    print("trade records:", len(df), "| usable:", df.exclusion_reason.isna().sum())
    print(
        df[
            [
                "origin_raw",
                "source",
                "target",
                "commodity_name",
                "year",
                "extraction_confidence",
                "exclusion_reason",
            ]
        ].to_string(max_colwidth=60)
    )


if __name__ == "__main__":
    main()
