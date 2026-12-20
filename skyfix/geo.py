"""Small geodesy helpers. Maps are north-up and linear in lon/lat (EPSG:4326 grid)."""
from __future__ import annotations

import math

EARTH_R = 6_371_008.8  # mean Earth radius (m)
M_PER_DEG_LAT = 111_320.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


def m_per_deg_lon(lat: float) -> float:
    return M_PER_DEG_LAT * math.cos(math.radians(lat))


def bounds_around(lat: float, lon: float, half_m: float) -> tuple[float, float, float, float]:
    """[min_lon, min_lat, max_lon, max_lat] of a square of side 2*half_m centred on (lat, lon)."""
    dlat = half_m / M_PER_DEG_LAT
    dlon = half_m / m_per_deg_lon(lat)
    return (lon - dlon, lat - dlat, lon + dlon, lat + dlat)


def pixel_to_lonlat(x: float, y: float, w: int, h: int, bounds) -> tuple[float, float]:
    """Pixel (x right, y down; pixel centres at +0.5) -> (lon, lat) for a north-up linear map."""
    min_lon, min_lat, max_lon, max_lat = bounds
    lon = min_lon + (x / w) * (max_lon - min_lon)
    lat = max_lat - (y / h) * (max_lat - min_lat)
    return lon, lat


def lonlat_to_pixel(lon: float, lat: float, w: int, h: int, bounds) -> tuple[float, float]:
    min_lon, min_lat, max_lon, max_lat = bounds
    x = (lon - min_lon) / (max_lon - min_lon) * w
    y = (max_lat - lat) / (max_lat - min_lat) * h
    return x, y
