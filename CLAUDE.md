# hike-planner

Personal hike planning app. `core/` is pure-Python domain logic behind one `Planner` service (no Flask imports); `web/` is a thin Flask + Jinja + HTMX layer over it.

## Commands

- Set up: `py -3.12 -m venv .venv` then `.venv/Scripts/python.exe -m pip install -e .[dev]`
- Run: `.venv/Scripts/python.exe -m flask --app web run --debug` (SQLite DB in `instance/`)
- Test: `.venv/Scripts/python.exe -m pytest`
- Typecheck: `.venv/Scripts/python.exe -m mypy`

## Testing seams

- Primary: the `Planner` public interface, against `Planner.in_memory()` (tests in `tests/core/`).
- Secondary: Flask test-client smoke tests for wiring only (tests in `tests/web/`).

## Agent skills

### Issue tracker

Issues live as local markdown files under `.scratch/<feature-slug>/` (spec in `spec.md`, tickets in `issues/NN-<slug>.md`). See `docs/agents/issue-tracker.md`.

### Triage labels

Uses the five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one root `GLOSSARY.md` plus `docs/adr/` (created as needed). See `docs/agents/domain.md`.
