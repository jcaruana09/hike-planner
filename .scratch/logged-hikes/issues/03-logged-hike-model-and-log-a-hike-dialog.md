# 03: Logged hike model and the "Log a hike" dialog

**What to build:** Add the `LoggedHike` and `LoggedStage` models and `Planner.log_hike(...)`, plus a "Log a hike" dialog on the home page's Logbook header (name, type, GPX files, optional date). See spec § Logged hike model and § Date rules when logging. Until 05 lands, a successful log redirects to the home page.

**Blocked by:** 01, 02

**Status:** ready-for-agent

- [ ] `LoggedHike` has name, type, date, optional unique `plan_id`, raw GPX and ordered `LoggedStage`s (distance, ascent, profile, elapsed, moving)
- [ ] `log_hike` uses the typed date if given, else the GPX's first local date, else raises a missing-date error
- [ ] A blank name takes the GPX track name, else raises a missing-name error
- [ ] One Logged stage per local day. A timestamp-less GPX gives one stage with no times
- [ ] Invalid GPX and a timestamp-less file mixed with others raise domain errors
- [ ] The dialog posts with a `multiple` file input, and errors re-show it with a message
- [ ] Core tests for the above, a web smoke test for POST redirect and error, and mypy passes
