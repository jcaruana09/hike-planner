from datetime import date
from pathlib import Path

import pytest

from core import CannotLogHike, PlanType, Planner

TIMED = (Path(__file__).parent.parent / "fixtures" / "timed_hike.gpx").read_bytes()
HIKE_DAY = date(2025, 5, 3)  # the day TIMED was walked


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def test_a_plan_can_be_logged_from_its_start_date_and_only_once() -> None:
    before = planner_on(date(2025, 5, 2))
    early = before.create_plan("Ben Lomond", PlanType.MUNRO, HIKE_DAY)
    on_the_day = planner_on(HIKE_DAY)
    plan = on_the_day.create_plan("Ben Lomond", PlanType.MUNRO, HIKE_DAY)

    assert not before.get_plan(early.id).can_log
    assert on_the_day.get_plan(plan.id).can_log

    hike = on_the_day.log_hike("Ben Lomond", PlanType.MUNRO, [TIMED], None, plan_id=plan.id)

    detail = on_the_day.get_plan(plan.id)
    assert (detail.can_log, detail.logged_hike_id) == (False, hike.id)
    logged = on_the_day.get_logged_hike(hike.id)
    assert logged.plan is not None and logged.plan.id == plan.id
    with pytest.raises(CannotLogHike, match="already"):
        on_the_day.log_hike("Again", PlanType.MUNRO, [TIMED], None, plan_id=plan.id)


def test_logging_a_plan_completes_it_before_its_last_day() -> None:
    planner = planner_on(HIKE_DAY)  # the evening of a one-day hike
    plan = planner.create_plan("Ben Lomond", PlanType.MUNRO, HIKE_DAY)
    assert [p.plan.name for p in planner.upcoming_plans()] == ["Ben Lomond"]

    planner.log_hike(None, PlanType.MUNRO, [TIMED], None, plan_id=plan.id)

    assert planner.upcoming_plans() == []
    assert planner.get_plan(plan.id).completed


def test_logging_a_plan_early_ticks_it_as_a_linked_hike() -> None:
    planner = planner_on(HIKE_DAY)
    trek = planner.create_plan("Glen Affric", PlanType.MULTI_DAY_TREK, date(2025, 6, 1))
    munro = planner.create_plan("Ben Lomond", PlanType.MUNRO, HIKE_DAY)

    def linked_ticked() -> list[bool]:
        training = planner.get_training_schedule(trek.id)
        assert training is not None
        return [s.ticked for w in training.weeks for s in w.sessions if s.linked_plan]

    assert linked_ticked() == [False]
    planner.log_hike(None, PlanType.MUNRO, [TIMED], None, plan_id=munro.id)
    assert linked_ticked() == [True]


def test_deleting_a_plan_keeps_its_logged_hike() -> None:
    planner = planner_on(date(2026, 1, 1))
    plan = planner.create_plan("Ben Lomond", PlanType.MUNRO, HIKE_DAY)
    hike = planner.log_hike(None, PlanType.MUNRO, [TIMED], None, plan_id=plan.id)

    planner.delete_plan(plan.id)

    assert planner.get_logged_hike(hike.id).plan is None
    assert [e.id for e in planner.logbook()] == [hike.id]


def test_completed_plans_without_a_logged_hike_are_listed_for_logging() -> None:
    planner = planner_on(date(2026, 1, 1))
    logged = planner.create_plan("Ben Lomond", PlanType.MUNRO, HIKE_DAY)
    planner.log_hike(None, PlanType.MUNRO, [TIMED], None, plan_id=logged.id)
    planner.create_plan("Schiehallion", PlanType.MUNRO, date(2025, 3, 14))
    planner.create_plan("Ben Lawers", PlanType.MUNRO, date(2025, 9, 6))
    planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    assert [p.name for p in planner.unlogged_completed_plans()] == ["Ben Lawers", "Schiehallion"]
