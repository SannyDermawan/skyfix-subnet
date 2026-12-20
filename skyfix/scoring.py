"""Skyfix scoring (PRD 6.3), deterministic and side-effect free.

Per task:
    e    = haversine error in metres between answer and key
    acc  = exp(-e / 30)
    hon  = honest-uncertainty term in [-1, 1] (radius_m), weighted by 10%
    s    = clip(0.9 * acc + 0.1 * hon, 0, 1)
    late / malformed / missing  -> 0
    answers within TWIN_M of each other are "twins": each gets s / k (k = group size)
Per miner:
    ema  = (1 - ALPHA) * ema + ALPHA * s
Weights:
    w_i  = ema_i ** 2 if ema_i >= MIN_EMA else 0, then normalised to sum 1
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Optional

from .geo import haversine_m

ACC_SCALE_M = 30.0
HONESTY_WEIGHT = 0.10
TWIN_M = 0.5
EMA_ALPHA = 0.10
MIN_EMA = 0.05
MAX_RADIUS_M = 2000.0
SMALL_RADIUS_M = 100.0  # radius at or below this counts as a confident claim


def accuracy(error_m: float) -> float:
    if error_m is None or not math.isfinite(error_m) or error_m < 0:
        return 0.0
    return math.exp(-error_m / ACC_SCALE_M)


def honesty(error_m: float, radius_m: float) -> float:
    """Reward calibrated confidence. Confident (small radius) and right -> up to +1;
    confident and wrong -> down to -1; wide radius -> close to 0 either way."""
    if radius_m is None or not math.isfinite(radius_m):
        return 0.0
    r = min(max(radius_m, 1.0), MAX_RADIUS_M)
    confidence = max(0.0, 1.0 - r / SMALL_RADIUS_M) if r <= SMALL_RADIUS_M else 0.0
    if confidence == 0.0:
        return 0.0
    return confidence if error_m <= r else -confidence


def task_score(error_m: Optional[float], radius_m: Optional[float]) -> float:
    if error_m is None:
        return 0.0
    s = (1 - HONESTY_WEIGHT) * accuracy(error_m) + HONESTY_WEIGHT * honesty(error_m, radius_m or MAX_RADIUS_M)
    return min(1.0, max(0.0, s))


@dataclass
class Answer:
    uid: int
    lat: Optional[float] = None
    lon: Optional[float] = None
    radius_m: Optional[float] = None
    ok: bool = False  # False = late, error, malformed or missing


def validate_answer_fields(lat, lon, radius_m) -> bool:
    try:
        lat, lon, radius_m = float(lat), float(lon), float(radius_m)
    except (TypeError, ValueError):
        return False
    if not all(math.isfinite(v) for v in (lat, lon, radius_m)):
        return False
    return -90 <= lat <= 90 and -180 <= lon <= 180 and 0 <= radius_m <= MAX_RADIUS_M


def score_task(key_lat: float, key_lon: float, answers: Iterable[Answer]) -> dict[int, dict]:
    """Score one task for all miners, applying the twin split. Returns uid -> details."""
    answers = list(answers)
    out: dict[int, dict] = {}
    valid = [a for a in answers if a.ok and validate_answer_fields(a.lat, a.lon, a.radius_m)]
    for a in answers:
        out[a.uid] = {"error_m": None, "raw": 0.0, "score": 0.0, "twins": 1}
    for a in valid:
        e = haversine_m(key_lat, key_lon, a.lat, a.lon)
        out[a.uid].update(error_m=e, raw=task_score(e, a.radius_m))
    # twin groups: union-find on answers closer than TWIN_M
    parent = {a.uid: a.uid for a in valid}

    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    for i, a in enumerate(valid):
        for b in valid[i + 1:]:
            if haversine_m(a.lat, a.lon, b.lat, b.lon) < TWIN_M:
                parent[find(a.uid)] = find(b.uid)
    groups: dict[int, list[int]] = {}
    for a in valid:
        groups.setdefault(find(a.uid), []).append(a.uid)
    for members in groups.values():
        k = len(members)
        for u in members:
            out[u]["twins"] = k
            out[u]["score"] = out[u]["raw"] / k
    return out


@dataclass
class EmaState:
    alpha: float = EMA_ALPHA
    ema: dict[int, float] = field(default_factory=dict)
    hotkeys: dict[int, str] = field(default_factory=dict)

    def update(self, uid: int, score: float, hotkey: Optional[str] = None) -> float:
        if hotkey is not None and self.hotkeys.get(uid) not in (None, hotkey):
            self.ema[uid] = 0.0  # UID was re-registered by someone else: reset history
        if hotkey is not None:
            self.hotkeys[uid] = hotkey
        prev = self.ema.get(uid, 0.0)
        self.ema[uid] = (1 - self.alpha) * prev + self.alpha * score
        return self.ema[uid]

    def to_dict(self) -> dict:
        return {"alpha": self.alpha, "ema": {str(k): v for k, v in self.ema.items()},
                "hotkeys": {str(k): v for k, v in self.hotkeys.items()}}

    @classmethod
    def from_dict(cls, d: Mapping) -> "EmaState":
        return cls(alpha=d.get("alpha", EMA_ALPHA),
                   ema={int(k): float(v) for k, v in d.get("ema", {}).items()},
                   hotkeys={int(k): v for k, v in d.get("hotkeys", {}).items()})


def weights_from_ema(ema: Mapping[int, float], min_ema: float = MIN_EMA) -> dict[int, float]:
    raw = {uid: (v * v if v >= min_ema else 0.0) for uid, v in ema.items()}
    total = sum(raw.values())
    if total <= 0:
        return {uid: 0.0 for uid in ema}
    return {uid: v / total for uid, v in raw.items()}
