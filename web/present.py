"""Presentation helpers for templates: shapes and scales only, no domain rules."""

from dataclasses import dataclass

from core.planner import ProfileSegment, SessionView, WeekView


@dataclass(frozen=True)
class Sparkline:
    line: str
    area: str
    """SVG path data, in a `width` x `height` viewBox."""


@dataclass(frozen=True)
class Bar:
    label: str
    value: float
    pct: int
    """Height as a percentage of the tallest bar."""


def sparkline(segments: list[ProfileSegment], width: int, height: int) -> Sparkline | None:
    """An elevation sparkline over the whole plan; None with fewer than two points."""
    points = [p for seg in segments for p in seg.points]
    if len(points) < 2:
        return None
    step = max(1, len(points) // 160)
    points = points[::step] + [points[-1]]
    max_x = max(x for x, _ in points) or 1.0
    low, high = min(y for _, y in points), max(y for _, y in points)
    span = (high - low) or 1.0
    coords = [(x / max_x * width, height - 4 - (y - low) / span * (height - 12)) for x, y in points]
    line = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    return Sparkline(line=line, area=f"{line} L{width},{height} L0,{height} Z")


def bars(labelled: list[tuple[str, float]], floor: int = 0) -> list[Bar]:
    """Scale values to the tallest; `floor` keeps tiny non-zero bars visible."""
    top = max((v for _, v in labelled), default=0.0) or 1.0
    return [
        Bar(label, value, max(floor, round(value / top * 100)) if value else 0)
        for label, value in labelled
    ]


def ascent_bars(ascents: list[float]) -> list[Bar]:
    return bars([(f"Day {n}", a) for n, a in enumerate(ascents, 1)], floor=4)


def chart_series(segments: list[ProfileSegment]) -> list[dict[str, object]]:
    """Chart.js scatter datasets, one per GPX Stage."""
    return [
        {"label": f"Day {seg.stage_number}", "data": [{"x": x, "y": y} for x, y in seg.points]}
        for seg in segments
    ]


def week_state(week: WeekView) -> str:
    if week.total and week.completed == week.total:
        return "done"
    return "partial" if week.completed else "todo"


def week_key(week: WeekView) -> str:
    """A Week's key in the `#week-<key>` hash: its number, or `x<id>` for an off-grid week."""
    return str(week.number) if week.number is not None else f"x{week.id}"


def pct(done: int, total: int) -> int:
    return round(done / total * 100) if total else 0


def session_detail(s: SessionView) -> str:
    parts = []
    if s.minutes:
        parts.append(f"{s.minutes} min")
    if s.hours:
        total_minutes = round(s.hours * 60)
        parts.append(f"{total_minutes // 60}h {total_minutes % 60:02d}m")
    if s.pack_kg:
        parts.append(f"{s.pack_kg:g} kg pack")
    return " · ".join(parts)
