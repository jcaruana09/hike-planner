"""The planner service: the single public interface to hike-planner's domain logic."""

import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core import schedule
from core.altitude import ALTITUDE_DISCLAIMER, ALTITUDE_KEYS, ALTITUDE_REMINDERS
from core.completion import is_completed, trail_days
from core.gpx import GpxRecording, GpxRoute, parse_gpx, parse_recording
from core.models import (
    TRAINING_ON_BY_DEFAULT,
    AltitudeTick,
    Base,
    LoggedGpxFile,
    LoggedHike,
    LoggedStage,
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


class LoggedHikeNotFound(LookupError):
    pass


class CannotLogHike(ValueError):
    """A hike that can't be logged as given; the message says what to fix."""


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
    days_to_go: int
    """Days until the start date; zero or less once the hike is underway or over."""
    completed: bool
    """A Completed plan: it has a Logged hike, or its last day is before today."""
    logged_hike_id: int | None
    can_log: bool
    """The hike has started and hasn't been logged yet."""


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
    number: int | None
    """The Week number: its Slot's position. None for a History week outside every Slot."""
    earlier: bool
    """An off-grid History week from before the schedule's first Slot."""
    starts_on: date
    ends_on: date
    kind: str
    edited: bool
    current: bool
    """Today falls inside this Week."""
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
class TrainingProgress:
    """How far an Upcoming plan's Training schedule has got."""

    completed: int
    total: int
    length_weeks: int
    starts_on: date
    """The first Week's start date."""
    starts_in_days: int
    """Days until the first Week starts; zero or less once training is underway."""
    next_week: WeekView | None
    """The first Week with an unticked Session, if any."""


@dataclass(frozen=True)
class UpcomingPlan:
    plan: PlanSummary
    totals: Totals
    days_to_go: int
    """Days until the start date; zero or less once the hike is underway."""
    stage_ascents: list[float]
    profile: list[ProfileSegment]
    training: TrainingProgress | None


@dataclass(frozen=True)
class LogbookEntry:
    """One Logged hike in the Logbook."""

    id: int
    """The Logged hike's id."""
    name: str
    type: PlanType
    start_date: date
    distance_km: float
    ascent_m: float
    days: int
    highest_m: float | None
    """The highest GPX elevation; None when the GPX had no elevation."""
    moving_hours: float | None
    """None when the GPX had no timestamps."""
    trained: bool
    """It was logged from a Plan that had a Training schedule."""


@dataclass(frozen=True)
class LoggedHikeSummary:
    id: int
    name: str
    type: PlanType
    start_date: date
    plan_id: int | None


@dataclass(frozen=True)
class LoggedStageView:
    number: int
    date: date
    distance_km: float
    ascent_m: float
    elapsed_hours: float | None
    """None when the GPX had no timestamps."""
    moving_hours: float | None
    naismith_hours: float
    """The Naismith estimate at the default pace factor, to compare with the actual time."""


@dataclass(frozen=True)
class LoggedTotals:
    distance_km: float
    ascent_m: float
    days: int
    elapsed_hours: float | None
    moving_hours: float | None
    naismith_hours: float


@dataclass(frozen=True)
class LoggedHikeDetail:
    id: int
    name: str
    type: PlanType
    start_date: date
    plan: PlanSummary | None
    """The Plan it was logged from, if any."""
    trained: bool
    """The linked Plan had a Training schedule."""
    pace_factor: float
    stages: list[LoggedStageView]
    totals: LoggedTotals
    highest_m: float | None
    profile: list[ProfileSegment]


@dataclass(frozen=True)
class Record:
    """A Summit board record: the Logged hike that holds it and its value (m or km)."""

    hike_id: int
    name: str
    value: float


@dataclass(frozen=True)
class DistanceBucket:
    starts_on: date
    """The first day of the month (year board) or year (all-time board)."""
    distance_km: float


@dataclass(frozen=True)
class SummitBoard:
    distance_km: float
    ascent_m: float
    hikes: int
    days: int
    highest: Record | None
    longest: Record | None
    buckets: list[DistanceBucket]


class Planner:
    def __init__(self, engine: Engine, today: Callable[[], date] = date.today) -> None:
        """`today` is the clock used to tell past training weeks from future ones."""
        Base.metadata.create_all(engine)
        _migrate(engine)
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

    def today(self) -> date:
        """The Planner's clock, e.g. for picking this year's Summit board."""
        return self._today()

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
            settings = _settings(s)
            if settings.default_fitness == fitness:
                return
            settings.default_fitness = fitness
            following = select(Plan).where(
                Plan.training_enabled.is_(True), Plan.fitness_override.is_(None)
            )
            for plan in s.scalars(following):
                schedule.reconcile(plan, fitness, self._today(), _other_plans(s, plan))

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
            schedule.reconcile(plan, _fitness(s, plan), self._today(), others=[])
            s.flush()
            return _summary(plan)

    def list_plans(self) -> list[PlanSummary]:
        with self._sessions() as s:
            plans = s.scalars(select(Plan).order_by(Plan.start_date, Plan.id))
            return [_summary(p) for p in plans]

    def upcoming_plans(self) -> list[UpcomingPlan]:
        """Plans that aren't Completed plans yet, nearest first."""
        with self._sessions.begin() as s:
            today, settings = self._today(), _settings(s)
            result = []
            for plan in _all_plans(s):
                if is_completed(plan, today):
                    continue
                detail = self._detail(plan, settings)
                result.append(
                    UpcomingPlan(
                        plan=_summary(plan),
                        totals=detail.totals,
                        days_to_go=detail.days_to_go,
                        stage_ascents=[st.ascent_m for st in detail.stages],
                        profile=_profile(plan),
                        training=_progress(self._schedule_view(s, plan), today),
                    )
                )
            return result

    def logbook(self) -> list[LogbookEntry]:
        """Logged hikes, newest first."""
        with self._sessions.begin() as s:
            hikes = s.scalars(
                select(LoggedHike).order_by(LoggedHike.start_date.desc(), LoggedHike.id.desc())
            )
            return [_logbook_entry(h) for h in hikes]

    def summit_board(self, year: int | None) -> SummitBoard:
        """Totals over Logged hikes that start in `year`, or over all of them for None.

        Distance is bucketed by month for a year, or by year (first Logged hike's year
        to this year) for all time.
        """
        entries = self.logbook()
        this_year = self._today().year
        if year is None:
            first = min((e.start_date.year for e in entries), default=this_year)
            starts = [date(y, 1, 1) for y in range(first, this_year + 1)]
        else:
            entries = [e for e in entries if e.start_date.year == year]
            starts = [date(year, m, 1) for m in range(1, 13)]

        def bucket_of(e: LogbookEntry) -> date:
            return date(e.start_date.year, 1 if year is None else e.start_date.month, 1)

        highest = max(
            (e for e in entries if e.highest_m is not None),
            key=lambda e: e.highest_m or 0.0,
            default=None,
        )
        longest = max(entries, key=lambda e: e.distance_km, default=None)
        return SummitBoard(
            distance_km=sum(e.distance_km for e in entries),
            ascent_m=sum(e.ascent_m for e in entries),
            hikes=len(entries),
            days=sum(e.days for e in entries),
            highest=Record(highest.id, highest.name, highest.highest_m or 0.0)
            if highest
            else None,
            longest=Record(longest.id, longest.name, longest.distance_km) if longest else None,
            buckets=[
                DistanceBucket(
                    starts_on, sum(e.distance_km for e in entries if bucket_of(e) == starts_on)
                )
                for starts_on in starts
            ],
        )

    def unlogged_completed_plans(self) -> list[PlanSummary]:
        """Completed plans that have no Logged hike yet, newest first."""
        with self._sessions.begin() as s:
            today = self._today()
            plans = [p for p in reversed(_all_plans(s)) if p.logged_hike is None]
            return [_summary(p) for p in plans if is_completed(p, today)]

    def get_plan(self, plan_id: int) -> PlanDetail:
        with self._sessions.begin() as s:
            return self._detail(_load_plan(s, plan_id), _settings(s))

    def update_plan(
        self,
        plan_id: int,
        name: str,
        type: PlanType,
        start_date: date,
        pace_factor_override: float | None,
    ) -> None:
        """Edit a plan's details. A None pace override falls back to the personal default."""
        if pace_factor_override is not None and pace_factor_override <= 0:
            raise ValueError("pace factor must be positive")
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            before = schedule.inputs(plan, _fitness(s, plan))
            moved_by = start_date - plan.start_date
            plan.name, plan.type, plan.start_date = name, type, start_date
            plan.pace_factor_override = pace_factor_override
            self._reconcile_if_changed(s, plan, before, moved_by)

    def delete_plan(self, plan_id: int) -> None:
        with self._sessions.begin() as s:
            s.delete(_load_plan(s, plan_id))

    # --- Logged hikes ------------------------------------------------------

    def log_hike(
        self,
        name: str | None,
        type: PlanType,
        gpx_files: list[bytes],
        start_date: date | None,
        plan_id: int | None = None,
    ) -> LoggedHikeSummary:
        """Record a walked hike from its GPX file(s).

        A blank name takes the GPX's track name, and a missing date the first timestamp's
        local date. With `plan_id` the Logged hike is linked to that Plan, which then
        counts as a Completed plan.
        """
        recording = parse_recording(gpx_files)
        name = (name or "").strip() or recording.name
        if not name:
            raise CannotLogHike("Give the hike a name: its GPX file doesn't have one.")
        start_date = start_date or recording.days[0].date
        if start_date is None:
            raise CannotLogHike("Enter the hike's date: its GPX file has no timestamps.")
        with self._sessions.begin() as s:
            plan = None
            if plan_id is not None:
                plan = _load_plan(s, plan_id)
                if plan.logged_hike is not None:
                    raise CannotLogHike("This plan has already been logged.")
            hike = LoggedHike(name=name, type=type, start_date=start_date, plan=plan)
            _apply_recording(hike, recording, gpx_files)
            s.add(hike)
            s.flush()
            return _logged_summary(hike)

    def get_logged_hike(self, hike_id: int) -> LoggedHikeDetail:
        with self._sessions.begin() as s:
            hike = _load_logged_hike(s, hike_id)
            pace = _settings(s).default_pace_factor
            stages = [
                LoggedStageView(
                    number=i,
                    date=hike.start_date + timedelta(days=i - 1),
                    distance_km=st.distance_km,
                    ascent_m=st.ascent_m,
                    elapsed_hours=_hours(st.elapsed_s),
                    moving_hours=_hours(st.moving_s),
                    naismith_hours=naismith_hours(st.distance_km, st.ascent_m, pace),
                )
                for i, st in enumerate(hike.stages, 1)
            ]
            profile = _segments(hike.stages)
            return LoggedHikeDetail(
                id=hike.id,
                name=hike.name,
                type=hike.type,
                start_date=hike.start_date,
                plan=_summary(hike.plan) if hike.plan else None,
                trained=_trained(hike),
                pace_factor=pace,
                stages=stages,
                totals=LoggedTotals(
                    distance_km=sum(st.distance_km for st in stages),
                    ascent_m=sum(st.ascent_m for st in stages),
                    days=len(stages),
                    elapsed_hours=_total(st.elapsed_hours for st in stages),
                    moving_hours=_total(st.moving_hours for st in stages),
                    naismith_hours=sum(st.naismith_hours for st in stages),
                ),
                highest_m=_highest(profile),
                profile=profile,
            )

    def update_logged_hike(self, hike_id: int, name: str, type: PlanType, start_date: date) -> None:
        """Edit a Logged hike's details. Its days move with the start date."""
        with self._sessions.begin() as s:
            hike = _load_logged_hike(s, hike_id)
            hike.name, hike.type, hike.start_date = name, type, start_date

    def replace_logged_hike_gpx(self, hike_id: int, gpx_files: list[bytes]) -> None:
        """Recalculate a Logged hike's stages from new GPX file(s); its details stay."""
        recording = parse_recording(gpx_files)
        with self._sessions.begin() as s:
            _apply_recording(_load_logged_hike(s, hike_id), recording, gpx_files)

    def delete_logged_hike(self, hike_id: int) -> None:
        with self._sessions.begin() as s:
            s.delete(_load_logged_hike(s, hike_id))

    # --- Training ----------------------------------------------------------

    def get_training_schedule(self, plan_id: int) -> TrainingScheduleView | None:
        with self._sessions.begin() as s:
            return self._schedule_view(s, _load_plan(s, plan_id))

    def _schedule_view(self, s: Session, plan: Plan) -> TrainingScheduleView | None:
        if not plan.training_enabled:
            return None
        today = self._today()
        others = _other_plans(s, plan)
        numbers = schedule.week_numbers(plan, today)
        weeks = [_week_view(plan, w, numbers, others, today) for w in plan.weeks]
        return TrainingScheduleView(
            length_weeks=schedule.length(plan),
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
        """Restart progression at Week number N, e.g. after illness or a break.

        N must be a numbered Slot (1..length). The non-History Weeks in Slots N and later
        are rebuilt, in order, as a fresh schedule of that many weeks starting from the
        given fitness level (default: the plan's). History weeks and Slots before N are
        untouched.
        """
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            schedule.regenerate_from(
                plan,
                week_number,
                fitness or _fitness(s, plan),
                self._today(),
                _other_plans(s, plan),
            )

    def tick_session(self, session_id: int, ticked: bool) -> WeekView:
        """Tick or untick a training session; returns its updated week."""
        with self._sessions.begin() as s:
            session = _load_session(s, session_id)
            session.ticked = ticked
            week = session.week
            return self._single_week_view(s, week)

    def set_training(
        self,
        plan_id: int,
        enabled: bool,
        length_override: int | None,
        fitness_override: FitnessLevel | None,
    ) -> None:
        """Set a plan's training settings together and reconcile its schedule once.

        A None length uses the plan type's default; a None fitness uses the personal default.
        """
        if length_override is not None and not 1 <= length_override <= 52:
            raise ValueError("training length must be between 1 and 52 weeks")
        with self._sessions.begin() as s:
            plan = _load_plan(s, plan_id)
            before = schedule.inputs(plan, _fitness(s, plan))
            plan.training_enabled = enabled
            plan.training_weeks_override = length_override
            plan.fitness_override = fitness_override
            self._reconcile_if_changed(s, plan, before)

    def _reconcile_if_changed(
        self,
        s: Session,
        plan: Plan,
        before: schedule.Inputs,
        moved_by: timedelta = timedelta(0),
    ) -> None:
        fitness = _fitness(s, plan)
        if schedule.inputs(plan, fitness) != before:
            schedule.reconcile(plan, fitness, self._today(), _other_plans(s, plan), moved_by)

    def _single_week_view(self, s: Session, week: TrainingWeek) -> WeekView:
        plan, today = week.plan, self._today()
        numbers = schedule.week_numbers(plan, today)
        return _week_view(plan, week, numbers, _other_plans(s, plan), today)

    # --- Altitude reminders --------------------------------------------------

    def altitude_checklist(self, plan_id: int) -> AltitudeChecklist | None:
        """The altitude reminders checklist; only high-altitude summit plans have one."""
        with self._sessions() as s:
            plan = _load_plan(s, plan_id)
            if plan.type != PlanType.HIGH_ALTITUDE_SUMMIT:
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
            return _profile(_load_plan(s, plan_id))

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
            days_to_go=(plan.start_date - self._today()).days,
            completed=is_completed(plan, self._today()),
            logged_hike_id=plan.logged_hike.id if plan.logged_hike else None,
            can_log=plan.logged_hike is None and plan.start_date <= self._today(),
        )


def _migrate(engine: Engine) -> None:
    """Bring data stored by older versions up to date. Every step is idempotent."""
    with engine.begin() as conn:
        # Expedition was split into the newer types; its plans were high-altitude summits.
        conn.execute(text("UPDATE plan SET type = 'HIGH_ALTITUDE_SUMMIT' WHERE type = 'EXPEDITION'"))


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


def _load_logged_hike(s: Session, hike_id: int) -> LoggedHike:
    hike = s.get(LoggedHike, hike_id)
    if hike is None:
        raise LoggedHikeNotFound(hike_id)
    return hike


def _apply_recording(hike: LoggedHike, recording: GpxRecording, files: list[bytes]) -> None:
    hike.stages = [
        LoggedStage(
            position=i,
            distance_km=day.route.distance_km,
            ascent_m=day.route.ascent_m or 0.0,
            profile_json=json.dumps(day.route.profile) if day.route.profile else None,
            elapsed_s=day.elapsed_s,
            moving_s=day.moving_s,
        )
        for i, day in enumerate(recording.days)
    ]
    hike.files = [LoggedGpxFile(position=i, data=data) for i, data in enumerate(files)]


def _logged_summary(hike: LoggedHike) -> LoggedHikeSummary:
    return LoggedHikeSummary(hike.id, hike.name, hike.type, hike.start_date, hike.plan_id)


def _trained(hike: LoggedHike) -> bool:
    return hike.plan is not None and hike.plan.training_enabled


def _hours(seconds: float | None) -> float | None:
    return None if seconds is None else seconds / 3600


def _total(values: Iterable[float | None]) -> float | None:
    """The sum, or None if any value is unknown."""
    known = list(values)
    if any(v is None for v in known):
        return None
    return sum(v for v in known if v is not None)


def _highest(profile: list[ProfileSegment]) -> float | None:
    return max((ele for seg in profile for _, ele in seg.points), default=None)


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


def _profile(plan: Plan) -> list[ProfileSegment]:
    return _segments(plan.stages)


def _segments(stages: Sequence[Stage | LoggedStage]) -> list[ProfileSegment]:
    """Each stage's profile against distance from the start of the whole hike."""
    segments = []
    offset_km = 0.0
    for number, stage in enumerate(stages, 1):
        if stage.profile_json is not None:
            points = [(offset_km + km, ele) for km, ele in json.loads(stage.profile_json)]
            segments.append(ProfileSegment(number, points))
        offset_km += stage.distance_km
    return segments


def _progress(view: TrainingScheduleView | None, today: date) -> TrainingProgress | None:
    if view is None or not view.weeks:
        return None
    return TrainingProgress(
        completed=view.completed,
        total=view.total,
        length_weeks=view.length_weeks,
        starts_on=view.weeks[0].starts_on,
        starts_in_days=(view.weeks[0].starts_on - today).days,
        next_week=next((w for w in view.weeks if w.completed < w.total), None),
    )


def _all_plans(s: Session) -> list[Plan]:
    """Every Plan, in date order."""
    return list(s.scalars(select(Plan).order_by(Plan.start_date, Plan.id)))


def _logbook_entry(hike: LoggedHike) -> LogbookEntry:
    return LogbookEntry(
        id=hike.id,
        name=hike.name,
        type=hike.type,
        start_date=hike.start_date,
        distance_km=sum(st.distance_km for st in hike.stages),
        ascent_m=sum(st.ascent_m for st in hike.stages),
        days=len(hike.stages),
        highest_m=_highest(_segments(hike.stages)),
        moving_hours=_total(_hours(st.moving_s) for st in hike.stages),
        trained=_trained(hike),
    )


def _other_plans(s: Session, plan: Plan) -> list[Plan]:
    """The user's other Plans, in date order: candidates for Linked hikes."""
    return list(
        s.scalars(select(Plan).where(Plan.id != plan.id).order_by(Plan.start_date, Plan.id))
    )


def _week_view(
    plan: Plan,
    week: TrainingWeek,
    numbers: dict[TrainingWeek, int],
    others: list[Plan],
    today: date,
) -> WeekView:
    number = numbers.get(week)
    earlier = number is None and week.starts_on < schedule.first_slot_start(plan)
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
    for hike in schedule.linked_hikes(week, others):
        done, linked_plan = is_completed(hike, today), _summary(hike)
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
                    ticked=done,
                    linked_plan=linked_plan,
                )
            )
        else:
            x = sessions[slot]
            sessions[slot] = replace(x, ticked=x.ticked or done, linked_plan=linked_plan)
    return WeekView(
        id=week.id,
        number=number,
        earlier=earlier,
        starts_on=week.starts_on,
        ends_on=ends_on,
        kind=week.kind,
        edited=week.edited,
        current=week.starts_on <= today <= ends_on,
        sessions=sessions,
        completed=sum(x.ticked for x in sessions),
        total=len(sessions),
    )


def _fitness(s: Session, plan: Plan) -> FitnessLevel:
    if plan.fitness_override is not None:
        return plan.fitness_override
    return _settings(s).default_fitness


def _renumber(stages: list[Stage]) -> None:
    for position, stage in enumerate(stages):
        stage.position = position


def _summary(plan: Plan) -> PlanSummary:
    return PlanSummary(plan.id, plan.name, plan.type, plan.start_date)
