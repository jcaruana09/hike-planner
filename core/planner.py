"""The planner service: the single public interface to hike-planner's domain logic."""

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core.altitude import ALTITUDE_DISCLAIMER, ALTITUDE_KEYS, ALTITUDE_REMINDERS
from core.gpx import GpxRoute, parse_gpx
from core.models import (
    DEFAULT_TRAINING_WEEKS,
    TRAINING_ON_BY_DEFAULT,
    AltitudeTick,
    Base,
    Plan,
    PlanType,
    Settings,
    Stage,
    TrainingSession,
    TrainingWeek,
)
from core.training import (
    DISCLAIMER,
    FitnessLevel,
    SessionEdit,
    SessionType,
    WeekSpec,
    generate_weeks,
)
from core.naismith import naismith_hours


class PlanNotFound(LookupError):
    pass


class StageNotFound(LookupError):
    pass


class SessionNotFound(LookupError):
    pass


class WeekNotFound(LookupError):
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
    default_fitness: FitnessLevel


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


@dataclass(frozen=True)
class SessionView:
    id: int | None
    """None for a session that only exists because another hike falls in this week."""
    type: SessionType
    minutes: int | None
    hours: float | None
    pack_kg: float | None
    note: str | None
    ticked: bool
    linked_plan: PlanSummary | None = None
    """Another of the user's hikes that this long-hike session stands for."""


@dataclass(frozen=True)
class WeekView:
    id: int
    number: int
    starts_on: date
    ends_on: date
    kind: str
    edited: bool
    sessions: list[SessionView]
    completed: int
    total: int


@dataclass(frozen=True)
class TrainingScheduleView:
    length_weeks: int
    length_override: int | None
    fitness: FitnessLevel
    fitness_override: FitnessLevel | None
    weeks: list[WeekView]
    completed: int
    total: int
    disclaimer: str


@dataclass(frozen=True)
class ChecklistItem:
    key: str
    text: str
    ticked: bool


@dataclass(frozen=True)
class AltitudeChecklist:
    items: list[ChecklistItem]
    completed: int
    total: int
    disclaimer: str


@dataclass(frozen=True)
class OtherHike:
    plan: PlanSummary
    done: bool


class Planner:
    def __init__(self, engine: Engine, today: Callable[[], date] = date.today) -> None:
        """`today` is the clock used to tell past training weeks from future ones."""
        Base.metadata.create_all(engine)
        self._sessions = sessionmaker(engine, expire_on_commit=False)
        self._today = today

    @classmethod
    def in_memory(cls, today: Callable[[], date] = date.today) -> "Planner":
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        return cls(engine, today)

    @classmethod
    def from_url(cls, url: str, today: Callable[[], date] = date.today) -> "Planner":
        return cls(create_engine(url), today)

    # --- Settings --------------------------------------------------------

    def get_settings(self) -> SettingsView:
        with self._sessions.begin() as s:
            settings = _settings(s)
            return SettingsView(settings.default_pace_factor, settings.default_fitness)

    def set_default_pace_factor(self, pace_factor: float) -> None:
        if pace_factor <= 0:
            raise ValueError("pace factor must be positive")
        with self._sessions.begin() as s:
            _settings(s).default_pace_factor = pace_factor

    def set_default_fitness(self, fitness: FitnessLevel) -> None:
        with self._sessions.begin() as s:
            _settings(s).default_fitness = fitness
            for plan in s.scalars(select(Plan).where(Plan.fitness_override.is_(None))):
                _sync_training(plan, fitness, self._today())

    # --- Plans -----------------------------------------------------------

    def create_plan(self, name: str, type: PlanType, start_date: date) -> PlanSummary:
        with self._sessions.begin() as s:
            plan = Plan(
                name=name,
                type=type,
                start_date=start_date,
                training_enabled=type in TRAINING_ON_BY_DEFAULT,
            )
            s.add(plan)
            _sync_training(plan, _fitness(s, plan), self._today())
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
            _sync_training(plan, _fitness(s, plan), self._today())

    def set_plan_pace_factor(self, plan_id: int, pace_factor: float | None) -> None:
        """Override the pace factor for one plan; None falls back to the personal default."""
        if pace_factor is not None and pace_factor <= 0:
            raise ValueError("pace factor must be positive")
        with self._sessions.begin() as s:
            _load_plan(s, plan_id).pace_factor_override = pace_factor

    def delete_plan(self, plan_id: int) -> None:
        with self._sessions.begin() as s:
            s.delete(_load_plan(s, plan_id))

    # --- Training ----------------------------------------------------------

    def get_training_schedule(self, plan_id: int) -> TrainingScheduleView | None:
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            if not plan.training_enabled:
                return None
            hikes = self._other_hikes(s, plan)
            weeks = [_week_view(w, n, hikes) for n, w in enumerate(plan.weeks, 1)]
            return TrainingScheduleView(
                length_weeks=_training_length(plan),
                length_override=plan.training_weeks_override,
                fitness=_fitness(s, plan),
                fitness_override=plan.fitness_override,
                weeks=weeks,
                completed=sum(w.completed for w in weeks),
                total=sum(w.total for w in weeks),
                disclaimer=DISCLAIMER,
            )

    def get_week(self, week_id: int) -> WeekView:
        with self._sessions() as s:
            week = _load_week(s, week_id)
            return self._single_week_view(s, week)

    def update_week(self, week_id: int, sessions: list[SessionEdit]) -> WeekView:
        """Replace one week's sessions and mark it edited. Sessions passed with an id keep
        their tick; sessions left out are removed."""
        with self._sessions.begin() as s:
            week = _load_week(s, week_id)
            existing = {x.id: x for x in week.sessions}
            kept: list[TrainingSession] = []
            for position, edit in enumerate(sessions):
                session = existing.get(edit.id) if edit.id is not None else None
                if session is None:
                    session = TrainingSession(ticked=False)
                session.position = position
                session.type = edit.type
                session.minutes = edit.minutes
                session.hours = edit.hours
                session.pack_kg = edit.pack_kg
                session.note = edit.note or None
                kept.append(session)
            week.sessions = kept
            week.edited = True
            s.flush()
            return self._single_week_view(s, week)

    def regenerate_from(
        self, plan_id: int, week_number: int, fitness: FitnessLevel | None = None
    ) -> None:
        """Restart progression at week N (1-based), e.g. after illness or a break.

        From week N on, every week that isn't history (started, ticked or edited) is
        rebuilt, in order, as a fresh plan of that many weeks starting from the given
        fitness level (default: the plan's). History weeks and weeks before N are untouched.
        """
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            if not 1 <= week_number <= len(plan.weeks):
                raise ValueError(f"week must be between 1 and {len(plan.weeks)}")
            today = self._today()
            replaceable = [
                w for w in plan.weeks[week_number - 1 :] if not _is_history(w, today)
            ]
            specs = generate_weeks(len(replaceable), fitness or _fitness(s, plan))
            for week, spec in zip(replaceable, specs):
                _fill_week(week, spec)

    def tick_session(self, session_id: int, ticked: bool) -> WeekView:
        """Tick or untick a training session; returns its updated week."""
        with self._sessions.begin() as s:
            session = _load_session(s, session_id)
            session.ticked = ticked
            week = session.week
            return self._single_week_view(s, week)

    def set_training_enabled(self, plan_id: int, enabled: bool) -> None:
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            plan.training_enabled = enabled
            _sync_training(plan, _fitness(s, plan), self._today())

    def set_training_length(self, plan_id: int, weeks: int | None) -> None:
        """Override the number of training weeks; None uses the plan type's default."""
        if weeks is not None and not 1 <= weeks <= 52:
            raise ValueError("training length must be between 1 and 52 weeks")
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            plan.training_weeks_override = weeks
            _sync_training(plan, _fitness(s, plan), self._today())

    def set_plan_fitness(self, plan_id: int, fitness: FitnessLevel | None) -> None:
        """Override starting fitness for one plan; None uses the personal default."""
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            plan.fitness_override = fitness
            _sync_training(plan, _fitness(s, plan), self._today())

    def _single_week_view(self, s: Session, week: TrainingWeek) -> WeekView:
        number = week.plan.weeks.index(week) + 1
        return _week_view(week, number, self._other_hikes(s, week.plan))

    def _other_hikes(self, s: Session, plan: Plan) -> list[OtherHike]:
        """The user's other hikes that start inside this plan's training weeks."""
        if not plan.weeks:
            return []
        window_start = plan.weeks[0].starts_on
        window_end = plan.weeks[-1].starts_on + timedelta(days=6)
        others = s.scalars(
            select(Plan)
            .where(Plan.id != plan.id, Plan.start_date.between(window_start, window_end))
            .order_by(Plan.start_date, Plan.id)
        )
        today = self._today()
        return [
            OtherHike(_summary(o), done=_last_day(o) < today) for o in others
        ]

    # --- Altitude reminders --------------------------------------------------

    def altitude_checklist(self, plan_id: int) -> AltitudeChecklist | None:
        """The altitude reminders checklist; only expedition plans have one."""
        with self._sessions() as s:
            plan = _load_plan(s, plan_id)
            if plan.type != PlanType.EXPEDITION:
                return None
            ticked = {t.item_key for t in plan.altitude_ticks}
            items = [ChecklistItem(k, text, k in ticked) for k, text in ALTITUDE_REMINDERS]
            return AltitudeChecklist(
                items=items,
                completed=sum(i.ticked for i in items),
                total=len(items),
                disclaimer=ALTITUDE_DISCLAIMER,
            )

    def tick_altitude_item(self, plan_id: int, key: str, ticked: bool) -> None:
        if key not in ALTITUDE_KEYS:
            raise ValueError(f"unknown altitude reminder: {key}")
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            existing = next((t for t in plan.altitude_ticks if t.item_key == key), None)
            if ticked and existing is None:
                plan.altitude_ticks.append(AltitudeTick(item_key=key))
            elif not ticked and existing is not None:
                plan.altitude_ticks.remove(existing)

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
        settings = Settings(id=1, default_pace_factor=1.0, default_fitness=FitnessLevel.REGULAR)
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


def _training_length(plan: Plan) -> int:
    if plan.training_weeks_override is not None:
        return plan.training_weeks_override
    return DEFAULT_TRAINING_WEEKS[plan.type]


def _load_week(s: Session, week_id: int) -> TrainingWeek:
    week = s.get(TrainingWeek, week_id)
    if week is None:
        raise WeekNotFound(week_id)
    return week


def _load_session(s: Session, session_id: int) -> TrainingSession:
    session = s.get(TrainingSession, session_id)
    if session is None:
        raise SessionNotFound(session_id)
    return session


def _last_day(plan: Plan) -> date:
    return plan.start_date + timedelta(days=max(1, len(plan.stages)) - 1)


def _week_view(week: TrainingWeek, number: int, other_hikes: list[OtherHike]) -> WeekView:
    ends_on = week.starts_on + timedelta(days=6)
    sessions = [
        SessionView(
            id=x.id,
            type=x.type,
            minutes=x.minutes,
            hours=x.hours,
            pack_kg=x.pack_kg,
            note=x.note,
            ticked=x.ticked,
        )
        for x in week.sessions
    ]
    for hike in other_hikes:
        if not week.starts_on <= hike.plan.start_date <= ends_on:
            continue
        slot = next(
            (
                i
                for i, x in enumerate(sessions)
                if x.type == SessionType.LONG_HIKE and x.linked_plan is None
            ),
            None,
        )
        if slot is None:
            sessions.append(
                SessionView(
                    id=None,
                    type=SessionType.LONG_HIKE,
                    minutes=None,
                    hours=None,
                    pack_kg=None,
                    note=None,
                    ticked=hike.done,
                    linked_plan=hike.plan,
                )
            )
        else:
            x = sessions[slot]
            sessions[slot] = replace(x, ticked=x.ticked or hike.done, linked_plan=hike.plan)
    return WeekView(
        id=week.id,
        number=number,
        starts_on=week.starts_on,
        ends_on=ends_on,
        kind=week.kind,
        edited=week.edited,
        sessions=sessions,
        completed=sum(x.ticked for x in sessions),
        total=len(sessions),
    )


def _fitness(s: Session, plan: Plan) -> FitnessLevel:
    if plan.fitness_override is not None:
        return plan.fitness_override
    return _settings(s).default_fitness


def _sync_training(plan: Plan, fitness: FitnessLevel, today: date) -> None:
    """Bring a plan's stored training weeks in line with its settings, keeping history.

    Weeks that have started, weeks with any ticks and edited weeks stay exactly as they
    are. The remaining (future, untouched) weeks are regenerated so the plan counts back
    from the hike start date over its current length. Once a plan has weeks, none are
    added in the past, and a slot already covered by a kept week is skipped. A plan
    with no weeks yet gets its full schedule, even if some of it has already started.
    """
    if not plan.training_enabled:
        plan.weeks.clear()
        return

    fresh = not plan.weeks
    # An edited week that would now fall on or after the hike has nothing left to train
    # for; weeks that have started or have ticks are always kept.
    kept = [
        w
        for w in plan.weeks
        if _is_done_or_started(w, today) or (w.edited and w.starts_on < plan.start_date)
    ]
    plan.weeks = kept

    length = _training_length(plan)
    first_week = plan.start_date - timedelta(weeks=length)
    for i, spec in enumerate(generate_weeks(length, fitness)):
        starts_on = first_week + timedelta(weeks=i)
        if starts_on <= today and not fresh:
            continue
        if any(abs((w.starts_on - starts_on).days) < 7 for w in kept):
            continue
        week = TrainingWeek(starts_on=starts_on)
        _fill_week(week, spec)
        plan.weeks.append(week)
    plan.weeks.sort(key=lambda w: w.starts_on)


def _is_history(week: TrainingWeek, today: date) -> bool:
    """A week regeneration must not overwrite: started, ticked or edited."""
    return _is_done_or_started(week, today) or week.edited


def _is_done_or_started(week: TrainingWeek, today: date) -> bool:
    return week.starts_on <= today or any(x.ticked for x in week.sessions)


def _fill_week(week: TrainingWeek, spec: WeekSpec) -> None:
    """Replace a week's sessions with freshly generated ones."""
    week.kind = spec.kind
    week.sessions = [
        TrainingSession(
            position=p,
            type=x.type,
            minutes=x.minutes,
            hours=x.hours,
            pack_kg=x.pack_kg,
            ticked=False,
        )
        for p, x in enumerate(spec.sessions)
    ]


def _renumber(stages: list[Stage]) -> None:
    for position, stage in enumerate(stages):
        stage.position = position


def _summary(plan: Plan) -> PlanSummary:
    return PlanSummary(plan.id, plan.name, plan.type, plan.start_date)
