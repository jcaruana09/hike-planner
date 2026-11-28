# Spec: Hike Planner v1 (plans, stages, Naismith timing, training plans)

**Status:** ready-for-agent

## Problem Statement

I'm planning a year of hikes for 2027: Scottish Munros, UK long-distance trails, thru-hikes and a Kilimanjaro expedition. Right now the route data (GPX files, operator itineraries), time estimates and training preparation are scattered across apps, spreadsheets and notes. I can't see in one place how long each stage will take, what the whole trip adds up to, or whether my training is on track for the start date. Building a sensible, progressive training plan that counts back from each hike date and copes with edits, date changes and overlapping hikes is tedious to do by hand.

## Solution

A personal, locally-run web app (laptop/desktop, single user) for planning hikes. I create a **Plan** of a given type (Munro / UK trail / thru-hike / expedition) with a start date and one or more **Stages**. Stage route data comes from a GPX upload or, as a fallback, manual entry. The app computes distance, ascent and Naismith-based time per stage and in total, then shows an elevation profile chart. Any plan can optionally have a **Training plan**: a weekly checklist of sessions generated backwards from the hike start date, with sensible progression, deloads and a taper. I can tick sessions off, edit individual weeks, regenerate from a given week, and change the plan length without losing my progress. Other hikes that fall inside a training window appear as long-hike sessions and are auto-ticked when completed. Kilimanjaro plans also get an altitude reminders checklist.

This v1 is also a deliberately thin, properly styled end-to-end prototype on Flask + HTMX. Planning Kilimanjaro end-to-end in it will decide whether the frontend stays on Flask or moves to a JS frontend.

## User Stories

### Plans

1. As a hiker, I want to create a Plan with a name, a type (Munro, UK trail, thru-hike, expedition) and a start date, so that each hike I'm considering has its own home.
2. As a hiker, I want to see a list of all my Plans with their type and start date, so that I can get an overview of my 2027 hiking year.
3. As a hiker, I want to open a Plan and see its full details on one page, so that I don't have to piece the trip together from multiple screens.
4. As a hiker, I want to edit a Plan's name, type and start date, so that I can correct mistakes or follow changes to my schedule.
5. As a hiker, I want to delete a Plan, so that hikes I've abandoned don't clutter my list.
6. As a hiker, I want every distance and height shown in metric (km, m), so that figures are consistent with UK maps and guidebooks.

### Stages and route data

7. As a hiker, I want to add one or more Stages to a Plan, so that I can model single-day and multi-day hikes alike.
8. As a hiker, I want to upload a GPX file for a Stage, so that its distance, ascent and elevation profile come from real route data.
9. As a hiker, I want the app to smooth GPX elevation noise (about a 5 m threshold) when computing ascent, so that GPS jitter doesn't inflate total ascent.
10. As a hiker, I want a warning when an uploaded GPX has no elevation data, so that I know the ascent figure can't be computed from it.
11. As a hiker, I want to enter ascent manually for a Stage whose GPX has no elevation, so that its time estimate is still meaningful.
12. As a hiker, I want to create a Stage by manual entry (distance and ascent) without a GPX, so that I can plan trips like Kilimanjaro from an operator's itinerary.
13. As a hiker, I want to define the days/stages of a multi-day trip myself, so that the split matches my real itinerary.
14. As a hiker, I want to reorder, edit and delete Stages, so that I can refine the itinerary as plans change.
15. As a hiker, I want to replace a Stage's GPX with a new file, so that I can switch to an updated or alternative route.

### Timing and totals

16. As a hiker, I want each Stage's time estimated with Naismith's rule (5 km/h plus 1 hour per 600 m ascent), so that I have a standard, well-understood estimate.
17. As a hiker, I want to set a personal default pace factor that multiplies Naismith times, so that estimates reflect how fast I actually walk.
18. As a hiker, I want to override the pace factor for an individual Plan, so that I can allow for heavy packs, altitude or a slower group on that trip.
19. As a hiker, I want to see distance, ascent and estimated time for each Stage, so that I can judge each day's effort.
20. As a hiker, I want to see total distance, total ascent, total time and the number of days for the whole Plan, so that I understand the size of the trip.
21. As a hiker, I want an elevation profile chart for the Plan built from its GPX data, so that I can see where the big climbs fall.
22. As a hiker, I want manual-entry Stages included in totals even though they don't appear on the elevation chart, so that the totals stay complete.

### Training plan setup

23. As a hiker, I want a "Training plan" toggle on every Plan regardless of type, so that I can choose to train for any hike, including a Munro.
24. As a hiker, I want the toggle to default to on for thru-hikes and expeditions and off for Munros and UK trails, so that the default matches how demanding each type usually is.
25. As a hiker, I want the training plan to be generated as a weekly checklist counting back from the hike start date, so that it finishes exactly when the hike begins.
26. As a hiker, I want sensible default training lengths (Munro 6 weeks, UK trail 6, thru-hike 16, Kilimanjaro/expedition 16), so that I get a reasonable plan without configuring anything.
27. As a hiker, I want to override the training plan length for a Plan, so that I can fit it to the time I actually have.
28. As a hiker, I want to set a personal starting fitness level (Beginner / Regular / Fit), so that week 1 volume matches where I'm starting from.
29. As a hiker, I want to override the starting fitness level per Plan, so that I can account for fitness changing over the year.
30. As a hiker, I want sessions of these types: Strength, Cardio (minutes), Incline/stairs (minutes), Long hike/weighted walk (hours + pack kg) and Rest/taper, so that the plan covers the conditioning hiking needs.
31. As a hiker, I want each session to optionally carry a free-text note, so that I can add reminders or context without the app prescribing exercises.

### Training progression

32. As a hiker, I want training volume to rise about 10% per week, so that I build fitness steadily without overdoing it.
33. As a hiker, I want every 4th week to be a deload week, so that I recover and lower my risk of injury.
34. As a hiker, I want a 1–2 week taper before the hike, so that I arrive fresh rather than fatigued.
35. As a Beginner, I want week 1 to start light (for example 1 strength + 2×30 min cardio), so that the plan is achievable from day one.
36. As a Fit hiker, I want week 1 to start at a higher volume (for example 2 strength + 2×60 min cardio + 1 long hike), so that the plan actually challenges me.

### Tracking

37. As a hiker, I want to tick a checkbox for each completed session, so that I can track what I've done.
38. As a hiker, I want ticking a session to update the page in place without a full reload, so that logging feels quick.
39. As a hiker, I want to untick a session I ticked by mistake, so that my record stays accurate.
40. As a hiker, I want to see a completion count for each week, so that I know whether I'm keeping up week to week.
41. As a hiker, I want to see an overall completion count for the training plan, so that I can judge my readiness for the hike.

### Editing and regeneration

42. As a hiker, I want to edit any week's sessions and volumes, so that I can fit training around real life.
43. As a hiker, I want my edits to apply only to that week, and the week to be marked "edited", so that I can see which weeks I've customised.
44. As a hiker, I want to regenerate the plan from week N onward, so that I can reset future training after illness or a break.
45. As a hiker, I want regeneration to preserve weeks I've edited, so that my customisations aren't lost.
46. As a hiker, I want past weeks, ticks and edited weeks kept when I change the plan length or the hike date, so that my history is never lost.
47. As a hiker, I want only future, unedited weeks to regenerate around a new hike date or length, so that the plan adapts without wiping my progress.
48. As a hiker, I want to turn off the training plan on a Plan, so that I can drop training I no longer need.

### Overlapping hikes

49. As a hiker, I want another of my hikes that falls inside a training window to appear as that week's long-hike session, so that my real hikes count as training.
50. As a hiker, I want that overlapping-hike session auto-ticked once the hike is completed, so that I don't have to log it twice.

### Kilimanjaro / expedition extras

51. As a Kilimanjaro hiker, I want an altitude reminders checklist on the Plan, so that I remember altitude-specific preparation.
52. As a hiker, I want a clear "general conditioning guidance, not medical advice" note on training plans, so that I treat the plan as guidance.

### Prototype evaluation

53. As the developer-owner, I want the prototype styled properly with Tailwind + DaisyUI, so that the Flask-vs-JS comparison judges the real experience rather than unstyled pages.
54. As the developer-owner, I want to plan Kilimanjaro end-to-end in the prototype, so that I can decide whether styling, the chart or the training grid justify moving to a JS frontend.
55. As the developer-owner, I want all domain logic kept free of Flask, so that a later JS frontend can reuse it unchanged behind a JSON API.

## Implementation Decisions

- **Stack:** Flask + Jinja + HTMX for the web layer, SQLite via SQLAlchemy for persistence, and `gpxpy` for GPX parsing. Tailwind + DaisyUI and Chart.js load from a CDN, so there's no Node toolchain or build step. Python 3.12.
- **Two packages:**
  - **core:** pure Python domain logic and persistence: GPX stats, Naismith timing, and training plan generation and progression. It must not import Flask.
  - **web:** a thin Flask layer that renders pages and HTMX fragments by calling core. It holds no domain rules.
- **Planner service (the deep module):** a single service in core is the public interface for everything the web layer does. Plan CRUD, Stage creation from GPX or manual entry, Stage reorder/edit/delete, computed per-Stage and total figures (distance, ascent, time, days), elevation profile data, pace factor and fitness settings, the training toggle, generation, week edit, regenerate from week N, resize/re-date, ticking/unticking, completion counts, overlapping-hike sessions and the altitude reminders checklist. Internal helpers (GPX smoothing, Naismith, progression) sit behind it.
- **Domain model:**
  - **Plan:** name, type (Munro / UK trail / thru-hike / expedition), start date, optional pace factor override, optional fitness level override, training enabled flag, optional training length override, and 1..N ordered Stages.
  - **Stage:** order, source (GPX or manual), distance (km), ascent (m), and optional elevation profile points kept from the GPX. A GPX Stage without elevation is flagged and accepts a manual ascent.
  - **Training plan:** belongs to a Plan and is made of Weeks counted back from the start date.
  - **Week:** index relative to the hike, an "edited" flag, and Sessions.
  - **Session:** type (Strength, Cardio, Incline/stairs, Long hike/weighted walk, Rest/taper), volume (minutes, or hours + pack kg as appropriate), an optional note, a ticked flag, and an optional link to another Plan when it represents an overlapping hike.
  - **Personal settings:** default pace factor and default starting fitness level.
- **GPX processing:** parse with `gpxpy` and compute distance and ascent with roughly 5 m elevation smoothing. If elevation is missing, return a warning and leave ascent for manual entry. No online elevation lookup.
- **Timing:** time = (distance / 5 km/h + ascent / 600 m per hour) × pace factor. The pace factor resolves to the Plan override if set, otherwise the personal default.
- **Training generation:** the default length depends on Plan type (6 / 6 / 16 / 16 weeks) and can be overridden. Week 1 volume comes from the fitness level (Beginner / Regular / Fit). Volume grows about 10% per week, every 4th week is a deload, and the final 1–2 weeks taper. Generation is deterministic for the same inputs.
- **Regeneration rules:** regenerate from week N rebuilds weeks ≥ N but leaves edited weeks unchanged. Changing the length or start date keeps past weeks, ticks and edited weeks, and regenerates only future unedited weeks against the new hike date.
- **Overlapping hikes:** when another Plan's start date falls inside a training window, that week's long-hike session represents that hike. It is auto-ticked once that hike's date has passed (the hike counts as completed).
- **Training toggle default:** on for thru-hike and expedition, off for Munro and UK trail. The user can change it on any Plan.
- **Altitude reminders:** a checklist shown on Kilimanjaro/expedition Plans.
- **Ticking via HTMX:** ticking or unticking a session returns the updated week fragment (sessions plus that week's completion count) for an in-place swap.
- **Units:** metric only, everywhere.
- **Elevation chart:** one Chart.js elevation profile per Plan, built from the profile data of its GPX Stages.
- **Future-proofing:** if the frontend moves to JS later, core goes behind a JSON API (Flask or FastAPI) unchanged and only the frontend is rewritten.

## Testing Decisions

- **What makes a good test:** it exercises external behaviour through the public interface and asserts on observable results (computed figures, generated weeks, preserved ticks), never on internal helpers or how storage is laid out. Tests should survive refactoring of the internals.
- **Primary seam: the planner service in core.** pytest tests against in-memory SQLite, using small GPX fixture files (with elevation, without elevation, noisy elevation). Coverage: Plan and Stage creation, GPX import and smoothing, the no-elevation warning and manual ascent, manual-entry Stages, per-Stage and total figures, Naismith timing with default and overridden pace factors, toggle defaults per type, generation (lengths, fitness-based week 1, ~10% progression, deloads, taper), editing a week, regenerating from week N with edited weeks preserved, resizing and re-dating with history preserved, ticking and completion counts, overlapping-hike sessions and auto-ticking, and the altitude reminders checklist.
- **Thin secondary seam: Flask test client.** A few smoke tests that check the main pages render and that the HTMX tick endpoint returns the updated week fragment. These check wiring only; domain behaviour is not re-tested here.
- **Prior art:** none yet. This is a greenfield repo, so these tests set the pattern.

## Out of Scope

- Maps and route visualisation beyond the elevation profile
- Weather
- Gear lists
- Budget and permits
- A Munro reference list
- Online elevation lookup
- Detailed workout logging (weights, heart rate, per-session logs beyond ticks and notes)
- Imperial units
- Auto-splitting multi-day routes into stages
- Sharing, multi-user, mobile and offline use
- Detailed exercise prescriptions or medical guidance
- The 2027 calendar view of all hikes (planned as the first post-v1 addition)

## Further Notes

- **Flask vs JS decision:** after planning Kilimanjaro end-to-end in this prototype, move to a JS frontend only if styling, the chart or the training grid felt painful to build or use. Otherwise stay on Flask. Visual polish is mostly CSS, so a JS framework mainly wins on complex client-side state and component ecosystems.
- **Training toggle default** (on for thru-hike/expedition, off for Munro/UK trail) was recommended during design but never explicitly confirmed. It's cheap to change if it feels wrong in use.
- Source: `docs/design-notes.md` (grilling session, 2026-11-28).
