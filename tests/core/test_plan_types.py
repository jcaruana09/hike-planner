from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from core import PlanType, Planner


@pytest.mark.parametrize(
    ("plan_type", "label", "enabled", "weeks"),
    [
        (PlanType.MUNRO, "Munro", False, 6),
        (PlanType.UK_TRAIL, "UK trail", False, 6),
        (PlanType.THRU_HIKE, "Thru-hike", True, 16),
        (PlanType.HIGH_ALTITUDE_SUMMIT, "High-altitude summit", True, 16),
        (PlanType.MULTI_DAY_TREK, "Multi-day trek", True, 12),
        (PlanType.WILD_CAMPING, "Wild camping", False, 6),
        (PlanType.TRAINING_HIKE, "Training hike", False, 4),
    ],
)
def test_each_plan_type_has_its_label_and_training_defaults(
    plan_type: PlanType, label: str, enabled: bool, weeks: int
) -> None:
    planner = Planner.in_memory()
    plan = planner.create_plan("Hike", plan_type, date(2027, 9, 1))

    assert plan_type.label == label
    assert (planner.get_training_schedule(plan.id) is not None) == enabled
    planner.set_training(plan.id, enabled=True, length_override=None, fitness_override=None)
    training = planner.get_training_schedule(plan.id)
    assert training is not None and training.length_weeks == weeks


def test_there_is_no_expedition_type() -> None:
    assert "EXPEDITION" not in PlanType.__members__


def test_stored_expedition_plans_open_as_high_altitude_summits_with_their_ticks(
    tmp_path: Path,
) -> None:
    url = f"sqlite:///{tmp_path / 'old.sqlite3'}"
    first = Planner.from_url(url)
    kili = first.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    checklist = first.altitude_checklist(kili.id)
    assert checklist is not None
    first.tick_altitude_item(kili.id, checklist.items[0].key, True)
    with create_engine(url).begin() as conn:  # as an older version of the app stored it
        conn.execute(text("UPDATE plan SET type = 'EXPEDITION'"))

    reopened = Planner.from_url(url)

    assert reopened.get_plan(kili.id).type == PlanType.HIGH_ALTITUDE_SUMMIT
    checklist = reopened.altitude_checklist(kili.id)
    assert checklist is not None and checklist.completed == 1
