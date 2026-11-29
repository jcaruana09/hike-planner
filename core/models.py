"""SQLAlchemy persistence models. Internal to core: the web layer uses the Planner."""

from datetime import date
from enum import Enum

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from core.training import FitnessLevel, SessionType


class PlanType(str, Enum):
    MUNRO = "munro"
    UK_TRAIL = "uk_trail"
    THRU_HIKE = "thru_hike"
    HIGH_ALTITUDE_SUMMIT = "high_altitude_summit"
    WILD_CAMPING = "wild_camping"
    TRAINING_HIKE = "training_hike"
    MULTI_DAY_TREK = "multi_day_trek"

    @property
    def label(self) -> str:
        return {
            PlanType.MUNRO: "Munro",
            PlanType.UK_TRAIL: "UK trail",
            PlanType.THRU_HIKE: "Thru-hike",
            PlanType.HIGH_ALTITUDE_SUMMIT: "High-altitude summit",
            PlanType.WILD_CAMPING: "Wild camping",
            PlanType.TRAINING_HIKE: "Training hike",
            PlanType.MULTI_DAY_TREK: "Multi-day trek",
        }[self]


TRAINING_ON_BY_DEFAULT = {
    PlanType.THRU_HIKE,
    PlanType.HIGH_ALTITUDE_SUMMIT,
    PlanType.MULTI_DAY_TREK,
}
DEFAULT_TRAINING_WEEKS = {
    PlanType.MUNRO: 6,
    PlanType.UK_TRAIL: 6,
    PlanType.THRU_HIKE: 16,
    PlanType.HIGH_ALTITUDE_SUMMIT: 16,
    PlanType.MULTI_DAY_TREK: 12,
    PlanType.WILD_CAMPING: 6,
    PlanType.TRAINING_HIKE: 4,
}


class Base(DeclarativeBase):
    pass


class Settings(Base):
    """Single-row table of personal settings."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    default_pace_factor: Mapped[float] = mapped_column(default=1.0)
    default_fitness: Mapped[FitnessLevel] = mapped_column(default=FitnessLevel.REGULAR)


class Plan(Base):
    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    type: Mapped[PlanType]
    start_date: Mapped[date]
    pace_factor_override: Mapped[float | None]
    training_enabled: Mapped[bool] = mapped_column(default=False)
    training_weeks_override: Mapped[int | None]
    fitness_override: Mapped[FitnessLevel | None]
    altitude_ticks: Mapped[list["AltitudeTick"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )
    weeks: Mapped[list["TrainingWeek"]] = relationship(
        back_populates="plan", order_by="TrainingWeek.starts_on", cascade="all, delete-orphan"
    )
    stages: Mapped[list["Stage"]] = relationship(
        back_populates="plan", order_by="Stage.position", cascade="all, delete-orphan"
    )


class Stage(Base):
    __tablename__ = "stage"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plan.id"))
    position: Mapped[int]
    distance_km: Mapped[float]
    ascent_m: Mapped[float]
    source: Mapped[str] = mapped_column(default="manual")
    """'manual' or 'gpx'."""
    elevation_missing: Mapped[bool] = mapped_column(default=False)
    """A GPX stage whose file had no elevation and whose ascent hasn't been entered."""
    profile_json: Mapped[str | None] = mapped_column(Text, default=None)
    """JSON list of [cumulative km, elevation m] pairs from the GPX."""
    plan: Mapped[Plan] = relationship(back_populates="stages")


class TrainingWeek(Base):
    __tablename__ = "training_week"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plan.id"))
    starts_on: Mapped[date]
    kind: Mapped[str] = mapped_column(default="build")
    edited: Mapped[bool] = mapped_column(default=False)
    plan: Mapped[Plan] = relationship(back_populates="weeks")
    sessions: Mapped[list["TrainingSession"]] = relationship(
        back_populates="week", order_by="TrainingSession.position", cascade="all, delete-orphan"
    )


class AltitudeTick(Base):
    """A ticked item on a high-altitude summit plan's altitude reminders checklist."""

    __tablename__ = "altitude_tick"

    plan_id: Mapped[int] = mapped_column(ForeignKey("plan.id"), primary_key=True)
    item_key: Mapped[str] = mapped_column(primary_key=True)
    plan: Mapped[Plan] = relationship(back_populates="altitude_ticks")


class TrainingSession(Base):
    __tablename__ = "training_session"

    id: Mapped[int] = mapped_column(primary_key=True)
    week_id: Mapped[int] = mapped_column(ForeignKey("training_week.id"))
    position: Mapped[int]
    type: Mapped[SessionType]
    minutes: Mapped[int | None]
    hours: Mapped[float | None]
    pack_kg: Mapped[float | None]
    note: Mapped[str | None]
    ticked: Mapped[bool] = mapped_column(default=False)
    week: Mapped[TrainingWeek] = relationship(back_populates="sessions")
