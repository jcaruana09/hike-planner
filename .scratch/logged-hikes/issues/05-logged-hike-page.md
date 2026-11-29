# 05: Logged hike page

**What to build:** A page per Logged hike at `/logged/<id>` with totals, the elevation profile, a per-day table comparing actual time with the Naismith estimate, editing (name, type, date), Replace GPX and Delete. Logbook rows and Summit board records link here, and logging redirects here.

**Blocked by:** 04

**Status:** ready-for-agent

- [ ] `get_logged_hike(id)` returns totals, highest point, profile, the linked Plan (if any), trained, and per-stage date, distance, ascent, elapsed, moving and Naismith estimate (default pace factor)
- [ ] Each stage's date is the hike date plus (position − 1). Editing the date shifts all of them
- [ ] `update_logged_hike`, `replace_logged_hike_gpx` (recalculates stages) and `delete_logged_hike` work, and unknown ids give a not-found error / 404
- [ ] The page shows "—" for actual times when the GPX had no timestamps
- [ ] Logbook rows and Summit board records link to the page, and `log_hike` success redirects to it
- [ ] Core tests and a web smoke test (200, edit redirect, delete redirect), and mypy passes
