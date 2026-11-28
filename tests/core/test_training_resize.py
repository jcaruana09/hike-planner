from datetime import date

from core import PlanType, Planner, SessionEdit, SessionType
from core.planner import TrainingScheduleView, WeekView


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def shape(week: WeekView) -> tuple[object, ...]:
    return (
        week.starts_on,
        week.kind,
        tuple((s.type, s.minutes, s.hours, s.note, s.ticked) for s in week.sessions),
    )


def test_moving_the_hike_date_keeps_past_ticked_and_edited_weeks() -> None:
    planner = planner_on(date(2027, 7, 15))  # weeks 1-10 of 16 have started
    plan = planner.create_plan("Kilimanjaro", PlanType.EXPEDITION, date(2027, 9, 1))
    before = training(planner, plan.id)
    planner.tick_session(before.weeks[2].sessions[0].id, True)
    week_twelve = before.weeks[11]
    assert week_twelve.starts_on == date(2027, 7, 28)
    planner.update_week(week_twelve.id, [SessionEdit(SessionType.REST, note="Wedding")])
    before = training(planner, plan.id)

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.EXPEDITION, date(2027, 9, 15), pace_factor_override=None
    )

    after = training(planner, plan.id)
    assert [shape(w) for w in after.weeks[:10]] == [shape(w) for w in before.weeks[:10]]
    assert after.weeks[2].completed == 1
    edited = next(w for w in after.weeks if w.edited)
    assert (edited.starts_on, edited.sessions[0].note) == (date(2027, 7, 28), "Wedding")
    # Future weeks now run up to the new hike date, skipping the edited week's slot.
    assert [w.starts_on for w in after.weeks[10:]] == [
        date(2027, 7, 21), date(2027, 7, 28), date(2027, 8, 4), date(2027, 8, 11),
        date(2027, 8, 18), date(2027, 8, 25), date(2027, 9, 1), date(2027, 9, 8),
    ]
    assert after.weeks[-1].ends_on == date(2027, 9, 14)
    assert [w.kind for w in after.weeks[-2:]] == ["taper", "taper"]


def test_lengthening_before_training_starts_keeps_ticked_and_edited_weeks() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    before = training(planner, plan.id)  # 6 weeks: 1 May .. 5 Jun
    planner.tick_session(before.weeks[1].sessions[0].id, True)
    planner.update_week(before.weeks[3].id, [SessionEdit(SessionType.STRENGTH)])
    before = training(planner, plan.id)

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id)
    assert [w.starts_on for w in after.weeks] == [
        date(2027, 4, 17), date(2027, 4, 24), date(2027, 5, 1), date(2027, 5, 8),
        date(2027, 5, 15), date(2027, 5, 22), date(2027, 5, 29), date(2027, 6, 5),
    ]
    assert shape(after.weeks[3]) == shape(before.weeks[1])  # ticked week, kept as is
    assert shape(after.weeks[5]) == shape(before.weeks[3])  # edited week, kept as is
    # Unticked, unedited weeks were regenerated for an 8-week plan (taper in week 8 only);
    # the kept edited week was a deload in the old 6-week plan and stays one.
    assert [w.kind for w in after.weeks] == [
        "build", "build", "build", "build", "build", "deload", "build", "taper",
    ]


def test_shortening_before_training_starts_drops_unneeded_future_weeks() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.EXPEDITION, date(2027, 9, 1))

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id)
    assert len(after.weeks) == 8
    assert after.weeks[0].starts_on == date(2027, 7, 7)
    assert after.weeks[-1].ends_on == date(2027, 8, 31)


def test_shortening_after_training_starts_keeps_the_weeks_already_done() -> None:
    planner = planner_on(date(2027, 6, 1))  # weeks 1-3 of 16 have started
    plan = planner.create_plan("Kilimanjaro", PlanType.EXPEDITION, date(2027, 9, 1))
    before = training(planner, plan.id)

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id)
    assert [shape(w) for w in after.weeks[:3]] == [shape(w) for w in before.weeks[:3]]
    assert [w.starts_on for w in after.weeks[3:]] == [
        date(2027, 7, 7), date(2027, 7, 14), date(2027, 7, 21), date(2027, 7, 28),
        date(2027, 8, 4), date(2027, 8, 11), date(2027, 8, 18), date(2027, 8, 25),
    ]


def test_moving_the_hike_earlier_drops_edited_weeks_that_would_fall_after_it() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    last_week = training(planner, plan.id).weeks[-1]  # 5 - 11 Jun
    planner.update_week(last_week.id, [SessionEdit(SessionType.REST, note="Taper")])

    planner.update_plan(
        plan.id, "Ben Nevis", PlanType.MUNRO, date(2027, 5, 29), pace_factor_override=None
    )

    after = training(planner, plan.id)
    assert not any(w.edited for w in after.weeks)
    assert after.weeks[-1].ends_on == date(2027, 5, 28)
    assert len(after.weeks) == 6
