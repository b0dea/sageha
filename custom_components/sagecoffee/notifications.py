"""Notifications for machine events, sent through Home Assistant's notifiers."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback

from .const import CONF_NOTIFY_EVENTS, CONF_NOTIFY_TARGETS, DEFAULT_NAME
from .live_activity import NOTIFY_DOMAIN, _device_url, _tag
from .machine_events import (
    EVENT_FAULT,
    EVENT_READY,
    EVENT_TURNED_OFF,
    EVENT_TURNED_ON,
    EVENT_WATER_LOW,
    MachineEvent,
    MachineEventTracker,
)

if TYPE_CHECKING:
    from . import SageCoffeeCoordinator

_LOGGER = logging.getLogger(__name__)


def appliance_label(appliance: Any) -> str:
    """The name to show for a machine. One named after its serial number gets the default."""
    name = appliance.name
    return name if name and name != appliance.serial_number else DEFAULT_NAME


MESSAGES = {
    EVENT_READY: "Ready to brew.",
    EVENT_TURNED_ON: "Switched on, heating up.",
    EVENT_TURNED_OFF: "Switched off.",
    EVENT_WATER_LOW: "The water tank needs refilling.",
}


def _readable_fault(fault: str | None) -> str:
    """Turn the vendor's name for a fault into words; a bare code stays a code."""
    if not fault or fault.isdecimal():
        return f"code {fault}"
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", fault)
    return words[0].upper() + words[1:].lower()


def _duration(seconds: float) -> str:
    """Write a warm-up time the way it is said: "45 s", "4 min", "4 min 30 s"."""
    minutes, rest = divmod(round(seconds), 60)
    parts = [f"{minutes} min"] if minutes else []
    if rest or not minutes:
        parts.append(f"{rest} s")
    return " ".join(parts)


def _message(event: MachineEvent) -> str:
    if event.type == EVENT_FAULT:
        return f"The machine reports a fault: {_readable_fault(event.fault)}."
    # A warm-up under a second is a machine that was already hot.
    if event.type == EVENT_READY and event.warm_up_seconds and event.warm_up_seconds >= 1:
        return f"Ready to brew. Heated up in {_duration(event.warm_up_seconds)}."
    return MESSAGES[event.type]


class SageCoffeeNotifier:
    """Send the chosen machine events to the chosen notifiers."""

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: SageCoffeeCoordinator,
        options: Mapping[str, Any],
    ) -> None:
        """Initialize from the config entry options."""
        self._hass = hass
        self._coordinator = coordinator
        self._targets: list[str] = list(options[CONF_NOTIFY_TARGETS])
        self._events: frozenset[str] = frozenset(options[CONF_NOTIFY_EVENTS])
        self._entry_id: str = coordinator.config_entry.entry_id
        # The event entity keeps a tracker of its own; both read the same
        # reports, so they see the same events.
        self._tracker = MachineEventTracker()

    @callback
    def async_update(self) -> None:
        """Take the machines' newest reports and send what they changed."""
        for appliance in self._coordinator.appliances:
            serial = appliance.serial_number
            state = self._coordinator.get_state(serial)
            if state is None:
                continue
            for event in self._tracker.update(serial, state):
                if event.type in self._events:
                    self._send(serial, appliance_label(appliance), event)

    def _send(self, serial: str, title: str, event: MachineEvent) -> None:
        # A tag per kind of event: a second "ready" replaces the first, while a
        # fault stays visible next to it.
        data: dict[str, Any] = {"tag": f"{_tag(serial)}_{event.type}"[:64]}
        if url := _device_url(self._hass, self._entry_id, serial):
            data["url"] = url
            data["clickAction"] = url
        payload = {"title": title, "message": _message(event), "data": data}
        self._hass.async_create_task(self._async_send(payload), name="sagecoffee_notify")

    async def _async_send(self, payload: dict[str, Any]) -> None:
        # Notifiers fail in their own ways (a missing service, a rejected
        # payload, a network error); one failing must not silence the rest.
        results = await asyncio.gather(
            *(
                self._hass.services.async_call(NOTIFY_DOMAIN, target, payload, blocking=True)
                for target in self._targets
            ),
            return_exceptions=True,
        )
        for target, result in zip(self._targets, results, strict=True):
            if isinstance(result, Exception):
                _LOGGER.warning(
                    "Could not send the %r notification through notify.%s: %s: %s",
                    payload["message"],
                    target,
                    type(result).__name__,
                    result,
                )
