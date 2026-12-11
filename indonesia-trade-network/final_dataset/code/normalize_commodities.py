"""Commodity name normalisation + HS 2022 classification.

Codes are given as 'HS2022:<code>'.  Where the source names a generic product
(e.g. 'Ikan', 'Minyak goreng') only the HS chapter/heading that unambiguously
contains it is used, rather than guessing a subheading.
"""

import re

# canonical name, HS code, matching regex (applied to lower-cased raw name)
COMMODITIES = [
    ("Cabai rawit", "HS2022:0709.60", r"\bcab[ae]i? rawit|\bcabe rawit"),
    ("Cabai merah", "HS2022:0709.60", r"\bcab[ae]i? merah|\bcabe merah"),
    ("Cabai", "HS2022:0709.60", r"^cab[ae]i?$|^cabai\b|^cabe\b"),
    ("Bawang merah", "HS2022:0703.10", r"bawang merah"),
    ("Bawang putih", "HS2022:0703.20", r"bawang putih"),
    ("Beras", "HS2022:1006.30", r"^beras"),
    ("Telur ayam ras", "HS2022:0407.21", r"telo?u?r ayam ras"),
    ("Telur", "HS2022:0407", r"^telo?u?r$"),
    ("Daging itik", "HS2022:0207.4", r"daging itik|daging bebek"),
    ("Daging ayam kampung", "HS2022:0207.1", r"daging ayam kampung"),
    ("Daging ayam ras", "HS2022:0207.1", r"daging ayam( ras)?$"),
    ("Daging sapi", "HS2022:0201", r"daging sapi"),
    ("Ikan", "HS2022:03", r"^ikan"),
    ("Gula pasir", "HS2022:1701.99", r"gula( pasir)?"),
    ("Minyak goreng", "HS2022:15", r"minyak goreng"),
    ("Labu siam", "HS2022:0709.99", r"labu siam"),
    ("Kubis/kol", "HS2022:0704.90", r"\bkol\b|kubis"),
    ("Tomat", "HS2022:0702.00", r"tomat"),
    ("Mangga", "HS2022:0804.50", r"mangga"),
    ("Kentang", "HS2022:0701.90", r"kentang"),
    ("Jagung", "HS2022:1005.90", r"jagung"),
]


def normalize_commodity(raw):
    """Return (canonical_name, hs_code). Unknown -> (raw stripped, '')."""
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    low = s.lower()
    for name, code, pat in COMMODITIES:
        if re.search(pat, low):
            return name, code
    return s, ""


if __name__ == "__main__":
    for t in [
        "Cabe Rawit",
        "Cabe Merah",
        "Telor ayam ras",
        "Daging Itik",
        "Ikan",
        "Bawang Merah",
        "Beras",
        "Cabai",
        "Kol",
        "Minyak goreng",
    ]:
        print(t, "->", normalize_commodity(t))
