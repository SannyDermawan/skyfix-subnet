"""Generator geometry: the key must be the ground point under the query's centre pixel."""
import cv2
import numpy as np
import pytest

from skyfix import geo, tasks
from skyfix.tasks import Scene, derive_seed, make_query, make_task


def synthetic_scene(seed=0):
    rng = np.random.default_rng(seed)
    n_map = int(2 * tasks.MAP_HALF_M / tasks.MAP_RES_M)
    n_src = int(2 * tasks.MAP_HALF_M / tasks.SRC_RES_M)
    base = (rng.random((n_src // 8, n_src // 8, 3)) * 255).astype(np.uint8)
    src = cv2.resize(base, (n_src, n_src), interpolation=cv2.INTER_CUBIC)
    src = cv2.add(src, (rng.random(src.shape) * 40).astype(np.uint8))
    bounds = geo.bounds_around(40.0, -105.0, tasks.MAP_HALF_M)
    return Scene("synthetic", "test", bounds, cv2.resize(src, (n_map, n_map)), src, src, {"A": 1, "B": 2, "C": 3})


@pytest.mark.parametrize("mode", ["A", "B"])
def test_key_is_query_centre(mode):
    sc = synthetic_scene()
    rng = np.random.default_rng(42)
    for _ in range(4):
        q, lat, lon, meta = make_query(sc.src_a, sc.bounds, rng, mode)
        assert 384 <= q.shape[0] <= 512
        sift = cv2.SIFT_create(8000)
        g1 = cv2.cvtColor(q, cv2.COLOR_RGB2GRAY)
        g2 = cv2.cvtColor(sc.src_a, cv2.COLOR_RGB2GRAY)
        k1, d1 = sift.detectAndCompute(g1, None)
        k2, d2 = sift.detectAndCompute(g2, None)
        m = cv2.BFMatcher().knnMatch(d1, d2, k=2)
        good = [a for a, b in m if a.distance < 0.75 * b.distance]
        H, _ = cv2.findHomography(np.float32([k1[a.queryIdx].pt for a in good]),
                                  np.float32([k2[a.trainIdx].pt for a in good]), cv2.RANSAC, 4.0)
        c = cv2.perspectiveTransform(np.float32([[[q.shape[1] / 2, q.shape[0] / 2]]]), H)[0, 0]
        est_lon, est_lat = geo.pixel_to_lonlat(c[0], c[1], sc.src_a.shape[1], sc.src_a.shape[0], sc.bounds)
        assert geo.haversine_m(lat, lon, est_lat, est_lon) < 3.0


def test_key_inside_map_and_task_fields():
    sc = synthetic_scene(1)
    t = make_task(sc, np.random.default_rng(3), "A")
    b = t.bounds
    assert b[0] < t.key_lon < b[2] and b[1] < t.key_lat < b[3]
    assert t.map_img.shape[0] == int(2 * tasks.MAP_HALF_M / tasks.MAP_RES_M)


def test_seed_depends_on_secret_and_block():
    s1 = derive_seed(b"secret-1", "0xabc", 1, 0)
    assert s1 == derive_seed(b"secret-1", "0xabc", 1, 0)
    assert s1 != derive_seed(b"secret-2", "0xabc", 1, 0)
    assert s1 != derive_seed(b"secret-1", "0xabd", 1, 0)
    assert s1 != derive_seed(b"secret-1", "0xabc", 1, 1)


def test_round_tasks_are_fresh_and_mixed():
    sc = synthetic_scene(2)
    gen = tasks.TaskGenerator(b"s", cache=None, scenes=[sc])
    r1 = gen.round_tasks("0x01", 1, 20)
    r2 = gen.round_tasks("0x02", 2, 20)
    keys1 = {(round(t.key_lat, 6), round(t.key_lon, 6)) for t in r1}
    keys2 = {(round(t.key_lat, 6), round(t.key_lon, 6)) for t in r2}
    assert not keys1 & keys2
    modes = [t.mode for t in r1 + r2]
    assert 10 <= modes.count("A") <= 30
