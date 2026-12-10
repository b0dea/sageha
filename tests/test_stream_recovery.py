"""Tests for what the entities show when the cloud connection is lost."""

import asyncio
from typing import Any
from unittest.mock import MagicMock

import httpx
import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sagecoffee import DeviceState

from .conftest import MOCK_SERIAL
from .test_sensor_updates import boiler_entity_ids, make_state, read, wait_for

WARMING = make_state("warming", (107.0, 131.0), (87.0, 93.3))
READY = make_state("ready", (131.0, 131.0), (93.3, 93.3))


def unauthorised() -> httpx.HTTPStatusError:
    return httpx.HTTPStatusError(
        "unauthorised", request=MagicMock(), response=MagicMock(status_code=401)
    )


async def test_stream_is_opened_without_the_librarys_own_reconnecting(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    """The library's reconnect loop never reports a connection that stays down."""
    seen: list[dict[str, Any]] = []

    async def tail_state(**kwargs: Any):
        seen.append(kwargs)
        await asyncio.Event().wait()
        yield  # pragma: no cover

    mock_client.tail_state = tail_state
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert seen == [{"auto_reconnect": False}]


async def test_working_connection_that_closes_is_reopened_without_a_gap(
    hass: HomeAssistant,
    mock_client: MagicMock,
    config_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Entities keep their values across a routine reconnect."""
    monkeypatch.setattr("custom_components.sagecoffee.STREAM_SETTLED_AFTER", 0)
    reopened = asyncio.Event()
    calls = 0

    async def tail_state(**kwargs: Any):
        nonlocal calls
        calls += 1
        if calls == 1:
            yield WARMING
            return  # the connection closes
        reopened.set()
        await asyncio.Event().wait()

    mock_client.tail_state = tail_state
    mock_client.get_last_state.return_value = None
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    ids = boiler_entity_ids(hass)

    await asyncio.wait_for(reopened.wait(), 1)
    await hass.async_block_till_done()

    assert read(hass, ids)["brew_temp"] == "87.0"
    assert config_entry.runtime_data.last_update_success is True


async def test_expired_login_while_running_makes_entities_unavailable(
    hass: HomeAssistant,
    mock_client: MagicMock,
    config_entry: MockConfigEntry,
) -> None:
    """Until the owner signs in again the last values would otherwise look live."""

    async def tail_state(**kwargs: Any):
        yield WARMING
        raise unauthorised()

    mock_client.tail_state = tail_state
    mock_client.get_last_state.return_value = None
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    ids = boiler_entity_ids(hass)

    await wait_for(hass, lambda: read(hass, ids)["brew_temp"] == "unavailable")
    flows = hass.config_entries.flow.async_progress_by_handler("sagecoffee")
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_rejected_login_at_setup_asks_to_sign_in_again(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    """A revoked token is not a connection problem: retrying can never fix it."""
    mock_client.list_appliances.side_effect = unauthorised()

    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler("sagecoffee")
    assert [f["context"]["source"] for f in flows] == ["reauth"]
    mock_client.__aexit__.assert_awaited_once()


async def test_setup_waits_for_the_first_report_to_pick_the_sensors(
    hass: HomeAssistant,
    mock_client: MagicMock,
    config_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nothing is cached before the stream opens: one boiler is only known from the first report."""
    monkeypatch.setattr("custom_components.sagecoffee.FIRST_STATE_TIMEOUT", 5)
    single_boiler = DeviceState(
        raw_data={"reported": {"state": "ready", "boiler": [{"cur_temp": 93.0, "temp_sp": 93.3}]}},
        serial_number=MOCK_SERIAL,
        version=1,
    )

    async def tail_state(**kwargs: Any):
        await asyncio.sleep(0.05)
        yield single_boiler
        await asyncio.Event().wait()

    mock_client.tail_state = tail_state
    mock_client.get_last_state.return_value = None
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    ids = boiler_entity_ids(hass)
    assert ids["brew_temp"] is not None
    assert ids["steam_temp"] is None
