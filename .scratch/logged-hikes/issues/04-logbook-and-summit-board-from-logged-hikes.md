# 04: Logbook and Summit board from Logged hikes

**What to build:** Switch `logbook()` and `summit_board(year)` from Completed plans to Logged hikes, and add a moving-time column to the Logbook. See spec § Planner interface additions.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] `logbook()` returns Logged hikes newest first, with id, name, type, date, distance, ascent, days (Logged stage count), highest point, moving time (None without timestamps) and trained
- [ ] Trained is true only when the linked Plan has training on
- [ ] `summit_board` totals, records and buckets come from Logged hikes. The year filter uses the Logged hike's date
- [ ] Completed plans with no Logged hike no longer appear in either
- [ ] The Logbook table shows moving time (blank when unknown)
- [ ] The existing Logbook and Summit board tests are rewritten against Logged hikes, and mypy passes
