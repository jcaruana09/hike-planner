# Hike Planner

Personal planning for hikes: their route data and timings, and the training that leads up to them.

## Hikes

**Plan**:
One hike the user is planning, with a type, a start date and one or more **Stages**.
_Avoid_: Hike (in code and docs), trip

**Stage**:
One ordered leg of a **Plan**, usually one day's walking, with a distance and an ascent.
_Avoid_: Day, leg

**Completed plan**:
A **Plan** that has a **Logged hike**, or whose last day (its start date plus one day per **Stage**) is before today.
_Avoid_: Past hike, finished trip

**Upcoming plan**:
A **Plan** that is not yet a **Completed plan**, including one that is underway.
_Avoid_: Future hike

**Logged hike**:
A hike that has been walked, recorded from an uploaded GPX of it, with one or more **Logged stages**. It may be linked to the **Plan** it was prepared under, but doesn't need one.
_Avoid_: Completed hike, activity, log entry

**Logged stage**:
One calendar day of a **Logged hike**, with its distance, ascent, elevation profile and, when the GPX has timestamps, elapsed and moving time.
_Avoid_: Day, Stage (that word belongs to a **Plan**)

**Logbook**:
The record of **Logged hikes**, newest first, grouped by year.
_Avoid_: History (that word belongs to **History week**)

**Summit board**:
The totals over **Logged hikes** (distance, ascent, hikes, days on trail, highest point, longest hike), for all time or for one year.
_Avoid_: Stats page, dashboard

## Training

**Training schedule**:
The run of **Weeks** that leads up to a **Plan**'s start date, laid out on **Slots**.
_Avoid_: Training plan (as a noun for the stored weeks), programme

**Slot**:
A seven-day position in a **Training schedule**, counted back in whole weeks from the **Plan**'s start date.
_Avoid_: Week position

**Week**:
One week of a **Training schedule**, holding its **Sessions** and its kind (build, deload or taper).
_Avoid_: Training week

**Week number**:
The position of a **Week**'s **Slot**: week 1 is the earliest **Slot** and the last number is the **Slot** just before the **Plan** starts. A **History week** that sits outside every **Slot** has no number.
_Avoid_: Week index

**Session**:
One planned piece of training within a **Week**, such as strength, cardio or a long hike, which the user can tick off.
_Avoid_: Workout, exercise

**History week**:
A **Week** that must survive any change to its **Training schedule**: it has started, has a ticked **Session** (including a completed **Linked hike**), or the user has edited it.
_Avoid_: Locked week, kept week

**Linked hike**:
Another **Plan** whose start date falls inside a **Week**, shown as that week's long-hike **Session** and ticked once that hike is over.
_Avoid_: Overlapping hike
