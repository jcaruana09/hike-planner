from datetime import date
from pathlib import Path

from core import PlanType, Planner

HIKE_DAY = date(2026, 6, 12)


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def test_a_plan_is_upcoming_on_its_last_day_and_completed_the_day_after() -> None:
    on_the_day = planner_on(HIKE_DAY)
    on_the_day.create_plan("Ben Nevis", PlanType.MUNRO, HIKE_DAY)
    day_after = planner_on(date(2026, 6, 13))
    day_after.create_plan("Ben Nevis", PlanType.MUNRO, HIKE_DAY)

    assert [p.plan.name for p in on_the_day.upcoming_plans()] == ["Ben Nevis"]
    assert on_the_day.logbook() == []
    assert day_after.upcoming_plans() == []
    assert [e.name for e in day_after.logbook()] == ["Ben Nevis"]


def test_a_multi_stage_plan_is_completed_only_after_its_last_stage_day() -> None:
    planner = planner_on(date(2026, 6, 14))  # day three of a three-stage hike
    plan = planner.create_plan("Skye Trail", PlanType.UK_TRAIL, HIKE_DAY)
    for _ in range(3):
        planner.add_manual_stage(plan.id, distance_km=20, ascent_m=800)

    assert planner.logbook() == []

    later = planner_on(date(2026, 6, 15))
    plan = later.create_plan("Skye Trail", PlanType.UK_TRAIL, HIKE_DAY)
    for _ in range(3):
        later.add_manual_stage(plan.id, distance_km=20, ascent_m=800)
    [entry] = later.logbook()
    assert (entry.distance_km, entry.ascent_m, entry.days) == (60, 2400, 3)


def test_logbook_is_newest_first_and_marks_plans_that_had_training() -> None:
    planner = planner_on(date(2026, 12, 1))
    planner.create_plan("Ben Lomond", PlanType.MUNRO, date(2025, 4, 20))
    planner.create_plan("Tour du Mont Blanc", PlanType.THRU_HIKE, date(2026, 7, 12))
    planner.create_plan("Schiehallion", PlanType.MUNRO, date(2026, 3, 14))

    entries = planner.logbook()

    assert [(e.name, e.trained) for e in entries] == [
        ("Tour du Mont Blanc", True),
        ("Schiehallion", False),
        ("Ben Lomond", False),
    ]


def test_highest_point_comes_from_gpx_elevation_and_is_empty_for_manual_plans() -> None:
    climb = (Path(__file__).parent.parent / "fixtures" / "climb.gpx").read_bytes()
    planner = planner_on(date(2026, 12, 1))
    gpx = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2026, 8, 22))
    planner.add_manual_stage(gpx.id, distance_km=5, ascent_m=300)
    planner.add_gpx_stage(gpx.id, climb)
    manual = planner.create_plan("Schiehallion", PlanType.MUNRO, date(2026, 3, 14))
    planner.add_manual_stage(manual.id, distance_km=11, ascent_m=760)

    highest = {e.name: e.highest_m for e in planner.logbook()}

    assert highest == {"Ben Nevis": 500, "Schiehallion": None}
