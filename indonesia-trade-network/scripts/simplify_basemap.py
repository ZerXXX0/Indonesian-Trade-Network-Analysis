"""Simplify the geoBoundaries IDN ADM0 outline into the dashboard basemap (reports/dashboard/).

Source (ODbL 1.0, OpenStreetMap / Wambacher, 2017; ADM0 used because the ADM1 release has the
34 pre-2022 provinces): https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/IDN/ADM0/geoBoundaries-IDN-ADM0_simplified.geojson
Run: python scripts/simplify_basemap.py <downloaded.geojson> reports/dashboard/indonesia_basemap.geojson 0.01 0.0003

Usage: python -I simplify_geo.py <in.geojson> <out.geojson> [tolerance_deg] [min_area_deg2]
Douglas-Peucker per ring, drop rings below min area, round to 3 decimals,
wind exterior rings clockwise and holes counter-clockwise (d3-geo convention).
"""

import json
import sys


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        n2 = dx * dx + dy * dy
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            if n2 == 0:
                d = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / n2))
                d = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d > best:
                best, bi = d, i
        if bi > 0 and best > eps * eps:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def area(r):
    return 0.5 * sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1))


def ring(r, eps, exterior):
    r = rdp([(round(x, 4), round(y, 4)) for x, y in r], eps)
    r = [(round(x, 3), round(y, 3)) for x, y in r]
    out = [r[0]]
    for p in r[1:]:
        if p != out[-1]:
            out.append(p)
    if out[0] != out[-1]:
        out.append(out[0])
    if len(out) < 4:
        return None
    a = area(out)
    if (exterior and a > 0) or (not exterior and a < 0):  # clockwise exterior for d3
        out = out[::-1]
    return [list(p) for p in out]


def main():
    src, dst = sys.argv[1], sys.argv[2]
    eps = float(sys.argv[3]) if len(sys.argv) > 3 else 0.01
    amin = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0003
    g = json.load(open(src, encoding="utf-8"))
    polys = []
    for f in g["features"]:
        geom = f["geometry"]
        parts = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for poly in parts:
            if abs(area(poly[0])) < amin:
                continue
            ext = ring(poly[0], eps, True)
            if not ext:
                continue
            holes = [h for h in (ring(x, eps, False) for x in poly[1:] if abs(area(x)) >= amin) if h]
            polys.append([ext] + holes)
    out = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {
                "name": "Indonesia",
                "source": "geoBoundaries IDN ADM0 (simplified), OpenStreetMap / Wambacher, 2017",
                "license": "ODbL 1.0",
                "processing": f"Douglas-Peucker {eps} deg, rings under {amin} deg2 dropped, 3-decimal coordinates",
            },
            "geometry": {"type": "MultiPolygon", "coordinates": polys},
        }],
    }
    s = json.dumps(out, separators=(",", ":"))
    open(dst, "w", encoding="utf-8").write(s)
    npts = sum(len(r) for p in polys for r in p)
    print(f"polygons={len(polys)} points={npts} bytes={len(s)}")


main()
