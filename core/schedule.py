"""The Training schedule: decides which Weeks a Plan has, laid out on Slots.

Works directly on a Plan's stored Weeks inside the Planner's transaction. A schedule of
length L has L Slots counted back in whole weeks from the Plan's start date; Slot L is
the seven days just before the hike. Terms follow GLOSSARY.md.
"""

from datetime import date, timedelta

from core.models import DEFAULT_TRAINING_WEEKS, Plan, TrainingSession, TrainingWeek
from core.training import FitnessLevel, WeekSpec, generate_weeks, week_spec

WEEK = timedelta(weeks=1)


def length(plan: Plan) -> int:
    if plan.training_weeks_override is not None:
        return plan.training_weeks_override
    return DEFAULT_TRAINING_WEEKS[plan.type]


Inputs = tuple[bool, date, int, FitnessLevel]


def inputs(plan: Plan, fitness: FitnessLevel) -> Inputs:
    """Everything a schedule depends on. Reconcile only when these change."""
    return plan.training_enabled, plan.start_date, length(plan), fitness


def is_history(week: TrainingWeek, today: date) -> bool:
    """A Week that must survive any change: started, ticked or edited."""
    return week.starts_on <= today or week.edited or any(x.ticked for x in week.sessions)


def reconcile(
    plan: Plan, fitness: FitnessLevel, today: date, moved_by: timedelta = timedelta(0)
) -> None:
    """Bring a Plan's Weeks in line with its settings, keeping History weeks.

    `moved_by` is how far the hike date just moved; future History weeks move with it so
    they keep their distance from the hike. Started weeks keep their dates.
    """
    if not plan.training_enabled:
        plan.weeks.clear()
        return

    history = [w for w in plan.weeks if is_history(w, today)]
    for week in history:
        if week.starts_on > today:
            week.starts_on += moved_by

    slots = _slot_starts(plan)
    claimed = _claim_slots(slots, history, today)
    # Reuse the existing non-History Weeks, in order, so their ids survive; Weeks are
    # only created or deleted when the number of free Slots changes.
    reusable = sorted(
        (w for w in plan.weeks if not is_history(w, today)), key=lambda w: w.starts_on
    )
    weeks = list(history)
    for number, starts_on in enumerate(slots, 1):
        if number in claimed:
            continue
        week = reusable.pop(0) if reusable else TrainingWeek()
        week.starts_on = starts_on
        _fill(week, week_spec(number, len(slots), fitness))
        weeks.append(week)
    plan.weeks = sorted(weeks, key=lambda w: w.starts_on)


def regenerate_from(plan: Plan, week_number: int, fitness: FitnessLevel, today: date) -> None:
    """Restart progression at week N: the non-History Weeks from N on are refilled, in
    order, as a fresh schedule of that many weeks. History weeks are untouched."""
    if not 1 <= week_number <= len(plan.weeks):
        raise ValueError(f"week must be between 1 and {len(plan.weeks)}")
    targets = [w for w in plan.weeks[week_number - 1 :] if not is_history(w, today)]
    for week, spec in zip(targets, generate_weeks(len(targets), fitness)):
        _fill(week, spec)


def _slot_starts(plan: Plan) -> list[date]:
    n = length(plan)
    return [plan.start_date - WEEK * (n - i) for i in range(n)]


def _claim_slots(
    slots: list[date], history: list[TrainingWeek], today: date
) -> dict[int, TrainingWeek]:
    """Which Slot (1-based) each History week occupies. Started weeks claim first, as
    they can't move; each week claims at most one Slot: the one it overlaps most."""
    claimed: dict[int, TrainingWeek] = {}
    ordered = sorted(history, key=lambda w: (w.starts_on > today, w.starts_on))
    for week in ordered:
        overlapping = [
            (abs((starts_on - week.starts_on).days), number)
            for number, starts_on in enumerate(slots, 1)
            if abs((starts_on - week.starts_on).days) < 7 and number not in claimed
        ]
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
