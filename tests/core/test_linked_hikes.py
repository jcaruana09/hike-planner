from datetime import date

from core import FitnessLevel, PlanType, Planner, SessionType
from core.planner import SessionView, TrainingScheduleView, WeekView

KILI_START = date(2027, 9, 1)  # 16 training weeks starting Wed 12 May
BEN_NEVIS_DAY = date(2027, 6, 12)  # inside week 5 (Wed 9 - Tue 15 Jun)


def planner_on(today: date) -> Planner:
    return Planner.in_memory(today=lambda: today)


def training(planner: Planner, plan_id: int) -> TrainingScheduleView:
    view = planner.get_training_schedule(plan_id)
    assert view is not None
    return view


def linked(week: WeekView) -> list[SessionView]:
    return [s for s in week.sessions if s.linked_plan is not None]


def test_another_hike_inside_the_training_window_becomes_that_weeks_long_hike() -> None:
    planner = planner_on(date(2027, 5, 1))
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    planner.create_plan("Ben Nevis", PlanType.MUNRO, BEN_NEVIS_DAY)

    weeks = training(planner, kili.id).weeks

    assert [w.number for w in weeks if linked(w)] == [5]
    [session] = linked(weeks[4])
    assert session.type == SessionType.LONG_HIKE
    assert session.linked_plan is not None and session.linked_plan.name == "Ben Nevis"
    assert not session.ticked
    assert len(weeks[4].sessions) == 5  # replaces the generated long hike, not added


def test_overlapping_hike_session_is_auto_ticked_once_the_hike_is_done() -> None:
    planner = planner_on(date(2027, 6, 20))
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    planner.create_plan("Ben Nevis", PlanType.MUNRO, BEN_NEVIS_DAY)

    view = training(planner, kili.id)

    [session] = linked(view.weeks[4])
    assert session.ticked
    assert view.weeks[4].completed == 1
    assert view.completed == 1


def test_multi_day_hike_counts_as_done_only_after_its_last_day() -> None:
    planner = planner_on(date(2027, 6, 13))
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    two_day = planner.create_plan("Cairngorm 4000s", PlanType.UK_TRAIL, BEN_NEVIS_DAY)
    planner.add_manual_stage(two_day.id, distance_km=20, ascent_m=1500)
    planner.add_manual_stage(two_day.id, distance_km=18, ascent_m=1200)

    [session] = linked(training(planner, kili.id).weeks[4])

    assert not session.ticked  # day two is 13 Jun, today


def test_moving_or_deleting_the_other_hike_updates_the_session() -> None:
    planner = planner_on(date(2027, 5, 1))
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    ben = planner.create_plan("Ben Nevis", PlanType.MUNRO, BEN_NEVIS_DAY)

    planner.update_plan(
        ben.id, "Ben Nevis", PlanType.MUNRO, date(2027, 7, 3), pace_factor_override=None
    )
    assert [w.number for w in training(planner, kili.id).weeks if linked(w)] == [8]

    planner.delete_plan(ben.id)
    assert [w.number for w in training(planner, kili.id).weeks if linked(w)] == []


def test_week_without_a_long_hike_gains_one_for_the_overlapping_hike() -> None:
    planner = planner_on(date(2027, 5, 1))
    planner.set_default_fitness(FitnessLevel.BEGINNER)  # beginner weeks have no long hike
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    planner.create_plan("Ben Nevis", PlanType.MUNRO, BEN_NEVIS_DAY)

    week = training(planner, kili.id).weeks[4]

    assert [s.type for s in week.sessions][-1] == SessionType.LONG_HIKE
    assert len(linked(week)) == 1
    assert week.total == 4


def test_a_week_with_a_completed_linked_hike_survives_a_re_date_and_a_regenerate() -> None:
    planner = planner_on(date(2027, 6, 20))  # Ben Nevis is done
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, KILI_START)
    planner.create_plan("Ben Nevis", PlanType.MUNRO, BEN_NEVIS_DAY)
    before = training(planner, kili.id).weeks[4]

    planner.update_plan(
        kili.id, "Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 4), pace_factor_override=None
    )
    planner.regenerate_from(kili.id, 1)

    after = next(w for w in training(planner, kili.id).weeks if linked(w))
    assert after == before
    assert after.completed == 1
