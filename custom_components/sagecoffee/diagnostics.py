"""Diagnostics download for the Sage Coffee integration."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import json_dumps

from sagecoffee import profile_for

from . import SageCoffeeConfigEntry
from .const import CONF_BRAND

# Keys whose values identify the owner or their home. Serial numbers are also
# removed wherever they appear, since a report carries them in several places.
TO_REDACT = {
    "name",
    "applianceName",
    "ssid",
    "bssid",
    "wifi_ssid",
    "ip",
    "ip_address",
    "ipAddress",
    "mac",
    "mac_address",
    "macAddress",
    "hostname",
    "email",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SageCoffeeConfigEntry
) -> dict[str, Any]:
    """Return what the machine last reported and the newest raw messages."""
    coordinator = entry.runtime_data
    data = {
        "brand": entry.data.get(CONF_BRAND),
        "connected": coordinator.last_update_success,
        "appliances": [
            {
                "model": appliance.model,
                # How well the library knows this model: tested, reported, app or unknown.
                "model_support": profile_for(appliance.model).source,
                "name": appliance.name,
                "pairing_type": appliance.pairing_type,
            }
            for appliance in coordinator.appliances
        ],
        "states": [
            coordinator.get_state(appliance.serial_number)
            for appliance in coordinator.appliances
        ],
        "messages": list(coordinator.raw_messages),
    }

    dumped = json_dumps(async_redact_data(data, TO_REDACT))
    for appliance in coordinator.appliances:
        dumped = dumped.replace(appliance.serial_number, REDACTED)
    return json.loads(dumped)
