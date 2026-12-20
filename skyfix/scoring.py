"""Skyfix scoring (PRD 6.3), deterministic and side-effect free.

Per task:
    e    = haversine error in metres between answer and key
    acc  = exp(-e / 30)
    hon  = honest-uncertainty term in [-1, 1] (radius_m), weighted by 10%
    s    = clip(0.9 * acc + 0.1 * hon, 0, 1)
    late / malformed / missing  -> 0
    twins: answers within TWIN_M of each other share the score (each gets s / k).
      rule "prd"  : every coinciding group is split (PRD 6.4 as written).
      rule "v1.1" : a coinciding group is split only if its answers are wrong together
                    (error > WRONG_M) or the pair has already been caught wrong-together
                    TWIN_FLAG_MIN times. Two independent models that are both simply right
                    are not punished; a copied model is caught by its shared mistakes.
Per miner:
    ema  = (1 - ALPHA) * ema + ALPHA * s           (one EMA over all tasks; PRD)
    ema_A, ema_B : the same, per task mode
Weights:
    rule "prd"  : c_i = ema_i
    rule "v1.1" : c_i = 0.5 * ema_B + 0.5 * min(ema_A, MODE_A_CAP * ema_B)
                  (public Mode A credit is capped by what the miner proves on secret Mode B)
    w_i  = c_i ** 2 if c_i >= MIN_EMA else 0, then normalised to sum 1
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
WRONG_M = 30.0          # "wrong" for twin evidence
TWIN_FLAG_MIN = 3       # wrong-together coincidences before a pair counts as twins
MODE_A_CAP = 1.5        # v1.1: Mode A credit <= 1.5 x Mode B credit
DEFAULT_RULE = "v1.1"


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


class TwinTracker:
    """Counts, per miner pair, tasks where both were wrong and answered within TWIN_M."""

    def __init__(self, counts: Optional[dict] = None):
        self.counts: dict[str, int] = dict(counts or {})

    @staticmethod
    def key(u: int, v: int) -> str:
        return f"{min(u, v)}-{max(u, v)}"

    def flagged(self, u: int, v: int) -> bool:
        return self.counts.get(self.key(u, v), 0) >= TWIN_FLAG_MIN

    def observe(self, u: int, v: int) -> None:
        k = self.key(u, v)
        self.counts[k] = self.counts.get(k, 0) + 1


def score_task(key_lat: float, key_lon: float, answers: Iterable[Answer], *,
               rule: str = DEFAULT_RULE, tracker: Optional[TwinTracker] = None) -> dict[int, dict]:
    """Score one task for all miners, applying the twin split. Returns uid -> details."""
    answers = list(answers)
    out: dict[int, dict] = {}
    valid = [a for a in answers if a.ok and validate_answer_fields(a.lat, a.lon, a.radius_m)]
    for a in answers:
        out[a.uid] = {"error_m": None, "raw": 0.0, "score": 0.0, "twins": 1}
    for a in valid:
        e = haversine_m(key_lat, key_lon, a.lat, a.lon)
        out[a.uid].update(error_m=e, raw=task_score(e, a.radius_m))
    parent = {a.uid: a.uid for a in valid}

    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    wrong_together = []
    for i, a in enumerate(valid):
        for b in valid[i + 1:]:
            if haversine_m(a.lat, a.lon, b.lat, b.lon) >= TWIN_M:
                continue
            both_wrong = out[a.uid]["error_m"] > WRONG_M and out[b.uid]["error_m"] > WRONG_M
            if both_wrong:
                wrong_together.append((a.uid, b.uid))
            if rule == "prd" or both_wrong or (tracker is not None and tracker.flagged(a.uid, b.uid)):
                parent[find(a.uid)] = find(b.uid)
    groups: dict[int, list[int]] = {}
    for a in valid:
        groups.setdefault(find(a.uid), []).append(a.uid)
    for members in groups.values():
        k = len(members)
        for u in members:
            out[u]["twins"] = k
            out[u]["score"] = out[u]["raw"] / k
    if tracker is not None:
        for u, v in wrong_together:
            tracker.observe(u, v)
    return out


@dataclass
class EmaState:
    alpha: float = EMA_ALPHA
    ema: dict[int, float] = field(default_factory=dict)      # all tasks (PRD)
    ema_a: dict[int, float] = field(default_factory=dict)    # Mode A tasks
    ema_b: dict[int, float] = field(default_factory=dict)    # Mode B tasks
    hotkeys: dict[int, str] = field(default_factory=dict)
    twins: TwinTracker = field(default_factory=TwinTracker)

    def update(self, uid: int, score: float, hotkey: Optional[str] = None, mode: Optional[str] = None) -> float:
        if hotkey is not None and self.hotkeys.get(uid) not in (None, hotkey):
            # UID was re-registered by someone else: reset its history
            for d in (self.ema, self.ema_a, self.ema_b):
                d[uid] = 0.0
            self.twins.counts = {k: v for k, v in self.twins.counts.items() if str(uid) not in k.split("-")}
        if hotkey is not None:
            self.hotkeys[uid] = hotkey
        a = self.alpha
        self.ema[uid] = (1 - a) * self.ema.get(uid, 0.0) + a * score
        if mode == "A":
            self.ema_a[uid] = (1 - a) * self.ema_a.get(uid, 0.0) + a * score
        elif mode == "B":
            self.ema_b[uid] = (1 - a) * self.ema_b.get(uid, 0.0) + a * score
        return self.ema[uid]

    def credit(self, uid: int, rule: str = DEFAULT_RULE) -> float:
        if rule == "prd":
            return self.ema.get(uid, 0.0)
        ea, eb = self.ema_a.get(uid, 0.0), self.ema_b.get(uid, 0.0)
        return 0.5 * eb + 0.5 * min(ea, MODE_A_CAP * eb)

    def credits(self, uids: Optional[Iterable[int]] = None, rule: str = DEFAULT_RULE) -> dict[int, float]:
        uids = list(uids) if uids is not None else sorted(set(self.ema) | set(self.ema_a) | set(self.ema_b))
        return {u: self.credit(u, rule) for u in uids}

    def weights(self, uids: Optional[Iterable[int]] = None, rule: str = DEFAULT_RULE) -> dict[int, float]:
        return weights_from_ema(self.credits(uids, rule))

    def to_dict(self) -> dict:
        enc = lambda d: {str(k): v for k, v in d.items()}  # noqa: E731
        return {"alpha": self.alpha, "ema": enc(self.ema), "ema_a": enc(self.ema_a), "ema_b": enc(self.ema_b),
                "hotkeys": enc(self.hotkeys), "twins": dict(self.twins.counts)}

    @classmethod
    def from_dict(cls, d: Mapping) -> "EmaState":
        dec = lambda x: {int(k): float(v) for k, v in (x or {}).items()}  # noqa: E731
        return cls(alpha=d.get("alpha", EMA_ALPHA), ema=dec(d.get("ema")), ema_a=dec(d.get("ema_a")),
                   ema_b=dec(d.get("ema_b")), hotkeys={int(k): v for k, v in d.get("hotkeys", {}).items()},
                   twins=TwinTracker(d.get("twins")))


def weights_from_ema(ema: Mapping[int, float], min_ema: float = MIN_EMA) -> dict[int, float]:
    raw = {uid: (v * v if v >= min_ema else 0.0) for uid, v in ema.items()}
    total = sum(raw.values())
    if total <= 0:
        return {uid: 0.0 for uid in ema}
    return {uid: v / total for uid, v in raw.items()}
