"""Projection used to place a report on the schematic India map.

The same constants were used to draw app/static/img/india.svg, so a point lands in
the right place on the outline. Coordinates are returned in the SVG's 520x600
viewBox and also as percentages for absolutely positioned markers.
"""

from __future__ import annotations

MIN_LON, MAX_LON = 68.176645, 97.402561
MIN_LAT, MAX_LAT = 7.965535, 35.49401
LAT0 = 24.018866154411768
COS_LAT0 = 0.9134114792973399
SCALE = 17.920766201180967
OX, OY = 20.799999999999983, 53.334317824972345
W, H = 520.0, 600.0


def project(lat: float, lon: float) -> dict:
    lat = min(max(lat, MIN_LAT), MAX_LAT)
    lon = min(max(lon, MIN_LON), MAX_LON)
    x = OX + (lon - MIN_LON) * COS_LAT0 * SCALE
    y = OY + (MAX_LAT - lat) * SCALE
    return {"x": round(x, 1), "y": round(y, 1),
            "left": round(x / W * 100, 2), "top": round(y / H * 100, 2)}
