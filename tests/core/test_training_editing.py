from datetime import date

import pytest

from core import FitnessLevel, PlanType, Planner, SessionEdit, SessionType
from core.planner import TrainingPlanView, WeekView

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
    return planner.create_plan("Kilimanjaro", PlanType.EXPEDITION, date(2027, 9, 1)).id


def training(planner: Planner, plan_id: int) -> TrainingPlanView:
    view = planner.get_training_plan(plan_id)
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
    week_nine, week_ten = before.weeks[8], before.weeks[9]
    planner.tick_session(week_nine.sessions[0].id, True)
    planner.update_week(week_ten.id, [SessionEdit(R, note="Ill: rest")])

    planner.regenerate_from(plan_id, 9)

    after = training(planner, plan_id)
    assert [shape(w) for w in after.weeks[:8]] == [shape(w) for w in before.weeks[:8]]
    # Weeks 9-16 restart as an 8-week build from Regular week one; week 10 stays as edited.
    assert [cardio(w) for w in after.weeks[8:]] == [45, None, 55, 40, 60, 65, 70, 35]
    assert [w.kind for w in after.weeks[8:]] == [
        "build", "build", "build", "deload", "build", "build", "build", "taper",
    ]
    assert shape(after.weeks[9]) == [(R, None, None, None, "Ill: rest")]
    assert after.weeks[9].edited
    assert after.weeks[8].completed == 0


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
