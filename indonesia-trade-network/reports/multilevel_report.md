# Two-level trade network (kabupaten/kota + province)

Built by `scripts/build_multilevel.py` from the kab/kota trade layer and the BPS province layer. Neither layer is changed; they are joined by `part_of` edges (kab/kota -> its province).

## Counts

* Nodes: **65** (27 kabupaten/kota + 38 provinces)
* Edges: **267** (57 kab/kota trade, 183 province trade, 27 part_of)
* Weakly connected components: whole graph 1; kab/kota layer alone 3; province layer alone 1
* Kab/kota coordinates: osm_nominatim_verified: 24, manual_seat_coordinates: 2, osm_nominatim_province_match: 1

## Checks

10 checks, 0 failed.

* PASS - node ids unique
* PASS - every edge endpoint is a node
* PASS - kab_trade edges join two kab/kota nodes
* PASS - province_trade edges join two province nodes
* PASS - one part_of edge per kab/kota node
* PASS - part_of target is the kab/kota's own province
* PASS - edge count preserved (57 + 183 + memberships)
* PASS - no weight mixing: kab rows have no trade_value
* PASS - no weight mixing: province rows have no trade_volume
* PASS - GEXF round-trip keeps node and edge counts

## Roll-up check (kab/kota evidence vs province layer)

37 of 57 kab/kota edges stay inside one province and have no province-level counterpart. The other 20 reduce to 5 province pairs:

| Origin province | Destination province | Kab/kota edges | Commodities | In province layer | Province value (Rp bn) |
|---|---|---:|---|---|---:|
| Jawa Barat | Daerah Khusus Ibukota Jakarta | 2 | Bawang merah | Yes (High) | 63,540.00 |
| Jawa Tengah | Daerah Khusus Ibukota Jakarta | 7 | Bawang merah;Cabai | Yes (Medium) | 14,310.00 |
| Daerah Istimewa Yogyakarta | Daerah Khusus Ibukota Jakarta | 1 | Cabai | Yes (Medium) | 440.00 |
| Jawa Timur | Daerah Khusus Ibukota Jakarta | 3 | Bawang merah;Cabai | Yes (Medium) | 14,160.00 |
| Sulawesi Selatan | Kalimantan Selatan | 7 | Bawang merah;Cabai;Cabai merah;Kubis/kol;Labu siam;Mangga;Tomat | No (not in either top-3) | - |

## How to use it

* Filter by `layer` (edges) and `level` (nodes). Compute degree, centrality and similar measures inside one level only.
* `trade_volume` (tonnes, kab/kota layer) and `trade_value` (IDR billion, province layer) are different units. Never add or compare them directly.
* `part_of` edges carry no weight. They encode the administrative hierarchy for aggregation, visual grouping and hierarchical layouts.
