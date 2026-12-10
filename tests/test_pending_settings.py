"""A setting keeps the value just sent while the cloud is still delivering it."""

import asyncio
from typing import Any
from unittest.mock import MagicMock

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sagecoffee.models import DeviceState

from .conftest import MOCK_SERIAL


def report(work_light: int, desired: dict[str, Any] | None = None) -> DeviceState:
    """A ready machine with the work light at ``work_light`` and ``desired`` waiting."""
    return DeviceState(
        raw_data={
            "reported": {
                "state": "ready",
                "cfg": {"default": {"work_light_brightness": work_light}},
            },
            "desired": {"cfg": {"default": desired}} if desired else {},
        },
        serial_number=MOCK_SERIAL,
        version=1,
    )


async def test_work_light_does_not_flip_back_between_the_two_reports_of_a_command(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    """Recorded from a BES995: the cloud first repeats the old value with the new one pending."""
    queue: asyncio.Queue[DeviceState] = asyncio.Queue()

    async def tail_state(**kwargs: Any):
        while True:
            yield await queue.get()

    mock_client.tail_state = tail_state
    mock_client.get_last_state.return_value = report(0)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    light = er.async_get(hass).async_get_entity_id(
        "light", "sagecoffee", f"{MOCK_SERIAL}_work_light"
    )
    assert hass.states.get(light).state == STATE_OFF

    await hass.services.async_call("light", "turn_on", {"entity_id": light}, blocking=True)
    assert hass.states.get(light).state == STATE_ON

    # The cloud accepted the command: the machine still reports the old value.
    await queue.put(report(0, desired={"work_light_brightness": 100}))
    await hass.async_block_till_done()
    assert hass.states.get(light).state == STATE_ON

    # The machine applied it.
    await queue.put(report(100))
    await hass.async_block_till_done()
    assert hass.states.get(light).state == STATE_ON

    # Switched off at the machine: nothing pending, so the report is believed.
    await queue.put(report(0))
    await hass.async_block_till_done()
    assert hass.states.get(light).state == STATE_OFF
