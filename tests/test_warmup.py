"""Tests for the warm-up sensors."""

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)
from sagecoffee.models import DeviceState

from .conftest import MOCK_SERIAL

STEAM = {"cur_temp": 100.0, "temp_sp": 131.0}


def report(state: str, brew: float | None) -> DeviceState:
    """A dual boiler report with the brew boiler at the given temperature, target 93."""
    boilers = [] if brew is None else [STEAM, {"cur_temp": brew, "temp_sp": 93.0}]
    return DeviceState(
        raw_data={"reported": {"state": state, "boiler": boilers}},
        serial_number=MOCK_SERIAL,
        version=1,
    )


async def setup_with_stream(
    hass: HomeAssistant, mock_client: MagicMock, entry: MockConfigEntry, first: DeviceState
) -> asyncio.Queue[DeviceState]:
    queue: asyncio.Queue[DeviceState] = asyncio.Queue()

    async def tail_state(**kwargs: Any):
        while True:
            yield await queue.get()

    mock_client.tail_state = tail_state
    mock_client.get_last_state.return_value = first
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return queue


def read(hass: HomeAssistant) -> dict[str, str]:
    registry = er.async_get(hass)
    return {
        key: hass.states.get(
            registry.async_get_entity_id("sensor", "sagecoffee", f"{MOCK_SERIAL}_{key}")
        ).state
        for key in ("warm_up_progress", "ready_at", "last_warm_up")
    }


async def test_a_warm_up_is_followed_to_the_end(
    hass: HomeAssistant,
    mock_client: MagicMock,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    queue = await setup_with_stream(hass, mock_client, config_entry, report("asleep", 33.0))
    assert read(hass) == {
        "warm_up_progress": "0",
        "ready_at": "unknown",
        "last_warm_up": "unknown",
    }

    async def push(state: DeviceState, after: int) -> None:
        freezer.tick(timedelta(seconds=after))
        await queue.put(state)
        await hass.async_block_till_done()

    await push(report("warming", 33.0), after=10)
    assert read(hass)["warm_up_progress"] == "0"
    assert read(hass)["ready_at"] == "unknown"

    # 30 degrees in 60 seconds, 30 more to go: ready in another 60 seconds.
    await push(report("warming", 63.0), after=60)
    assert read(hass)["warm_up_progress"] == "50"
    expected = (dt_util.utcnow() + timedelta(seconds=60)).replace(microsecond=0)
    assert dt_util.parse_datetime(read(hass)["ready_at"]) == expected

    await push(report("ready", 93.0), after=60)
    assert read(hass) == {
        "warm_up_progress": "100",
        "ready_at": "unknown",
        # Stored in seconds, shown in minutes.
        "last_warm_up": "2.0",
    }


async def test_a_warm_up_joined_halfway_is_not_timed(
    hass: HomeAssistant,
    mock_client: MagicMock,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Home Assistant started during the warm-up: its length is unknown, so the last one stays."""
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("sensor.kitchen_last_warm_up", "240"),
                {"native_value": 240, "native_unit_of_measurement": "s"},
            )
        ],
    )
    queue = await setup_with_stream(hass, mock_client, config_entry, report("warming", 80.0))

    freezer.tick(timedelta(seconds=30))
    await queue.put(report("ready", 93.0))
    await hass.async_block_till_done()

    assert read(hass)["last_warm_up"] == "4.0"
