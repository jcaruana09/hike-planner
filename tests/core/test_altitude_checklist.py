from datetime import date

import pytest

from core import PlanType, Planner


@pytest.fixture
def planner() -> Planner:
    return Planner.in_memory()


def test_high_altitude_summit_plans_get_an_unticked_altitude_checklist(planner: Planner) -> None:
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    checklist = planner.altitude_checklist(kili.id)

    assert checklist is not None
    assert len(checklist.items) >= 5
    assert not any(item.ticked for item in checklist.items)
    assert "not medical advice" in checklist.disclaimer


@pytest.mark.parametrize("plan_type", [PlanType.MUNRO, PlanType.UK_TRAIL, PlanType.THRU_HIKE])
def test_other_plan_types_have_no_altitude_checklist(planner: Planner, plan_type: PlanType) -> None:
    plan = planner.create_plan("Hike", plan_type, date(2027, 9, 1))

    assert planner.altitude_checklist(plan.id) is None


def test_altitude_items_can_be_ticked_and_unticked(planner: Planner) -> None:
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))
    checklist = planner.altitude_checklist(kili.id)
    assert checklist is not None
    first, second = checklist.items[0].key, checklist.items[1].key

    planner.tick_altitude_item(kili.id, first, True)
    planner.tick_altitude_item(kili.id, second, True)
    planner.tick_altitude_item(kili.id, second, False)

    checklist = planner.altitude_checklist(kili.id)
    assert checklist is not None
    assert [i.key for i in checklist.items if i.ticked] == [first]
    assert (checklist.completed, checklist.total) == (1, len(checklist.items))


def test_ticking_an_unknown_altitude_item_is_rejected(planner: Planner) -> None:
    kili = planner.create_plan("Kilimanjaro", PlanType.HIGH_ALTITUDE_SUMMIT, date(2027, 9, 1))

    with pytest.raises(ValueError):
        planner.tick_altitude_item(kili.id, "no-such-item", True)
