# 06: A completed Linked hike makes a History week

**What to build:** As a hiker, a week whose Linked hike is complete counts as history, so it's never regenerated or dropped. The Training schedule module becomes the one place that decides what "done" means, for the history check and for the week view's auto-tick. The Linked hike stays derived on read, not stored.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] The History week check counts a completed Linked hike as a tick
- [ ] The week view's auto-tick and the history check use the same rule from the Training schedule module, not separate logic in `_week_view`
- [ ] A Planner test: a future week holding another Plan's completed hike survives a re-date and a regenerate-from-N that would otherwise refill it
- [ ] The existing overlapping-hike tests pass

## Comments

**2026-11-28 (implementation):** A Linked hike is complete once its last day is before today, and its start date lies inside the Week, so any Week holding a completed Linked hike has already started and is a History week by that rule. The "future week holding a completed hike" in the acceptance test can't occur with the current definitions. The rule is unified in `core/schedule.py` (`linked_hikes`, `hike_done`, `has_ticks`, `is_history`) and used by both the history check and the week view's auto-tick. The Planner test covers a re-date and a regenerate-from-1 around a started week with a completed Linked hike. It is a regression guard, not a red test.
