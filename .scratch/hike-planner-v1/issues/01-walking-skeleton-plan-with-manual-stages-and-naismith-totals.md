# 01: Walking skeleton: Plan with manual Stages and Naismith totals

**What to build:** The first thin end-to-end path through the app, plus the project scaffolding. Set up the `core` package (pure Python, no Flask) holding the planner service and SQLAlchemy/SQLite persistence, the thin `web` Flask package with HTMX, and a base layout using Tailwind + DaisyUI from CDN (no build step). Add pytest.

As a hiker I can create a Plan (name, type: Munro / UK trail / thru-hike / expedition, start date), see a list of my Plans, open a Plan, and add Stages by manual entry (distance in km, ascent in m). The Plan page shows per-Stage and total distance, ascent, Naismith time and number of days. Time = (distance / 5 km/h + ascent / 600 m per hour) × pace factor, using a personal default pace factor setting.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Project runs locally with Flask; `core` has no Flask imports
- [ ] A Plan can be created with name, type and start date, and appears in the Plan list
- [ ] Manual-entry Stages can be added to a Plan in order
- [ ] Plan page shows per-Stage and total distance (km), ascent (m), Naismith time and number of days
- [ ] Naismith time applies the personal default pace factor, which the user can set
- [ ] Planner-service pytest tests run against in-memory SQLite through its public interface only
- [ ] A Flask test-client smoke test confirms the Plan list and Plan pages render
- [ ] Pages are styled with Tailwind + DaisyUI
