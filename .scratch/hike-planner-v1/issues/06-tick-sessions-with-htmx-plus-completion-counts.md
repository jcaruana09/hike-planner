# 06: Tick sessions with HTMX, plus completion counts

**What to build:** As a hiker I can tick and untick each training session. Ticking updates the week in place via HTMX without reloading the page. I see a completion count for each week and an overall count for the training plan.

**Blocked by:** 05 (Generate a training plan)

**Status:** done

- [x] Each session has a checkbox that can be ticked and unticked
- [x] The HTMX tick request returns the updated week fragment (sessions plus that week's count) and swaps it in place
- [x] Per-week and overall completion counts are correct after ticking and unticking
- [x] Ticks persist across page loads
- [x] Planner-service tests cover ticking, unticking and counts
- [x] A Flask smoke test confirms the HTMX tick endpoint returns the updated week
