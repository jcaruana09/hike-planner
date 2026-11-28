# 03: GPX upload for a Stage

**What to build:** As a hiker I can create a Stage by uploading a GPX file. The app parses it with `gpxpy` and computes distance and ascent, smoothing elevation with a ~5 m threshold so GPS noise doesn't inflate the ascent. If the GPX has no elevation data, I see a warning and can enter ascent manually. I can replace a Stage's GPX with a new file. The elevation profile points are stored for later charting. No online elevation lookup.

**Blocked by:** 01 (Walking skeleton: Plan with manual Stages and Naismith totals)

**Status:** ready-for-agent

- [ ] Uploading a GPX creates a Stage with distance (km) and smoothed ascent (m)
- [ ] Elevation smoothing (~5 m threshold) gives lower ascent than the raw sum on a noisy fixture
- [ ] A GPX with no elevation produces a warning and accepts a manual ascent value
- [ ] A Stage's GPX can be replaced, and its figures recalculate
- [ ] Elevation profile points from the GPX are persisted with the Stage
- [ ] GPX Stages count in Plan totals and Naismith times like manual Stages
- [ ] Planner-service tests use small GPX fixture files (with elevation, without elevation, noisy)
