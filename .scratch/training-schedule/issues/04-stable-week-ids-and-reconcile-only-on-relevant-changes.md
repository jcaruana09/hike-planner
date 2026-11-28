# 04: Stable week ids, and reconcile only on relevant changes

**What to build:** As a hiker, an open week card or edit form keeps working after I change something.

- The Training schedule reuses the existing non-History Week for each Slot and refills it in place, so its id survives. Weeks are only created or deleted when the number of Slots changes.
- Reconciliation runs only on changes that affect the schedule:
  - training turned on;
  - the start date;
  - the type, only when this changes the default length and there is no length override;
  - the length override;
  - the effective fitness level.
- Changing the personal default fitness reconciles every training-enabled Plan that has no fitness override.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] Refilling a Slot keeps its Week's id. Its sessions may be replaced.
- [ ] Renaming a Plan, or changing its pace factor, leaves every Week id and its sessions unchanged
- [ ] Changing the type with a length override in place doesn't reconcile
- [ ] `set_default_fitness` reconciles every training-enabled Plan without a fitness override, and leaves other Plans alone
- [ ] Planner tests cover id stability across a rename, a pace change and a re-date that keeps the number of Slots, plus the default-fitness re-sync
