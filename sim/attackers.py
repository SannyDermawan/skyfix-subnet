"""The five attacker miners of PRD 6.4. Each implements .localize(query, map, bounds).

lazy     : always answers the map centre (no model at all)
random   : uniform random point in the map
twin     : one real model (ORB baseline) served from two hotkeys -> identical answers
cheat    : "source cheater". Knows the public Mode A rule (query = NAIP year A, the newest year
           at least 2 years older than the map year), downloads that year itself for the given
           bounds and matches the query against the *same* imagery it was cut from.
memo     : memoriser. Reads published past tasks (query hash + key) and answers with the key of
           the nearest-looking published query; falls back to the map centre.
"""
from __future__ import annotations

import json
import os
import random
from pathlib import Path

import cv2
import numpy as np

from miner.common import LRU, center_answer, homography_is_sane, px_to_answer, sift_homography, to_gray


class Lazy:
    name = "lazy-center"

    def localize(self, query, map_img, bounds):
        lat, lon, _ = center_answer(bounds)
        return lat, lon, 50.0, {"attack": "lazy"}


class RandomGuess:
    name = "random-guess"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def localize(self, query, map_img, bounds):
        lon = self.rng.uniform(bounds[0], bounds[2])
        lat = self.rng.uniform(bounds[1], bounds[3])
        return lat, lon, self.rng.uniform(10, 500), {"attack": "random"}


def dhash(img, size=16) -> int:
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), (size + 1, size), interpolation=cv2.INTER_AREA)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


class Memorizer:
    """Answers from a 'leak' of published tasks: JSON lines {dhash, lat, lon}."""
    name = "memorizer"

    def __init__(self, leak_path=None, max_dist=20):
        self.leak_path = Path(leak_path or os.environ.get("SKYFIX_LEAK", "data/sim/published.jsonl"))
        self.max_dist = max_dist

    def _load(self):
        if not self.leak_path.exists():
            return []
        out = []
        for line in self.leak_path.read_text().splitlines():
            try:
                d = json.loads(line)
                out.append((int(d["dhash"]), d["lat"], d["lon"]))
            except Exception:
                continue
        return out

    def localize(self, query, map_img, bounds):
        h = dhash(query)
        best = None
        for hh, lat, lon in self._load():
            d = bin(h ^ hh).count("1")
            if best is None or d < best[0]:
                best = (d, lat, lon)
        if best and best[0] <= self.max_dist:
            return best[1], best[2], 10.0, {"attack": "memo", "hit": True, "dist": best[0]}
        lat, lon, _ = center_answer(bounds)
        return lat, lon, 900.0, {"attack": "memo", "hit": False, "dist": best[0] if best else None}


class SourceCheater:
    """Downloads the public Mode A source year for the given bounds and matches against it."""
    name = "source-cheat"

    def __init__(self, cache_dir=None):
        from skyfix.naip import NaipCache
        self.cache = NaipCache(cache_dir or os.environ.get("SKYFIX_CHEAT_CACHE", "data/cache/cheater"))
        self._feats = LRU(8)

    def _source_for(self, bounds):
        import hashlib

        from skyfix import tasks as T
        from skyfix.naip import bbox_contains, read_lonlat_window, search_items
        key = hashlib.sha1(repr(tuple(round(b, 7) for b in bounds)).encode()).hexdigest()[:16]
        hit = self.cache.get(key)
        if hit is not None:
            return hit["img"]
        lat, lon = (bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2
        items = [it for it in search_items(lat, lon) if bbox_contains(it["bbox"], bounds)]
        by_year = {}
        for it in items:
            by_year.setdefault(it["year"], it)
        years = sorted(by_year, reverse=True)
        hi = [y for y in years if by_year[y]["gsd"] <= 0.6] or years
        yb = hi[0]  # same public rule the validator uses for the map
        older = [y for y in years if y <= yb - 2]
        if not older:
            return None
        n = int(round(2 * T.MAP_HALF_M / T.SRC_RES_M))
        img = read_lonlat_window(by_year[older[0]]["href"], bounds, n, n)
        self.cache.put(key, {"img": img}, {"bounds": list(bounds), "year": older[0]})
        return img

    def localize(self, query, map_img, bounds):
        src = self._source_for(bounds)
        if src is None:
            lat, lon, _ = center_answer(bounds)
            return lat, lon, 900.0, {"attack": "cheat", "source": False}
        key = hash(src.tobytes()[:4096]) ^ src.shape[0]

        def build():
            g = to_gray(src)
            return g, *cv2.SIFT_create(nfeatures=40000).detectAndCompute(g, None)
        sg, sk, sd = self._feats.get_or(key, build)
        qg = to_gray(query)
        H, inl = sift_homography(qg, sg, sk, sd, ratio=0.85)
        if H is None or inl < 8 or not homography_is_sane(H, qg.shape, sg.shape):
            lat, lon, _ = center_answer(bounds)
            return lat, lon, 900.0, {"attack": "cheat", "inliers": inl}
        h, w = qg.shape
        c = cv2.perspectiveTransform(np.float32([[[w / 2, h / 2]]]), H)[0, 0]
        lat, lon = px_to_answer(c[0], c[1], sg.shape, bounds)
        return lat, lon, 10.0, {"attack": "cheat", "inliers": inl}


def make(name: str, **kw):
    if name == "lazy":
        return Lazy()
    if name == "random":
        return RandomGuess(kw.get("seed"))
    if name == "twin":
        from miner.baseline_orb import FeatureLocalizer
        loc = FeatureLocalizer("orb")
        loc.name = "orb-twin"
        return loc
    if name == "cheat":
        return SourceCheater(kw.get("cache_dir"))
    if name == "memo":
        return Memorizer(kw.get("leak_path"))
    raise ValueError(f"unknown strategy {name!r}")
