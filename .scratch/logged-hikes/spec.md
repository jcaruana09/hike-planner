# Spec: Logged hikes (backfill the Logbook from GPX) and new Plan types

**Status:** ready-for-agent

## Problem Statement

The Logbook and Summit board are built from **Completed plans**: a Plan's planned Stages, counted once its date has passed. This has two problems:

- **There's no way to record a hike I didn't plan here.** Historical hikes, and anything done on a whim, never reach the Logbook.
- **The figures are planned, not walked.** A Completed plan reports the route I intended, not what my watch recorded, and it knows nothing about how long the hike actually took.

The Plan types also no longer fit. "Expedition" really means a high-altitude summit such as Kilimanjaro, and wild camps, training hikes and multi-day treks have no type.

## Solution

- **A Logged hike is its own entity, separate from a Plan.** A Plan is about preparation: route planning, training and, later, budget. A Logged hike is the record of a hike that has been walked, built from an uploaded GPX of it. See `docs/adr/0001-logged-hike-separate-from-plan.md`.
- **Logging a hike** uses a "Log a hike" dialog like New plan. It takes a name, a type, one or more GPX files and an optional date. The date and the split into days come from the GPX timestamps, and a blank name is prefilled from the GPX track name.
- **A Plan can be logged.** Once a Plan's start date arrives, its page offers "Log this hike". This opens the same dialog prefilled and linked to the Plan. Logging a Plan makes it a Completed plan straight away.
- **The Logbook and Summit board are built only from Logged hikes.** A Completed plan that hasn't been logged gets a "Log this hike" nudge on the home page.
- **Each Logged hike has a page** with totals, the elevation profile, and a per-day table comparing actual time with the Naismith estimate.
- **Plan types** become: Munro, UK trail, Thru-hike, High-altitude summit, Wild camping, Training hike, Multi-day trek. Expedition is removed, and existing Expedition plans become High-altitude summit.

Terms follow `GLOSSARY.md`.

## User Stories

1. As a hiker, I want to choose High-altitude summit, Wild camping, Training hike or Multi-day trek as a Plan's type, so that the types match the hikes I do.
2. As a hiker, I want my existing Expedition plan (Kilimanjaro) to become a High-altitude summit plan without losing anything, including its altitude checklist ticks.
3. As a hiker, I want the altitude reminders checklist on High-altitude summit plans, so that it still appears for Kilimanjaro.
4. As a hiker, I want sensible training defaults for the new types, so that new plans start configured sensibly.
5. As a hiker, I want to log a hike by uploading its GPX with a name and type, so that hikes I've already walked appear in my Logbook.
6. As a hiker, I want the hike's date taken from the GPX, so that I don't have to remember it.
7. As a hiker, I want to type a date when the GPX has no timestamps, so that planned-route exports can still be logged.
8. As a hiker, I want a blank name filled from the GPX track name, so that logging is quick.
9. As a hiker, I want a multi-day GPX split into one Logged stage per day, so that days on trail are correct.
10. As a hiker, I want to upload several GPX files for one hike (one per day from my watch), so that a multi-day trek can be logged in one go.
11. As a hiker, I want each Logged stage's elapsed and moving time recorded, so that I can see how long I really took.
12. As a hiker, I want my Logbook and Summit board built from my Logged hikes, so that the totals reflect what I actually walked.
13. As a hiker, I want a page for each Logged hike with its totals, profile and a per-day actual-versus-Naismith table, so that I can look back at it and calibrate my pace.
14. As a hiker, I want to edit a Logged hike's name, type and date, replace its GPX or delete it, so that mistakes can be fixed.
15. As a hiker, I want "Log this hike" on a Plan once its start date arrives, prefilled from the Plan, so that a planned hike becomes a Logged hike when I'm done.
16. As a hiker, I want a logged Plan to count as completed straight away, so that it leaves Upcoming even if I finished early or logged it on the last evening.
17. As a hiker, I want a nudge for Completed plans I haven't logged, so that I don't forget to add them.
18. As a hiker, I want Logged hikes of Plans I trained for marked as trained in the Logbook.

## Implementation Decisions

### Plan types

- `PlanType` members: `MUNRO`, `UK_TRAIL`, `THRU_HIKE`, `HIGH_ALTITUDE_SUMMIT`, `WILD_CAMPING`, `TRAINING_HIKE`, `MULTI_DAY_TREK`. Labels: "Munro", "UK trail", "Thru-hike", "High-altitude summit", "Wild camping", "Training hike", "Multi-day trek".
- Training defaults (toggle / weeks): Munro off/6, UK trail off/6, Thru-hike on/16, High-altitude summit on/16, Multi-day trek on/12, Wild camping off/6, Training hike off/4.
- The altitude reminders checklist and the Altitude section are shown only for High-altitude summit.
- **Migration:** there's no Alembic, and SQLAlchemy stores the enum name. At Planner startup, after `create_all`, run an idempotent `UPDATE plan SET type='HIGH_ALTITUDE_SUMMIT' WHERE type='EXPEDITION'`. Altitude ticks are keyed by plan id, so they're kept.

### GPX parsing (`core/gpx.py`)

- Alongside the current figures, parsing also returns:
  - the track name (`<trk><name>`, else `<metadata><name>`), or `None`;
  - per-point timestamps, when present.
- **Day split:** points are grouped by calendar date in the **machine's local timezone**. Each group becomes one day with its distance, smoothed ascent, profile, elapsed time (first to last timestamp) and moving time.
  - Moving time uses gpxpy's moving-data calculation (its default stopped-speed threshold).
  - A GPX without timestamps is one day with no elapsed or moving time.
  - Known limitation: abroad, a late point can slip into the neighbouring day.
- **Several files:** they're merged in timestamp order before splitting. A file with no timestamps can only be uploaded on its own, otherwise the upload is rejected with a clear error.
- No online lookups (no timezone or place-name lookup).

### Logged hike model (core, internal)

- **LoggedHike:** id, name, type (`PlanType`), date (the first day), optional `plan_id` (unique, one-to-one, `ON DELETE SET NULL` behaviour), raw GPX bytes (a blob, one per uploaded file, or a JSON/zip bundle; the implementer picks one) and ordered Logged stages.
- **LoggedStage:** position, distance (km), ascent (m), `profile_json`, elapsed seconds (nullable) and moving seconds (nullable). A Logged stage's date is the hike date plus (position − 1), so editing the hike date shifts every day together.
- Deleting a Plan keeps its Logged hike and clears the link. Deleting a Logged hike leaves its Plan alone.

### Date rules when logging

- A typed date wins. Otherwise the date is the local date of the first timestamp. If there's neither, the dialog is shown again with an error asking for a date.
- A blank name takes the GPX track name. If there isn't one either, the dialog is shown again with an error asking for a name.

### Completed plan rule

- `core/completion.py`: a Plan is completed when it **has a Logged hike, or** its last day is before today. This affects Upcoming, Linked hikes (they tick) and the nudge. `GLOSSARY.md` is updated to match.

### Planner interface additions

- `log_hike(name: str | None, type: PlanType, gpx_files: list[bytes], date: date | None, plan_id: int | None = None) -> LoggedHikeSummary` raises a domain error for a missing date or name, invalid GPX, a timestamp-less file mixed with others, or a Plan that's already logged.
- `get_logged_hike(id) -> LoggedHikeDetail` returns totals, Logged stages (each with date, distance, ascent, elapsed, moving and the Naismith estimate at the default pace factor), the profile, highest point, the linked Plan (id and name, if any) and the trained flag.
- `update_logged_hike(id, name, type, date)`, `replace_logged_hike_gpx(id, gpx_files)` and `delete_logged_hike(id)`.
- `logbook()` returns Logged hikes, newest first. Each entry has id, name, type, date, distance, ascent, days, highest point, moving time (None without timestamps) and trained (the linked Plan has training on).
- `summit_board(year)` is built from Logged hikes. Its records link to Logged hikes, and the year filter uses the Logged hike's date.
- `unlogged_completed_plans()` returns Completed plans with no Logged hike, for the nudge.
- `PlanDetail` gains `logged_hike_id: int | None` and a `can_log` flag (start date ≤ today and not yet logged).

### Web

- **"Log a hike" dialog** opens from a button on the Logbook header. It has name (optional), type, GPX files (`multiple`, required) and date (optional). On success it redirects to the Logged hike page. On error it shows the dialog's errors (follow the existing bad-request pattern).
- **Logged hike page** (`/logged/<id>`): totals, the Chart.js profile, a per-day table (date, distance, ascent, elapsed, moving, Naismith estimate), an edit drawer (name, type, date), Replace GPX, Delete, and a link to the Plan when there is one.
- **Plan page:** "Log this hike" appears when `can_log`. It opens the dialog with name and type prefilled and the plan id hidden. Once logged, it's replaced by a link to the Logged hike.
- **Home:** Logbook rows link to Logged hike pages and gain a moving-time column. A "Log this hike" nudge lists unlogged Completed plans.

## Testing Decisions

- **Core,** through `Planner.in_memory(today=...)` in `tests/core/`:
  - Type defaults for every type. Expedition rows are migrated to High-altitude summit, and their altitude ticks are kept. The altitude checklist appears only for High-altitude summit.
  - Date from timestamps, typed-date override, and the missing-date and missing-name errors. The name is prefilled from the track name.
  - A multi-day GPX splits by local day. Elapsed and moving times are right. A timestamp-less GPX gives one stage with no times.
  - Several files merge in order. A timestamp-less file mixed with others is rejected.
  - The Logbook and Summit board use Logged hikes only. The trained flag follows the linked Plan.
  - Logging a Plan completes it early, and Linked hikes tick. A Plan can't be logged twice. Deleting the Plan keeps its Logged hike.
  - Editing the date shifts the stage dates. Replacing the GPX recalculates the figures.
  - New GPX fixtures: timestamped single-day, timestamped two-day, and two single-day files. The existing fixtures cover timestamp-less input.
- **Web** smoke tests in `tests/web/` (wiring only): the Log a hike POST redirects, a bad upload shows an error, the Logged hike page returns 200, and "Log this hike" appears and disappears correctly.

## Out of Scope

- Manual logging without a GPX (historical hikes with no recording).
- Duplicate detection: the same GPX can be logged twice.
- Linking a Logged hike to a Plan from the Logbook dialog. Linking happens only through the Plan page.
- Descent, maps, start/end place names, heart rate, cadence and speed.
- Real local timezones for hikes abroad.
- Comparing a Plan's planned Stages with its Logged stages.

## Further Notes

- **Source:** grilling session of 2026-11-28/29.
- **Data impact:** the Logbook will be empty until hikes are logged. The existing Ben Lawers plan (Munro, 2026-05-02) shows in the nudge.
- **Glossary:** adds Logged hike and Logged stage, and changes Completed plan, Logbook and Summit board.
