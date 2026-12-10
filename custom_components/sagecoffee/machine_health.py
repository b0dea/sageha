"""Repair issues for two settings on the machine that quietly break remote use."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfoNotFoundError

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from sagecoffee.checkup import same_clock

from .const import DOMAIN
from .notifications import appliance_label

if TYPE_CHECKING:
    from . import SageCoffeeCoordinator

ISSUE_REMOTE_POWER_OFF = "remote_power_off"
ISSUE_CLOCK_DIFFERS = "clock_differs"


def _clock_differs(machine_zone: str, home_zone: str) -> bool:
    """Whether the machine shows another time than Home Assistant over the next year."""
    try:
        return not same_clock(machine_zone, home_zone, dt_util.utcnow())
    except (ZoneInfoNotFoundError, ValueError):
        return False


class MachineHealthWatch:
    """Keep a repair issue showing while a machine has one of these problems.

    Remote power-on switched off: the only other sign is a power switch that
    refuses to turn on. A clock in another time zone: the only other sign is a
    wake schedule that runs at the wrong hour.
    """

    def __init__(self, hass: HomeAssistant, coordinator: SageCoffeeCoordinator) -> None:
        self._hass = hass
        self._coordinator = coordinator
        # What each machine last reported, so a report that changes nothing
        # here costs nothing. The date is in it because time zone rules change.
        self._checked: dict[str, tuple[bool, str | None, str, date]] = {}
        self._shown: set[str] = set()

    @callback
    def async_clear(self) -> None:
        """Remove the issues this watch raised: they must not outlive the config entry."""
        for issue_id in self._shown:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        self._shown.clear()

    @callback
    def async_update(self) -> None:
        """Take the machines' newest reports."""
        for appliance in self._coordinator.controllable_appliances:
            serial = appliance.serial_number
            state = self._coordinator.get_state(serial)
            if state is None:
                continue
            refused = bool(state.get("remote_wake_refused"))
            zone = state.get("timezone")
            machine_zone = zone if isinstance(zone, str) and zone else None
            home_zone = self._hass.config.time_zone
            seen = (refused, machine_zone, home_zone, dt_util.utcnow().date())
            if self._checked.get(serial) == seen:
                continue
            self._checked[serial] = seen

            name = appliance_label(appliance)
            self._show(ISSUE_REMOTE_POWER_OFF, serial, refused, {"name": name})
            self._hass.async_create_task(
                self._async_check_clock(serial, name, machine_zone, home_zone),
                name="sagecoffee_clock_check",
            )

    async def _async_check_clock(
        self, serial: str, name: str, machine_zone: str | None, home_zone: str
    ) -> None:
        # Reading time zone data can touch the disk, so not in the event loop.
        differs = machine_zone is not None and await self._hass.async_add_executor_job(
            _clock_differs, machine_zone, home_zone
        )
        self._show(
            ISSUE_CLOCK_DIFFERS,
            serial,
            differs,
            {"name": name, "machine_zone": str(machine_zone), "home_zone": home_zone},
        )

    @callback
    def _show(
        self, issue: str, serial: str, active: bool, placeholders: dict[str, str]
    ) -> None:
        issue_id = f"{issue}_{serial}"
        if not active:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            self._shown.discard(issue_id)
            return
        self._shown.add(issue_id)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue,
            translation_placeholders=placeholders,
        )
