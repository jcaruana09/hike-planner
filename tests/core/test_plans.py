from datetime import date

import pytest

from core import PlanType, Planner


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


def test_created_plan_appears_in_plan_list(planner: Planner) -> None:
    planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    plans = planner.list_plans()

    assert [(p.name, p.type, p.start_date) for p in plans] == [
        ("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    ]


def test_manual_stages_give_per_stage_and_total_naismith_figures(planner: Planner) -> None:
    plan = planner.create_plan("West Highland Way", PlanType.UK_TRAIL, date(2027, 5, 1))
    planner.add_manual_stage(plan.id, distance_km=10, ascent_m=600)
    planner.add_manual_stage(plan.id, distance_km=15, ascent_m=1200)

    detail = planner.get_plan(plan.id)

    assert [(s.distance_km, s.ascent_m, s.time_hours) for s in detail.stages] == [
        (10, 600, pytest.approx(3.0)),
        (15, 1200, pytest.approx(5.0)),
    ]
    assert detail.totals.distance_km == 25
    assert detail.totals.ascent_m == 1800
    assert detail.totals.time_hours == pytest.approx(8.0)
    assert detail.totals.days == 2


def test_personal_default_pace_factor_scales_naismith_times(planner: Planner) -> None:
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.add_manual_stage(plan.id, distance_km=10, ascent_m=600)
    planner.add_manual_stage(plan.id, distance_km=15, ascent_m=1200)

    planner.set_default_pace_factor(1.25)

    detail = planner.get_plan(plan.id)
    assert planner.get_settings().default_pace_factor == 1.25
    assert [s.time_hours for s in detail.stages] == [pytest.approx(3.75), pytest.approx(6.25)]
    assert detail.totals.time_hours == pytest.approx(10.0)


def test_pace_factor_defaults_to_one(planner: Planner) -> None:
    assert planner.get_settings().default_pace_factor == 1.0
