"""GPX parsing: a planned route's distance, smoothed ascent and elevation profile, and a
recorded hike's days with their actual times."""

from dataclasses import dataclass
from datetime import date, datetime, timezone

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


Point = gpxpy.gpx.GPXTrackPoint | gpxpy.gpx.GPXRoutePoint


@dataclass(frozen=True)
class GpxDay:
    """One calendar day of a recording, in the machine's local timezone."""

    date: date | None
    """None when the recording has no timestamps."""
    route: GpxRoute
    elapsed_s: float | None
    """First to last timestamp of the day; None without timestamps."""
    moving_s: float | None
    """Time spent moving faster than gpxpy's stopped-speed threshold; None without timestamps."""


@dataclass(frozen=True)
class GpxRecording:
    name: str | None
    """The first file's track name, else its metadata name."""
    days: list[GpxDay]


def parse_gpx(data: bytes) -> GpxRoute:
    return _route(_read(data)[1])


def parse_recording(files: list[bytes]) -> GpxRecording:
    """Read one or more GPX files of a walked hike, merged in time order and split by day.

    A file without timestamps can only be read on its own, as a single day.
    """
    if not files:
        raise InvalidGpx("Choose a GPX file to upload.")
    read = [_read(data) for data in files]
    timed = [(name, points) for name, points in read if all(p.time for p in points)]
    if len(timed) != len(read):
        if len(read) > 1:
            raise InvalidGpx(
                "Every file needs timestamps when uploading several; "
                "upload a file without timestamps on its own."
            )
        name, points = read[0]
        return GpxRecording(name, [GpxDay(None, _route(points), None, None)])

    timed.sort(key=lambda r: _local(r[1][0]))
    days: dict[date, list[Point]] = {}
    for _, points in timed:
        for p in sorted(points, key=_local):
            days.setdefault(_local(p).date(), []).append(p)
    return GpxRecording(
        timed[0][0],
        [_day(day, points) for day, points in sorted(days.items())],
    )


def _read(data: bytes) -> tuple[str | None, list[Point]]:
    try:
        parsed = gpxpy.parse(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, gpxpy.gpx.GPXException) as e:
        raise InvalidGpx(f"Couldn't read GPX file: {e}") from e

    points: list[Point] = [
        p for track in parsed.tracks for seg in track.segments for p in seg.points
    ]
    if not points:
        points = [p for route in parsed.routes for p in route.points]
    if len(points) < 2:
        raise InvalidGpx("GPX file has no track or route points")
    names = [t.name for t in parsed.tracks] + [r.name for r in parsed.routes] + [parsed.name]
    return next((n.strip() for n in names if n and n.strip()), None), points


def _local(point: Point) -> datetime:
    assert point.time is not None
    time = point.time if point.time.tzinfo else point.time.replace(tzinfo=timezone.utc)
    return time.astimezone()


def _day(day: date, points: list[Point]) -> GpxDay:
    elapsed = (_local(points[-1]) - _local(points[0])).total_seconds()
    segment = gpxpy.gpx.GPXTrackSegment()
    segment.points = [
        gpxpy.gpx.GPXTrackPoint(p.latitude, p.longitude, p.elevation, p.time) for p in points
    ]
    moving = segment.get_moving_data()
    return GpxDay(day, _route(points), elapsed, moving.moving_time if moving else 0.0)


def _route(points: list[Point]) -> GpxRoute:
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
