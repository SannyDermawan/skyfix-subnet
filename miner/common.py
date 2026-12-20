"""Shared helpers for baseline localizers."""
from __future__ import annotations

import hashlib
from collections import OrderedDict

import cv2
import numpy as np

from skyfix import geo


def map_digest(map_rgb: np.ndarray) -> str:
    return hashlib.sha1(map_rgb.tobytes()).hexdigest()


class LRU(OrderedDict):
    def __init__(self, size=8):
        super().__init__()
        self.size = size

    def get_or(self, key, fn):
        if key in self:
            self.move_to_end(key)
            return self[key]
        v = fn()
        self[key] = v
        if len(self) > self.size:
            self.popitem(last=False)
        return v


def to_gray(rgb: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(g)


def center_answer(bounds, radius_m: float = 900.0):
    lon = (bounds[0] + bounds[2]) / 2
    lat = (bounds[1] + bounds[3]) / 2
    return lat, lon, radius_m


def px_to_answer(x, y, map_shape, bounds):
    h, w = map_shape[:2]
    x = float(np.clip(x, 0, w))
    y = float(np.clip(y, 0, h))
    lon, lat = geo.pixel_to_lonlat(x, y, w, h, bounds)
    return lat, lon


def sift_homography(q_gray, m_gray, m_kp=None, m_des=None, n_q=4000, ratio=0.8):
    """SIFT + ratio test + RANSAC. Returns (H query->map, inliers) or (None, 0)."""
    sift = cv2.SIFT_create(nfeatures=n_q)
    kq, dq = sift.detectAndCompute(q_gray, None)
    if m_kp is None:
        m_kp, m_des = cv2.SIFT_create(nfeatures=30000).detectAndCompute(m_gray, None)
    if dq is None or m_des is None or len(kq) < 8 or len(m_kp) < 8:
        return None, 0
    # RootSIFT
    def root(d):
        d = d / (np.abs(d).sum(axis=1, keepdims=True) + 1e-7)
        return np.sqrt(d).astype(np.float32)
    flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=64))
    matches = flann.knnMatch(root(dq), root(m_des), k=2)
    good = [m for m, n in (p for p in matches if len(p) == 2) if m.distance < ratio * n.distance]
    if len(good) < 8:
        return None, len(good)
    src = np.float32([kq[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([m_kp[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 8.0, maxIters=5000, confidence=0.999)
    if H is None:
        return None, 0
    return H, int(mask.sum())


def homography_is_sane(H, q_shape, map_shape, max_scale_ratio=4.0):
    """Reject degenerate warps: the mapped query outline must be convex with a plausible area."""
    h, w = q_shape[:2]
    pts = cv2.perspectiveTransform(np.float32([[[0, 0]], [[w, 0]], [[w, h]], [[0, h]]]), H).reshape(4, 2)
    if not cv2.isContourConvex(pts.astype(np.float32)):
        return False
    area = cv2.contourArea(pts.astype(np.float32))
    ratio = area / float(w * h)
    return (1 / max_scale_ratio ** 2) < ratio < max_scale_ratio ** 2
