"""Baseline 1 (light): local features + RANSAC homography between query and map.

ORB is the classic fast choice; across NAIP years SIFT (RootSIFT + MAGSAC) proved far more
robust in our runs, so `method="sift"` is the default and `method="orb"` stays available.
Map features are cached per map, so repeated tasks on one map are fast.
"""
from __future__ import annotations

import cv2
import numpy as np

from .common import LRU, center_answer, homography_is_sane, map_digest, px_to_answer, sift_homography, to_gray


class FeatureLocalizer:
    name = "sift-ransac"

    def __init__(self, method: str = "sift"):
        self.method = method
        self.name = f"{method}-ransac"
        self._cache = LRU(8)

    def _map_feats(self, map_rgb):
        def build():
            g = to_gray(map_rgb)
            if self.method == "orb":
                return g, *cv2.ORB_create(nfeatures=40000, scaleFactor=1.2, nlevels=10).detectAndCompute(g, None)
            return g, *cv2.SIFT_create(nfeatures=30000).detectAndCompute(g, None)
        return self._cache.get_or(map_digest(map_rgb), build)

    def localize(self, query_rgb, map_rgb, bounds):
        mg, mk, md = self._map_feats(map_rgb)
        qg = to_gray(query_rgb)
        if self.method == "orb":
            H, inl = self._orb(qg, mk, md)
        else:
            H, inl = sift_homography(qg, mg, mk, md)
        if H is None or inl < 10 or not homography_is_sane(H, qg.shape, mg.shape):
            lat, lon, r = center_answer(bounds)
            return lat, lon, r, {"inliers": inl, "fallback": True}
        h, w = qg.shape
        c = cv2.perspectiveTransform(np.float32([[[w / 2, h / 2]]]), H)[0, 0]
        lat, lon = px_to_answer(c[0], c[1], mg.shape, bounds)
        radius = 15.0 if inl >= 40 else 40.0 if inl >= 20 else 120.0
        return lat, lon, radius, {"inliers": inl, "fallback": False}

    @staticmethod
    def _orb(qg, mk, md):
        kq, dq = cv2.ORB_create(nfeatures=5000, scaleFactor=1.2, nlevels=10).detectAndCompute(qg, None)
        if dq is None or md is None:
            return None, 0
        bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        good = [m for m, n in (p for p in bf.knnMatch(dq, md, k=2) if len(p) == 2) if m.distance < 0.8 * n.distance]
        if len(good) < 8:
            return None, len(good)
        src = np.float32([kq[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        dst = np.float32([mk[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
        H, mask = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 8.0, maxIters=5000, confidence=0.999)
        return (H, int(mask.sum())) if H is not None else (None, 0)
