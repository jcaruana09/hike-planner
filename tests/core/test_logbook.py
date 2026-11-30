from datetime import date
from pathlib import Path

import pytest

from core import PlanType, Planner

FIXTURES = Path(__file__).parent.parent / "fixtures"
TIMED = (FIXTURES / "timed_hike.gpx").read_bytes()  # 3 May 2025, ~4 km, 400 m, 1 h moving
TWO_DAYS = (FIXTURES / "two_days.gpx").read_bytes()  # 10-11 July 2025, ~4 km, 300 m
UNTIMED = (FIXTURES / "climb.gpx").read_bytes()  # no timestamps, ~10 km, 500 m

HIKE_DAY = date(2026, 6, 12)


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def test_a_plan_is_upcoming_on_its_last_day_and_completed_the_day_after() -> None:
    on_the_day = planner_on(HIKE_DAY)
    on_the_day.create_plan("Ben Nevis", PlanType.MUNRO, HIKE_DAY)
    day_after = planner_on(date(2026, 6, 13))
    plan = day_after.create_plan("Ben Nevis", PlanType.MUNRO, HIKE_DAY)

    assert [p.plan.name for p in on_the_day.upcoming_plans()] == ["Ben Nevis"]
    assert day_after.upcoming_plans() == []
    assert day_after.get_plan(plan.id).completed


def test_a_multi_stage_plan_is_completed_only_after_its_last_stage_day() -> None:
    for today, completed in [(date(2026, 6, 14), False), (date(2026, 6, 15), True)]:
        planner = planner_on(today)  # a three-stage hike from 12 June
        plan = planner.create_plan("Skye Trail", PlanType.UK_TRAIL, HIKE_DAY)
        for _ in range(3):
            planner.add_manual_stage(plan.id, distance_km=20, ascent_m=800)

        assert planner.get_plan(plan.id).completed == completed, today


def test_the_logbook_holds_logged_hikes_newest_first_and_not_unlogged_plans() -> None:
    planner = planner_on(date(2026, 12, 1))
    planner.create_plan("Schiehallion", PlanType.MUNRO, date(2026, 3, 14))  # never logged
    planner.log_hike("Pen y Fan", PlanType.MUNRO, [UNTIMED], date(2024, 8, 3))
    planner.log_hike(None, PlanType.WILD_CAMPING, [TWO_DAYS], None)
    planner.log_hike(None, PlanType.MUNRO, [TIMED], None)

    entries = planner.logbook()

    assert [(e.name, e.start_date) for e in entries] == [
        ("Glen Affric wild camp", date(2025, 7, 10)),
        ("Ben Lomond by the Ptarmigan", date(2025, 5, 3)),
        ("Pen y Fan", date(2024, 8, 3)),
    ]


def test_a_logbook_entry_has_the_walked_figures() -> None:
    planner = planner_on(date(2026, 12, 1))
    timed = planner.log_hike(None, PlanType.WILD_CAMPING, [TWO_DAYS], None)
    untimed = planner.log_hike("Pen y Fan", PlanType.MUNRO, [UNTIMED], date(2024, 8, 3))

    entries = {e.id: e for e in planner.logbook()}

    two_days, pen_y_fan = entries[timed.id], entries[untimed.id]
    assert two_days.distance_km == pytest.approx(4.0, abs=0.1)
    assert (two_days.ascent_m, two_days.days, two_days.highest_m) == (300, 2, 300)
    assert two_days.moving_hours == pytest.approx(4.0)
    assert (pen_y_fan.days, pen_y_fan.highest_m, pen_y_fan.moving_hours) == (1, 500, None)


def test_a_logged_hike_is_trained_when_its_plan_had_training() -> None:
    planner = planner_on(date(2026, 12, 1))
    trek = planner.create_plan("Glen Affric", PlanType.MULTI_DAY_TREK, date(2025, 7, 10))
    munro = planner.create_plan("Ben Lomond", PlanType.MUNRO, date(2025, 5, 3))
    planner.log_hike(None, PlanType.MULTI_DAY_TREK, [TWO_DAYS], None, plan_id=trek.id)
    planner.log_hike(None, PlanType.MUNRO, [TIMED], None, plan_id=munro.id)
    planner.log_hike("Pen y Fan", PlanType.MUNRO, [UNTIMED], date(2024, 8, 3))

    assert [(e.name, e.trained) for e in planner.logbook()] == [
        ("Glen Affric wild camp", True),
        ("Ben Lomond by the Ptarmigan", False),
        ("Pen y Fan", False),
    ]
