"""Wiring-only smoke tests. Domain behaviour is tested through the Planner in tests/core."""

from datetime import date

import pytest
from flask.testing import FlaskClient

from io import BytesIO
from pathlib import Path

from core import PlanType, Planner
from web import create_app

FIXTURES = Path(__file__).parent.parent / "fixtures"
TIMED = (FIXTURES / "timed_hike.gpx").read_bytes()  # Ben Lomond by the Ptarmigan, 3 May 2025
UNTIMED = (FIXTURES / "climb.gpx").read_bytes()


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


@pytest.fixture
def client(planner: Planner) -> FlaskClient:
    return create_app(planner).test_client()


def test_plan_list_page_renders(client: FlaskClient, planner: Planner) -> None:
    planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    response = client.get("/")

    assert response.status_code == 200
    assert b"Kilimanjaro" in response.data


def test_plan_page_renders_stages_and_totals(client: FlaskClient, planner: Planner) -> None:
    plan = planner.create_plan("West Highland Way", PlanType.UK_TRAIL, date(2027, 5, 1))
    planner.add_manual_stage(plan.id, distance_km=10, ascent_m=600)

    response = client.get(f"/plans/{plan.id}")

    assert response.status_code == 200
    assert b"West Highland Way" in response.data
    assert b"3h 00m" in response.data


def test_creating_a_plan_via_form_redirects_to_it(client: FlaskClient, planner: Planner) -> None:
    response = client.post(
        "/plans", data={"name": "Ben Nevis", "type": "munro", "start_date": "2027-06-12"}
    )

    assert response.status_code == 302
    assert [p.name for p in planner.list_plans()] == ["Ben Nevis"]


def test_editing_a_plan_via_form_saves_details_and_pace_override(
    client: FlaskClient, planner: Planner
) -> None:
    plan = planner.create_plan("Kili", PlanType.THRU_HIKE, date(2027, 9, 1))

    response = client.post(
        f"/plans/{plan.id}/edit",
        data={
            "name": "Kilimanjaro",
            "type": "high_altitude_summit",
            "start_date": "2027-09-15",
            "pace_factor_override": "1.5",
        },
    )

    assert response.status_code == 302
    detail = planner.get_plan(plan.id)
    assert (detail.name, detail.pace_factor_override) == ("Kilimanjaro", 1.5)


def test_stage_controls_move_and_delete_stages(client: FlaskClient, planner: Planner) -> None:
    plan = planner.create_plan("Skye Trail", PlanType.UK_TRAIL, date(2027, 5, 20))
    planner.add_manual_stage(plan.id, distance_km=1, ascent_m=0)
    planner.add_manual_stage(plan.id, distance_km=2, ascent_m=0)
    first, second = (s.id for s in planner.get_plan(plan.id).stages)

    client.post(f"/plans/{plan.id}/stages/{second}/move", data={"to_number": "1"})
    client.post(f"/plans/{plan.id}/stages/{first}/delete")

    assert [s.id for s in planner.get_plan(plan.id).stages] == [second]
    assert client.get(f"/plans/{plan.id}").status_code == 200


def test_uploading_gpx_adds_a_stage_and_shows_no_elevation_warning(
    client: FlaskClient, planner: Planner
) -> None:
    from io import BytesIO
    from pathlib import Path

    fixture = Path(__file__).parent.parent / "fixtures" / "no_elevation.gpx"
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    response = client.post(
        f"/plans/{plan.id}/stages/gpx",
        data={"gpx": (BytesIO(fixture.read_bytes()), "route.gpx")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 302
    assert len(planner.get_plan(plan.id).stages) == 1
    assert b"no elevation data" in client.get(f"/plans/{plan.id}/route").data


def test_uploading_an_invalid_gpx_shows_an_error(client: FlaskClient, planner: Planner) -> None:
    from io import BytesIO

    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    response = client.post(
        f"/plans/{plan.id}/stages/gpx",
        data={"gpx": (BytesIO(b"nope"), "route.gpx")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert b"GPX" in response.data


def test_plan_page_shows_elevation_chart_only_when_there_is_profile_data(
    client: FlaskClient, planner: Planner
) -> None:
    from pathlib import Path

    climb = (Path(__file__).parent.parent / "fixtures" / "climb.gpx").read_bytes()
    with_gpx = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.add_gpx_stage(with_gpx.id, climb)
    manual_only = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.add_manual_stage(manual_only.id, distance_km=10, ascent_m=1000)

    assert b'id="elevation-chart"' in client.get(f"/plans/{with_gpx.id}/route").data
    manual_route = client.get(f"/plans/{manual_only.id}/route").data
    assert b'id="elevation-chart"' not in manual_route
    assert b"Daily ascent" in manual_route


def test_plan_page_shows_training_checklist_with_guidance_note(
    client: FlaskClient, planner: Planner
) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    page = client.get(f"/plans/{plan.id}/training").data

    assert b"Week 16" in page
    assert b"not medical advice" in page


def test_training_settings_form_updates_toggle_length_and_fitness(
    client: FlaskClient, planner: Planner
) -> None:
    from core import FitnessLevel

    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    response = client.post(
        f"/plans/{plan.id}/training",
        data={"enabled": "on", "length_override": "8", "fitness_override": "fit"},
    )

    assert response.status_code == 302
    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert (training.length_weeks, training.fitness) == (8, FitnessLevel.FIT)

    client.post(f"/plans/{plan.id}/training", data={"length_override": "", "fitness_override": ""})
    assert planner.get_training_schedule(plan.id) is None


def test_settings_form_saves_default_fitness(client: FlaskClient, planner: Planner) -> None:
    from core import FitnessLevel

    client.post("/settings", data={"default_pace_factor": "1.1", "default_fitness": "beginner"})

    assert planner.get_settings().default_fitness == FitnessLevel.BEGINNER


def test_htmx_tick_returns_the_updated_week_fragment(client: FlaskClient, planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    training = planner.get_training_schedule(plan.id)
    assert training is not None
    week = training.weeks[0]

    response = client.post(
        f"/plans/{plan.id}/sessions/{week.sessions[0].id}/tick",
        data={"ticked": "on"},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    assert f'id="week-card-{week.id}"'.encode() in response.data
    assert b"1/5" in response.data
    assert b"<html" not in response.data
    for oob in ["training-progress", "nav-training-status", f"week-dot-{week.id}"]:
        assert f'id="{oob}"'.encode() in response.data
    assert response.data.count(b'hx-swap-oob="true"') == 3


def test_week_edit_form_saves_sessions_and_returns_edited_week(
    client: FlaskClient, planner: Planner
) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    training = planner.get_training_schedule(plan.id)
    assert training is not None
    week = training.weeks[0]

    form = client.get(f"/plans/{plan.id}/weeks/{week.id}/edit", headers={"HX-Request": "true"})
    assert form.status_code == 200
    assert b"<form" in form.data

    response = client.post(
        f"/plans/{plan.id}/weeks/{week.id}",
        data={
            "rows": "3",
            "id-0": str(week.sessions[0].id), "type-0": "strength",
            "type-1": "cardio", "minutes-1": "40", "note-1": "Hills",
            "id-2": str(week.sessions[1].id), "type-2": "cardio", "minutes-2": "45", "remove-2": "on",
        },
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    assert b"Edited" in response.data
    updated = planner.get_training_schedule(plan.id)
    assert updated is not None
    assert [(s.type.value, s.minutes, s.note) for s in updated.weeks[0].sessions] == [
        ("strength", None, None),
        ("cardio", 40, "Hills"),
    ]


def test_regenerate_form_restarts_from_the_given_week(client: FlaskClient, planner: Planner) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    response = client.post(
        f"/plans/{plan.id}/training/regenerate", data={"week_number": "9", "fitness": "beginner"}
    )

    assert response.status_code == 302
    training = planner.get_training_schedule(plan.id)
    assert training is not None
    assert [s.minutes for s in training.weeks[8].sessions] == [None, 30, 30]


def test_plan_page_shows_overlapping_hike_as_a_long_hike_session(
    client: FlaskClient, planner: Planner
) -> None:
    from core import FitnessLevel

    planner.set_default_fitness(FitnessLevel.BEGINNER)  # overlap adds a session without an id
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    response = client.get(f"/plans/{kili.id}/training")

    assert response.status_code == 200
    assert b"Ben Nevis" in response.data


def test_altitude_checklist_renders_for_high_altitude_summits_and_ticks_via_htmx(
    client: FlaskClient, planner: Planner
) -> None:
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    munro = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    assert b"Altitude reminders" in client.get(f"/plans/{kili.id}/altitude").data
    assert client.get(f"/plans/{munro.id}/altitude").status_code == 404
    checklist = planner.altitude_checklist(kili.id)
    assert checklist is not None

    response = client.post(
        f"/plans/{kili.id}/altitude/{checklist.items[0].key}",
        data={"ticked": "on"},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    assert b'id="altitude"' in response.data
    assert f"1/{checklist.total} done".encode() in response.data
    assert b'id="nav-altitude-status" hx-swap-oob="true"' in response.data


def test_plan_page_labels_history_weeks_outside_the_schedule() -> None:
    planner = Planner.in_memory(today=lambda: date(2027, 6, 1))
    client = create_app(planner).test_client()
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    page = client.get(f"/plans/{plan.id}/training").data

    assert b"Earlier week" in page
    assert b"Week 8" in page


def test_home_page_renders_with_no_plans(client: FlaskClient) -> None:
    page = client.get("/")

    assert page.status_code == 200
    assert b"Summit board" in page.data
    assert b"No hikes planned yet" in page.data


def test_home_page_renders_logged_hikes_in_the_logbook() -> None:
    planner = Planner.in_memory(today=lambda: date(2026, 12, 1))
    client = create_app(planner).test_client()
    plan = planner.create_plan("Tour du Mont Blanc", PlanType.THRU_HIKE, date(2025, 5, 3))
    hike = planner.log_hike(None, PlanType.THRU_HIKE, [TIMED], None, plan_id=plan.id)

    page = client.get("/").data

    assert b"Ben Lomond by the Ptarmigan" in page
    assert f'href="/logged/{hike.id}"'.encode() in page
    assert b"trained" in page
    assert b"1h 00m" in page  # moving time
    assert b"No hikes planned yet" in page


def test_home_page_nudges_to_log_completed_plans() -> None:
    planner = Planner.in_memory(today=lambda: date(2026, 12, 1))
    client = create_app(planner).test_client()
    plan = planner.create_plan("Ben Lawers", PlanType.MUNRO, date(2026, 5, 2))

    page = client.get("/").data

    assert b"Ben Lawers" in page
    assert f'href="/plans/{plan.id}#log"'.encode() in page


def test_home_page_renders_upcoming_plans_as_next_up() -> None:
    planner = Planner.in_memory(today=lambda: date(2027, 5, 1))
    client = create_app(planner).test_client()
    planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))

    page = client.get("/").data

    assert b"Kilimanjaro" in page and b"Ben Nevis" in page
    assert b"42" in page  # Ben Nevis, the nearest, in 42 days
    assert b"Hikes appear here once you log them" in page


def test_every_plan_section_renders(client: FlaskClient, planner: Planner) -> None:
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    munro = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.add_manual_stage(munro.id, distance_km=17, ascent_m=1350)

    for plan in (kili, munro):
        for section in ("", "/route", "/training"):
            assert client.get(f"/plans/{plan.id}{section}").status_code == 200, (plan, section)
    assert client.get(f"/plans/{kili.id}/altitude").status_code == 200
    assert b"Set up training" in client.get(f"/plans/{munro.id}").data


def test_post_routes_redirect_to_the_section_they_change(
    client: FlaskClient, planner: Planner
) -> None:
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    base = f"/plans/{plan.id}"

    def location(url: str, data: dict[str, str]) -> str:
        response = client.post(url, data=data)
        assert response.status_code == 302, url
        return response.headers["Location"]

    assert location(f"{base}/stages", {"distance_km": "5", "ascent_m": "100"}) == f"{base}/route"
    assert location(f"{base}/training", {"enabled": "on"}) == f"{base}/training"
    assert location(f"{base}/training/regenerate", {"week_number": "1"}) == f"{base}/training"
    edit = {"name": "Ben Nevis", "type": "munro", "start_date": "2027-06-12"}
    assert location(f"{base}/edit", edit) == base
    assert location("/settings", {"default_pace_factor": "1"}) == "/"
    assert location(f"{base}/delete", {}) == "/"


def test_stage_inputs_hold_large_values_without_thousands_separators(
    client: FlaskClient, planner: Planner
) -> None:
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.add_manual_stage(plan.id, distance_km=6, ascent_m=1200)

    page = client.get(f"/plans/{plan.id}/route").data

    assert b'value="1200"' in page


def test_a_completed_plan_page_says_completed() -> None:
    planner = Planner.in_memory(today=lambda: date(2026, 12, 1))
    client = create_app(planner).test_client()
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2026, 8, 22))

    assert b"Completed" in client.get(f"/plans/{plan.id}").data


def test_logging_a_hike_via_form_redirects_to_its_page(
    client: FlaskClient, planner: Planner
) -> None:
    response = client.post(
        "/logged",
        data={
            "name": "",
            "type": "munro",
            "start_date": "",
            "gpx": [(BytesIO(TIMED), "hike.gpx")],
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 302
    [entry] = planner.logbook()
    assert response.headers["Location"] == f"/logged/{entry.id}"
    page = client.get(f"/logged/{entry.id}").data
    assert b"Ben Lomond by the Ptarmigan" in page
    assert b'id="elevation-chart"' in page
    assert b"1h 30m" in page  # elapsed time


def test_logging_a_hike_without_a_date_shows_why(client: FlaskClient) -> None:
    response = client.post(
        "/logged",
        data={"name": "Ben Lomond", "type": "munro", "gpx": (BytesIO(UNTIMED), "hike.gpx")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert b"date" in response.data


def test_logged_hike_page_edits_replaces_and_deletes(
    client: FlaskClient, planner: Planner
) -> None:
    hike = planner.log_hike("Ben Lomond", PlanType.MUNRO, [UNTIMED], date(2019, 8, 1))
    base = f"/logged/{hike.id}"

    edit = {"name": "Ben Lomond", "type": "wild_camping", "start_date": "2019-08-02"}
    assert client.post(f"{base}/edit", data=edit).headers["Location"] == base
    assert planner.get_logged_hike(hike.id).type == PlanType.WILD_CAMPING
    response = client.post(
        f"{base}/gpx",
        data={"gpx": (BytesIO(TIMED), "hike.gpx")},
        content_type="multipart/form-data",
    )
    assert response.headers["Location"] == base
    assert planner.get_logged_hike(hike.id).stages[0].ascent_m == 400
    assert client.post(f"{base}/delete").headers["Location"] == "/"
    assert client.get(base).status_code == 404


def test_plan_page_offers_log_this_hike_then_links_to_the_logged_hike() -> None:
    planner = Planner.in_memory(today=lambda: date(2025, 5, 3))
    client = create_app(planner).test_client()
    plan = planner.create_plan("Ben Lomond", PlanType.MUNRO, date(2025, 5, 3))

    page = client.get(f"/plans/{plan.id}").data
    assert b"Log this hike" in page
    assert f'name="plan_id" value="{plan.id}"'.encode() in page

    response = client.post(
        "/logged",
        data={
            "name": "Ben Lomond",
            "type": "munro",
            "plan_id": str(plan.id),
            "gpx": (BytesIO(TIMED), "hike.gpx"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302

    page = client.get(f"/plans/{plan.id}").data
    assert b"Log this hike" not in page
    assert response.headers["Location"].encode() in page


def test_logging_several_gpx_files_makes_one_multi_day_hike(
    client: FlaskClient, planner: Planner
) -> None:
    files = [(BytesIO((FIXTURES / n).read_bytes()), n) for n in ("day_two.gpx", "day_one.gpx")]

    response = client.post(
        "/logged",
        data={"name": "Glen Affric", "type": "wild_camping", "gpx": files},
        content_type="multipart/form-data",
    )

    assert response.status_code == 302
    [entry] = planner.logbook()
    assert (entry.start_date, entry.days) == (date(2025, 7, 10), 2)
