# 01: Rename "Training plan" to "Training schedule" in code

**What to build:** Bring the code in line with `GLOSSARY.md` before the behaviour changes, so that later tickets use the new terms. This is a pure rename with no behaviour change.

**Blocked by:** none

**Status:** ready-for-agent

- [ ] `TrainingPlanView` is renamed `TrainingScheduleView`, and `get_training_plan` is renamed `get_training_schedule`, including exports, web routes, templates and tests
- [ ] The UI heading and toggle label "Training plan" read "Training", and the empty-state copy no longer says "training plan"
- [ ] The ORM classes `TrainingWeek` and `TrainingSession` keep their names
- [ ] Tests and mypy pass
