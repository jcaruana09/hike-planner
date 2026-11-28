# 05: Generate a training plan

**What to build:** As a hiker I can turn on a "Training plan" toggle on any Plan. It defaults to on for thru-hike and expedition and off for Munro and UK trail. The plan is generated as a weekly checklist counting back from the hike start date. Default lengths are Munro 6, UK trail 6, thru-hike 16 and expedition 16 weeks, overridable per Plan. A personal starting fitness level (Beginner / Regular / Fit), overridable per Plan, sets week 1 volume (for example Beginner = 1 strength + 2×30 min cardio; Fit = 2 strength + 2×60 min cardio + 1 long hike).

Session types are Strength, Cardio (minutes), Incline/stairs (minutes), Long hike/weighted walk (hours + pack kg) and Rest/taper. Volume grows ~10% per week, with a deload every 4th week and a 1–2 week taper before the hike. Generation is deterministic. The training plan view shows a "general conditioning guidance, not medical advice" note.

**Blocked by:** 01 (Walking skeleton: Plan with manual Stages and Naismith totals)

**Status:** ready-for-agent

- [ ] The training toggle defaults by Plan type as above and can be changed on any Plan
- [ ] Turning the toggle off removes the training plan from the Plan
- [ ] The number of weeks matches the type default or the per-Plan override, ending at the hike start date
- [ ] Week 1 volume follows the resolved fitness level (personal default or Plan override)
- [ ] Volume rises ~10% week on week, every 4th week is a deload, and the final 1–2 weeks taper
- [ ] The same inputs always produce the same plan
- [ ] The training plan renders as a weekly checklist with the guidance note
- [ ] Planner-service tests cover defaults, overrides and the progression rules
