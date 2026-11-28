# 02: Manage Plans and Stages, plus a per-Plan pace factor

**What to build:** As a hiker I can manage my Plans and Stages after creating them: edit a Plan's name, type and start date, delete a Plan, and reorder, edit or delete its Stages. I can also override the pace factor for a single Plan, and its Naismith times and totals use the override instead of my personal default.

**Blocked by:** 01 (Walking skeleton: Plan with manual Stages and Naismith totals)

**Status:** ready-for-agent

- [ ] A Plan's name, type and start date can be edited
- [ ] A Plan can be deleted, along with its Stages
- [ ] Stages can be reordered, edited and deleted, and the totals update to match
- [ ] A per-Plan pace factor override replaces the personal default in that Plan's times
- [ ] Clearing the override goes back to the personal default
- [ ] Planner-service tests cover editing, deleting, reordering and pace factor resolution
