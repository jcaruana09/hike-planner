"""When a Plan's hike is over. Shared by Linked hikes, Upcoming plans and the plan page.

Terms follow GLOSSARY.md: a Completed plan is one with a Logged hike, or whose last day is
before today; every other Plan is an Upcoming plan, including one that is underway.
"""

from datetime import date, timedelta

from core.models import Plan


def trail_days(plan: Plan) -> int:
    """Days on the trail: one per Stage, and at least one."""
    return max(1, len(plan.stages))


def last_day(plan: Plan) -> date:
    return plan.start_date + timedelta(days=trail_days(plan) - 1)


def is_completed(plan: Plan, today: date) -> bool:
    return plan.logged_hike is not None or last_day(plan) < today
