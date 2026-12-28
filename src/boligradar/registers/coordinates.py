"""Converts between the coordinates of the registers and those of the map."""

from __future__ import annotations

from pyproj import Transformer

# The registers use EPSG:25832, in metres. The map needs longitude and latitude in WGS84.
_TO_WGS84 = Transformer.from_crs(25832, 4326, always_xy=True)
_FROM_WGS84 = Transformer.from_crs(4326, 25832, always_xy=True)


def to_degrees(easting: float, northing: float, digits: int = 6) -> tuple[float, float]:
    """The longitude and latitude in WGS84. Six digits are about 10 cm."""
    longitude, latitude = _TO_WGS84.transform(easting, northing, errcheck=True)
    return round(longitude, digits), round(latitude, digits)


def to_metres(longitude: float, latitude: float) -> tuple[float, float]:
    """The easting and northing in the system of the registers."""
    easting, northing = _FROM_WGS84.transform(longitude, latitude, errcheck=True)
    return round(easting, 1), round(northing, 1)
