# Spec: Training schedule (one module owns which Weeks a Plan has)

**Status:** ready-for-agent

## Problem Statement

My training is meant to survive changes. When I move a hike, change the training length or fitness, or regenerate after a break, I expect to keep the weeks I've trained in, ticked or edited, and the rest of the schedule to line up neatly before the hike. In practice:

- **Turning training on with a custom length can give the wrong number of weeks.** With a hike on 2027-06-12 and today 2027-05-20, turning training on with 8 weeks shows "8 weeks" above only 6 week cards. The result depends on the order the web form calls three separate settings changes.
- **Moving a hike a few days breaks the grid.** One ticked week can knock out two neighbouring weeks. The result is gaps between weeks, fewer weeks than the length I set, and a build-up that skips straight to the taper.
- **Renaming a hike rebuilds every future week.** Their ids change, so a week card or edit form I already have open stops working.
- **Week numbers shift after a resize,** so "regenerate from week 5" may hit a different week than I meant.
- **Two definitions of history.** An edited week survives a regenerate but can vanish when I move the hike. A week auto-ticked by a completed Linked hike can still be regenerated.

The cause is structural. The rules for which Weeks survive are spread over six helpers in `core/planner.py`, with two conflicting definitions of history, and the web layer decides the order they run in.

## Solution

A single **Training schedule** module decides which Weeks a Plan's schedule has, every time anything that matters changes. It lays the schedule out on **Slots** counted back from the hike date. It keeps **History weeks** under one definition, fills every other Slot with the progression's week for that position, and reuses existing Weeks so their ids survive. The Planner gains one operation for a Plan's training settings, so a form submit reconciles once. Terms follow `GLOSSARY.md`.

## User Stories

1. As a hiker, I want turning training on with a custom length and fitness to always give exactly that many weeks, so that the schedule matches what I asked for.
2. As a hiker, I want my schedule to always show one numbered week per Slot, from week 1 up to the week before the hike, so that the page matches the length I set.
3. As a hiker, I want weeks I've started to keep their real dates, so that my record shows when I actually trained.
4. As a hiker, I want weeks I've edited or ticked in advance to stay at the same distance from the hike when it moves, so that an edited taper week is still my taper week.
5. As a hiker, I want moving my hike to leave no gaps or overlaps between future weeks, so that the schedule stays contiguous.
6. As a hiker, I want regenerated weeks to follow the normal build-up for their position, with the taper just before the hike, so that a change never skips part of the progression.
7. As a hiker, I want renaming a hike or changing its pace factor to leave my training untouched, so that unrelated edits don't rebuild weeks.
8. As a hiker, I want a week card or edit form I have open to keep working after a change, so that I don't hit "not found" errors.
9. As a hiker, I want a week whose Linked hike is complete to count as history, so that it's never regenerated away.
10. As a hiker, I want ticks never deleted by a shorter schedule or an earlier hike date, so that my record of what I did is kept.
11. As a hiker, I want week numbers counted from the Slot grid, so that "regenerate from week N" always means the same week relative to my hike.
12. As a hiker, I want changing my personal default fitness to refresh the future, unedited weeks of every Plan using that default, so that all my schedules reflect it.
13. As a hiker, I want lengthening a schedule to fill the new earlier weeks, even if they're in the past, so that I can tick them retroactively.

## Implementation Decisions

- **Training schedule module:** a new `core/schedule.py`.
  - It works directly on a Plan's stored Weeks (ORM rows) inside the Planner's transaction.
  - There is no separate persistence seam, because SQLAlchemy is the only adapter.
  - The Planner loads the Plan, asks the module to reconcile (or to regenerate from week N), and saves.
  - `core/training.py`'s `generate_weeks` stays as it is and is used by the module.
  - The six helpers (`_sync_training`, `_is_history`, `_is_done_or_started`, `_fill_week`, the `regenerate_from` filter, and the less-than-7-days slot clash) are absorbed.
- **Slots:**
  - A schedule of length L has L Slots. Week 1 starts L weeks before the Plan's start date, and Slot L is the seven days just before it.
  - Every Slot always holds a Week, past Slots included. There is no "fresh schedule" special case.
- **History week:** a Week that has started (`starts_on <= today`), has a ticked Session, has a completed Linked hike in it, or is edited. This is the single definition used everywhere.
- **Reconciliation rules:**
  1. A started week keeps its dates. If it overlaps a Slot, it occupies that Slot: it takes the Slot's number and its place in the progression, and nothing is generated there.
  2. A future History week keeps its position counted back from the hike and moves its dates with that position. Each History week claims exactly one Slot.
  3. If a future History week has no Slot (after a shorter length or an earlier hike):
     - edited-only weeks are dropped;
     - weeks with ticks keep their dates outside the grid.
  4. A History week outside every Slot has no Week number and is shown as "earlier" or "outside plan".
  5. A free Slot gets the progression's spec for its position in a full L-week progression. The progression is not restarted, so the taper stays just before the hike.
  6. The existing non-History Week for a Slot is reused and refilled, so its id survives. Its sessions may be replaced. Weeks are only created or deleted when the number of Slots changes.
- **When reconciliation runs:**
  - It runs when training is enabled, or on a change to:
    - the Plan's start date;
    - its type, only when this changes the default length and there is no length override;
    - the length override;
    - the effective fitness level.
  - Changing the personal default fitness reconciles every training-enabled Plan without a fitness override.
  - Renames and pace-factor changes don't reconcile.
  - Turning training off clears all Weeks, as today. Turning it back on builds a full schedule.
- **Regenerate from week N:**
  - N must be a numbered Slot.
  - The non-History Weeks in Slots N and later are refilled, in order, with a fresh progression of that many weeks from the given fitness. This is a restart, unlike reconciliation.
  - History weeks and Slots before N are untouched.
- **Planner interface:**
  - One operation sets a Plan's training settings (enabled, length override, fitness override) and reconciles once. It replaces `set_training_enabled`, `set_training_length` and `set_plan_fitness`.
  - The per-Plan pace override joins `update_plan`, replacing `set_plan_pace_factor`.
  - The web routes `update_training` and `edit_plan` each make one Planner call.
  - Validation stays the same: length 1–52 and a positive pace factor.
- **Week number:** the Slot's position, not the list position. `WeekView.number` is empty for off-grid History weeks.
- **Naming:**
  - `TrainingPlanView` becomes `TrainingScheduleView`, and `get_training_plan` becomes `get_training_schedule`.
  - The UI heading "Training plan" becomes "Training".
  - The ORM classes `TrainingWeek` and `TrainingSession` keep their names.
- **Schema:** no change expected. The Week number is derived from the Slot grid.

## Testing Decisions

- All new behaviour is tested through the `Planner` interface against `Planner.in_memory(today=...)`, as in `tests/core/`. There are no tests directly against `core/schedule.py`.
- The existing resize, editing, generation and overlapping-hike tests must keep passing. Update them only for the renamed and merged Planner operations.
- New Planner-level tests:
  - turning training on with an 8-week length when weeks have already started gives 8 weeks;
  - with a ticked mid-plan week, moving the hike 3 days later still gives L contiguous, numbered weeks with a correct taper;
  - week ids survive a rename, a pace change, and a refill of the same Slot;
  - a week with a completed Linked hike counts as history;
  - shrinking the length with ticked and edited future weeks keeps the ticked week off-grid and drops the edited-only one;
  - lengthening fills past Slots;
  - changing the personal default fitness reconciles Plans without an override;
  - regenerate-from-N targets Slot numbers after a resize.
- Web smoke tests are updated for the merged training and plan-edit routes. They test wiring only.

## Out of Scope

- Ticking or editing returning plan-level progress in one call, and checking ids against the plan in the URL (architecture review candidate #4).
- Merging the four lookup helpers and NotFound exceptions, and giving "effective setting" a single home (candidate #5).
- Keeping Weeks when training is turned off.
- Storing the Linked hike on the Session. It stays derived on read.

## Further Notes

- Source: the architecture review and grilling session of 2026-11-28 (candidates #1, #2 and #3).
- Glossary terms settled in that session: Training schedule, Slot, Week, Week number, Session, History week, Linked hike.
