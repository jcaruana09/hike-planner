# 09: Overlapping hikes count as long-hike sessions

**What to build:** As a hiker, when another of my Plans has a start date inside a training window, it appears as that week's long-hike session, linked to that Plan. Once that hike's date has passed (the hike is completed), the session is auto-ticked, so my real hikes count as training without logging them twice.

**Blocked by:** 06 (Tick sessions with HTMX, plus completion counts)

**Status:** ready-for-agent

- [ ] Another Plan falling inside a training window becomes that week's long-hike session
- [ ] The session links to, or names, the overlapping Plan
- [ ] The session is auto-ticked once the overlapping hike's date has passed and counts towards completion
- [ ] Adding, moving or deleting the other Plan updates the session to match
- [ ] Planner-service tests cover overlap detection and auto-ticking
