from datetime import date
from pathlib import Path

from core import PlanType, Planner

CLIMB = (Path(__file__).parent.parent / "fixtures" / "climb.gpx").read_bytes()  # peaks at 500 m


def planner_with_history() -> Planner:
    """Three Completed plans over 2024 and 2026, plus one Upcoming plan, on 1 Dec 2026."""
    planner = Planner.in_memory(today=lambda: date(2026, 12, 1))
    pen_y_fan = planner.create_plan("Pen y Fan", PlanType.MUNRO, date(2024, 8, 3))
    planner.add_manual_stage(pen_y_fan.id, distance_km=16, ascent_m=900)
    whw = planner.create_plan("West Highland Way", PlanType.UK_TRAIL, date(2026, 6, 6))
    planner.add_manual_stage(whw.id, distance_km=80, ascent_m=1500)
    planner.add_manual_stage(whw.id, distance_km=74, ascent_m=2000)
    ben = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2026, 8, 22))
    planner.add_gpx_stage(ben.id, CLIMB)
    future = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.add_manual_stage(future.id, distance_km=500, ascent_m=5000)
    return planner


def test_all_time_board_totals_every_completed_plan() -> None:
    planner = planner_with_history()
    ben_km = next(e for e in planner.logbook() if e.name == "Ben Nevis").distance_km
    ben_ascent = next(e for e in planner.logbook() if e.name == "Ben Nevis").ascent_m

    board = planner.summit_board(None)

    assert board.distance_km == 16 + 154 + ben_km
    assert board.ascent_m == 900 + 3500 + ben_ascent
    assert (board.hikes, board.days) == (3, 4)
    assert board.highest is not None and (board.highest.name, board.highest.value) == (
        "Ben Nevis",
        500,
    )
    assert board.longest is not None and (board.longest.name, board.longest.value) == (
        "West Highland Way",
        154,
    )


def test_year_board_counts_only_plans_starting_that_year() -> None:
    board = planner_with_history().summit_board(2024)

    assert (board.distance_km, board.ascent_m, board.hikes, board.days) == (16, 900, 1, 1)
    assert board.highest is None  # Pen y Fan was entered by hand
    assert board.longest is not None and board.longest.name == "Pen y Fan"


def test_a_year_with_no_completed_plans_is_empty() -> None:
    board = planner_with_history().summit_board(2025)

    assert (board.distance_km, board.hikes, board.highest, board.longest) == (0, 0, None, None)


def test_year_board_buckets_distance_into_all_twelve_months() -> None:
    board = planner_with_history().summit_board(2026)

    assert [b.starts_on for b in board.buckets] == [date(2026, m, 1) for m in range(1, 13)]
    by_month = {b.starts_on.month: b.distance_km for b in board.buckets}
    assert by_month[6] == 154
    assert by_month[8] > 0
    assert by_month[1] == by_month[12] == 0


def test_all_time_board_buckets_each_year_from_the_first_hike_to_this_year() -> None:
    board = planner_with_history().summit_board(None)

    assert [(b.starts_on.year, b.distance_km > 0) for b in board.buckets] == [
        (2024, True),
        (2025, False),
        (2026, True),
    ]
