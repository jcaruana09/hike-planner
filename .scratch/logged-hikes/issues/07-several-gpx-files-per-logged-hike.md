# 07: Several GPX files per Logged hike

**What to build:** Make multi-file uploads work from end to end. The dialog's file input and Replace GPX accept several files, which merge in timestamp order (from 02) and are stored raw, so a multi-day trek recorded one file per day becomes one Logged hike.

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] Logging two single-day files gives one Logged hike with two Logged stages, dated from the first file
- [ ] Files uploaded out of order are merged in time order
- [ ] A timestamp-less file mixed with others is rejected with a clear message on the form
- [ ] Replace GPX accepts several files, and all raw files are stored with the Logged hike
- [ ] Core tests and a web smoke test, and mypy passes
