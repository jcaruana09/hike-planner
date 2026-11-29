from datetime import date

import pytest

from core import FitnessLevel, PlanType, Planner
from core.planner import TrainingScheduleView


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def test_turning_training_on_with_a_custom_length_gives_exactly_that_many_weeks() -> None:
    planner = planner_on(date(2027, 5, 20))  # some of the 8 weeks have already started
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    view = training(planner, plan.id)
    assert view.length_weeks == 8
    assert [w.number for w in view.weeks] == list(range(1, 9))
    assert view.weeks[0].starts_on == date(2027, 4, 17)
    assert view.weeks[-1].ends_on == date(2027, 6, 11)


def test_training_settings_apply_together() -> None:
    planner = planner_on(date(2027, 1, 1))
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    planner.set_training(
        plan.id, enabled=True, length_override=10, fitness_override=FitnessLevel.FIT
    )

    view = training(planner, plan.id)
    assert (view.length_override, view.fitness_override) == (10, FitnessLevel.FIT)
    assert len(view.weeks) == 10


def test_turning_training_off_clears_the_schedule() -> None:
    planner = planner_on(date(2027, 1, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    planner.set_training(plan.id, enabled=False, length_override=None, fitness_override=None)

    assert planner.get_training_schedule(plan.id) is None


@pytest.mark.parametrize("weeks", [0, 53])
def test_training_length_must_be_between_1_and_52_weeks(weeks: int) -> None:
    planner = planner_on(date(2027, 1, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    with pytest.raises(ValueError):
        planner.set_training(plan.id, enabled=True, length_override=weeks, fitness_override=None)
