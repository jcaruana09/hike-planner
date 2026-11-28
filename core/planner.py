"""The planner service: the single public interface to hike-planner's domain logic."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core.models import Base, Plan, PlanType, Settings, Stage
from core.naismith import naismith_hours


class PlanNotFound(LookupError):
    pass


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

    # --- Stages ----------------------------------------------------------

    def add_manual_stage(self, plan_id: int, distance_km: float, ascent_m: float) -> None:
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            plan.stages.append(
                Stage(position=len(plan.stages), distance_km=distance_km, ascent_m=ascent_m)
            )

    # --- Internals -------------------------------------------------------

    def _detail(self, plan: Plan, settings: Settings) -> PlanDetail:
        pace = settings.default_pace_factor
        stages = [
            StageView(
                id=st.id,
                number=i,
                distance_km=st.distance_km,
                ascent_m=st.ascent_m,
                time_hours=naismith_hours(st.distance_km, st.ascent_m, pace),
            )
            for i, st in enumerate(plan.stages, 1)
        ]
        totals = Totals(
            distance_km=sum(st.distance_km for st in stages),
            ascent_m=sum(st.ascent_m for st in stages),
            time_hours=sum(st.time_hours for st in stages),
            days=len(stages),
        )
        return PlanDetail(plan.id, plan.name, plan.type, plan.start_date, stages, totals)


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


def _summary(plan: Plan) -> PlanSummary:
    return PlanSummary(plan.id, plan.name, plan.type, plan.start_date)
