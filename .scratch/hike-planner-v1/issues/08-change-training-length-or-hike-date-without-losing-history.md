# 08: Change training length or hike date without losing history

**What to build:** As a hiker I can change a Plan's training length or the hike start date without losing my history. Past weeks, ticked sessions and edited weeks are kept. Only future unedited weeks regenerate around the new hike date or length.

**Blocked by:** 06 (Tick sessions with HTMX, plus completion counts), 07 (Edit a week and regenerate from week N)

**Status:** ready-for-agent

- [ ] Changing the training length keeps past weeks, ticks and edited weeks
- [ ] Changing the hike start date keeps past weeks, ticks and edited weeks
- [ ] Future unedited weeks regenerate so the plan still ends at the hike start date
- [ ] Planner-service tests cover lengthening, shortening and re-dating with ticks and edited weeks in place
