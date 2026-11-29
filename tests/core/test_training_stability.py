from datetime import date

from core import FitnessLevel, PlanType, Planner, SessionType
from core.planner import TrainingScheduleView

KILI_START = date(2027, 9, 1)


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def week_ids(planner: Planner, plan_id: int) -> list[int]:
    return [w.id for w in training(planner, plan_id).weeks]


def test_renaming_a_plan_or_changing_its_pace_leaves_its_weeks_untouched() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kili", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    before = training(planner, plan.id)

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START, pace_factor_override=None
    )
    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START, pace_factor_override=1.3
    )

    assert training(planner, plan.id).weeks == before.weeks


def test_moving_the_hike_keeps_week_ids_when_the_number_of_slots_is_unchanged() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    before = week_ids(planner, plan.id)

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 8), pace_factor_override=None
    )

    after = training(planner, plan.id)
    assert [w.id for w in after.weeks] == before
    assert after.weeks[0].starts_on == date(2027, 5, 19)


def test_refilling_a_slot_with_a_new_fitness_keeps_its_week_id() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    before = week_ids(planner, plan.id)

    planner.set_training(
        plan.id, enabled=True, length_override=None, fitness_override=FitnessLevel.BEGINNER
    )

    after = training(planner, plan.id)
    assert [w.id for w in after.weeks] == before
    assert [s.type for s in after.weeks[0].sessions] == [
        SessionType.STRENGTH, SessionType.CARDIO, SessionType.CARDIO,
    ]


def test_lengthening_keeps_existing_week_ids_and_adds_new_weeks() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    before = week_ids(planner, plan.id)

    planner.set_training(plan.id, enabled=True, length_override=18, fitness_override=None)

    after = week_ids(planner, plan.id)
    assert len(after) == 18
    assert set(before) <= set(after)


def test_changing_the_type_with_a_length_override_leaves_the_weeks_untouched() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Pennine Way", PlanType.THRU_HIKE, KILI_START)
    planner.set_training(plan.id, enabled=True, length_override=10, fitness_override=None)
    before = training(planner, plan.id)

    planner.update_plan(
        plan.id, "Pennine Way", PlanType.UK_TRAIL, KILI_START, pace_factor_override=None
    )

    assert training(planner, plan.id).weeks == before.weeks


def test_resubmitting_unchanged_training_settings_leaves_the_weeks_untouched() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    before = training(planner, plan.id)

    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)

    assert training(planner, plan.id).weeks == before.weeks


def test_changing_the_default_fitness_resyncs_only_plans_that_follow_it() -> None:
    planner = planner_on(date(2027, 4, 1))
    follows = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    own_level = planner.create_plan("Pennine Way", PlanType.THRU_HIKE, KILI_START)
    planner.set_training(
        own_level.id, enabled=True, length_override=None, fitness_override=FitnessLevel.FIT
    )
    follows_ids = week_ids(planner, follows.id)
    own_before = training(planner, own_level.id)

    planner.set_default_fitness(FitnessLevel.BEGINNER)

    follows_after = training(planner, follows.id)
    assert [w.id for w in follows_after.weeks] == follows_ids
    assert follows_after.fitness == FitnessLevel.BEGINNER
    assert len(follows_after.weeks[0].sessions) == 3
    assert training(planner, own_level.id).weeks == own_before.weeks


def test_lengthening_keeps_each_existing_week_id_on_its_own_dates() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    before = {w.starts_on: w.id for w in training(planner, plan.id).weeks}

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = {w.starts_on: w.id for w in training(planner, plan.id).weeks}
    assert {d: after[d] for d in before} == before
