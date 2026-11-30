from datetime import date

import pytest

from core import FitnessLevel, PlanType, Planner, SessionEdit, SessionType
from core.planner import TrainingScheduleView, WeekView

S, C, I, L, R = (
    SessionType.STRENGTH,
    SessionType.CARDIO,
    SessionType.INCLINE,
    SessionType.LONG_HIKE,
    SessionType.REST,
)


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


@pytest.fixture
def plan_id(planner: Planner) -> int:
    # Regular fitness, 16 weeks.
    return planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1)).id


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def shape(week: WeekView) -> list[tuple[object, ...]]:
    return [(s.type, s.minutes, s.hours, s.pack_kg, s.note) for s in week.sessions]


def test_editing_a_week_changes_only_that_week_and_marks_it_edited(
    planner: Planner, plan_id: int
) -> None:
    before = training(planner, plan_id)
    week_two = before.weeks[1]
    strength, cardio, _, incline, long_hike = week_two.sessions
    assert incline.type == I

    planner.update_week(
        week_two.id,
        [
            SessionEdit(S, id=strength.id),
            SessionEdit(C, minutes=40, note="Easy spin, knee niggle", id=cardio.id),
            SessionEdit(L, hours=3.0, pack_kg=6.0, id=long_hike.id),
            SessionEdit(S),
        ],
    )

    after = training(planner, plan_id)
    assert shape(after.weeks[1]) == [
        (S, None, None, None, None),
        (C, 40, None, None, "Easy spin, knee niggle"),
        (L, None, 3.0, 6.0, None),
        (S, None, None, None, None),
    ]
    assert [w.edited for w in after.weeks[:3]] == [False, True, False]
    assert shape(after.weeks[0]) == shape(before.weeks[0])
    assert shape(after.weeks[2]) == shape(before.weeks[2])


def test_editing_a_week_keeps_ticks_on_sessions_it_keeps(planner: Planner, plan_id: int) -> None:
    week = training(planner, plan_id).weeks[0]
    planner.tick_session(week.sessions[0].id, True)

    planner.update_week(
        week.id,
        [SessionEdit(s.type, s.minutes, s.hours, s.pack_kg, id=s.id) for s in week.sessions[:2]],
    )

    updated = training(planner, plan_id).weeks[0]
    assert [s.ticked for s in updated.sessions] == [True, False]
    assert (updated.completed, updated.total) == (1, 2)


def cardio(week: WeekView) -> int | None:
    return next((s.minutes for s in week.sessions if s.type == C), None)


def test_regenerating_from_week_n_restarts_progression_and_keeps_edited_weeks(
    planner: Planner, plan_id: int
) -> None:
    before = training(planner, plan_id)
    week_ten = before.weeks[9]
    planner.update_week(week_ten.id, [SessionEdit(R, note="Ill: rest")])

    planner.regenerate_from(plan_id, 9)

    after = training(planner, plan_id)
    assert [shape(w) for w in after.weeks[:8]] == [shape(w) for w in before.weeks[:8]]
    # Week 10 stays as edited; the other 7 weeks restart as a 7-week build from
    # Regular week one (deload in its 4th week, one-week taper at the end).
    assert [cardio(w) for w in after.weeks[8:]] == [45, None, 50, 55, 40, 60, 65, 35]
    assert [w.kind for w in after.weeks[8:]] == [
        "build", "build", "build", "build", "deload", "build", "build", "taper",
    ]
    assert shape(after.weeks[9]) == [(R, None, None, None, "Ill: rest")]
    assert after.weeks[9].edited


def test_regenerating_keeps_ticked_weeks_and_restarts_around_them(
    planner: Planner, plan_id: int
) -> None:
    before = training(planner, plan_id)
    week_nine = before.weeks[8]
    planner.tick_session(week_nine.sessions[0].id, True)

    planner.regenerate_from(plan_id, 9)

    after = training(planner, plan_id)
    # Week 9 (ticked) keeps its peak-ish volume, 45 * 1.1^6 ~= 79.7 -> 80 min.
    assert (cardio(after.weeks[8]), after.weeks[8].completed) == (80, 1)
    # Weeks 10-16 restart as a 7-week build from week one.
    assert [cardio(w) for w in after.weeks[9:]] == [45, 50, 55, 40, 60, 65, 35]


def test_regenerating_from_a_week_that_has_started_leaves_started_weeks_alone() -> None:
    planner = Planner.in_memory(today=lambda: date(2027, 7, 15))  # weeks 1-10 started
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    before = training(planner, plan.id)

    planner.regenerate_from(plan.id, 9)

    after = training(planner, plan.id)
    assert [shape(w) for w in after.weeks[:10]] == [shape(w) for w in before.weeks[:10]]
    # Weeks 11-16 restart as a 6-week build: 45, 50, 55, deload 40, 60, taper 30.
    assert [cardio(w) for w in after.weeks[10:]] == [45, 50, 55, 40, 60, 30]


def test_regenerating_can_restart_at_a_different_fitness_level(
    planner: Planner, plan_id: int
) -> None:
    planner.regenerate_from(plan_id, 13, fitness=FitnessLevel.BEGINNER)

    after = training(planner, plan_id)
    assert shape(after.weeks[12]) == [
        (S, None, None, None, None),
        (C, 30, None, None, None),
        (C, 30, None, None, None),
    ]
