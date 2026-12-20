"""Wire format for POST /v1/localize (PRD 6.2). Versioned, JSON over HTTP, signed with btauth/1."""
from __future__ import annotations

import base64
import io
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from . import PROTOCOL_VERSION

LOCALIZE_PATH = "/v1/localize"
MAX_QUERY_PX = 512
MAX_MAP_PX = 2048
DEFAULT_DEADLINE_MS = 12_000
MAX_BODY_BYTES = 8 * 1024 * 1024


class LocalizeRequest(BaseModel):
    task_id: str = Field(min_length=8, max_length=64)
    query_jpeg_b64: str
    map_jpeg_b64: str
    map_bounds: tuple[float, float, float, float]  # min_lon, min_lat, max_lon, max_lat
    deadline_ms: int = Field(default=DEFAULT_DEADLINE_MS, ge=500, le=60_000)
    version: int = PROTOCOL_VERSION

    @field_validator("map_bounds")
    @classmethod
    def _bounds_ok(cls, b):
        min_lon, min_lat, max_lon, max_lat = b
        if not (-180 <= min_lon < max_lon <= 180 and -90 <= min_lat < max_lat <= 90):
            raise ValueError("map_bounds must be [min_lon, min_lat, max_lon, max_lat]")
        return b


class LocalizeResponse(BaseModel):
    task_id: str
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius_m: float = Field(ge=0, le=2000)
    model: str = Field(default="unknown", max_length=64)
    version: int = PROTOCOL_VERSION


def jpeg_b64(img_rgb, quality: int = 88) -> str:
    """numpy HxWx3 uint8 RGB -> base64 JPEG."""
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(img_rgb).save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


def decode_jpeg_b64(s: str, max_px: Optional[int] = None):
    import numpy as np
    from PIL import Image

    raw = base64.b64decode(s, validate=True)
    img = Image.open(io.BytesIO(raw))
    img.load()
    if max_px is not None and max(img.size) > max_px:
        raise ValueError(f"image larger than {max_px}px")
    return np.asarray(img.convert("RGB"))
