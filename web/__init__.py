"""Thin Flask layer over core.Planner. No domain rules live here."""

from datetime import date
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from core import PlanType, Planner
from core.planner import PlanNotFound


def format_hours(hours: float) -> str:
    total_minutes = round(hours * 60)
    return f"{total_minutes // 60}h {total_minutes % 60:02d}m"


def format_number(value: float) -> str:
    return f"{value:,.1f}".rstrip("0").rstrip(".")


def create_app(planner: Planner | None = None) -> Flask:
    app = Flask(__name__)
    if planner is None:
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
        planner = Planner.from_url(f"sqlite:///{Path(app.instance_path) / 'hike-planner.sqlite3'}")

    app.jinja_env.filters["hours"] = format_hours
    app.jinja_env.filters["num"] = format_number
    app.jinja_env.globals["plan_types"] = list(PlanType)

    @app.errorhandler(PlanNotFound)
    def plan_not_found(_: PlanNotFound) -> tuple[str, int]:
        return render_template("not_found.html"), 404

    @app.get("/")
    def plan_list() -> str:
        return render_template(
            "plan_list.html", plans=planner.list_plans(), settings=planner.get_settings()
        )

    @app.post("/plans")
    def create_plan() -> Response:
        form = request.form
        try:
            plan = planner.create_plan(
                form["name"].strip() or abort(400),
                PlanType(form["type"]),
                date.fromisoformat(form["start_date"]),
            )
        except ValueError:
            abort(400)
        return redirect(url_for("plan_page", plan_id=plan.id))

    @app.get("/plans/<int:plan_id>")
    def plan_page(plan_id: int) -> str:
        return render_template("plan.html", plan=planner.get_plan(plan_id))

    @app.post("/plans/<int:plan_id>/stages")
    def add_stage(plan_id: int) -> Response:
        try:
            distance = float(request.form["distance_km"])
            ascent = float(request.form["ascent_m"])
        except ValueError:
            abort(400)
        planner.add_manual_stage(plan_id, distance_km=distance, ascent_m=ascent)
        return redirect(url_for("plan_page", plan_id=plan_id))

    @app.post("/settings")
    def update_settings() -> Response:
        try:
            planner.set_default_pace_factor(float(request.form["default_pace_factor"]))
        except ValueError:
            abort(400)
        return redirect(request.referrer or url_for("plan_list"))

    return app
