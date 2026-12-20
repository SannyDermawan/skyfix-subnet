"""Baseline 2 (stronger): DINOv2-small retrieval over a grid of map tiles, then SIFT refinement.

1. Cut the map into overlapping square tiles (several sizes), embed each with DINOv2 ViT-S/14
   (CLS token + mean patch token, L2-normalised). Cached per map.
2. Embed the query at 4 rotations; similarity = max over rotations. Take the top-k tiles.
3. Around each candidate, run RootSIFT + MAGSAC between the query and a map window.
   The candidate with the most inliers gives a homography -> query centre -> lat/lon.
4. If no refinement succeeds, answer the best tile centre with a wide radius (honest doubt).

Model: facebook/dinov2-small (Apache-2.0), loaded once per process from Hugging Face.
"""
from __future__ import annotations

import os

import cv2
import numpy as np

from .common import LRU, homography_is_sane, map_digest, px_to_answer, sift_homography, to_gray

MODEL_ID = os.environ.get("SKYFIX_DINO_MODEL", "facebook/dinov2-small")
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


class DinoLocalizer:
    name = "dinov2s-sift"

    def __init__(self, map_tokens=44, window_tokens=(8, 11, 15), top_k=6, device="cpu"):
        import torch
        from transformers import AutoModel

        self.torch = torch
        self.model = AutoModel.from_pretrained(MODEL_ID).eval().to(device)
        self.device = device
        self.map_tokens = map_tokens
        self.window_tokens = window_tokens
        self.top_k = top_k
        self._cache = LRU(8)

    def _tokens(self, imgs: list[np.ndarray], px: int) -> np.ndarray:
        """Patch tokens (B, px/14, px/14, 384) for images resized to px x px."""
        torch = self.torch
        x = np.stack([cv2.resize(im, (px, px), interpolation=cv2.INTER_AREA) for im in imgs]).astype(np.float32) / 255.0
        x = (x - MEAN) / STD
        t = torch.from_numpy(x.transpose(0, 3, 1, 2)).to(self.device)
        with torch.inference_mode():
            h = self.model(pixel_values=t).last_hidden_state[:, 1:]
        g = px // 14
        return h.reshape(len(imgs), g, g, -1).cpu().numpy()

    def _map_index(self, map_rgb):
        def build():
            tok = self._tokens([map_rgb], self.map_tokens * 14)[0]  # (G, G, D)
            G = tok.shape[0]
            ii = np.zeros((G + 1, G + 1, tok.shape[2]), np.float32)
            ii[1:, 1:] = tok.cumsum(0).cumsum(1)
            index = {}
            for w in self.window_tokens:
                n = G - w + 1
                s = ii[w:, w:] - ii[:n, w:] - ii[w:, :n] + ii[:n, :n]
                d = s.reshape(n * n, -1)
                d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
                ys, xs = np.mgrid[0:n, 0:n]
                index[w] = (d, np.stack([xs.ravel() + w / 2, ys.ravel() + w / 2], 1))
            return index, to_gray(map_rgb)
        return self._cache.get_or(map_digest(map_rgb), build)

    def localize(self, query_rgb, map_rgb, bounds):
        index, mg = self._map_index(map_rgb)
        Hm, Wm = mg.shape
        tok_px = Wm / self.map_tokens  # map pixels per token
        rots = [np.ascontiguousarray(np.rot90(query_rgb, k)) for k in range(4)]
        cands = []  # (sim, x_px, y_px, window_px)
        for w, (d, centers) in index.items():
            qt = self._tokens(rots, w * 14).mean(axis=(1, 2))
            qt /= np.linalg.norm(qt, axis=1, keepdims=True) + 1e-6
            sim = (d @ qt.T).max(axis=1)
            for i in np.argsort(-sim)[: self.top_k * 3]:
                cands.append((float(sim[i]), centers[i][0] * tok_px, centers[i][1] * tok_px, w * tok_px))
        cands.sort(key=lambda c: -c[0])
        picks = []
        for c in cands:
            if all(np.hypot(c[1] - p[1], c[2] - p[2]) > 120 for p in picks):
                picks.append(c)
            if len(picks) >= self.top_k:
                break
        qg = cv2.resize(to_gray(query_rgb), (360, 360), interpolation=cv2.INTER_AREA)
        best = None
        for sim, cx, cy, wpx in picks:
            half = int(wpx * 1.1) + 60
            x0, y0 = int(max(0, cx - half)), int(max(0, cy - half))
            x1, y1 = int(min(Wm, cx + half)), int(min(Hm, cy + half))
            win = mg[y0:y1, x0:x1]
            H, inl = sift_homography(qg, win, n_q=3000, ratio=0.85)
            if H is not None and inl >= 9 and homography_is_sane(H, qg.shape, win.shape):
                if best is None or inl > best[1]:
                    c = cv2.perspectiveTransform(np.float32([[[180, 180]]]), H)[0, 0]
                    best = ((c[0] + x0, c[1] + y0), inl)
        if best is not None:
            (x, y), inl = best
            lat, lon = px_to_answer(x, y, mg.shape, bounds)
            radius = 15.0 if inl >= 30 else 40.0 if inl >= 15 else 100.0
            return lat, lon, radius, {"inliers": inl, "refined": True, "sim": picks[0][0]}
        sim, cx, cy, _ = picks[0]
        lat, lon = px_to_answer(cx, cy, mg.shape, bounds)
        return lat, lon, 250.0, {"inliers": 0, "refined": False, "sim": sim}
