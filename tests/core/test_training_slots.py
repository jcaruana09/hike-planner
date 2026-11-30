from datetime import date

import pytest

from core import PlanType, Planner, SessionEdit, SessionType
from core.planner import TrainingScheduleView, WeekView

KILI_START = date(2027, 9, 1)  # 16 weeks from Wed 12 May


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def cardio(week: WeekView) -> int | None:
    return next((s.minutes for s in week.sessions if s.type == SessionType.CARDIO), None)


def test_shrinking_keeps_ticked_future_weeks_off_grid_and_drops_edited_only_ones() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    weeks = training(planner, plan.id).weeks
    planner.tick_session(weeks[1].sessions[0].id, True)  # 19 May
    planner.update_week(weeks[2].id, [SessionEdit(SessionType.REST, note="Away")])  # 26 May

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id).weeks
    assert [w.number for w in after] == [None, 1, 2, 3, 4, 5, 6, 7, 8]
    ticked = after[0]
    assert (ticked.starts_on, ticked.completed, ticked.earlier) == (date(2027, 5, 19), 1, True)
    assert not any(w.edited for w in after)
    assert after[1].starts_on == date(2027, 7, 7)
    assert not any(w.earlier for w in after[1:])


def test_week_numbers_come_from_slots_after_shrinking_once_training_has_started() -> None:
    planner = planner_on(date(2027, 6, 1))  # weeks from 12, 19 and 26 May have started
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id).weeks
    assert [w.number for w in after] == [None, None, None, 1, 2, 3, 4, 5, 6, 7, 8]
    assert planner.get_week(after[3].id).number == 1
    assert planner.get_week(after[0].id).number is None


def test_regenerate_from_week_n_targets_slot_numbers_after_a_resize() -> None:
    planner = planner_on(date(2027, 6, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)
    before = training(planner, plan.id).weeks

    planner.regenerate_from(plan.id, 5)

    after = training(planner, plan.id).weeks
    assert after[:7] == before[:7]  # off-grid weeks and slots 1-4 untouched
    # Slots 5-8 restart as a 4-week schedule: three build weeks, then a taper.
    assert [w.number for w in after[7:]] == [5, 6, 7, 8]
    assert [cardio(w) for w in after[7:10]] == [45, 50, 55]
    assert [w.kind for w in after[7:]] == ["build", "build", "build", "taper"]


@pytest.mark.parametrize("week_number", [0, 9])
def test_regenerate_from_rejects_a_week_outside_the_slots(week_number: int) -> None:
    planner = planner_on(date(2027, 6, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    with pytest.raises(ValueError):
        planner.regenerate_from(plan.id, week_number)
