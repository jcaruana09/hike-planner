# Spec: Trailhead UI (rebuild the home and plan pages)

**Status:** ready-for-agent

## Problem Statement

The app works, but it looks like a default daisyUI template and is hard to read:

- **Training has no hierarchy.** The settings form and the "restart progression" form sit above the weeks. Every week card has the same weight, so the first thing I see is controls, not what to do this week.
- **The plan page is one long scroll.** Elevation, Stages, Training and Altitude are stacked cards. Budget and Equipment are coming, and scrolling past everything to reach one section won't work.
- **My Plans is a stock table** next to two permanent form cards (New plan, Personal settings). It shows nothing about what I've done or what's coming.

## Solution

Rebuild the home page and the plan page in the **Trailhead+** design chosen in the UI prototype (variant E on branch `prototype/ui-styles`; the verdict is in that branch's `.scratch/ui-styles/notes.md`). It keeps the current stack (Flask, Jinja, Tailwind, daisyUI, HTMX, Chart.js) and adds a custom theme.

- **Home** has four parts:
  - a **Summit board** of all-time and this-year stats;
  - a **Next up** card for the nearest planned hike;
  - an **Upcoming** calendar list of planned hikes;
  - a **Logbook** of completed hikes, grouped by year.
- **Plan page** is a sidebar shell with one section shown at a time: Overview, Route, Training and Altitude (expeditions only).
  - Training puts the selected week first, picked from a minimal dot timeline.
  - Settings move into an "Adjust plan" drawer.

The Logbook and Summit board are built only from **Completed plans**. Logging a hike after the fact is a later feature. Terms follow `GLOSSARY.md`.

## User Stories

1. As a hiker, I want a Summit board with my total distance, elevation gain, hike count, days on trail, highest point and longest hike, so that I can see what I've achieved.
2. As a hiker, I want to switch the Summit board between all time and the current year, so that I can track this year on its own.
3. As a hiker, I want my highest point to stand out in a different colour, so that it reads as the headline achievement.
4. As a hiker, I want a chart of distance per month (this year) or per year (all time), so that I can see when I've been active.
5. As a hiker, I want my nearest planned hike shown large, with a countdown, its distance, ascent and days, and its training progress and next week's sessions, so that what's next is obvious.
6. As a hiker, I want my planned hikes listed in date order as calendar entries, so that I can see what's coming at a glance.
7. As a hiker, I want my completed hikes in a Logbook grouped by year, with yearly totals, so that I can look back.
8. As a hiker, I want hikes I trained for marked in the Logbook, so that I can tell them apart.
9. As a hiker, I want to create a plan and change my personal settings from dialogs, so that the home page isn't cluttered with forms.
10. As a hiker, I want a plan's sections in a sidebar with a short status beside each (days, sessions done, reminders done), so that I can jump straight to one.
11. As a hiker, I want a plan Overview with the key totals and a Training card (progress, week 1's sessions, a strip of every week), so that I see the state of the plan without opening each section.
12. As a hiker, I want to pick any training week from a dot timeline or with previous and next, and see that week large with its sessions, so that I can look ahead or back.
13. As a hiker, I want deload and taper weeks labelled on the timeline, done and partly done weeks shown by the dot, and the current week marked "now", so that I can read my progress at a glance.
14. As a hiker, I want ticking a session to update the week, its dot and my overall progress straight away, so that the page stays in step.
15. As a hiker, I want to edit the selected week in place, so that I don't lose my position.
16. As a hiker, I want the training settings, regenerate and disclaimer in an "Adjust plan" drawer, so that they're there when I need them and hidden when I don't.
17. As a hiker, I want to add, edit, reorder and delete stages in the Route section, next to the elevation profile, so that route editing lives with the route.
18. As a hiker, I want to see daily ascent bars when a plan has no GPX profile, so that the Route section is still useful.
19. As a hiker, I want to edit a plan's name, type, date and pace, or delete it, from an "Edit plan" dialog, so that it's reachable from every section.
20. As a hiker, I want each section to have its own URL, so that reloading or bookmarking keeps me where I was.

## Implementation Decisions

### Look

- **Theme:** a custom daisyUI theme `trail`, defined in `base.html`:
  - primary forest green, secondary ochre (also used for the highlighted highest point), accent lake blue;
  - warm off-white backgrounds;
  - larger rounding;
  - colour values from `web/templates/prototype/a/_head.html` on the prototype branch.
- **Font:** Manrope from Google Fonts, with tabular numerals for figures.
- **Assets:** the CDN pins stay (daisyUI 4.12.24, Tailwind 3.4.17, HTMX 2.0.4, Chart.js 4.4.7). Theme CSS and the small amount of custom CSS (timeline, week strip) go in one `web/static/app.css`.
- **Width:** desktop only. There is no mobile layout, and the plan shell assumes a wide screen. Light theme only.

### Templates and routes

- **Templates:** two shells.
  - `base.html` has a top header with the logo, a "New plan" button and a settings icon. It's used by the home page.
  - `plan_base.html` has a sticky left sidebar. It's used by every plan section.
- **Plan sections are separate server routes:**
  - `GET /plans/<id>` Overview, `GET /plans/<id>/route`, `GET /plans/<id>/training`.
  - `GET /plans/<id>/altitude` returns 404 unless the plan has an altitude checklist.
  - The sidebar links to these URLs and highlights the current one.
  - Adding Budget or Equipment later means adding a route, a sidebar entry and an Overview tile.
- **Existing POST routes keep their URLs and behaviour.** Their redirects go to the section the change belongs to:
  - stage changes → Route;
  - training settings and regenerate → Training;
  - plan edit → Overview;
  - delete → home;
  - settings → home.
- **The current single `plan.html`** and the permanent New plan and Personal settings cards are removed.

### Home page

- **Summit board:** a green banner with the title, an All time / current-year toggle, and the big distance figure.
  - It has four stat tiles: highest point (ochre, with the hike's name), elevation gain, longest hike (with name), and days on trail.
  - Beside them is a bar chart: per month for the year, per year for all time.
  - The toggle switches between two server-rendered panels with a few lines of JS. It makes no request.
- **Next up:** the nearest Upcoming plan as a large card:
  - name, type badge, date, days to go;
  - distance, ascent and days, with an elevation sparkline (or stage-ascent bars when there's no profile);
  - if training is on: a progress ring, "x/y sessions", "starts in N days" or "underway", and the next unfinished week's sessions as chips.
  - With no Upcoming plans, show an empty state that opens the New plan dialog.
- **Upcoming:** every Upcoming plan as a calendar entry (month, day, year), with name, type, "in N days" and a thin training-progress bar, plus a final "Plan a hike" row.
- **Logbook:** a full-width table of Completed plans, newest first, grouped by year.
  - Each year header shows the hike count, total km and total ascent.
  - Columns: date, name (links to the plan), type, distance, ascent, highest point (blank without GPX), days, and a "trained" badge.
- **Dialogs:** New plan (posts `create_plan`) and Personal settings (posts `update_settings`), as daisyUI modals.

### Plan page

- **Sidebar:**
  - logo, "← All hikes", plan name, type badge, date, days to go;
  - the section nav with a status beside each: days for Route, sessions done for Training, reminders done for Altitude;
  - an "Edit plan" button that opens a dialog with name, type, date, pace override and delete.
- **Overview:**
  - a row of totals: distance, ascent, walking time, days;
  - the Training card, two rows tall: progress ring, "x/y sessions · N weeks", week 1's sessions, a strip of every week coloured by done, partial, deload or taper, and the start date;
  - a Route tile (sparkline or daily ascent bars) and, for expeditions, an Altitude tile. Each tile links to its section.
  - Training off shows a compact "Set up training" tile.
- **Route:**
  - the Chart.js elevation profile, or labelled daily ascent bars when no stage has a profile;
  - the stages table with the existing inline editing, Replace GPX, move up and down, delete, and missing-ascent warnings;
  - an "Add a stage" card with GPX upload and manual entry. All of these restyle the existing forms.
- **Training:**
  - **Header:** "N weeks · fitness start · hike in N days", overall progress, and an "Adjust plan" button. The button opens a right-hand drawer holding the training toggle, length and fitness form, the regenerate form and the disclaimer.
  - **Dot timeline:** one dot per Week.
    - Selected is filled primary and enlarged, done is filled, partial is half-filled.
    - Deload and taper are labelled above the dot, and the current week has a "now" tag.
    - Off-grid History weeks appear in date order, marked "earlier" or "outside plan" instead of a number.
  - **Selected week card:** dates, Week title (via `_week_title.html`), kind and "this week" badges, "x/y" done, and the sessions with tick boxes. Linked hike sessions link to their plan and are disabled.
  - **Card footer:** "Edit" swaps in `_week_edit.html` (restyled) via HTMX, as now, plus "Previous week" and "Next week".
  - **Week selection is client-side:**
    - All Weeks are rendered, and only the selected one is shown.
    - The selection lives in the URL hash (`#week-N`) so a reload keeps it. The default is week 1, not the current week.
  - **HTMX:**
    - A tick swaps the week card.
    - It updates the overall progress, the sidebar Training status and that week's dot out-of-band.
    - A week save does the same.
  - **Training off:** an empty state with a "Set up training" button that opens the drawer.
- **Altitude:** the checklist restyled as a card with HTMX ticks, plus the disclaimer.

### Planner interface (core)

The Planner gets new read operations. The web layer does presentation only: it builds sparklines, chart scales and formatting.

- **Completed plan:** a Plan whose last day (start date plus one day per Stage, minimum one) is before today. This is the rule `schedule.hike_done` uses today. It moves to one shared helper, used by both Linked hikes and the operations below. An **Upcoming plan** is any Plan that isn't completed.
- **`upcoming_plans()`:** Upcoming plans ordered by start date, each with:
  - its summary, totals, days to go, stage ascents and elevation profile;
  - if training is on: completed and total sessions, length, first week's start date, and the first unfinished Week (its view).
- **`logbook()`:** Completed plans, newest first, each with id, name, type, start date, distance, ascent, days, highest point and whether it had training.
  - Highest point is the maximum GPX elevation across its Stages. It's empty when no Stage has a profile.
- **`summit_board(year: int | None)`:** totals over Completed plans that start in `year`, or all of them for `None`.
  - It returns distance, ascent, hike count and days on trail.
  - It also returns the highest point and the longest hike, each with its plan's name; they're empty when there are none.
  - Its chart buckets are 12 months for a year, or one per year (from the first completed plan's year to today's year) for all time.
- Existing operations are unchanged, apart from removing the duplicated "is this hike over" rule.

### Removal

- The prototype isn't merged. Nothing from `web/prototype.py`, the variant switcher or `?variant=` reaches master.
- Templates are rebuilt properly, with the prototype as visual reference only.

## Testing Decisions

- **Core:** behaviour is tested through the `Planner` interface against `Planner.in_memory(today=...)`, in `tests/core/`.
  - A plan whose last day is today is still Upcoming. It's Completed the day after.
  - A multi-stage plan's completion counts its Stages.
  - The Logbook is newest first, and the trained flag follows whether training is on.
  - Highest point comes from GPX elevation, and is empty for manual-only plans.
  - The Summit board filters by year (start date). All-time totals add up, and the highest and longest name the right plans.
  - Month buckets cover all 12 months. Year buckets span the first completed year to today's year.
  - `upcoming_plans` orders by date and reports days to go, training progress and the first unfinished week.
  - The existing Linked-hike tests still pass on the shared completion helper.
- **Web:** Flask test-client smoke tests in `tests/web/`, for wiring only.
  - The home page renders with no plans, with only Completed plans, and with only Upcoming plans.
  - Each plan section returns 200.
  - Altitude returns 404 for a non-expedition plan.
  - POST routes redirect to their section.
  - A tick response includes the out-of-band progress and dot fragments.
- **Visual:** check against the prototype screenshots by running the app. There are no automated visual tests.

## Out of Scope

- **Logging a hike after the fact** (a hike without a Plan). The Logbook and Summit board use Completed plans only, for now.
- **A dedicated completed-hike page.** A Completed plan opens the same plan page.
- **Budget and Equipment.** See Further Notes.
- Mobile and tablet layouts, and a dark theme.
- Defaulting the selected week to the current week. It stays week 1, with the "now" marker only.
- Any change to training, schedule or stage rules.

## Further Notes

- **Source:** the UI grilling and prototype session of 2026-11-28.
  - The prototype is on branch `prototype/ui-styles`. Variant E is the target, latest commit `4a8fb3e`.
  - To compare, run the app in debug mode on that branch and open `/?variant=e`.
- **Planned: Budget and Equipment sections.** These are not built here, so they're recorded to make sure they aren't forgotten. Each needs its own spec, because each brings new domain concepts and storage.
  - Each one adds a plan section route, a sidebar entry with a status, and an Overview tile, using the shell this spec builds.
  - **Budget**, as prototyped in variant E (D's structure in Trailhead style):
    - header "£committed of £total";
    - a "By category" card with a stacked bar and a legend showing each category's amount and share, plus "still estimated";
    - a line-item table with a category colour key, item, status (paid, booked, deposit, estimate) and cost, with a total row.
    - The sidebar status is the total.
    - The Overview tile shows committed of total, with a bar.
  - **Equipment**, as prototyped in variant A:
    - "x/y packed · kg total";
    - items grouped (clothing, sleep, carry, health, electronics) as checklist cards, each item with its weight.
    - The sidebar status is packed of total.
    - The Overview tile shows packed of total and the weight, with a bar.
- **Open question for a later spec:** is a logged hike the same concept as a Completed plan, or something separate that the Logbook merges in?
- **Glossary:** this spec adds Completed plan, Upcoming plan, Summit board and Logbook to `GLOSSARY.md`.
