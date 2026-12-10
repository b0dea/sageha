"""The remove_wake_schedule action."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from sagecoffee.http_api import wake_cron

from .const import DOMAIN

SERVICE_REMOVE_WAKE_SCHEDULE = "remove_wake_schedule"

ATTR_SERIAL = "serial"
ATTR_HOURS = "hours"
ATTR_MINUTES = "minutes"
ATTR_DAYS = "days"

DAY_NUMBERS = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 7}

def _days_need_a_time(data: dict[str, Any]) -> dict[str, Any]:
    """Days alone would read as "no time given", which deletes every schedule."""
    if ATTR_DAYS in data and ATTR_HOURS not in data:
        raise vol.Invalid("Give the hour and minute of the schedule along with its days")
    return data


REMOVE_WAKE_SCHEDULE_SCHEMA = vol.Schema(
    vol.All(
        {
            vol.Optional(ATTR_SERIAL): cv.string,
            vol.Inclusive(ATTR_HOURS, "time"): vol.Range(min=0, max=23),
            vol.Inclusive(ATTR_MINUTES, "time"): vol.Range(min=0, max=59),
            vol.Optional(ATTR_DAYS): [vol.In(list(DAY_NUMBERS))],
        },
        _days_need_a_time,
    )
)


def _client_for(hass: HomeAssistant, serial: str | None) -> tuple[Any, str]:
    """Find the client of the machine with this serial, or of the only machine."""
    machines = [
        (entry.runtime_data.client, appliance.serial_number)
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        for appliance in entry.runtime_data.appliances
    ]
    if serial is None:
        if len(machines) != 1:
            raise ServiceValidationError(
                "Give the serial number: there is more than one machine, or none"
            )
        return machines[0]
    for client, machine_serial in machines:
        if machine_serial == serial:
            return client, machine_serial
    raise ServiceValidationError(f"Appliance {serial} not found")


def async_register_schedule_services(hass: HomeAssistant) -> None:
    """Register the actions of this module."""

    async def remove_wake_schedule(call: ServiceCall) -> None:
        """Delete one wake schedule, or every schedule when no time is given."""
        client, serial = _client_for(hass, call.data.get(ATTR_SERIAL))
        cron = None
        if ATTR_HOURS in call.data:
            days = [DAY_NUMBERS[day] for day in call.data.get(ATTR_DAYS) or []]
            cron = wake_cron(call.data[ATTR_HOURS], call.data[ATTR_MINUTES], days)
        try:
            removed = await client.remove_wake_schedule(cron, serial)
        except Exception as err:
            raise HomeAssistantError(f"Failed to remove the wake schedule: {err}") from err
        if removed is None:
            raise ServiceValidationError(
                "The machine has no wake schedule for that time and those days"
                if cron
                else "The machine has no wake schedules"
            )

    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_WAKE_SCHEDULE,
        remove_wake_schedule,
        schema=REMOVE_WAKE_SCHEDULE_SCHEMA,
    )
