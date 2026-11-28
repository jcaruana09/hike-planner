"""SQLAlchemy persistence models. Internal to core: the web layer uses the Planner."""

from datetime import date
from enum import Enum

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class PlanType(str, Enum):
    MUNRO = "munro"
    UK_TRAIL = "uk_trail"
    THRU_HIKE = "thru_hike"
    EXPEDITION = "expedition"

    @property
    def label(self) -> str:
        return {
            PlanType.MUNRO: "Munro",
            PlanType.UK_TRAIL: "UK trail",
            PlanType.THRU_HIKE: "Thru-hike",
            PlanType.EXPEDITION: "Expedition",
        }[self]


class Base(DeclarativeBase):
    pass


class Settings(Base):
    """Single-row table of personal settings."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    default_pace_factor: Mapped[float] = mapped_column(default=1.0)


class Plan(Base):
    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    type: Mapped[PlanType]
    start_date: Mapped[date]
    pace_factor_override: Mapped[float | None]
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
