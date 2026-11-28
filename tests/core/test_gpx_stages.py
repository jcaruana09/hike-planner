from datetime import date
from pathlib import Path

import pytest

from core import InvalidGpx, PlanType, Planner

FIXTURES = Path(__file__).parent.parent / "fixtures"


def gpx(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


@pytest.fixture
def plan_id(planner: Planner) -> int:
    return planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12)).id


def test_gpx_upload_creates_stage_with_distance_ascent_and_naismith_time(
    planner: Planner, plan_id: int
) -> None:
    stage = planner.add_gpx_stage(plan_id, gpx("climb.gpx"))

    assert stage.source == "gpx"
    assert stage.warning is None
    assert stage.distance_km == pytest.approx(10.0, abs=0.05)
    assert stage.ascent_m == pytest.approx(500)
    assert stage.time_hours == pytest.approx(2.84, abs=0.01)
    assert stage.has_elevation_profile


def test_elevation_smoothing_ignores_gps_jitter(planner: Planner, plan_id: int) -> None:
    # Raw positive elevation changes in this fixture sum to 60 m; only the 50 m climb is real.
    stage = planner.add_gpx_stage(plan_id, gpx("noisy.gpx"))

    assert stage.ascent_m == pytest.approx(50)


def test_gpx_without_elevation_warns_and_accepts_manual_ascent(
    planner: Planner, plan_id: int
) -> None:
    stage = planner.add_gpx_stage(plan_id, gpx("no_elevation.gpx"))
    assert stage.warning is not None
    assert stage.distance_km == pytest.approx(10.0, abs=0.05)
    assert not stage.has_elevation_profile

    planner.set_stage_ascent(stage.id, 600)

    [updated] = planner.get_plan(plan_id).stages
    assert updated.warning is None
    assert updated.ascent_m == 600
    assert updated.time_hours == pytest.approx(3.0, abs=0.01)


def test_replacing_a_stage_gpx_recalculates_its_figures(planner: Planner, plan_id: int) -> None:
    stage = planner.add_gpx_stage(plan_id, gpx("no_elevation.gpx"))

    planner.replace_stage_gpx(stage.id, gpx("climb.gpx"))

    [updated] = planner.get_plan(plan_id).stages
    assert updated.id == stage.id
    assert updated.warning is None
    assert updated.ascent_m == pytest.approx(500)
    assert updated.has_elevation_profile


def test_gpx_stages_count_in_totals_alongside_manual_stages(
    planner: Planner, plan_id: int
) -> None:
    planner.add_gpx_stage(plan_id, gpx("climb.gpx"))
    planner.add_manual_stage(plan_id, distance_km=5, ascent_m=100)

    totals = planner.get_plan(plan_id).totals

    assert totals.distance_km == pytest.approx(15.0, abs=0.05)
    assert totals.ascent_m == pytest.approx(600)
    assert totals.days == 2


def test_invalid_gpx_is_rejected(planner: Planner, plan_id: int) -> None:
    with pytest.raises(InvalidGpx):
        planner.add_gpx_stage(plan_id, b"not a gpx file")

    assert planner.get_plan(plan_id).stages == []


def test_elevation_profile_spans_gpx_stages_in_order_on_cumulative_distance(
    planner: Planner, plan_id: int
) -> None:
    planner.add_gpx_stage(plan_id, gpx("climb.gpx"))
    planner.add_manual_stage(plan_id, distance_km=5, ascent_m=0)
    planner.add_gpx_stage(plan_id, gpx("climb.gpx"))

    profile = planner.elevation_profile(plan_id)

    assert [segment.stage_number for segment in profile] == [1, 3]
    first, third = profile
    assert first.points[0] == (0.0, 0.0)
    assert first.points[-1] == (pytest.approx(10.0, abs=0.05), 500)
    # The manual 5 km stage leaves a gap: stage 3 starts at ~15 km, not ~10 km.
    assert third.points[0] == (pytest.approx(15.0, abs=0.05), 0)
    assert third.points[-1] == (pytest.approx(25.0, abs=0.1), 500)


def test_elevation_profile_is_empty_without_gpx_elevation(planner: Planner, plan_id: int) -> None:
    planner.add_manual_stage(plan_id, distance_km=5, ascent_m=100)
    planner.add_gpx_stage(plan_id, gpx("no_elevation.gpx"))

    assert planner.elevation_profile(plan_id) == []
