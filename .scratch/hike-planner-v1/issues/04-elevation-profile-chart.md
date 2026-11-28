# 04: Elevation profile chart

**What to build:** As a hiker I see one elevation profile chart (Chart.js from CDN) on the Plan page, built from the GPX data of its Stages in Stage order, so that I can see where the big climbs fall. Manual-entry Stages don't appear on the chart but still count in the totals.

**Blocked by:** 03 (GPX upload for a Stage)

**Status:** ready-for-agent

- [ ] The Plan page shows one elevation profile chart across its GPX Stages, in order
- [ ] The x-axis is cumulative distance (km) and the y-axis is elevation (m)
- [ ] Manual-entry Stages are left off the chart without breaking it
- [ ] A Plan with no GPX Stages shows no chart (or an empty state) rather than an error
- [ ] The planner service exposes the chart data and has tests for it
- [ ] A smoke test confirms the Plan page renders with the chart
