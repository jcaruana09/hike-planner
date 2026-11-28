"""Thin Flask layer over core.Planner. No domain rules live here."""

from datetime import date
from pathlib import Path
from typing import NoReturn

from flask import Flask, abort, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from core import (
    FitnessLevel,
    InvalidGpx,
    PlanNotFound,
    PlanType,
    Planner,
    SessionEdit,
    SessionType,
)
from core.planner import SessionNotFound, StageNotFound, WeekNotFound, WeekView


def format_hours(hours: float) -> str:
    total_minutes = round(hours * 60)
    return f"{total_minutes // 60}h {total_minutes % 60:02d}m"


def format_number(value: float) -> str:
    return f"{value:,.1f}".rstrip("0").rstrip(".")


def _bad_request() -> NoReturn:
    abort(400)


def _plan_fields() -> tuple[str, PlanType, date]:
    form = request.form
    try:
        name = form["name"].strip()
        plan_type = PlanType(form["type"])
        start_date = date.fromisoformat(form["start_date"])
    except (KeyError, ValueError):
        _bad_request()
    if not name:
        _bad_request()
    return name, plan_type, start_date


def _float_field(name: str) -> float:
    try:
        return float(request.form[name])
    except (KeyError, ValueError):
        _bad_request()


def _optional_float_field(name: str) -> float | None:
    raw = request.form.get(name, "").strip()
    return _float_field(name) if raw else None


def _optional_int_field(name: str) -> int | None:
    value = _optional_float_field(name)
    return None if value is None else int(value)


def _optional_fitness_field(name: str) -> FitnessLevel | None:
    raw = request.form.get(name, "").strip()
    try:
        return FitnessLevel(raw) if raw else None
    except ValueError:
        _bad_request()


def _session_edits() -> list[SessionEdit]:
    """Parse the week editor's numbered rows; blank or removed rows are dropped."""
    edits = []
    for i in range(int(_float_field("rows"))):
        raw_type = request.form.get(f"type-{i}", "").strip()
        if not raw_type or request.form.get(f"remove-{i}") == "on":
            continue
        try:
            session_type = SessionType(raw_type)
        except ValueError:
            _bad_request()
        minutes = _optional_int_field(f"minutes-{i}")
        session_id = _optional_int_field(f"id-{i}")
        edits.append(
            SessionEdit(
                type=session_type,
                minutes=minutes,
                hours=_optional_float_field(f"hours-{i}"),
                pack_kg=_optional_float_field(f"pack_kg-{i}"),
                note=request.form.get(f"note-{i}", "").strip() or None,
                id=session_id,
            )
        )
    return edits


def _uploaded_file(name: str) -> bytes:
    upload = request.files.get(name)
    if upload is None or not upload.filename:
        raise InvalidGpx("Choose a GPX file to upload.")
    data: bytes = upload.read()
    return data


def create_app(planner: Planner | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # GPX uploads
    if planner is None:
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
        planner = Planner.from_url(f"sqlite:///{Path(app.instance_path) / 'hike-planner.sqlite3'}")

    app.jinja_env.filters["hours"] = format_hours
    app.jinja_env.filters["num"] = format_number
    app.jinja_env.globals["plan_types"] = list(PlanType)
    app.jinja_env.globals["fitness_levels"] = list(FitnessLevel)

    @app.errorhandler(PlanNotFound)
    @app.errorhandler(StageNotFound)
    @app.errorhandler(SessionNotFound)
    @app.errorhandler(WeekNotFound)
    def not_found(_: LookupError) -> tuple[str, int]:
        return render_template("not_found.html"), 404

    @app.errorhandler(InvalidGpx)
    def invalid_gpx(e: InvalidGpx) -> tuple[str, int]:
        return render_template("bad_request.html", message=str(e)), 400

    @app.errorhandler(ValueError)
    def invalid_value(_: ValueError) -> tuple[str, int]:
        return render_template("bad_request.html"), 400

    def back_to_plan(plan_id: int) -> Response:
        return redirect(url_for("plan_page", plan_id=plan_id))

    # --- Plans -------------------------------------------------------------

    @app.get("/")
    def plan_list() -> str:
        return render_template(
            "plan_list.html", plans=planner.list_plans(), settings=planner.get_settings()
        )

    @app.post("/plans")
    def create_plan() -> Response:
        plan = planner.create_plan(*_plan_fields())
        return back_to_plan(plan.id)

    @app.get("/plans/<int:plan_id>")
    def plan_page(plan_id: int) -> str:
        profile = [
            {"label": f"Day {seg.stage_number}", "data": [{"x": x, "y": y} for x, y in seg.points]}
            for seg in planner.elevation_profile(plan_id)
        ]
        return render_template(
            "plan.html",
            plan=planner.get_plan(plan_id),
            profile=profile,
            training=planner.get_training_schedule(plan_id),
            checklist=planner.altitude_checklist(plan_id),
        )

    @app.post("/plans/<int:plan_id>/edit")
    def edit_plan(plan_id: int) -> Response:
        planner.update_plan(plan_id, *_plan_fields())
        planner.set_plan_pace_factor(plan_id, _optional_float_field("pace_factor_override"))
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/delete")
    def delete_plan(plan_id: int) -> Response:
        planner.delete_plan(plan_id)
        return redirect(url_for("plan_list"))

    # --- Training ----------------------------------------------------------

    @app.post("/plans/<int:plan_id>/training")
    def update_training(plan_id: int) -> Response:
        enabled = request.form.get("enabled") == "on"
        planner.set_training_enabled(plan_id, enabled)
        if enabled:
            planner.set_training_length(plan_id, _optional_int_field("length_override"))
            planner.set_plan_fitness(plan_id, _optional_fitness_field("fitness_override"))
        return redirect(url_for("plan_page", plan_id=plan_id) + "#training")

    def week_fragment(plan_id: int, week: WeekView) -> str:
        """A week card plus the out-of-band overall progress, for HTMX swaps."""
        training = planner.get_training_schedule(plan_id)
        return render_template("_week.html", week=week, plan_id=plan_id) + render_template(
            "_training_progress.html", training=training, oob=True
        )

    @app.post("/plans/<int:plan_id>/sessions/<int:session_id>/tick")
    def tick_session(plan_id: int, session_id: int) -> str:
        week = planner.tick_session(session_id, request.form.get("ticked") == "on")
        return week_fragment(plan_id, week)

    @app.get("/plans/<int:plan_id>/weeks/<int:week_id>")
    def week_card(plan_id: int, week_id: int) -> str:
        return render_template("_week.html", week=planner.get_week(week_id), plan_id=plan_id)

    @app.get("/plans/<int:plan_id>/weeks/<int:week_id>/edit")
    def edit_week_form(plan_id: int, week_id: int) -> str:
        return render_template(
            "_week_edit.html",
            week=planner.get_week(week_id),
            plan_id=plan_id,
            session_types=list(SessionType),
            blank_rows=2,
        )

    @app.post("/plans/<int:plan_id>/weeks/<int:week_id>")
    def save_week(plan_id: int, week_id: int) -> str:
        week = planner.update_week(week_id, _session_edits())
        return week_fragment(plan_id, week)

    @app.post("/plans/<int:plan_id>/training/regenerate")
    def regenerate_training(plan_id: int) -> Response:
        planner.regenerate_from(
            plan_id, int(_float_field("week_number")), _optional_fitness_field("fitness")
        )
        return redirect(url_for("plan_page", plan_id=plan_id) + "#training")

    # --- Altitude reminders ------------------------------------------------

    @app.post("/plans/<int:plan_id>/altitude/<key>")
    def tick_altitude(plan_id: int, key: str) -> str:
        planner.tick_altitude_item(plan_id, key, request.form.get("ticked") == "on")
        return render_template(
            "_altitude.html", checklist=planner.altitude_checklist(plan_id), plan_id=plan_id
        )

    # --- Stages ------------------------------------------------------------

    @app.post("/plans/<int:plan_id>/stages")
    def add_stage(plan_id: int) -> Response:
        planner.add_manual_stage(
            plan_id, distance_km=_float_field("distance_km"), ascent_m=_float_field("ascent_m")
        )
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/stages/gpx")
    def add_gpx_stage(plan_id: int) -> Response:
        planner.add_gpx_stage(plan_id, _uploaded_file("gpx"))
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/stages/<int:stage_id>/gpx")
    def replace_stage_gpx(plan_id: int, stage_id: int) -> Response:
        planner.replace_stage_gpx(stage_id, _uploaded_file("gpx"))
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/stages/<int:stage_id>/ascent")
    def set_stage_ascent(plan_id: int, stage_id: int) -> Response:
        planner.set_stage_ascent(stage_id, _float_field("ascent_m"))
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/stages/<int:stage_id>/edit")
    def edit_stage(plan_id: int, stage_id: int) -> Response:
        planner.update_manual_stage(
            stage_id, distance_km=_float_field("distance_km"), ascent_m=_float_field("ascent_m")
        )
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/stages/<int:stage_id>/move")
    def move_stage(plan_id: int, stage_id: int) -> Response:
        planner.move_stage(stage_id, to_number=int(_float_field("to_number")))
        return back_to_plan(plan_id)

    @app.post("/plans/<int:plan_id>/stages/<int:stage_id>/delete")
    def delete_stage(plan_id: int, stage_id: int) -> Response:
        planner.delete_stage(stage_id)
        return back_to_plan(plan_id)

    # --- Settings ----------------------------------------------------------

    @app.post("/settings")
    def update_settings() -> Response:
        planner.set_default_pace_factor(_float_field("default_pace_factor"))
        fitness = _optional_fitness_field("default_fitness")
        if fitness is not None:
            planner.set_default_fitness(fitness)
        return redirect(url_for("plan_list"))

    return app
