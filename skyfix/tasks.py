"""Task generator (PRD 6.1).

A *scene* is one ~1.2 km square area with:
  map   : NAIP year B, warped north-up to lon/lat, 1.0 m/px (the reference map sent to miners)
  src_a : NAIP year A (public rule: newest year at least 2 years older than B), 0.75 m/px
  src_c : NAIP year C, chosen with the validator secret among the remaining years (Mode B)
A *task* is a drone-like query photo cut from src_a (Mode A) or src_c (Mode B) at a random
point, with random rotation/scale/tilt/colour/blur/noise/clouds, plus the map. The key is the
lon/lat of the query's centre pixel and is never sent.
"""
from __future__ import annotations

import hashlib
import hmac
import math
import secrets
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np

from . import geo
from .naip import NaipCache, bbox_contains, read_lonlat_window, search_items

MAP_HALF_M = 600.0
MAP_RES_M = 1.0
SRC_RES_M = 0.75
QUERY_BASE_FOOTPRINT_M = 300.0

# Public area list for Mode A: cities, farmland, forest, desert and coast in several US states.
AREAS = [
    ("minneapolis_mn", 44.9778, -93.2650), ("ames_ia", 42.0308, -93.6319),
    ("fresno_ca", 36.7378, -119.7871), ("phoenix_az", 33.4484, -112.0740),
    ("albuquerque_nm", 35.0844, -106.6504), ("miami_fl", 25.7617, -80.1918),
    ("charleston_sc", 32.7765, -79.9311), ("denver_co", 39.7392, -104.9903),
    ("austin_tx", 30.2672, -97.7431), ("salina_ks", 38.8403, -97.6114),
    ("salem_or", 44.9429, -123.0351), ("athens_ga", 33.9519, -83.3576),
    ("lincoln_ne", 40.8136, -96.7026), ("new_orleans_la", 29.9511, -90.0715),
    ("salt_lake_ut", 40.7608, -111.8910), ("fargo_nd", 46.8772, -96.7898),
]

AUG = {
    "A": dict(scale=(0.7, 1.3), tilt=0.04, bright=0.18, contrast=0.18, sat=0.20, hue=6,
              clouds=(0, 2), shadows=(0, 2), blur=(0.0, 1.0), noise=(0.0, 5.0), jpeg=(72, 90)),
    "B": dict(scale=(0.65, 1.4), tilt=0.06, bright=0.25, contrast=0.25, sat=0.30, hue=10,
              clouds=(0, 3), shadows=(0, 2), blur=(0.2, 1.3), noise=(1.0, 7.0), jpeg=(65, 85)),
}


def derive_seed(secret: bytes, block_hash: str, *parts) -> int:
    """Unpredictable per-task seed: HMAC(validator secret, latest block hash | round | index)."""
    msg = "|".join([block_hash, *map(str, parts)]).encode()
    return int.from_bytes(hmac.new(secret, msg, hashlib.sha256).digest()[:8], "big")


@dataclass
class Scene:
    scene_id: str
    area: str
    bounds: tuple  # min_lon, min_lat, max_lon, max_lat
    map_img: np.ndarray
    src_a: np.ndarray
    src_c: Optional[np.ndarray]
    years: dict = field(default_factory=dict)

    @property
    def center(self):
        b = self.bounds
        return ((b[1] + b[3]) / 2, (b[0] + b[2]) / 2)


@dataclass
class Task:
    task_id: str
    mode: str  # "A" or "B"
    scene_id: str
    query: np.ndarray
    map_img: np.ndarray
    bounds: tuple
    key_lat: float
    key_lon: float
    meta: dict = field(default_factory=dict)


def _pick_years(items: list[dict], bounds, rng: np.random.Generator):
    cover = [it for it in items if bbox_contains(it["bbox"], bounds)]
    by_year = {}
    for it in cover:
        by_year.setdefault(it["year"], it)
    years = sorted(by_year, reverse=True)
    if len(years) < 3:
        return None
    hi = [y for y in years if by_year[y]["gsd"] <= 0.6] or years
    yb = hi[0]
    older = [y for y in years if y <= yb - 2]
    if not older:
        return None
    ya = older[0]
    rest = [y for y in years if y not in (ya, yb)]
    yc = int(rng.choice(rest))
    return by_year[yb], by_year[ya], by_year[yc]


def build_scene(area: tuple, rng: np.random.Generator, cache: NaipCache, tries: int = 6) -> Optional[Scene]:
    name, lat0, lon0 = area
    items = None
    for _ in range(tries):
        dlat = rng.uniform(-4000, 4000) / geo.M_PER_DEG_LAT
        dlon = rng.uniform(-4000, 4000) / geo.m_per_deg_lon(lat0)
        lat, lon = lat0 + dlat, lon0 + dlon
        bounds = geo.bounds_around(lat, lon, MAP_HALF_M)
        items = search_items(lat, lon)
        picked = _pick_years(items, bounds, rng)
        if picked is None:
            continue
        b, a, c = picked
        key = hashlib.sha256(f"{name}|{bounds}|{b['id']}|{a['id']}|{c['id']}".encode()).hexdigest()[:16]
        hit = cache.get(key)
        if hit is not None:
            m = hit["meta"]
            return Scene(key, name, tuple(m["bounds"]), hit["map"], hit["src_a"], hit["src_c"], m["years"])
        n_map = int(round(2 * MAP_HALF_M / MAP_RES_M))
        n_src = int(round(2 * MAP_HALF_M / SRC_RES_M))
        map_img = read_lonlat_window(b["href"], bounds, n_map, n_map)
        src_a = read_lonlat_window(a["href"], bounds, n_src, n_src)
        src_c = read_lonlat_window(c["href"], bounds, n_src, n_src)
        if min(map_img.mean(), src_a.mean(), src_c.mean()) < 5:  # nodata / outside coverage
            continue
        years = {"B": b["year"], "A": a["year"], "C": c["year"],
                 "items": {"B": b["id"], "A": a["id"], "C": c["id"]}}
        meta = {"bounds": list(bounds), "years": years, "area": name}
        cache.put(key, {"map": map_img, "src_a": src_a, "src_c": src_c}, meta)
        return Scene(key, name, bounds, map_img, src_a, src_c, years)
    return None


def load_cached_scenes(cache: NaipCache) -> list[Scene]:
    out = []
    for key in cache.keys():
        d = cache.get(key)
        if d is None:
            continue
        m = d["meta"]
        out.append(Scene(key, m["area"], tuple(m["bounds"]), d["map"], d["src_a"], d["src_c"], m["years"]))
    return out


def _blob_mask(h, w, rng, n, rmin, rmax):
    mask = np.zeros((h, w), np.float32)
    for _ in range(n):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        for _ in range(int(rng.integers(3, 7))):
            r = rng.uniform(rmin, rmax)
            cv2.circle(mask, (int(cx + rng.normal(0, r)), int(cy + rng.normal(0, r))), int(r), 1.0, -1)
    k = int(max(h, w) * 0.12) | 1
    return cv2.GaussianBlur(mask, (k, k), 0)


def make_query(src: np.ndarray, bounds, rng: np.random.Generator, mode: str = "A"):
    """Cut and augment one drone-like query. Returns (jpeg-decoded RGB, key_lat, key_lon, meta)."""
    p = AUG[mode]
    H, W = src.shape[:2]
    scale = rng.uniform(*p["scale"])
    footprint_m = QUERY_BASE_FOOTPRINT_M * scale
    n_out = int(rng.integers(384, 513))
    theta = rng.uniform(0, 2 * math.pi)
    margin_px = (footprint_m * 0.75 + 20) / SRC_RES_M
    cx = rng.uniform(margin_px, W - margin_px)
    cy = rng.uniform(margin_px, H - margin_px)
    # dst (u,v) -> src (x,y):  [x,y] = c + R * ([u,v] - n/2) * k
    k = footprint_m / n_out / SRC_RES_M
    c, s = math.cos(theta), math.sin(theta)
    A = np.array([[c * k, -s * k, cx - (c * k * n_out / 2 - s * k * n_out / 2)],
                  [s * k, c * k, cy - (s * k * n_out / 2 + c * k * n_out / 2)]], np.float64)
    img = cv2.warpAffine(src, A, (n_out, n_out), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REFLECT)
    # mild perspective tilt with the centre pixel held fixed
    t = p["tilt"] * n_out
    pts0 = np.float32([[0, 0], [n_out, 0], [n_out, n_out], [0, n_out]])
    pts1 = pts0 + rng.uniform(-t, t, size=(4, 2)).astype(np.float32)
    Hm = cv2.getPerspectiveTransform(pts0, pts1)
    ctr = np.array([n_out / 2, n_out / 2, 1.0])
    mc = Hm @ ctr
    mc = mc[:2] / mc[2]
    T = np.array([[1, 0, n_out / 2 - mc[0]], [0, 1, n_out / 2 - mc[1]], [0, 0, 1]])
    img = cv2.warpPerspective(img, T @ Hm, (n_out, n_out), borderMode=cv2.BORDER_REFLECT)
    # photometric changes
    f = img.astype(np.float32)
    f = (f - 128) * (1 + rng.uniform(-p["contrast"], p["contrast"])) + 128
    f = f * (1 + rng.uniform(-p["bright"], p["bright"]))
    hsv = cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 0] = (hsv[..., 0] + rng.uniform(-p["hue"], p["hue"])) % 180
    hsv[..., 1] *= 1 + rng.uniform(-p["sat"], p["sat"])
    f = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    # synthetic cloud and shadow patches
    nc = int(rng.integers(p["clouds"][0], p["clouds"][1] + 1))
    if nc:
        m = _blob_mask(n_out, n_out, rng, nc, n_out * 0.04, n_out * 0.10)[..., None] * rng.uniform(0.35, 0.7)
        f = f * (1 - m) + 245 * m
    ns = int(rng.integers(p["shadows"][0], p["shadows"][1] + 1))
    if ns:
        m = _blob_mask(n_out, n_out, rng, ns, n_out * 0.03, n_out * 0.08)[..., None] * rng.uniform(0.25, 0.5)
        f = f * (1 - m)
    sigma = rng.uniform(*p["blur"])
    if sigma > 0.05:
        f = cv2.GaussianBlur(f, (0, 0), sigma)
    f = f + rng.normal(0, rng.uniform(*p["noise"]), f.shape)
    img = np.clip(f, 0, 255).astype(np.uint8)
    q = int(rng.integers(p["jpeg"][0], p["jpeg"][1] + 1))
    ok, enc = cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])
    img = cv2.cvtColor(cv2.imdecode(enc, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    lon, lat = geo.pixel_to_lonlat(cx, cy, W, H, bounds)
    meta = {"scale": round(scale, 3), "rot_deg": round(math.degrees(theta), 1), "footprint_m": round(footprint_m, 1),
            "size_px": n_out, "jpeg_q": q, "clouds": nc, "shadows": ns, "blur": round(sigma, 2)}
    return img, lat, lon, meta


def make_task(scene: Scene, rng: np.random.Generator, mode: str) -> Task:
    src = scene.src_a if mode == "A" else scene.src_c
    img, lat, lon, meta = make_query(src, scene.bounds, rng, mode)
    meta.update(area=scene.area, year_query=scene.years["A" if mode == "A" else "C"], year_map=scene.years["B"])
    tid = secrets.token_hex(8) if rng is None else "%016x" % int(rng.integers(0, 2**63))
    return Task(tid, mode, scene.scene_id, img, scene.map_img, scene.bounds, lat, lon, meta)


class TaskGenerator:
    """Mixes Mode A and Mode B 50/50 (PRD 6.1). Seeds come from the validator secret + block hash."""

    def __init__(self, secret: bytes, cache: NaipCache, scenes: Optional[list[Scene]] = None,
                 private_areas: Optional[list] = None):
        self.secret = secret
        self.cache = cache
        self.scenes = scenes if scenes is not None else load_cached_scenes(cache)
        self.private_areas = private_areas

    def ensure_scenes(self, n: int, block_hash: str = "init") -> int:
        rng = np.random.default_rng(derive_seed(self.secret, block_hash, "scenes", len(self.scenes)))
        added, attempts = 0, 0
        while len(self.scenes) < n and attempts < n * 3:
            attempts += 1
            area = AREAS[int(rng.integers(len(AREAS)))]
            sc = build_scene(area, rng, self.cache)
            if sc and sc.scene_id not in {s.scene_id for s in self.scenes}:
                self.scenes.append(sc)
                added += 1
        return added

    def round_tasks(self, block_hash: str, round_no: int, n: int) -> list[Task]:
        if not self.scenes:
            raise RuntimeError("no scenes available; run ensure_scenes() first")
        tasks = []
        for i in range(n):
            rng = np.random.default_rng(derive_seed(self.secret, block_hash, round_no, i))
            mode = "A" if rng.random() < 0.5 else "B"
            scene = self.scenes[int(rng.integers(len(self.scenes)))]
            tasks.append(make_task(scene, rng, mode))
        return tasks
