"""Administrative reference + region-name resolver.

Source of codes: Keputusan Menteri Dalam Negeri No. 300.2.2-2138 Tahun 2025
(Kode dan Data Wilayah Administrasi Pemerintahan), via the public transcription
github.com/cahyadsn/wilayah (db/wilayah.sql, MIT).  BPS's own code service
(sig.bps.go.id) sits behind an anti-bot JS challenge and was NOT bypassed.

Kemendagri kab/kota codes have the form PP.KK; we use PPKK (no dot) as node id.
Kemendagri and BPS codes coincide for almost all kab/kota but are not guaranteed
identical (notably the post-2022 Papua provinces), so `region_code` is labelled
as the Kemendagri code in metadata.json.

Run as a script to (re)build data/processed/all_regions_reference.csv.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "data" / "raw" / "S00_kode_wilayah" / "wilayah_kepmendagri_2025.sql"
REF = ROOT / "data" / "processed" / "all_regions_reference.csv"

ISLAND_BY_PROV = {}
for p in ["11", "12", "13", "14", "15", "16", "17", "18", "19", "21"]:
    ISLAND_BY_PROV[p] = "Sumatra"
for p in ["31", "32", "33", "34", "35", "36"]:
    ISLAND_BY_PROV[p] = "Java"
ISLAND_BY_PROV.update(
    {"51": "Bali-Nusa Tenggara", "52": "Bali-Nusa Tenggara", "53": "Bali-Nusa Tenggara"}
)
for p in ["61", "62", "63", "64", "65"]:
    ISLAND_BY_PROV[p] = "Kalimantan"
for p in ["71", "72", "73", "74", "75", "76"]:
    ISLAND_BY_PROV[p] = "Sulawesi"
ISLAND_BY_PROV.update({"81": "Maluku", "82": "Maluku"})
for p in ["91", "92", "93", "94", "95", "96"]:
    ISLAND_BY_PROV[p] = "Papua"


def build_reference():
    txt = SQL.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r"\('(\d\d(?:\.\d\d)?)','([^']+)'\)", txt)
    prov = {c: n for c, n in rows if len(c) == 2}
    out = []
    for c, n in rows:
        if len(c) != 5:
            continue
        pc = c[:2]
        kk = int(c[3:])
        if n.lower().startswith("kota") or kk >= 71:
            rtype = "City"
        else:
            rtype = "Regency"
        out.append(
            {
                "id": c.replace(".", ""),
                "region_name": n.strip(),
                "region_code": c,
                "region_type": rtype,
                "province_code": pc,
                "province_name": prov.get(pc, ""),
                "island_group": ISLAND_BY_PROV.get(pc, ""),
            }
        )
    df = pd.DataFrame(out).sort_values("id").reset_index(drop=True)
    return df


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace("&", " dan ")
    s = re.sub(
        r"\b(kab|kab\.|kabupaten|kota adm(inistrasi)?\.?|kota|kotamadya|regency|city|pulau|p\.)\b",
        " ",
        s,
    )
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\bkep\b", "kepulauan", s)
    s = re.sub(r"\b(administrasi|adm)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def type_hint(s: str):
    l = str(s).lower().strip()
    if re.match(r"^(kab\b|kab\.|kabupaten\b)", l):
        return "Regency"
    if re.match(r"^(kota\b|kotamadya\b|kota adm)", l):
        return "City"
    return None


@lru_cache(maxsize=1)
def reference():
    if REF.exists():
        return pd.read_csv(REF, dtype=str)
    return build_reference()


# Common spelling variants / former names -> canonical normalized key
ALIASES = {
    "jakarta timur": "jakarta timur",
    "jaktim": "jakarta timur",
    "sidrap": "sidenreng rappang",
    "pangkep": "pangkajene dan kepulauan",
    "selayar": "kepulauan selayar",
    "toba samosir": "toba",
    "tobasa": "toba",
    "labuan bajo": None,  # town, not a kab/kota name -> must be mapped explicitly
    "bau bau": "baubau",
    "pare pare": "parepare",
    "tanjungpinang": "tanjung pinang",
    "tanjung balai karimun": "karimun",
    "sitaro": "kepulauan siau tagulandang biaro",
    "talaud": "kepulauan talaud",
    "kepulauan sitaro": "kepulauan siau tagulandang biaro",
    "sangihe": "kepulauan sangihe",
    "kep sangihe": "kepulauan sangihe",
    "muara enim": "muara enim",
    "banyuasin": "banyuasin",
    "oku timur": "ogan komering ulu timur",
    "oku": "ogan komering ulu",
    "oki": "ogan komering ilir",
    "oku selatan": "ogan komering ulu selatan",
    "pali": "penukal abab lematang ilir",
    "mura": "musi rawas",
    "muratara": "musi rawas utara",
    "batubara": "batu bara",
    "lima puluh kota": "lima puluh kota",
    "50 kota": "lima puluh kota",
    "pesisir barat": "pesisir barat",
    "lamteng": "lampung tengah",
    "lamtim": "lampung timur",
    "lamsel": "lampung selatan",
    "tuban": "tuban",
    "sumenep": "sumenep",
    "kotabaru": "kotabaru",
    "kota baru": "kotabaru",
    "tanah laut": "tanah laut",
    "fakfak": "fakfak",
    "fak fak": "fakfak",
    "tolitoli": "toli toli",
    "toli toli": "toli toli",
    "pangandaran": "pangandaran",
    "kepulauan seribu": "kepulauan seribu",
    "kukar": "kutai kartanegara",
    "kutim": "kutai timur",
    "kubar": "kutai barat",
    "ppu": "penajam paser utara",
    "pasir": "paser",
    "kobar": "kotawaringin barat",
    "kotim": "kotawaringin timur",
    "hss": "hulu sungai selatan",
    "hst": "hulu sungai tengah",
    "hsu": "hulu sungai utara",
    "malteng": "maluku tengah",
    "sbb": "seram bagian barat",
    "sbt": "seram bagian timur",
    "mbd": "maluku barat daya",
    "halut": "halmahera utara",
    "halsel": "halmahera selatan",
    "halbar": "halmahera barat",
    "halteng": "halmahera tengah",
    "haltim": "halmahera timur",
    "morotai": "pulau morotai",
    "taliabu": "pulau taliabu",
    "bolmong": "bolaang mongondow",
    "minahasa utara": "minahasa utara",
    "bitung": "bitung",
    "jeneponto": "jeneponto",
    "bantaeng": "bantaeng",
    "enrekang": "enrekang",
    "wajo": "wajo",
    "bone": "bone",
    "soppeng": "soppeng",
    "pinrang": "pinrang",
    "tanatoraja": "tana toraja",
    "toraja utara": "toraja utara",
    "luwu timur": "luwu timur",
    "konsel": "konawe selatan",
    "konut": "konawe utara",
    "butur": "buton utara",
    "busel": "buton selatan",
    "buteng": "buton tengah",
    "wakatobi": "wakatobi",
    "kolut": "kolaka utara",
    "koltim": "kolaka timur",
    "mubar": "muna barat",
    "bombana": "bombana",
    "kep meranti": "kepulauan meranti",
    "meranti": "kepulauan meranti",
    "inhil": "indragiri hilir",
    "inhu": "indragiri hulu",
    "kuansing": "kuantan singingi",
    "rohil": "rokan hilir",
    "rohul": "rokan hulu",
    "tanjabtim": "tanjung jabung timur",
    "tanjabbar": "tanjung jabung barat",
    "tanjab timur": "tanjung jabung timur",
    "tanjab barat": "tanjung jabung barat",
    "babel": None,
    "natuna": "natuna",
    "anambas": "kepulauan anambas",
    "lingga": "lingga",
    "bintan": "bintan",
    "simeulue": "simeulue",
    "nias selatan": "nias selatan",
    "tapteng": "tapanuli tengah",
    "taput": "tapanuli utara",
    "tapsel": "tapanuli selatan",
    "madina": "mandailing natal",
    "labuhanbatu": "labuhan batu",
    "labuhanbatu utara": "labuhan batu utara",
    "labuhanbatu selatan": "labuhan batu selatan",
    "mentawai": "kepulauan mentawai",
    "sumba timur": "sumba timur",
    "manggarai barat": "manggarai barat",
    "ttu": "timor tengah utara",
    "tts": "timor tengah selatan",
    "rote": "rote ndao",
    "rote ndao": "rote ndao",
    "sabu raijua": "sabu raijua",
    "sabu": "sabu raijua",
    "lembata": "lembata",
    "alor": "alor",
    "flotim": "flores timur",
    "sikka": "sikka",
    "ende": "ende",
    "ngada": "ngada",
    "nagekeo": "nagekeo",
    "sumbawa barat": "sumbawa barat",
    "ksb": "sumbawa barat",
    "lombok timur": "lombok timur",
    "lotim": "lombok timur",
    "lobar": "lombok barat",
    "loteng": "lombok tengah",
    "klu": "lombok utara",
    "tidore": "tidore kepulauan",
    "tidore kepulauan": "tidore kepulauan",
    "sofifi": None,
    "nunukan": "nunukan",
    "berau": "berau",
    "bulungan": "bulungan",
    "tana tidung": "tana tidung",
    "malinau": "malinau",
    "tarakan": "tarakan",
    "gunungkidul": "gunung kidul",
    "kulonprogo": "kulon progo",
    "kulon progo": "kulon progo",
}


@lru_cache(maxsize=1)
def _index():
    df = reference()
    idx = {}
    for r in df.itertuples():
        key = norm(r.region_name).replace(" ", "")  # space-insensitive key
        idx.setdefault(key, []).append((r.id, r.region_type, r.province_code))
    return idx


def resolve(name: str, province_code: str | None = None, rtype: str | None = None):
    """Return (id, status) where status in {'exact','typed','province_disambiguated',
    'ambiguous:<ids>','not_found'}.  Never guesses between Kabupaten and Kota."""
    if name is None or str(name).strip() in ("", "-"):
        return None, "not_found"
    hint = rtype or type_hint(name)
    key = norm(name)
    if key in ALIASES:
        if ALIASES[key] is None:
            return None, "not_found"
        key = norm(ALIASES[key])
    cands = _index().get(key.replace(" ", ""), [])
    if province_code:
        pc = [c for c in cands if c[2] == province_code]
        if pc:
            cands = pc
    if hint:
        tc = [c for c in cands if c[1] == hint]
        if tc:
            cands = tc
    if len(cands) == 1:
        return cands[0][0], ("typed" if hint else "exact")
    if not cands:
        return None, "not_found"
    return None, "ambiguous:" + "|".join(c[0] for c in cands)


def name_of(rid: str) -> str:
    df = reference()
    m = df.loc[df["id"] == rid, "region_name"]
    return m.iloc[0] if len(m) else ""


if __name__ == "__main__":
    df = build_reference()
    REF.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(REF, index=False)
    print(
        "kab/kota:",
        len(df),
        "| regencies:",
        (df.region_type == "Regency").sum(),
        "| cities:",
        (df.region_type == "City").sum(),
        "| provinces:",
        df.province_code.nunique(),
    )
    for t in [
        "Kabupaten Malang",
        "Malang",
        "Kota Malang",
        "Probolinggo",
        "Sidrap",
        "Kota Surabaya",
        "Brebes",
        "Jakarta Timur",
    ]:
        print(t, "->", resolve(t))
