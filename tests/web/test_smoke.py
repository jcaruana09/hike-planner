"""Wiring-only smoke tests. Domain behaviour is tested through the Planner in tests/core."""

from datetime import date

import pytest
from flask.testing import FlaskClient

from core import PlanType, Planner
from web import create_app


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


@pytest.fixture
def client(planner: Planner) -> FlaskClient:
    return create_app(planner).test_client()


def test_plan_list_page_renders(client: FlaskClient, planner: Planner) -> None:
    planner.create_plan("Kilimanjaro", PlanType.EXPEDITION, date(2027, 9, 1))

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
