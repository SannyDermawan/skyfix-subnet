"""Name -> localizer factory. Honest baselines live in miner/, attackers in sim/attackers.py."""
from __future__ import annotations


def load_strategy(name: str, **kw):
    if name in ("sift", "orb"):
        from .baseline_orb import FeatureLocalizer
        return FeatureLocalizer(name)
    if name == "dino":
        from .baseline_dino import DinoLocalizer
        return DinoLocalizer()
    from sim import attackers
    return attackers.make(name, **kw)


HONEST = ("sift", "orb", "dino")
