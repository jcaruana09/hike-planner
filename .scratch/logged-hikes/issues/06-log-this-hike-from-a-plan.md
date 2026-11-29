# 06: "Log this hike" from a Plan, and the Completed plan rule

**What to build:** Link a Logged hike to a Plan by logging it from the plan page. Logging a Plan makes it a Completed plan straight away. Add a home-page nudge for Completed plans with no Logged hike. See spec § Completed plan rule.

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] `PlanDetail` has `logged_hike_id` and `can_log` (start date ≤ today and not yet logged)
- [ ] The plan page shows "Log this hike" when `can_log`, opening the dialog with name and type prefilled and the plan id hidden. Once logged, it shows a link to the Logged hike instead
- [ ] `log_hike(..., plan_id=...)` links the two, and logging an already-logged Plan raises a domain error
- [ ] `is_completed` is true when the Plan has a Logged hike, or its last day is before today. A logged Plan leaves Upcoming, and Linked hike sessions for it tick
- [ ] Deleting a Plan keeps its Logged hike with the link cleared
- [ ] `unlogged_completed_plans()` feeds a "Log this hike" nudge on the home page
- [ ] `GLOSSARY.md` matches (already updated with the spec). Core and web smoke tests pass, and mypy passes
