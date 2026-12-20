import math

import pytest

from skyfix import geo, scoring
from skyfix.scoring import Answer

KEY = (40.0, -105.0)


def offset(lat, lon, north_m=0.0, east_m=0.0):
    return lat + north_m / geo.M_PER_DEG_LAT, lon + east_m / geo.m_per_deg_lon(lat)


def test_haversine_known_distance():
    lat2, lon2 = offset(*KEY, north_m=1000)
    assert geo.haversine_m(*KEY, lat2, lon2) == pytest.approx(1000, rel=2e-3)


@pytest.mark.parametrize("err,expected", [(0, 1.0), (30, math.exp(-1)), (100, math.exp(-100 / 30))])
def test_accuracy_curve(err, expected):
    assert scoring.accuracy(err) == pytest.approx(expected, rel=1e-9)
    assert scoring.accuracy(30) == pytest.approx(0.3679, abs=1e-4)
    assert scoring.accuracy(100) == pytest.approx(0.0357, abs=1e-4)


def test_task_score_error_levels_and_honesty():
    perfect_confident = scoring.task_score(0, 5)
    perfect_unsure = scoring.task_score(0, 2000)
    assert perfect_confident == pytest.approx(0.9 + 0.1 * 0.95)
    assert perfect_unsure == pytest.approx(0.9)
    # confident but wrong is punished vs. admitting doubt
    assert scoring.task_score(100, 10) < scoring.task_score(100, 2000)
    assert scoring.task_score(30, 2000) == pytest.approx(0.9 * math.exp(-1))
    assert 0 <= scoring.task_score(5000, 1) <= 1


def test_late_malformed_missing_get_zero():
    lat, lon = offset(*KEY, east_m=3)
    out = scoring.score_task(*KEY, [
        Answer(1, lat, lon, 10, ok=True),
        Answer(2, lat, lon, 10, ok=False),          # late / http error
        Answer(3, "nan", lon, 10, ok=True),         # malformed
        Answer(4, 95.0, lon, 10, ok=True),          # out of range
        Answer(5, lat, lon, -1, ok=True),           # bad radius
        Answer(6, None, None, None, ok=False),      # missing
    ])
    assert out[1]["score"] > 0.8
    for uid in (2, 3, 4, 5, 6):
        assert out[uid]["score"] == 0.0 and out[uid]["error_m"] is None


def test_twin_answers_split_the_score():
    a = offset(*KEY, east_m=4)
    b = offset(*KEY, east_m=4.2)  # 0.2 m from a -> twin
    c = offset(*KEY, north_m=4)   # different answer, same quality
    out = scoring.score_task(*KEY, [Answer(1, *a, 15, True), Answer(2, *b, 15, True), Answer(3, *c, 15, True)])
    assert out[1]["twins"] == out[2]["twins"] == 2 and out[3]["twins"] == 1
    assert out[1]["score"] == pytest.approx(out[1]["raw"] / 2)
    assert out[1]["score"] + out[2]["score"] == pytest.approx(out[3]["score"], rel=0.01)


def test_twins_lose_weight_under_squared_ema():
    st = scoring.EmaState()
    for _ in range(100):
        st.update(1, 0.4)   # twin A (half of 0.8)
        st.update(2, 0.4)   # twin B
        st.update(3, 0.8)   # independent miner, same model quality
    w = scoring.weights_from_ema(st.ema)
    assert w[1] + w[2] < w[3]
    assert w[1] + w[2] == pytest.approx(0.5 * w[3], rel=1e-6)


def test_ema_and_threshold():
    st = scoring.EmaState(alpha=0.1)
    st.update(7, 1.0)
    assert st.ema[7] == pytest.approx(0.1)
    for _ in range(200):
        st.update(7, 1.0)
        st.update(8, 0.02)  # below MIN_EMA forever
    w = scoring.weights_from_ema(st.ema)
    assert w[8] == 0.0 and w[7] == pytest.approx(1.0)


def test_uid_reregistration_resets_ema():
    st = scoring.EmaState()
    for _ in range(50):
        st.update(3, 1.0, hotkey="old")
    st.update(3, 0.0, hotkey="new")
    assert st.ema[3] == 0.0


def test_state_roundtrip():
    st = scoring.EmaState()
    st.update(1, 0.5, "hk1")
    st2 = scoring.EmaState.from_dict(st.to_dict())
    assert st2.ema == st.ema and st2.hotkeys == st.hotkeys


def test_all_zero_weights_do_not_divide_by_zero():
    assert scoring.weights_from_ema({1: 0.0, 2: 0.01}) == {1: 0.0, 2: 0.0}
