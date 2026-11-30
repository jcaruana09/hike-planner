from datetime import date, timedelta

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


def test_moving_the_hike_keeps_started_weeks_and_moves_future_edited_ones() -> None:
    planner = planner_on(date(2027, 7, 15))  # weeks 1-10 of 16 have started
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    before = training(planner, plan.id)
    planner.tick_session(before.weeks[2].sessions[0].id, True)
    week_twelve = before.weeks[11]
    assert week_twelve.starts_on == date(2027, 7, 28)
    planner.update_week(week_twelve.id, [SessionEdit(SessionType.REST, note="Wedding")])
    before = training(planner, plan.id)

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 15), pace_factor_override=None
    )

    after = training(planner, plan.id)
    assert [shape(w) for w in after.weeks[:10]] == [shape(w) for w in before.weeks[:10]]
    assert after.weeks[2].completed == 1
    # The future edited week keeps its distance from the hike, so it moves two weeks later.
    edited = next(w for w in after.weeks if w.edited)
    assert (edited.starts_on, edited.sessions[0].note) == (date(2027, 8, 11), "Wedding")
    # Future weeks now run up to the new hike date, with no gaps.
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
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id)
    assert len(after.weeks) == 8
    assert after.weeks[0].starts_on == date(2027, 7, 7)
    assert after.weeks[-1].ends_on == date(2027, 8, 31)


def test_shortening_after_training_starts_keeps_the_weeks_already_done() -> None:
    planner = planner_on(date(2027, 6, 1))  # weeks 1-3 of 16 have started
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    before = training(planner, plan.id)

    planner.set_training(plan.id, enabled=True, length_override=8, fitness_override=None)

    after = training(planner, plan.id)
    assert [shape(w) for w in after.weeks[:3]] == [shape(w) for w in before.weeks[:3]]
    assert [w.starts_on for w in after.weeks[3:]] == [
        date(2027, 7, 7), date(2027, 7, 14), date(2027, 7, 21), date(2027, 7, 28),
        date(2027, 8, 4), date(2027, 8, 11), date(2027, 8, 18), date(2027, 8, 25),
    ]


def test_moving_the_hike_earlier_keeps_an_edited_taper_week_just_before_the_hike() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    last_week = training(planner, plan.id).weeks[-1]  # 5 - 11 Jun
    planner.update_week(last_week.id, [SessionEdit(SessionType.REST, note="Taper")])

    planner.update_plan(
        plan.id, "Ben Nevis", PlanType.MUNRO, date(2027, 5, 29), pace_factor_override=None
    )

    after = training(planner, plan.id)
    assert len(after.weeks) == 6
    assert after.weeks[-1].ends_on == date(2027, 5, 28)
    assert after.weeks[-1].edited
    assert after.weeks[-1].sessions[0].note == "Taper"
    assert not any(w.edited for w in after.weeks[:-1])


def contiguous(weeks: list[WeekView]) -> bool:
    return all(b.starts_on - a.starts_on == timedelta(weeks=1) for a, b in zip(weeks, weeks[1:]))


def test_moving_the_hike_a_few_days_around_a_ticked_week_keeps_a_full_schedule() -> None:
    planner = planner_on(date(2027, 4, 1))
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    week_eight = training(planner, plan.id).weeks[7]
    planner.tick_session(week_eight.sessions[0].id, True)

    planner.update_plan(
        plan.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 4), pace_factor_override=None
    )

    after = training(planner, plan.id)
    assert [w.number for w in after.weeks] == list(range(1, 17))
    assert contiguous(after.weeks)
    assert after.weeks[0].starts_on == date(2027, 5, 15)
    assert after.weeks[-1].ends_on == date(2027, 9, 3)
    assert (after.weeks[7].starts_on, after.weeks[7].completed) == (date(2027, 7, 3), 1)
    # Every other week follows a normal 16-week progression for its position.
    fresh = planner.create_plan("Fresh", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 4))
    expected = training(planner, fresh.id).weeks
    assert [shape(w) for i, w in enumerate(after.weeks) if i != 7] == [
        shape(w) for i, w in enumerate(expected) if i != 7
    ]
    assert [w.kind for w in after.weeks[-3:]] == ["build", "taper", "taper"]


def test_lengthening_after_training_starts_fills_the_new_past_weeks() -> None:
    planner = planner_on(date(2027, 6, 1))  # weeks 1-3 of 16 (from 12 May) have started
    plan = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    before = training(planner, plan.id)

    planner.set_training(plan.id, enabled=True, length_override=20, fitness_override=None)

    after = training(planner, plan.id)
    assert len(after.weeks) == 20
    assert contiguous(after.weeks)
    assert after.weeks[0].starts_on == date(2027, 4, 14)
    assert [shape(w) for w in after.weeks[4:7]] == [shape(w) for w in before.weeks[:3]]
    fresh = planner.create_plan("Fresh", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    planner.set_training(fresh.id, enabled=True, length_override=20, fitness_override=None)
    expected = training(planner, fresh.id).weeks
    assert [shape(w) for w in after.weeks[:4]] == [shape(w) for w in expected[:4]]


def test_moving_the_hike_earlier_never_pushes_an_edited_week_onto_a_started_one() -> None:
    planner = planner_on(date(2027, 5, 10))  # weeks from 1 and 8 May have started
    plan = planner.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    week_of_22_may = training(planner, plan.id).weeks[3]
    planner.update_week(week_of_22_may.id, [SessionEdit(SessionType.REST, note="Away")])

    planner.update_plan(
        plan.id, "Ben Nevis", PlanType.MUNRO, date(2027, 5, 29), pace_factor_override=None
    )

    after = training(planner, plan.id).weeks
    assert not any(w.edited for w in after)  # it would land on 8 May, which has started
    assert len({w.starts_on for w in after}) == len(after)
