"""The automation blueprints shipped with the integration load and switch the machine."""

from datetime import timedelta
from pathlib import Path

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint import models
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util import yaml as yaml_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

BLUEPRINTS = Path(__file__).parent.parent / "blueprints" / "automation" / "sagecoffee"
SWITCH = "switch.coffee_power"
LAST_WARM_UP = "sensor.coffee_last_warm_up"


@pytest.fixture
async def blueprints_in_place(hass: HomeAssistant) -> None:
    """Copy the repository's blueprints to where Home Assistant looks for them."""
    target = Path(hass.config.path("blueprints", "automation", "sagecoffee"))
    target.mkdir(parents=True, exist_ok=True)
    for source in BLUEPRINTS.glob("*.yaml"):
        (target / source.name).write_text(source.read_text())


@pytest.mark.parametrize("path", sorted(BLUEPRINTS.glob("*.yaml")), ids=lambda p: p.name)
def test_blueprint_is_valid(path: Path) -> None:
    blueprint = models.Blueprint(
        yaml_util.load_yaml_dict(str(path)),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    assert blueprint.metadata["source_url"].endswith(path.name)


async def test_ready_by_time_switches_on_one_warm_up_ahead(
    hass: HomeAssistant, blueprints_in_place: None, freezer: FrozenDateTimeFactory
) -> None:
    """With a 4 minute warm-up and a 2 minute margin, 07:00 means on at 06:54."""
    calls = async_mock_service(hass, "switch", "turn_on")
    hass.states.async_set(SWITCH, "off")
    hass.states.async_set(LAST_WARM_UP, "4.0", {"unit_of_measurement": "min"})
    # A Monday.
    freezer.move_to(dt_util.now().replace(year=2026, month=12, day=7, hour=6, minute=52, second=30))
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "sagecoffee/ready_by_time.yaml",
                    "input": {
                        "power_switch": SWITCH,
                        "last_warm_up": LAST_WARM_UP,
                        "ready_time": "07:00:00",
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()

    async def minute_passes() -> None:
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    await minute_passes()  # 06:53
    assert calls == []
    await minute_passes()  # 06:54
    assert [call.data["entity_id"] for call in calls] == [[SWITCH]]

    # Switched off by hand a minute later (the switch here never left "off"):
    # it is not switched on again for the rest of the lead time.
    await minute_passes()  # 06:55
    await minute_passes()  # 06:56
    assert len(calls) == 1

    # Stop the automation's minute timer before the test ends.
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
