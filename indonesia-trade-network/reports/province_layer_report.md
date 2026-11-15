# Province-level trade layer (BPS Perdagangan Antarwilayah 2024)

Source: BPS, *Perdagangan Antarwilayah Indonesia 2024* (user-supplied PDF). Its text layer is unreadable, so the rotated top-3 partner boxes on the 76 map pages were transcribed visually (VLM). Transcription: `data/raw/S21_bps_paw2024/paw_top3.json`; crops: `data/raw/S21_bps_paw2024/crops/`.

**Granularity: province x province.** The publication contains no kabupaten/kota origin-destination data (the survey samples 501 kab/kota, but publishes provincial aggregates only), so these edges are NOT in `edges.csv`.

## Counts

* Printed partner reports: 227 (38 provinces x 2 maps x top-3; Papua Pegunungan sales lists 2)
* Accepted directed edges: **183** across **38 provinces** (High, mirror-consistent: 37; Medium, one side: 146)
* Sent to review: 5 (suspected_publication_error: 3, mirror_conflict: 2)
* Weakly connected components: 1

## Checks

114 checks, 0 failed.

* Partners are listed in descending value on every map.
* On every purchase map, the top-3 sum does not exceed the province's total purchases (Lampiran 2).
* Mirror check: a flow printed by both provinces must carry the same value.


## Publication issues found

* Sulawesi Tengah's sales box (pdf p.188) is a copy of Kalimantan Utara's (p.176): same partners and values. Its reports are ignored unless another province's box confirms them.
* DKI Jakarta's sales box lists Kalimantan Selatan at 60.80 T, but Kalimantan Selatan's purchase box gives DKI Jakarta 5.22 T. The 60.80 T matches Jawa Tengah's purchases from DKI, so this is probably a wrong partner name. The conflicting DKI -> Kalimantan Selatan pair is sent to review.
* Lampiran 3 (sales totals) is unusable: the value column is sorted independently of the codes.
* Typos copied as printed: 'Sumaetra', 'triuliun', 'mliar'. Jambi's 'DKI Jakarta (2,377 triliun)' is kept at face value (2.377 T).

## Largest flows (IDR billion, 2024)

| Origin | Destination | Value | Confidence |
|---|---|---:|---|
| Sumatera Utara | Aceh | 137,990.00 | High |
| Daerah Khusus Ibukota Jakarta | Jawa Barat | 124,250.00 | High |
| Banten | Jawa Barat | 78,650.00 | High |
| Daerah Khusus Ibukota Jakarta | Jawa Timur | 75,050.00 | High |
| Sumatera Utara | Riau | 63,620.00 | High |
| Jawa Barat | Daerah Khusus Ibukota Jakarta | 63,540.00 | High |
| Daerah Khusus Ibukota Jakarta | Jawa Tengah | 60,800.00 | Medium |
| Banten | Daerah Khusus Ibukota Jakarta | 46,920.00 | High |
| Kalimantan Timur | Jawa Tengah | 44,720.00 | High |
| Sulawesi Tenggara | Jawa Timur | 36,510.00 | High |

## Limitations

* Only each province's top-3 partners are published as numbers, so the network is a top-k backbone, not a full matrix. Missing pairs mean 'not in the top 3', not zero trade.
* Values only. Per-partner volumes and per-commodity flows are not published.
* Values were transcribed visually. Two-sided agreement independently confirms 37 edges; one-sided edges rest on a single reading.
