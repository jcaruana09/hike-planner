# 02: GPX timestamps, track name and the day split

**What to build:** Extend `core/gpx.py` so that a parse also yields the track name and, when timestamps are present, splits the points into calendar days (machine-local timezone), each with distance, smoothed ascent, profile, elapsed and moving time. Several files merge in timestamp order. See spec § GPX parsing. The existing Stage upload keeps working unchanged.

**Blocked by:** none

**Status:** ready-for-agent

- [ ] Track name comes from `<trk><name>`, else `<metadata><name>`, else `None`
- [ ] A timestamped GPX gives its first local date, and points are grouped by local calendar day
- [ ] Each day has distance, smoothed ascent, profile, elapsed seconds and moving seconds (gpxpy moving data)
- [ ] A GPX without timestamps gives one day with no date and no times
- [ ] Several timestamped files merge in time order before the split. Mixing in a timestamp-less file raises `InvalidGpx` with a clear message
- [ ] New fixtures: timestamped single-day, timestamped two-day, and two single-day files
- [ ] Existing GPX Stage behaviour and tests are unchanged, and mypy passes
