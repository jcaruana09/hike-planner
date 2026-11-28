"""The planner service: the single public interface to hike-planner's domain logic."""

import json
from dataclasses import dataclass
from datetime import date

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core.gpx import GpxRoute, parse_gpx
from core.models import Base, Plan, PlanType, Settings, Stage
from core.naismith import naismith_hours


class PlanNotFound(LookupError):
    pass


class StageNotFound(LookupError):
    pass


NO_ELEVATION_WARNING = "This GPX file has no elevation data. Enter the stage's ascent manually."


@dataclass(frozen=True)
class PlanSummary:
    id: int
    name: str
    type: PlanType
    start_date: date


@dataclass(frozen=True)
class SettingsView:
    default_pace_factor: float


@dataclass(frozen=True)
class StageView:
    id: int
    number: int
    distance_km: float
    ascent_m: float
    time_hours: float
    source: str
    warning: str | None
    has_elevation_profile: bool


@dataclass(frozen=True)
class ProfileSegment:
    stage_number: int
    points: list[tuple[float, float]]
    """(km from the start of the plan, elevation m)."""


@dataclass(frozen=True)
class Totals:
    distance_km: float
    ascent_m: float
    time_hours: float
    days: int


@dataclass(frozen=True)
class PlanDetail:
    id: int
    name: str
    type: PlanType
    start_date: date
    pace_factor: float
    pace_factor_override: float | None
    stages: list[StageView]
    totals: Totals


class Planner:
    def __init__(self, engine: Engine) -> None:
        Base.metadata.create_all(engine)
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @classmethod
    def in_memory(cls) -> "Planner":
        return cls(
            create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
        )

    @classmethod
    def from_url(cls, url: str) -> "Planner":
        return cls(create_engine(url))

    # --- Settings --------------------------------------------------------

    def get_settings(self) -> SettingsView:
        with self._sessions.begin() as s:
            return SettingsView(_settings(s).default_pace_factor)

    def set_default_pace_factor(self, pace_factor: float) -> None:
        if pace_factor <= 0:
            raise ValueError("pace factor must be positive")
        with self._sessions.begin() as s:
            _settings(s).default_pace_factor = pace_factor

    # --- Plans -----------------------------------------------------------

    def create_plan(self, name: str, type: PlanType, start_date: date) -> PlanSummary:
        with self._sessions.begin() as s:
            plan = Plan(name=name, type=type, start_date=start_date)
            s.add(plan)
            s.flush()
            return _summary(plan)

    def list_plans(self) -> list[PlanSummary]:
        with self._sessions() as s:
            plans = s.scalars(select(Plan).order_by(Plan.start_date, Plan.id))
            return [_summary(p) for p in plans]

    def get_plan(self, plan_id: int) -> PlanDetail:
        with self._sessions.begin() as s:
            return self._detail(_load_plan(s, plan_id), _settings(s))

    def update_plan(self, plan_id: int, name: str, type: PlanType, start_date: date) -> None:
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            plan.name, plan.type, plan.start_date = name, type, start_date

    def set_plan_pace_factor(self, plan_id: int, pace_factor: float | None) -> None:
        """Override the pace factor for one plan; None falls back to the personal default."""
        if pace_factor is not None and pace_factor <= 0:
            raise ValueError("pace factor must be positive")
        with self._sessions.begin() as s:
            _load_plan(s, plan_id).pace_factor_override = pace_factor

    def delete_plan(self, plan_id: int) -> None:
        with self._sessions.begin() as s:
            s.delete(_load_plan(s, plan_id))

    # --- Stages ----------------------------------------------------------

    def add_manual_stage(self, plan_id: int, distance_km: float, ascent_m: float) -> None:
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            plan.stages.append(
                Stage(position=len(plan.stages), distance_km=distance_km, ascent_m=ascent_m)
            )

    def add_gpx_stage(self, plan_id: int, gpx: bytes) -> StageView:
        route = parse_gpx(gpx)
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            stage = Stage(position=len(plan.stages), distance_km=0.0, ascent_m=0.0)
            _apply_route(stage, route)
            plan.stages.append(stage)
            s.flush()
            return next(v for v in self._detail(plan, _settings(s)).stages if v.id == stage.id)

    def replace_stage_gpx(self, stage_id: int, gpx: bytes) -> None:
        route = parse_gpx(gpx)
        with self._sessions.begin() as s:
            _apply_route(_load_stage(s, stage_id), route)

    def set_stage_ascent(self, stage_id: int, ascent_m: float) -> None:
        """Enter ascent by hand, e.g. for a GPX stage whose file had no elevation data."""
        with self._sessions.begin() as s:
            stage = _load_stage(s, stage_id)
            stage.ascent_m = ascent_m
            stage.elevation_missing = False

    def update_manual_stage(self, stage_id: int, distance_km: float, ascent_m: float) -> None:
        with self._sessions.begin() as s:
            stage = _load_stage(s, stage_id)
            stage.distance_km, stage.ascent_m = distance_km, ascent_m

    def move_stage(self, stage_id: int, to_number: int) -> None:
        """Move a stage to a 1-based position within its plan; others shift to make room."""
        with self._sessions.begin() as s:
            stage = _load_stage(s, stage_id)
            stages = list(stage.plan.stages)
            stages.remove(stage)
            stages.insert(max(0, min(to_number - 1, len(stages))), stage)
            _renumber(stages)

    def delete_stage(self, stage_id: int) -> None:
        with self._sessions.begin() as s:
            stage = _load_stage(s, stage_id)
            plan = stage.plan
            plan.stages.remove(stage)
            _renumber(plan.stages)

    def elevation_profile(self, plan_id: int) -> list[ProfileSegment]:
        """Elevation of each GPX stage against cumulative plan distance.

        Stages without elevation data (manual or elevation-less GPX) are left out,
        but their distance still advances the x-axis so later stages line up with totals.
        """
        with self._sessions() as s:
            plan = _load_plan(s, plan_id)
            segments = []
            offset_km = 0.0
            for number, stage in enumerate(plan.stages, 1):
                if stage.profile_json is not None:
                    points = [(offset_km + km, ele) for km, ele in json.loads(stage.profile_json)]
                    segments.append(ProfileSegment(number, points))
                offset_km += stage.distance_km
            return segments

    # --- Internals -------------------------------------------------------

    def _detail(self, plan: Plan, settings: Settings) -> PlanDetail:
        pace = (
            plan.pace_factor_override
            if plan.pace_factor_override is not None
            else settings.default_pace_factor
        )
        stages = [
            StageView(
                id=st.id,
                number=i,
                distance_km=st.distance_km,
                ascent_m=st.ascent_m,
                time_hours=naismith_hours(st.distance_km, st.ascent_m, pace),
                source=st.source,
                warning=NO_ELEVATION_WARNING if st.elevation_missing else None,
                has_elevation_profile=st.profile_json is not None,
            )
            for i, st in enumerate(plan.stages, 1)
        ]
        totals = Totals(
            distance_km=sum(st.distance_km for st in stages),
            ascent_m=sum(st.ascent_m for st in stages),
            time_hours=sum(st.time_hours for st in stages),
            days=len(stages),
        )
        return PlanDetail(
            id=plan.id,
            name=plan.name,
            type=plan.type,
            start_date=plan.start_date,
            pace_factor=pace,
            pace_factor_override=plan.pace_factor_override,
            stages=stages,
            totals=totals,
        )


def _settings(s: Session) -> Settings:
    settings = s.get(Settings, 1)
    if settings is None:
        settings = Settings(id=1, default_pace_factor=1.0)
        s.add(settings)
    return settings


def _load_plan(s: Session, plan_id: int) -> Plan:
    plan = s.get(Plan, plan_id)
    if plan is None:
        raise PlanNotFound(plan_id)
    return plan


def _load_stage(s: Session, stage_id: int) -> Stage:
    stage = s.get(Stage, stage_id)
    if stage is None:
        raise StageNotFound(stage_id)
    return stage


def _apply_route(stage: Stage, route: GpxRoute) -> None:
    stage.source = "gpx"
    stage.distance_km = route.distance_km
    stage.ascent_m = route.ascent_m if route.ascent_m is not None else 0.0
    stage.elevation_missing = route.ascent_m is None
    stage.profile_json = json.dumps(route.profile) if route.profile else None


def _renumber(stages: list[Stage]) -> None:
    for position, stage in enumerate(stages):
        stage.position = position


def _summary(plan: Plan) -> PlanSummary:
    return PlanSummary(plan.id, plan.name, plan.type, plan.start_date)
