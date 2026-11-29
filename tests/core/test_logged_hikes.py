from datetime import date
from pathlib import Path

import pytest

from core import CannotLogHike, InvalidGpx, LoggedHikeNotFound, PlanType, Planner

FIXTURES = Path(__file__).parent.parent / "fixtures"
TIMED = (FIXTURES / "timed_hike.gpx").read_bytes()
"""Ben Lomond by the Ptarmigan, 3 May 2025: four ~1 km legs of 15 min each, a 30 min stop,
climbing 100 m to 500 m."""
TWO_DAYS = (FIXTURES / "two_days.gpx").read_bytes()
"""Glen Affric wild camp (metadata name only), 10-11 July 2025: two ~1 km legs per day, one
hour each; day 1 climbs 0 to 200 m, day 2 climbs 200 to 300 m then drops to 250 m."""
DAY_ONE = (FIXTURES / "day_one.gpx").read_bytes()
DAY_TWO = (FIXTURES / "day_two.gpx").read_bytes()
UNTIMED = (FIXTURES / "climb.gpx").read_bytes()
"""No timestamps; track name "fixture"; ~1 km per leg climbing 0 to 500 m."""


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory(today=lambda: date(2026, 11, 29))


def test_date_and_name_come_from_the_gpx_when_left_blank(planner: Planner) -> None:
    hike = planner.log_hike(None, PlanType.MUNRO, [TIMED], None)

    assert (hike.name, hike.type, hike.start_date) == (
        "Ben Lomond by the Ptarmigan",
        PlanType.MUNRO,
        date(2025, 5, 3),
    )


def test_a_typed_name_and_date_win_over_the_gpx(planner: Planner) -> None:
    hike = planner.log_hike("Ben Lomond", PlanType.MUNRO, [TIMED], date(2025, 5, 4))

    assert (hike.name, hike.start_date) == ("Ben Lomond", date(2025, 5, 4))


def test_the_metadata_name_is_used_when_the_track_has_none(planner: Planner) -> None:
    hike = planner.log_hike("", PlanType.WILD_CAMPING, [TWO_DAYS], None)

    assert hike.name == "Glen Affric wild camp"


def test_a_gpx_without_timestamps_needs_a_typed_date(planner: Planner) -> None:
    with pytest.raises(CannotLogHike, match="date"):
        planner.log_hike("Ben Lomond", PlanType.MUNRO, [UNTIMED], None)

    hike = planner.log_hike("Ben Lomond", PlanType.MUNRO, [UNTIMED], date(2019, 8, 1))
    assert hike.start_date == date(2019, 8, 1)


def test_a_name_is_needed_when_the_gpx_has_none(planner: Planner) -> None:
    nameless = UNTIMED.replace(b"<name>fixture</name>", b"")

    with pytest.raises(CannotLogHike, match="name"):
        planner.log_hike("  ", PlanType.MUNRO, [nameless], date(2019, 8, 1))


def test_an_invalid_gpx_or_no_file_is_rejected(planner: Planner) -> None:
    with pytest.raises(InvalidGpx):
        planner.log_hike("Hike", PlanType.MUNRO, [b"nope"], date(2019, 8, 1))
    with pytest.raises(InvalidGpx):
        planner.log_hike("Hike", PlanType.MUNRO, [], date(2019, 8, 1))


def test_a_one_day_hike_records_its_route_and_actual_times(planner: Planner) -> None:
    hike = planner.log_hike(None, PlanType.MUNRO, [TIMED], None)

    detail = planner.get_logged_hike(hike.id)

    [stage] = detail.stages
    assert stage.date == date(2025, 5, 3)
    assert stage.distance_km == pytest.approx(4.0, abs=0.05)
    assert stage.ascent_m == 400
    assert stage.elapsed_hours == pytest.approx(1.5)
    assert stage.moving_hours == pytest.approx(1.0)
    assert detail.highest_m == 500
    assert (detail.totals.days, detail.totals.ascent_m) == (1, 400)


def test_a_multi_day_gpx_splits_into_one_logged_stage_per_day(planner: Planner) -> None:
    hike = planner.log_hike(None, PlanType.WILD_CAMPING, [TWO_DAYS], None)

    detail = planner.get_logged_hike(hike.id)

    assert [(s.number, s.date, s.ascent_m) for s in detail.stages] == [
        (1, date(2025, 7, 10), 200),
        (2, date(2025, 7, 11), 100),
    ]
    assert [s.distance_km for s in detail.stages] == [
        pytest.approx(2.0, abs=0.05),
        pytest.approx(2.0, abs=0.05),
    ]
    assert [s.elapsed_hours for s in detail.stages] == [2, 2]
    assert detail.totals.distance_km == pytest.approx(4.0, abs=0.1)
    assert detail.totals.moving_hours == pytest.approx(4.0)
    assert detail.highest_m == 300


def test_a_gpx_without_timestamps_is_one_stage_with_no_actual_times(planner: Planner) -> None:
    hike = planner.log_hike("Ben Lomond", PlanType.MUNRO, [UNTIMED], date(2019, 8, 1))

    detail = planner.get_logged_hike(hike.id)

    [stage] = detail.stages
    assert (stage.date, stage.ascent_m) == (date(2019, 8, 1), 500)
    assert (stage.elapsed_hours, stage.moving_hours) == (None, None)
    assert (detail.totals.elapsed_hours, detail.totals.moving_hours) == (None, None)


def test_each_stage_has_a_naismith_estimate_at_the_default_pace(planner: Planner) -> None:
    planner.set_default_pace_factor(2.0)
    hike = planner.log_hike("Ben Lomond", PlanType.MUNRO, [UNTIMED], date(2019, 8, 1))

    [stage] = planner.get_logged_hike(hike.id).stages

    # ~10 km at 5 km/h plus 500 m at 600 m/h, doubled.
    assert stage.naismith_hours == pytest.approx((10.0 / 5 + 500 / 600) * 2, abs=0.05)


def test_several_files_merge_in_time_order_into_one_hike(planner: Planner) -> None:
    hike = planner.log_hike(None, PlanType.WILD_CAMPING, [DAY_TWO, DAY_ONE], None)

    detail = planner.get_logged_hike(hike.id)

    assert (hike.name, hike.start_date) == ("Glen Affric day 1", date(2025, 7, 10))
    assert [(s.date, s.ascent_m) for s in detail.stages] == [
        (date(2025, 7, 10), 200),
        (date(2025, 7, 11), 100),
    ]


def test_a_file_without_timestamps_cannot_be_mixed_with_others(planner: Planner) -> None:
    with pytest.raises(InvalidGpx, match="timestamps"):
        planner.log_hike("Hike", PlanType.MUNRO, [DAY_ONE, UNTIMED], None)


def test_editing_a_logged_hike_changes_its_details_and_shifts_its_days(planner: Planner) -> None:
    hike = planner.log_hike(None, PlanType.WILD_CAMPING, [TWO_DAYS], None)

    planner.update_logged_hike(hike.id, "Affric Kintail", PlanType.MULTI_DAY_TREK, date(2025, 7, 12))

    detail = planner.get_logged_hike(hike.id)
    assert (detail.name, detail.type, detail.start_date) == (
        "Affric Kintail",
        PlanType.MULTI_DAY_TREK,
        date(2025, 7, 12),
    )
    assert [s.date for s in detail.stages] == [date(2025, 7, 12), date(2025, 7, 13)]


def test_replacing_the_gpx_recalculates_the_stages_and_keeps_the_details(
    planner: Planner,
) -> None:
    hike = planner.log_hike("Glen Affric", PlanType.WILD_CAMPING, [TWO_DAYS], date(2025, 7, 9))

    planner.replace_logged_hike_gpx(hike.id, [TIMED])

    detail = planner.get_logged_hike(hike.id)
    assert (detail.name, detail.start_date) == ("Glen Affric", date(2025, 7, 9))
    assert [s.ascent_m for s in detail.stages] == [400]


def test_a_deleted_logged_hike_is_gone(planner: Planner) -> None:
    hike = planner.log_hike(None, PlanType.MUNRO, [TIMED], None)

    planner.delete_logged_hike(hike.id)

    assert planner.logbook() == []
    with pytest.raises(LoggedHikeNotFound):
        planner.get_logged_hike(hike.id)
    with pytest.raises(LoggedHikeNotFound):
        planner.update_logged_hike(hike.id, "x", PlanType.MUNRO, date(2025, 1, 1))


def test_the_gpx_can_be_replaced_with_several_files(planner: Planner) -> None:
    hike = planner.log_hike("Glen Affric", PlanType.WILD_CAMPING, [TIMED], None)

    planner.replace_logged_hike_gpx(hike.id, [DAY_ONE, DAY_TWO])

    assert [s.ascent_m for s in planner.get_logged_hike(hike.id).stages] == [200, 100]
