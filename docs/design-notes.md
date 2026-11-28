# Hike Planner — Design Notes

Agreed design from a grilling session on 2026-11-28. Source material for `/mattpocock-skills:to-spec`.

## Purpose & users

- Personal tool for planning 2027 hikes: Scottish Munros, UK trails, thru-hikes, Kilimanjaro.
- Single user (the owner), laptop/desktop, run locally. No sharing or mobile in v1.

## Stack (prototype)

- Flask + Jinja + HTMX; SQLite via SQLAlchemy; `gpxpy` for GPX parsing.
- Tailwind + DaisyUI and Chart.js loaded from CDN — no Node, no build step.
- Layout:
  - `core/` — pure Python domain logic (GPX stats, Naismith timing, training generation/progression). No Flask imports. pytest tests.
  - `web/` — thin Flask layer over `core/`.
- If the project later moves to a JS frontend, `core/` goes behind a JSON API (Flask or FastAPI) unchanged; only the frontend is rewritten.
- Existing venv was Python 3.12 (3.14 also installed on the machine).

## Plans & Stages

- A **Plan** has a type (Munro / UK trail / thru-hike / expedition), a start date, and 1..N **Stages**.
- Stage route data comes from **GPX upload** (primary) or **manual entry** (fallback, e.g. Kilimanjaro operator itinerary).
- GPX elevation smoothing with ~5 m threshold. If a GPX has no elevation → warn and allow manual ascent entry. No online elevation lookup.
- Time per stage via **Naismith's rule** (5 km/h + 1 h per 600 m ascent) × a **pace factor** (personal default, overridable per plan).
- Multi-day: user defines the days/stages; app computes per-stage and total figures. No auto-splitting in v1.
- Plan page shows per-stage and total distance, ascent, time, number of days, and **one elevation profile chart** (Chart.js) from GPX data.
- **Metric units only** (km, m).

## Training plans

- **Optional for every plan.** A "Training plan" toggle per plan; any type (including Munro) may have one.
  - Toggle default: **on** for thru-hike and Kilimanjaro/expedition, **off** for Munro and UK trail (recommended default; user had not explicitly confirmed — Q24).
- Generated as a **weekly checklist** counting back from the hike start date.
- Default lengths (user-overridable): Munro 6 weeks, UK trail 6, thru-hike 16, Kilimanjaro 16.
- Session types:
  - Strength
  - Cardio (minutes)
  - Incline / stairs (minutes)
  - Long hike / weighted walk (hours + pack kg)
  - Rest / taper
  - Each session may carry an optional free-text note. No detailed exercise prescriptions.
- Progression: ~10% volume increase per week, deload every 4th week, 1–2 week taper before the hike.
- Starting fitness level (Beginner / Regular / Fit) sets week 1 volume. Personal setting, overridable per plan.
  - e.g. Beginner = 1 strength + 2×30 min cardio; Fit = 2 strength + 2×60 min cardio + 1 long hike.
- **Tickable checkboxes** per session; completion counts per week and overall. No other logging (weights, HR, notes) in v1.
- **Editing**: a user can edit any week's sessions/volume. Edits apply to that week only and mark it "edited".
- **Regenerate from week N**: rebuilds later weeks, preserving edited weeks.
- **Changing plan length**: past weeks, ticks and edited weeks are kept; only future unedited weeks regenerate around the hike date.
- **Overlapping hikes**: another hike falling inside a training window appears as that week's long-hike session, auto-ticked when completed.
- Kilimanjaro also gets an **altitude reminders checklist**.
- General conditioning only, with a "guidance, not medical advice" note.

## Out of scope for v1

Maps, weather, gear lists, budget/permits, Munro reference list, online elevation lookup, detailed workout logging, imperial units, auto-splitting multi-day routes, sharing, mobile/offline.

First post-v1 addition: a **2027 calendar view** of all hikes.

## Flask vs JS decision

- Prototype = thin end-to-end v1, styled properly (Tailwind + DaisyUI) so the comparison is fair.
- Decide after planning one real hike (Kilimanjaro) end-to-end in the prototype.
- Switch to a JS frontend if **styling, the chart, or the training grid** felt painful to build or use; otherwise stay with Flask.
- Note: visual polish is mostly CSS, not Jinja-vs-JS. JS frameworks mainly win on complex client-side state and component ecosystems.

## Proposed test seams (pending user confirmation)

- **Primary seam:** a single planner service in `core/`, exercised against in-memory SQLite with small GPX fixture files. Covers plan/stage creation, GPX import, manual entry, totals and Naismith timings, training toggle, generation, edit week, regenerate from week N, resize, ticking, overlapping-hike sessions. Tests use only its public interface, not internal helpers.
- **Thin secondary:** a few Flask test-client smoke tests (pages render; HTMX tick returns the updated week). Wiring only.

## Next steps

1. Rename the project folder `claude-project` → `hike-planner`, recreate `.venv`, rename the PyCharm module.
2. `git init`, create the GitHub repo, add the remote, install `gh` and run `gh auth login`.
3. Re-run `/mattpocock-skills:setup-matt-pocock-skills` (GitHub issue tracker).
4. Run `/mattpocock-skills:to-spec` using these notes.
