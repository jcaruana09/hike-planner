# 07: Edit a week and regenerate from week N

**What to build:** As a hiker I can edit any single week's sessions: add, remove or change sessions, adjust their volume, and set an optional free-text note. Edits apply to that week only, and the week is marked "edited". I can also regenerate the plan from week N onward, which rebuilds later weeks but leaves edited weeks untouched.

**Blocked by:** 05 (Generate a training plan)

**Status:** ready-for-agent

- [ ] A week's sessions, volumes and notes can be edited without affecting other weeks
- [ ] Edited weeks are flagged and visibly marked "edited"
- [ ] Regenerating from week N rebuilds unedited weeks ≥ N with the generation rules
- [ ] Regeneration leaves edited weeks and weeks before N unchanged
- [ ] Planner-service tests cover editing and regeneration with edited weeks preserved
