from datetime import date

from core import PlanType, Planner

TODAY = date(2027, 5, 1)


def planner() -> Planner:
    return Planner.in_memory(today=lambda: TODAY)


def test_upcoming_plans_are_nearest_first_with_days_to_go() -> None:
    p = planner()
    p.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    p.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    p.create_plan("Old hike", PlanType.MUNRO, date(2027, 4, 1))

    upcoming = p.upcoming_plans()

    assert [(u.plan.name, u.days_to_go) for u in upcoming] == [
        ("Ben Nevis", 42),
        ("Kilimanjaro", 123),
    ]


def test_upcoming_plan_carries_totals_and_stage_ascents() -> None:
    p = planner()
    plan = p.create_plan("Skye Trail", PlanType.UK_TRAIL, date(2027, 5, 20))
    p.add_manual_stage(plan.id, distance_km=20, ascent_m=800)
    p.add_manual_stage(plan.id, distance_km=15, ascent_m=1200)

    [u] = p.upcoming_plans()

    assert (u.totals.distance_km, u.totals.ascent_m, u.totals.days) == (35, 2000, 2)
    assert u.stage_ascents == [800, 1200]
    assert u.profile == []


def test_upcoming_plan_without_training_has_no_progress() -> None:
    p = planner()
    p.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))  # munros default to off

    [u] = p.upcoming_plans()

    assert u.training is None


def test_upcoming_plan_reports_training_progress_and_the_first_unfinished_week() -> None:
    p = planner()
    plan = p.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    schedule = p.get_training_schedule(plan.id)
    assert schedule is not None
    for session in schedule.weeks[0].sessions:
        p.tick_session(session.id or 0, ticked=True)

    [u] = p.upcoming_plans()

    assert u.training is not None
    assert (u.training.completed, u.training.total) == (5, schedule.total)
    assert u.training.length_weeks == 16
    assert u.training.starts_on == date(2027, 5, 12)
    assert u.training.next_week is not None and u.training.next_week.number == 2


def test_plan_detail_counts_days_to_go_and_knows_when_it_is_completed() -> None:
    p = planner()
    ahead = p.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 6, 12))
    done = p.create_plan("Old hike", PlanType.MUNRO, date(2027, 4, 1))

    assert (p.get_plan(ahead.id).days_to_go, p.get_plan(ahead.id).completed) == (42, False)
    assert (p.get_plan(done.id).days_to_go, p.get_plan(done.id).completed) == (-30, True)


def test_the_week_containing_today_is_marked_current() -> None:
    p = planner()  # 1 May 2027
    plan = p.create_plan("Ben Nevis", PlanType.MUNRO, date(2027, 5, 20))
    p.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    schedule = p.get_training_schedule(plan.id)
    assert schedule is not None

    current = [w for w in schedule.weeks if w.current]

    assert [(w.starts_on, w.ends_on) for w in current] == [(date(2027, 4, 29), date(2027, 5, 5))]
    assert p.get_week(current[0].id).current


def test_training_progress_counts_days_until_training_starts() -> None:
    p = planner()
    p.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))  # week 1 is 12 May

    [u] = p.upcoming_plans()

    assert u.training is not None and u.training.starts_in_days == 11
