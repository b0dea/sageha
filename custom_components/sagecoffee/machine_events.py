"""What happened to a machine between two of its reports.

The cloud only sends the machine's current state. The event entity and the
notifications both need the moments something changed, so they share this.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from sagecoffee import LOW_WATER_CODES

from .const import STATE_ASLEEP, STATE_READY, STATE_WARMING

EVENT_READY = "ready"
EVENT_TURNED_ON = "turned_on"
EVENT_TURNED_OFF = "turned_off"
EVENT_WATER_LOW = "water_low"
EVENT_FAULT = "fault"

EVENT_TYPES = [
    EVENT_READY,
    EVENT_TURNED_ON,
    EVENT_TURNED_OFF,
    EVENT_WATER_LOW,
    EVENT_FAULT,
]

# The events worth a notification unless the user chooses otherwise.
DEFAULT_NOTIFY_EVENTS = [EVENT_READY, EVENT_WATER_LOW, EVENT_FAULT]

# The same two states the power switch counts as on.
_ON_STATES = (STATE_WARMING, STATE_READY)


@dataclass(frozen=True)
class MachineEvent:
    """One thing that happened. ``fault`` names the fault of an EVENT_FAULT."""

    type: str
    fault: str | None = None


@dataclass(frozen=True)
class _Seen:
    """The parts of a report that events are derived from."""

    state: str | None
    water_low: bool
    faults: frozenset[str]


class MachineEventTracker:
    """Turn a stream of reports into events, for any number of machines."""

    def __init__(self) -> None:
        self._seen: dict[str, _Seen] = {}

    def update(self, serial: str, state: Mapping[str, Any]) -> list[MachineEvent]:
        """Take a machine's newest report and return what changed since the last.

        The first report of a machine returns nothing: what it shows was already
        true before anyone was watching.
        """
        before = self._seen.get(serial)
        now = self._read(state, before)
        self._seen[serial] = now
        if before is None:
            return []

        events: list[MachineEvent] = []
        # Only a machine that was asleep or warming can become ready. One that
        # reappears after a dropped connection was ready all along.
        if now.state in _ON_STATES and before.state == STATE_ASLEEP:
            events.append(MachineEvent(EVENT_TURNED_ON))
        if now.state == STATE_READY and before.state in (STATE_ASLEEP, STATE_WARMING):
            events.append(MachineEvent(EVENT_READY))
        if now.state == STATE_ASLEEP and before.state in _ON_STATES:
            events.append(MachineEvent(EVENT_TURNED_OFF))
        if now.water_low and not before.water_low:
            events.append(MachineEvent(EVENT_WATER_LOW))
        events.extend(
            MachineEvent(EVENT_FAULT, fault)
            for fault in sorted(now.faults - before.faults)
        )
        return events

    @staticmethod
    def _read(state: Mapping[str, Any], before: _Seen | None) -> _Seen:
        known = before or _Seen(None, False, frozenset())
        # A machine that is off the cloud ("offline") or in a state not known
        # here says nothing about being on or off: the last known state stands,
        # so what it comes back as is compared with what it was before.
        reported = state.get("reported_state")
        power = reported if reported in (STATE_ASLEEP, *_ON_STATES) else known.state
        errors = state.get("errors")
        if not isinstance(errors, list):
            # No readable fault list: keep what was known, so the next readable
            # one is compared with the last readable one.
            return replace(known, state=power)
        return _Seen(
            power,
            any(error.code in LOW_WATER_CODES for error in errors),
            frozenset(
                error.label
                for error in errors
                if error.readable and error.code not in LOW_WATER_CODES
            ),
        )
