# 02: One operation for a Plan's training settings

**What to build:** As a hiker, when I submit the training form (enabled, length override, fitness override), the Planner applies all three settings in one transaction and reconciles once. The result no longer depends on the order of the calls. The per-Plan pace override also joins `update_plan`, so editing a Plan is one call too.

This fixes the "8 weeks heading over 6 week cards" bug for any schedule that hasn't been created yet. The remaining date-alignment problems are ticket 03.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] A single Planner operation sets enabled, length override and fitness override together. `set_training_enabled`, `set_training_length` and `set_plan_fitness` are removed.
- [ ] `update_plan` takes the pace override. `set_plan_pace_factor` is removed.
- [ ] The web routes `update_training` and `edit_plan` each make exactly one Planner call
- [ ] Validation is unchanged: length 1–52, and the pace factor must be positive
- [ ] A Planner test covers the order bug: hike 2027-06-12, today 2027-05-20, training turned on with 8 weeks gives 8 weeks
- [ ] Existing tests are updated to use the merged operations, and the smoke tests cover both routes
