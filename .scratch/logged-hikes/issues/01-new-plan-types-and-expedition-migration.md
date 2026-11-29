# 01: New Plan types and the Expedition migration

**What to build:** Replace `PlanType.EXPEDITION` with High-altitude summit, Wild camping, Training hike and Multi-day trek, keeping Munro, UK trail and Thru-hike. Existing Expedition plans become High-altitude summit, and the altitude checklist moves with them. See spec § Plan types.

**Blocked by:** none

**Status:** done

- [ ] `PlanType` has the seven members and labels from the spec, and `EXPEDITION` is gone from code, templates and tests
- [ ] Training defaults: Thru-hike on/16, High-altitude summit on/16, Multi-day trek on/12, Munro off/6, UK trail off/6, Wild camping off/6, Training hike off/4
- [ ] The altitude checklist and Altitude section appear only for High-altitude summit (404 otherwise)
- [ ] At Planner startup an idempotent update renames stored `EXPEDITION` rows to `HIGH_ALTITUDE_SUMMIT`, and their altitude ticks are kept (tested by seeding a raw `EXPEDITION` row)
- [ ] The local `instance/` DB opens, and Kilimanjaro shows as High-altitude summit
- [ ] Tests and mypy pass
