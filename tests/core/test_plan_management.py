from datetime import date

import pytest

from core import PlanNotFound, PlanType, Planner


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


def test_plan_name_type_and_start_date_can_be_edited(planner: Planner) -> None:
    plan = planner.create_plan("Kili", PlanType.THRU_HIKE, date(2027, 9, 1))

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 15), pace_factor_override=None
    )

    detail = planner.get_plan(plan.id)
    assert (detail.name, detail.type, detail.start_date) == (
        "Kilimanjaro",
        PlanType.HIGH_ALTITUDE_SUMMIT,
        date(2027, 9, 15),
    )


def test_deleted_plan_is_gone_along_with_its_stages(planner: Planner) -> None:
    keep = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    gone = planner.create_plan("Abandoned", PlanType.UK_TRAIL, date(2027, 7, 1))
    planner.add_manual_stage(gone.id, distance_km=10, ascent_m=100)

    planner.delete_plan(gone.id)

    assert [p.id for p in planner.list_plans()] == [keep.id]
    with pytest.raises(PlanNotFound):
        planner.get_plan(gone.id)


def test_stages_can_be_reordered_edited_and_deleted_with_totals_following(
    planner: Planner,
) -> None:
    plan = planner.create_plan("Cairngorms", PlanType.UK_TRAIL, date(2027, 8, 1))
    planner.add_manual_stage(plan.id, distance_km=10, ascent_m=0)
    planner.add_manual_stage(plan.id, distance_km=5, ascent_m=600)
    planner.add_manual_stage(plan.id, distance_km=20, ascent_m=1200)
    a, b, c = (s.id for s in planner.get_plan(plan.id).stages)

    planner.move_stage(c, to_number=1)
    planner.update_manual_stage(a, distance_km=15, ascent_m=0)
    planner.delete_stage(b)

    detail = planner.get_plan(plan.id)
    assert [(s.id, s.number, s.distance_km, s.time_hours) for s in detail.stages] == [
        (c, 1, 20, pytest.approx(6.0)),
        (a, 2, 15, pytest.approx(3.0)),
    ]
    assert detail.totals.distance_km == 35
    assert detail.totals.ascent_m == 1200
    assert detail.totals.time_hours == pytest.approx(9.0)
    assert detail.totals.days == 2


def test_moving_a_stage_down_shifts_the_others_up(planner: Planner) -> None:
    plan = planner.create_plan("Skye Trail", PlanType.UK_TRAIL, date(2027, 5, 20))
    for km in (1, 2, 3):
        planner.add_manual_stage(plan.id, distance_km=km, ascent_m=0)
    first = planner.get_plan(plan.id).stages[0].id

    planner.move_stage(first, to_number=3)

    assert [s.distance_km for s in planner.get_plan(plan.id).stages] == [2, 3, 1]


def test_plan_pace_factor_override_replaces_personal_default_for_that_plan(
    planner: Planner,
) -> None:
    planner.set_default_pace_factor(1.2)
    heavy = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    normal = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    for plan in (heavy, normal):
        planner.add_manual_stage(plan.id, distance_km=10, ascent_m=600)

    planner.update_plan(
        heavy.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1), pace_factor_override=1.5
    )

    heavy_detail = planner.get_plan(heavy.id)
    assert heavy_detail.pace_factor == 1.5
    assert heavy_detail.pace_factor_override == 1.5
    assert heavy_detail.totals.time_hours == pytest.approx(4.5)
    assert planner.get_plan(normal.id).totals.time_hours == pytest.approx(3.6)


def test_clearing_plan_pace_factor_override_falls_back_to_personal_default(
    planner: Planner,
) -> None:
    planner.set_default_pace_factor(1.2)
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.add_manual_stage(plan.id, distance_km=10, ascent_m=600)
    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1), pace_factor_override=1.5
    )

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1), pace_factor_override=None
    )

    detail = planner.get_plan(plan.id)
    assert detail.pace_factor_override is None
    assert detail.pace_factor == 1.2
    assert detail.totals.time_hours == pytest.approx(3.6)


def test_plan_pace_factor_override_must_be_positive(planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    with pytest.raises(ValueError):
        planner.update_plan(
            plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1), pace_factor_override=0
        )
