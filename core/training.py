"""Training schedule generation: pure functions, no persistence."""

import math
from dataclasses import dataclass
from enum import Enum

WEEKLY_INCREASE = 1.10
DELOAD_EVERY = 4
DELOAD_FACTOR = 0.7
TAPER_FACTORS_ONE_WEEK = [0.5]
TAPER_FACTORS_TWO_WEEKS = [0.7, 0.5]
"""Taper volume as a fraction of peak volume, final week last."""
LONG_TAPER_FROM_WEEKS = 9
"""Plans this long or longer get a two-week taper; shorter plans taper for one week."""

DISCLAIMER = (
    "General conditioning guidance, not medical advice. "
    "Check with a professional before starting a new training programme."
)


class FitnessLevel(str, Enum):
    BEGINNER = "beginner"
    REGULAR = "regular"
    FIT = "fit"

    @property
    def label(self) -> str:
        return self.value.capitalize()


class SessionType(str, Enum):
    STRENGTH = "strength"
    CARDIO = "cardio"
    INCLINE = "incline"
    LONG_HIKE = "long_hike"
    REST = "rest"

    @property
    def label(self) -> str:
        return {
            SessionType.STRENGTH: "Strength",
            SessionType.CARDIO: "Cardio",
            SessionType.INCLINE: "Incline / stairs",
            SessionType.LONG_HIKE: "Long hike / weighted walk",
            SessionType.REST: "Rest / taper",
        }[self]


@dataclass(frozen=True)
class SessionSpec:
    type: SessionType
    minutes: int | None = None
    hours: float | None = None
    pack_kg: float | None = None


@dataclass(frozen=True)
class SessionEdit:
    """A session as the user wants it in an edited week. `id` keeps an existing session."""

    type: SessionType
    minutes: int | None = None
    hours: float | None = None
    pack_kg: float | None = None
    note: str | None = None
    id: int | None = None


@dataclass(frozen=True)
class WeekSpec:
    kind: str
    """'build', 'deload' or 'taper'."""
    sessions: list[SessionSpec]


_S = SessionSpec
WEEK_ONE: dict[FitnessLevel, list[SessionSpec]] = {
    FitnessLevel.BEGINNER: [
        _S(SessionType.STRENGTH),
        _S(SessionType.CARDIO, minutes=30),
        _S(SessionType.CARDIO, minutes=30),
    ],
    FitnessLevel.REGULAR: [
        _S(SessionType.STRENGTH),
        _S(SessionType.CARDIO, minutes=45),
        _S(SessionType.CARDIO, minutes=45),
        _S(SessionType.INCLINE, minutes=20),
        _S(SessionType.LONG_HIKE, hours=2.0, pack_kg=5.0),
    ],
    FitnessLevel.FIT: [
        _S(SessionType.STRENGTH),
        _S(SessionType.STRENGTH),
        _S(SessionType.CARDIO, minutes=60),
        _S(SessionType.CARDIO, minutes=60),
        _S(SessionType.INCLINE, minutes=30),
        _S(SessionType.LONG_HIKE, hours=3.0, pack_kg=8.0),
    ],
}


def generate_weeks(length: int, fitness: FitnessLevel) -> list[WeekSpec]:
    """Weekly sessions counting up to the hike.

    Build weeks grow ~10% a week from the fitness level's week one. Every 4th week
    is a deload at 70% of the week before. The last 1-2 weeks taper off from peak.
    """
    return [week_spec(n, length, fitness) for n in range(1, length + 1)]


def week_spec(number: int, length: int, fitness: FitnessLevel) -> WeekSpec:
    """The generated sessions for week `number` (1-based) of a `length`-week plan."""
    kind, factor = _week_volume(number, length)
    sessions = [_scaled(s, factor) for s in WEEK_ONE[fitness]]
    if kind != "build":
        sessions.append(SessionSpec(SessionType.REST))
    return WeekSpec(kind, sessions)


def _week_volume(number: int, length: int) -> tuple[str, float]:
    taper = TAPER_FACTORS_TWO_WEEKS if length >= LONG_TAPER_FROM_WEEKS else TAPER_FACTORS_ONE_WEEK
    taper = taper[-length:]
    first_taper_week = length - len(taper) + 1

    build_factor = 1.0
    peak = 1.0
    for n in range(1, min(number, first_taper_week)):
        if n % DELOAD_EVERY != 0:
            peak = build_factor
            build_factor *= WEEKLY_INCREASE

    if number >= first_taper_week:
        return "taper", peak * taper[number - first_taper_week]
    if number % DELOAD_EVERY == 0:
        return "deload", peak * DELOAD_FACTOR
    return "build", build_factor


def _scaled(session: SessionSpec, factor: float) -> SessionSpec:
    return SessionSpec(
        type=session.type,
        minutes=None if session.minutes is None else int(_round_to(session.minutes * factor, 5)),
        hours=None if session.hours is None else _round_to(session.hours * factor, 0.25),
        pack_kg=session.pack_kg,
    )


def _round_to(value: float, step: float) -> float:
    """Round half-up to the nearest step, never below one step."""
    return max(step, math.floor(value / step + 0.5) * step)
