"""NAIP access via Microsoft Planetary Computer (STAC + COG), with a local cache.

No account is needed: STAC search is public and asset URLs are signed with a
short-lived anonymous SAS token. We only read small windows (about 1.2 km square)
and cache them, so a run downloads a few MB per scene.

Data: USDA NAIP, public domain. Credit: USDA Farm Production and Conservation -
Business Center, Geospatial Enterprise Operations. Served by Microsoft Planetary Computer.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

import numpy as np
import requests

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/naip"

_token: dict = {"value": None, "expires": 0.0}


def sas_token() -> str:
    now = time.time()
    if _token["value"] and now < _token["expires"] - 120:
        return _token["value"]
    r = requests.get(SAS_URL, timeout=30)
    r.raise_for_status()
    d = r.json()
    _token["value"] = d["token"]
    _token["expires"] = now + 45 * 60  # tokens last about an hour; refresh early
    return _token["value"]


def search_items(lat: float, lon: float) -> list[dict]:
    """All NAIP items covering a point, newest first: [{id, year, gsd, bbox, href}]."""
    body = {"collections": ["naip"], "intersects": {"type": "Point", "coordinates": [lon, lat]}, "limit": 50}
    r = requests.post(f"{STAC_URL}/search", json=body, timeout=60)
    r.raise_for_status()
    out = []
    for f in r.json().get("features", []):
        p = f["properties"]
        href = f["assets"]["image"]["href"]
        year = int(p.get("naip:year") or p["datetime"][:4])
        out.append({"id": f["id"], "year": year, "gsd": float(p.get("gsd", 1.0)), "bbox": f["bbox"], "href": href})
    out.sort(key=lambda d: d["year"], reverse=True)
    return out


def read_lonlat_window(href: str, bounds, width: int, height: int) -> np.ndarray:
    """Read RGB over [min_lon,min_lat,max_lon,max_lat], warped to a north-up lon/lat grid."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT

    signed = f"{href}?{sas_token()}"
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
               GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2")
    ca = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    if ca:
        env["CURL_CA_BUNDLE"] = ca
    with rasterio.Env(**env):
        with rasterio.open(signed) as src:
            transform = from_bounds(*bounds, width, height)
            with WarpedVRT(src, crs="EPSG:4326", transform=transform, width=width, height=height,
                           resampling=Resampling.bilinear) as vrt:
                arr = vrt.read(indexes=[1, 2, 3])
    return np.ascontiguousarray(np.transpose(arr, (1, 2, 0)))


def bbox_contains(bbox, bounds, margin_deg: float = 0.0005) -> bool:
    return (bbox[0] + margin_deg <= bounds[0] and bbox[1] + margin_deg <= bounds[1]
            and bbox[2] - margin_deg >= bounds[2] and bbox[3] - margin_deg >= bounds[3])


class NaipCache:
    """Caches warped windows as compressed .npz under data/cache/naip/."""

    def __init__(self, root: str | Path = "data/cache/naip"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        return self.root / f"{key}.npz"

    def get(self, key: str) -> Optional[dict]:
        p = self.path(key)
        if not p.exists():
            return None
        with np.load(p, allow_pickle=False) as z:
            d = {k: z[k] for k in z.files}
        d["meta"] = json.loads(str(d["meta"]))
        return d

    def put(self, key: str, arrays: dict, meta: dict) -> None:
        tmp = self.path(key + ".tmp")
        with open(tmp, "wb") as fh:
            np.savez_compressed(fh, meta=json.dumps(meta), **arrays)
        os.replace(tmp, self.path(key))

    def keys(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.npz"))
