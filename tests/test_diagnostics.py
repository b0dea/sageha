"""Tests for the diagnostics download."""

import json
from unittest.mock import MagicMock

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sagecoffee import DeviceState

import custom_components.sagecoffee as integration
from custom_components.sagecoffee.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import MOCK_REFRESH_TOKEN, MOCK_SERIAL


async def test_download_has_the_traffic_without_identifying_values(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: MagicMock,
) -> None:
    mock_client.get_last_state.return_value = DeviceState(
        serial_number=MOCK_SERIAL,
        raw_data={"reported": {"state": "ready", "errors": [{"code": 29120}]}},
        version=4,
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    # The integration hands this callback to the client, which calls it for
    # every WebSocket message.
    on_raw_message = integration.SageCoffeeClient.call_args.kwargs["on_raw_message"]
    on_raw_message(
        {
            "serialNumber": MOCK_SERIAL,
            "messageType": "stateReport",
            "data": {"reported": {"state": "ready", "ssid": "HomeWifi"}},
        }
    )
    for number in range(60):
        on_raw_message({"messageType": "syncCookHistoryReport", "number": number})
    on_raw_message({"messageType": "pong"})

    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    dumped = json.dumps(diagnostics)

    assert MOCK_SERIAL not in dumped
    assert MOCK_REFRESH_TOKEN not in dumped
    assert "HomeWifi" not in dumped
    assert "Kitchen" not in dumped
    assert diagnostics["appliances"][0]["model"] == "BES995"
    # So a report from another model says at once how far it can be trusted.
    assert diagnostics["appliances"][0]["model_support"] == "tested"
    assert diagnostics["states"][0]["reported_state"] == "ready"
    assert diagnostics["states"][0]["errors"] == [
        {"code": 29120, "name": "WaterTankEmpty"}
    ]
    # Only the newest messages are kept, so the download stays small.
    messages = [entry["message"] for entry in diagnostics["messages"]]
    assert len(messages) == 50
    assert messages[-1] == {"messageType": "syncCookHistoryReport", "number": 59}
    # A keep-alive reply every 30 seconds would push the state reports out.
    assert {"messageType": "pong"} not in messages
