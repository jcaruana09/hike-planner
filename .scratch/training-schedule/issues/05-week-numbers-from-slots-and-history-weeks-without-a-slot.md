# 05: Week numbers from Slots, and History weeks without a Slot

**What to build:** As a hiker, week numbers always mean the same position relative to my hike, and a shorter schedule never deletes my ticks.

- A Week's number is its Slot's position, not its position in the stored list.
- When a future History week has no Slot (after a shorter length or an earlier hike):
  - edited-only weeks are dropped;
  - weeks with ticks keep their dates outside the grid.
- History weeks outside every Slot have no number and are shown as "earlier" or "outside plan".
- Regenerate from week N only accepts numbered Slots. It restarts the progression over the non-History Weeks in Slots N and later.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] `WeekView.number` comes from the Slot, and is empty for off-grid History weeks
- [ ] The UI labels off-grid History weeks "earlier" or "outside plan" instead of showing a number
- [ ] Shortening the length drops edited-only future weeks that are left without a Slot, and keeps ticked ones at their dates
- [ ] Regenerate from week N rejects N outside 1..L, uses Slot numbers, and restarts the progression over its target weeks
- [ ] Planner tests cover a shrink with ticked and edited future weeks, and regenerate-from-N after a resize
