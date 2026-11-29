from datetime import date
from pathlib import Path

import pytest

from core import PlanType, Planner

FIXTURES = Path(__file__).parent.parent / "fixtures"
UNTIMED = (FIXTURES / "climb.gpx").read_bytes()  # ~10 km, 500 m up, peaks at 500 m
TIMED = (FIXTURES / "timed_hike.gpx").read_bytes().replace(b"<ele>500</ele>", b"<ele>974</ele>")
"""3 May 2025, ~4 km, 874 m up, peaks at 974 m."""
TWO_DAYS = (FIXTURES / "two_days.gpx").read_bytes()  # 10-11 July 2025, ~4 km, 300 m up


def planner_with_history() -> Planner:
    """Three Logged hikes over 2024 and 2025, plus an unlogged Completed plan and an
    Upcoming plan, on 1 Dec 2026."""
    planner = Planner.in_memory(today=lambda: date(2026, 12, 1))
    planner.log_hike("Pen y Fan", PlanType.MUNRO, [UNTIMED], date(2024, 8, 3))
    planner.log_hike("Ben Lomond", PlanType.MUNRO, [TIMED], None)
    planner.log_hike("Glen Affric", PlanType.WILD_CAMPING, [TWO_DAYS], None)
    unlogged = planner.create_plan("West Highland Way", PlanType.UK_TRAIL, date(2026, 6, 6))
    planner.add_manual_stage(unlogged.id, distance_km=154, ascent_m=3500)
    future = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.add_manual_stage(future.id, distance_km=500, ascent_m=5000)
    return planner


def test_all_time_board_totals_every_logged_hike() -> None:
    board = planner_with_history().summit_board(None)

    assert board.distance_km == pytest.approx(18.0, abs=0.2)
    assert board.ascent_m == 500 + 874 + 300
    assert (board.hikes, board.days) == (3, 4)
    assert board.highest is not None and (board.highest.name, board.highest.value) == (
        "Ben Lomond",
        974,
    )
    assert board.longest is not None and board.longest.name == "Pen y Fan"
    assert board.longest.value == pytest.approx(10.0, abs=0.1)


def test_board_records_point_at_their_logged_hikes() -> None:
    planner = planner_with_history()
    ids = {e.name: e.id for e in planner.logbook()}

    board = planner.summit_board(None)

    assert board.highest is not None and board.highest.hike_id == ids["Ben Lomond"]
    assert board.longest is not None and board.longest.hike_id == ids["Pen y Fan"]


def test_year_board_counts_only_hikes_logged_on_that_year() -> None:
    board = planner_with_history().summit_board(2025)

    assert (board.ascent_m, board.hikes, board.days) == (874 + 300, 2, 3)
    assert board.distance_km == pytest.approx(8.0, abs=0.2)
    assert board.highest is not None and board.highest.name == "Ben Lomond"


def test_a_year_with_no_logged_hikes_is_empty() -> None:
    board = planner_with_history().summit_board(2026)

    assert (board.distance_km, board.hikes, board.highest, board.longest) == (0, 0, None, None)


def test_year_board_buckets_distance_into_all_twelve_months() -> None:
    board = planner_with_history().summit_board(2025)

    assert [b.starts_on for b in board.buckets] == [date(2025, m, 1) for m in range(1, 13)]
    by_month = {b.starts_on.month: b.distance_km for b in board.buckets}
    assert by_month[5] == pytest.approx(4.0, abs=0.1)
    assert by_month[7] == pytest.approx(4.0, abs=0.1)
    assert by_month[1] == by_month[6] == by_month[12] == 0


def test_all_time_board_buckets_each_year_from_the_first_hike_to_this_year() -> None:
    board = planner_with_history().summit_board(None)

    assert [(b.starts_on.year, b.distance_km > 0) for b in board.buckets] == [
        (2024, True),
        (2025, True),
        (2026, False),
    ]
