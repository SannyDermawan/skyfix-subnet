import numpy as np
import pytest
from pydantic import ValidationError

from skyfix.protocol import LocalizeRequest, LocalizeResponse, decode_jpeg_b64, jpeg_b64


def test_roundtrip_jpeg():
    img = (np.random.default_rng(0).random((64, 80, 3)) * 255).astype(np.uint8)
    out = decode_jpeg_b64(jpeg_b64(img))
    assert out.shape == img.shape


def test_oversize_rejected():
    img = np.zeros((600, 600, 3), np.uint8)
    with pytest.raises(ValueError):
        decode_jpeg_b64(jpeg_b64(img), max_px=512)


def test_request_validation():
    ok = dict(task_id="abcdef0123", query_jpeg_b64="x", map_jpeg_b64="y", map_bounds=[-1, 1, 0, 2])
    LocalizeRequest(**ok)
    with pytest.raises(ValidationError):
        LocalizeRequest(**{**ok, "map_bounds": [0, 2, -1, 1]})
    with pytest.raises(ValidationError):
        LocalizeRequest(**{**ok, "task_id": "x"})


def test_response_ranges():
    LocalizeResponse(task_id="t", lat=1, lon=2, radius_m=10)
    with pytest.raises(ValidationError):
        LocalizeResponse(task_id="t", lat=91, lon=2, radius_m=10)
    with pytest.raises(ValidationError):
        LocalizeResponse(task_id="t", lat=1, lon=2, radius_m=5000)
