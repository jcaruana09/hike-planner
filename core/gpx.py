"""GPX route parsing: distance, smoothed ascent and an elevation profile."""

from dataclasses import dataclass

import gpxpy
import gpxpy.geo
import gpxpy.gpx

SMOOTHING_THRESHOLD_M = 5.0


class InvalidGpx(ValueError):
    pass


@dataclass(frozen=True)
class GpxRoute:
    distance_km: float
    ascent_m: float | None
    """None when the GPX carries no elevation data."""
    profile: list[tuple[float, float]]
    """(cumulative km, elevation m) pairs; empty without elevation data."""


def parse_gpx(data: bytes) -> GpxRoute:
    try:
        parsed = gpxpy.parse(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, gpxpy.gpx.GPXException) as e:
        raise InvalidGpx(f"Couldn't read GPX file: {e}") from e

    points: list[gpxpy.gpx.GPXTrackPoint | gpxpy.gpx.GPXRoutePoint] = [
        p for track in parsed.tracks for seg in track.segments for p in seg.points
    ]
    if not points:
        points = [p for route in parsed.routes for p in route.points]
    if len(points) < 2:
        raise InvalidGpx("GPX file has no track or route points")

    cumulative_km = [0.0]
    for prev, cur in zip(points, points[1:]):
        step_m = gpxpy.geo.haversine_distance(
            prev.latitude, prev.longitude, cur.latitude, cur.longitude
        )
        cumulative_km.append(cumulative_km[-1] + step_m / 1000)

    elevations = [p.elevation for p in points]
    if all(e is None for e in elevations):
        return GpxRoute(cumulative_km[-1], None, [])

    profile = [(km, e) for km, e in zip(cumulative_km, elevations) if e is not None]
    return GpxRoute(cumulative_km[-1], smoothed_ascent([e for _, e in profile]), profile)


def smoothed_ascent(elevations: list[float], threshold_m: float = SMOOTHING_THRESHOLD_M) -> float:
    """Sum climbs, ignoring wiggles smaller than the threshold (hysteresis smoothing)."""
    ascent = 0.0
    reference = elevations[0]
    for elevation in elevations[1:]:
        if elevation - reference >= threshold_m:
            ascent += elevation - reference
            reference = elevation
        elif reference - elevation >= threshold_m:
            reference = elevation
    return ascent
