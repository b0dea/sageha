"""Tests for the auto-off and screen temperature unit selects."""

from typing import Any
from unittest.mock import MagicMock

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sagecoffee.models import DeviceState

from .conftest import MOCK_SERIAL


def report(state: str, **cfg: Any) -> DeviceState:
    return DeviceState(
        raw_data={"reported": {"state": state, "cfg": {"default": cfg}}},
        serial_number=MOCK_SERIAL,
        version=1,
    )


async def setup(
    hass: HomeAssistant, mock_client: MagicMock, entry: MockConfigEntry, first: DeviceState
) -> dict[str, str]:
    """Set up the entry with one report and return the selects' entity IDs by key."""
    mock_client.get_last_state.return_value = first
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    return {
        key: registry.async_get_entity_id("select", "sagecoffee", f"{MOCK_SERIAL}_{key}")
        for key in ("auto_off_after", "screen_temperature_unit")
    }


async def test_selects_show_and_change_the_machines_settings(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    ids = await setup(
        hass, mock_client, config_entry, report("ready", idle_time=20, temp_unit=0)
    )
    assert hass.states.get(ids["auto_off_after"]).state == "20"
    assert hass.states.get(ids["screen_temperature_unit"]).state == "celsius"

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": ids["auto_off_after"], "option": "10"},
        blocking=True,
    )
    mock_client.set_auto_off_minutes.assert_awaited_once_with(10, MOCK_SERIAL)
    assert hass.states.get(ids["auto_off_after"]).state == "10"

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": ids["screen_temperature_unit"], "option": "fahrenheit"},
        blocking=True,
    )
    mock_client.set_temperature_unit.assert_awaited_once_with("fahrenheit", MOCK_SERIAL)
    assert hass.states.get(ids["screen_temperature_unit"]).state == "fahrenheit"


async def test_settings_cannot_be_changed_while_the_machine_sleeps(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    """A sleeping machine does not apply settings; the vendor app greys them out too."""
    ids = await setup(
        hass, mock_client, config_entry, report("asleep", idle_time=20, temp_unit=0)
    )
    assert hass.states.get(ids["auto_off_after"]).state == STATE_UNAVAILABLE


async def test_a_machine_that_does_not_report_a_setting_does_not_offer_it(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    ids = await setup(hass, mock_client, config_entry, report("ready", idle_time=20))
    assert hass.states.get(ids["auto_off_after"]).state == "20"
    assert hass.states.get(ids["screen_temperature_unit"]).state == STATE_UNAVAILABLE
