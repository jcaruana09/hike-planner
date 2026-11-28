"""The Training schedule: decides which Weeks a Plan has, laid out on Slots.

Works directly on a Plan's stored Weeks inside the Planner's transaction. A schedule of
length L has L Slots counted back in whole weeks from the Plan's start date; Slot L is
the seven days just before the hike. Terms follow GLOSSARY.md.
"""

from collections.abc import Sequence
from datetime import date, timedelta
from typing import NamedTuple

from core.models import DEFAULT_TRAINING_WEEKS, Plan, TrainingSession, TrainingWeek
from core.training import FitnessLevel, WeekSpec, generate_weeks, week_spec

WEEK = timedelta(weeks=1)


def length(plan: Plan) -> int:
    if plan.training_weeks_override is not None:
        return plan.training_weeks_override
    return DEFAULT_TRAINING_WEEKS[plan.type]


class Inputs(NamedTuple):
    """Everything a schedule depends on. Reconcile only when these change."""

    enabled: bool
    start_date: date
    length: int
    fitness: FitnessLevel


def inputs(plan: Plan, fitness: FitnessLevel) -> Inputs:
    return Inputs(plan.training_enabled, plan.start_date, length(plan), fitness)


def linked_hikes(week: TrainingWeek, others: Sequence[Plan]) -> list[Plan]:
    """The other Plans whose start date falls inside this Week, in the order given."""
    ends_on = week.starts_on + timedelta(days=6)
    return [o for o in others if week.starts_on <= o.start_date <= ends_on]


def hike_done(hike: Plan, today: date) -> bool:
    """A Linked hike counts as a ticked long-hike Session once its last day is over."""
    last_day = hike.start_date + timedelta(days=max(1, len(hike.stages)) - 1)
    return last_day < today


def has_ticks(week: TrainingWeek, today: date, others: Sequence[Plan]) -> bool:
    return any(x.ticked for x in week.sessions) or any(
        hike_done(h, today) for h in linked_hikes(week, others)
    )


def is_history(week: TrainingWeek, today: date, others: Sequence[Plan]) -> bool:
    """A Week that must survive any change: started, ticked (a completed Linked hike
    counts) or edited. `others` are the user's other Plans."""
    return week.starts_on <= today or week.edited or has_ticks(week, today, others)


def reconcile(
    plan: Plan,
    fitness: FitnessLevel,
    today: date,
    others: Sequence[Plan],
    moved_by: timedelta = timedelta(0),
) -> None:
    """Bring a Plan's Weeks in line with its settings, keeping History weeks.

    `others` are the user's other Plans, for Linked hikes. `moved_by` is how far the hike
    date just moved; future History weeks move with it so they keep their distance from
    the hike. Started weeks keep their dates.
    """
    if not plan.training_enabled:
        plan.weeks.clear()
        return

    # Judge every Week as it stands, before any dates move.
    history = [w for w in plan.weeks if is_history(w, today, others)]
    started = {w for w in history if w.starts_on <= today}
    ticked = {w for w in history if has_ticks(w, today, others)}
    kept = set(history)
    reusable = sorted((w for w in plan.weeks if w not in kept), key=lambda w: w.starts_on)
    for week in history:
        if week not in started:
            week.starts_on += moved_by

    slots = _slot_starts(plan)
    claimed = _claim_slots(slots, history, started)
    # A future History week left without a Slot keeps its dates only if it has ticks;
    # edited-only weeks have nothing worth keeping once they're outside the schedule.
    on_grid = set(claimed.values())
    history = [w for w in history if w in on_grid or w in started or w in ticked]

    # Reuse the existing non-History Weeks so their ids survive: first each one whose
    # hike-relative position is still a free Slot, then the rest in date order. Weeks
    # are only created or deleted when the number of free Slots changes.
    free = {starts_on: n for n, starts_on in enumerate(slots, 1) if n not in claimed}
    by_slot: dict[int, TrainingWeek] = {}
    for week in list(reusable):
        n = free.get(week.starts_on + moved_by)
        if n is not None and n not in by_slot:
            by_slot[n] = week
            reusable.remove(week)
    for n in sorted(free.values()):
        if n not in by_slot:
            by_slot[n] = reusable.pop(0) if reusable else TrainingWeek()
    for n, week in by_slot.items():
        week.starts_on = slots[n - 1]
        _fill(week, week_spec(n, len(slots), fitness))
    plan.weeks = sorted([*history, *by_slot.values()], key=lambda w: w.starts_on)


def regenerate_from(
    plan: Plan, week_number: int, fitness: FitnessLevel, today: date, others: Sequence[Plan]
) -> None:
    """Restart progression at Week number N: the non-History Weeks in Slots N and later
    are refilled, in order, as a fresh schedule of that many weeks. History weeks and
    Slots before N are untouched."""
    slots = _slot_starts(plan)
    if not 1 <= week_number <= len(slots):
        raise ValueError(f"week must be between 1 and {len(slots)}")
    by_slot = _claim_slots(slots, plan.weeks, _started(plan, today))
    targets = [
        by_slot[n]
        for n in range(week_number, len(slots) + 1)
        if n in by_slot and not is_history(by_slot[n], today, others)
    ]
    for week, spec in zip(targets, generate_weeks(len(targets), fitness)):
        _fill(week, spec)


def week_numbers(plan: Plan, today: date) -> dict[TrainingWeek, int]:
    """Each on-grid Week's number: the position of its Slot. Off-grid Weeks are absent."""
    claimed = _claim_slots(_slot_starts(plan), plan.weeks, _started(plan, today))
    return {w: n for n, w in claimed.items()}


def first_slot_start(plan: Plan) -> date:
    return _slot_starts(plan)[0]


def _started(plan: Plan, today: date) -> set[TrainingWeek]:
    return {w for w in plan.weeks if w.starts_on <= today}


def _slot_starts(plan: Plan) -> list[date]:
    n = length(plan)
    return [plan.start_date - WEEK * (n - i) for i in range(n)]


def _claim_slots(
    slots: list[date], weeks: list[TrainingWeek], started: set[TrainingWeek]
) -> dict[int, TrainingWeek]:
    """Which Week occupies each Slot (1-based). Started weeks claim first, as they can't
    move; each Week claims at most one Slot: the free one it overlaps most."""
    claimed: dict[int, TrainingWeek] = {}
    for week in sorted(weeks, key=lambda w: (w not in started, w.starts_on)):
        distances = [
            (abs((starts_on - week.starts_on).days), number)
            for number, starts_on in enumerate(slots, 1)
            if number not in claimed
        ]
        overlapping = [d for d in distances if d[0] < 7]
        if overlapping:
            claimed[min(overlapping)[1]] = week
    return claimed


def _fill(week: TrainingWeek, spec: WeekSpec) -> None:
    """Replace a Week's sessions with freshly generated ones."""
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
