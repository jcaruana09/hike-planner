# 0001: A Logged hike is a separate entity from a Plan

**Status:** accepted (2026-11-29)

## Context

The Logbook and Summit board were built from Completed plans, meaning planned Stages counted once the date had passed. That left two gaps: there was no way to backfill hikes that never had a Plan, and the figures were the planned route rather than what was walked. The trailhead-ui spec left open whether a logged hike is the same concept as a Completed plan.

## Decision

A **Logged hike** is its own entity, built from an uploaded GPX of a hike that has been walked. A **Plan** is about preparation (route, training and, later, budget). A Logged hike may link one-to-one to a Plan (logging from the plan page), but it doesn't need one. The Logbook and Summit board are built only from Logged hikes. A Plan with a Logged hike counts as completed straight away.

## Consequences

- Historical hikes can be backfilled without inventing a Plan, and figures come from recorded data, including actual time.
- A Completed plan that isn't logged drops out of the Logbook, so the home page nudges the user to log it.
- Planned Stages and Logged stages are separate tables, so the Stage-like logic (profile, ascent, Naismith) is shared through `core/gpx.py` and helpers, not through a common model.
- Deleting a Plan keeps its Logged hike, and the record of what was walked outlives the preparation.
