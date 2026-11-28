# 03: Training schedule module on the Slot grid

**What to build:** Move every rule about which Weeks a Plan has into a new Training schedule module (`core/schedule.py`), built on the Slot grid described in the spec. The rules:

- A schedule of length L has L Slots counted back from the hike, and every Slot always holds a Week, past Slots included.
- A started week keeps its dates and occupies any Slot it overlaps.
- A future History week keeps its position counted back from the hike, and claims exactly one Slot.
- Free Slots get the progression's spec for their position in a full L-week progression.
- History week has one definition: started, ticked or edited.

The module absorbs `_sync_training`, `_is_history`, `_is_done_or_started`, `_fill_week`, the `regenerate_from` filter and the slot-clash check from `core/planner.py`.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] A new `core/schedule.py` works on the Plan's stored Weeks inside the Planner transaction, and the Planner methods delegate to it
- [ ] There is one History week rule, and no separate "keep edited weeks only if they fall before the hike" rule
- [ ] Every Slot is filled, including past Slots when the schedule is lengthened. The "fresh schedule" special case is gone.
- [ ] A started week that overlaps a Slot occupies it, and nothing is generated there
- [ ] A future History week moves with its hike-relative position and claims one Slot
- [ ] Each free Slot gets the spec for its position in a full L-week progression, and the taper is always just before the hike
- [ ] A Planner test: with a ticked mid-plan week, moving the hike 3 days later gives L contiguous weeks and a correct taper
- [ ] A Planner test: lengthening the schedule fills past Slots
- [ ] The existing resize, editing and generation tests pass
