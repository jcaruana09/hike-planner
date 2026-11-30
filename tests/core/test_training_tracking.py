from datetime import date

import pytest

from core import PlanType, Planner
from core.planner import TrainingScheduleView


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def test_ticking_sessions_updates_week_and_overall_completion(planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    week_one = training(planner, plan.id).weeks[0]
    assert (week_one.completed, week_one.total) == (0, 5)

    planner.tick_session(week_one.sessions[0].id, True)
    updated = planner.tick_session(week_one.sessions[1].id, True)

    assert (updated.number, updated.completed, updated.total) == (1, 2, 5)
    view = training(planner, plan.id)
    assert (view.completed, view.total) == (2, 85)
    assert [s.ticked for s in view.weeks[0].sessions] == [True, True, False, False, False]


def test_unticking_a_session_reverses_the_count(planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    session = training(planner, plan.id).weeks[3].sessions[0]
    planner.tick_session(session.id, True)

    updated = planner.tick_session(session.id, False)

    assert (updated.number, updated.completed) == (4, 0)
    assert training(planner, plan.id).completed == 0


def test_a_single_week_can_be_fetched_by_id(planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    week = training(planner, plan.id).weeks[3]

    assert planner.get_week(week.id) == week
