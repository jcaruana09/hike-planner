from datetime import date

import pytest

from core import FitnessLevel, PlanType, Planner, SessionType


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


S, C, I, L, R = (
    SessionType.STRENGTH,
    SessionType.CARDIO,
    SessionType.INCLINE,
    SessionType.LONG_HIKE,
    SessionType.REST,
)


def week_sessions(planner: Planner, plan_id: int, number: int) -> list[tuple[object, ...]]:
    training = planner.get_training_schedule(plan_id)
    assert training is not None
    week = training.weeks[number - 1]
    return [(s.type, s.minutes, s.hours, s.pack_kg) for s in week.sessions]


@pytest.mark.parametrize(
    ("plan_type", "enabled"),
    [
        (PlanType.MUNRO, False),
        (PlanType.UK_TRAIL, False),
        (PlanType.THRU_HIKE, True),
        (PlanType.HIGH_ALTITUDE_SUMMIT, True),
    ],
)
def test_training_toggle_defaults_by_plan_type(
    planner: Planner, plan_type: PlanType, enabled: bool
) -> None:
    plan = planner.create_plan("Hike", plan_type, date(2027, 9, 1))

    assert (planner.get_training_schedule(plan.id) is not None) == enabled


def test_training_can_be_turned_on_for_a_munro_and_off_again(planner: Planner) -> None:
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    assert planner.get_training_schedule(plan.id) is not None

    planner.set_training(plan.id, enabled=False, length_override=None, fitness_override=None)
    assert planner.get_training_schedule(plan.id) is None


@pytest.mark.parametrize(
    ("plan_type", "weeks"),
    [
        (PlanType.MUNRO, 6),
        (PlanType.UK_TRAIL, 6),
        (PlanType.THRU_HIKE, 16),
        (PlanType.HIGH_ALTITUDE_SUMMIT, 16),
    ],
)
def test_default_training_length_depends_on_plan_type(
    planner: Planner, plan_type: PlanType, weeks: int
) -> None:
    plan = planner.create_plan("Hike", plan_type, date(2027, 9, 1))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)

    training = planner.get_training_schedule(plan.id)

    assert training is not None
    assert training.length_weeks == weeks
    assert [w.number for w in training.weeks] == list(range(1, weeks + 1))


def test_weeks_count_back_from_the_hike_start_date(planner: Planner) -> None:
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)

    training = planner.get_training_schedule(plan.id)

    assert training is not None
    assert training.weeks[0].starts_on == date(2027, 5, 1)
    assert training.weeks[-1].starts_on == date(2027, 6, 5)
    assert training.weeks[-1].ends_on == date(2027, 6, 11)


def test_training_length_can_be_overridden_and_reset(planner: Planner) -> None:
    plan = planner.create_plan("Pennine Way", PlanType.THRU_HIKE, date(2027, 9, 1))

    planner.set_training(plan.id, enabled=True, length_override=10, fitness_override=None)
    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert (training.length_weeks, training.length_override) == (10, 10)
    assert training.weeks[0].starts_on == date(2027, 6, 23)

    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert (training.length_weeks, training.length_override) == (16, None)
    assert training.weeks[0].starts_on == date(2027, 5, 12)


def test_week_one_uses_regular_fitness_by_default(planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    assert planner.get_settings().default_fitness == FitnessLevel.REGULAR
    assert week_sessions(planner, plan.id, 1) == [
        (S, None, None, None),
        (C, 45, None, None),
        (C, 45, None, None),
        (I, 20, None, None),
        (L, None, 2.0, 5.0),
    ]


def test_week_one_follows_personal_default_fitness_level(planner: Planner) -> None:
    planner.set_default_fitness(FitnessLevel.BEGINNER)
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    assert week_sessions(planner, plan.id, 1) == [
        (S, None, None, None),
        (C, 30, None, None),
        (C, 30, None, None),
    ]


def test_plan_fitness_override_beats_personal_default(planner: Planner) -> None:
    planner.set_default_fitness(FitnessLevel.BEGINNER)
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    planner.set_training(
        plan.id, enabled=True, length_override=None, fitness_override=FitnessLevel.FIT
    )

    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert (training.fitness, training.fitness_override) == (FitnessLevel.FIT, FitnessLevel.FIT)
    assert week_sessions(planner, plan.id, 1) == [
        (S, None, None, None),
        (S, None, None, None),
        (C, 60, None, None),
        (C, 60, None, None),
        (I, 30, None, None),
        (L, None, 3.0, 8.0),
    ]


def cardio_minutes(planner: Planner, plan_id: int) -> list[int | None]:
    training = planner.get_training_schedule(plan_id)
    assert training is not None
    return [next(s.minutes for s in w.sessions if s.type == C) for w in training.weeks]


def test_six_week_plan_builds_ten_percent_weekly_with_deload_and_one_week_taper(
    planner: Planner,
) -> None:
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)

    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert [w.kind for w in training.weeks] == [
        "build", "build", "build", "deload", "build", "taper",
    ]
    assert cardio_minutes(planner, plan.id) == [45, 50, 55, 40, 60, 30]
    long_hikes = [next(s for s in w.sessions if s.type == L) for w in training.weeks]
    assert [s.hours for s in long_hikes] == [2.0, 2.25, 2.5, 1.75, 2.75, 1.25]
    assert {s.pack_kg for s in long_hikes} == {5.0}


def test_deload_and_taper_weeks_include_a_rest_session(planner: Planner) -> None:
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)

    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert [any(s.type == R for s in w.sessions) for w in training.weeks] == [
        False, False, False, True, False, True,
    ]


def test_sixteen_week_plan_deloads_every_fourth_week_and_tapers_for_two(
    planner: Planner,
) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    training = planner.get_training_schedule(plan.id)
    assert training is not None
    kinds = [w.kind for w in training.weeks]
    assert [n for n, k in enumerate(kinds, 1) if k == "deload"] == [4, 8, 12]
    assert [n for n, k in enumerate(kinds, 1) if k == "taper"] == [15, 16]
    # Peak (week 14) is 45 min * 1.1^10 ~= 116.7 -> 115; tapers to 70% then 50% of peak.
    assert cardio_minutes(planner, plan.id)[13:] == [115, 80, 60]


def test_generation_is_deterministic(planner: Planner) -> None:
    a = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    b = planner.create_plan("Kilimanjaro again", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    def shape(plan_id: int) -> list[list[tuple[object, ...]]]:
        training = planner.get_training_schedule(plan_id)
        assert training is not None
        return [[(s.type, s.minutes, s.hours, s.pack_kg) for s in w.sessions] for w in training.weeks]

    assert shape(a.id) == shape(b.id)


def test_training_plan_carries_guidance_not_medical_advice_note(planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    training = planner.get_training_schedule(plan.id)

    assert training is not None
    assert "not medical advice" in training.disclaimer
