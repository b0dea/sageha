"""Warm-up sensors: how far along the machine is, when it will be ready, how long it took."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from . import SageCoffeeCoordinator
from .const import STATE_ASLEEP, STATE_READY, STATE_WARMING
from .entity import SageCoffeeEntity
from .live_activity import _boiler, _warm_up_percent


class WarmUpTracker:
    """Follow one machine's warm-ups from its temperature reports.

    The machine counts as ready when the brew boiler reaches its target, so
    that boiler alone measures progress. It heats at a near-constant rate, so
    the time left is read off the rate since the warm-up began.
    """

    def __init__(self, coordinator: SageCoffeeCoordinator, serial: str) -> None:
        self._coordinator = coordinator
        self._serial = serial
        self._started_at: datetime | None = None
        # The first temperature of this warm-up and when it was reported: the
        # point progress and the heating rate are measured from.
        self._reference: tuple[datetime, float] | None = None
        # A warm-up already under way when Home Assistant started has no known
        # beginning, so its duration is not recorded.
        self._seen_before = False
        self._timed = False
        self.progress: int | None = None
        self.ready_at: datetime | None = None
        self.last_duration: timedelta | None = None

    @callback
    def async_update(self) -> None:
        """Take the machine's newest report."""
        state = self._coordinator.get_state(self._serial)
        if state is None:
            return
        reported = state.get("reported_state")
        now = dt_util.utcnow()

        if reported == STATE_WARMING:
            if self._started_at is None:
                self._started_at = now
                self._timed = self._seen_before
            brew = _boiler(state, "brew") or {}
            self._measure(now, brew.get("cur_temp"), brew.get("temp_sp"))
        elif reported in (STATE_READY, STATE_ASLEEP):
            if reported == STATE_READY and self._started_at and self._timed:
                self.last_duration = now - self._started_at
            self._started_at = None
            self._reference = None
            self.ready_at = None
            self.progress = 100 if reported == STATE_READY else 0
        else:
            # Off the cloud in the middle of a warm-up: when it ends is no
            # longer known, so this one is not timed.
            self._timed = False
            self.ready_at = None
            self.progress = None
        self._seen_before = True

    def _measure(self, now: datetime, current: float | None, target: float | None) -> None:
        if current is None or target is None:
            self.progress = None
            self.ready_at = None
            return
        if self._reference is None:
            self._reference = (now, current)
        since, start_temp = self._reference
        self.progress = _warm_up_percent(current, target, start_temp)
        elapsed = (now - since).total_seconds()
        if current <= start_temp or elapsed <= 0 or current >= target:
            self.ready_at = None
            return
        rate = (current - start_temp) / elapsed
        # An estimate: whole seconds are already more precision than it has.
        self.ready_at = (now + timedelta(seconds=(target - current) / rate)).replace(
            microsecond=0
        )


class _WarmUpSensor(SageCoffeeEntity, SensorEntity):
    """Base for the sensors that read a WarmUpTracker."""

    def __init__(
        self, coordinator: SageCoffeeCoordinator, appliance: Any, tracker: WarmUpTracker
    ) -> None:
        super().__init__(coordinator, appliance)
        self._tracker = tracker
        self._attr_unique_id = f"{self._serial}_{self._attr_translation_key}"


class WarmUpProgressSensor(_WarmUpSensor):
    """How far the brew boiler is from the temperature the warm-up started at to its target."""

    _attr_translation_key = "warm_up_progress"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:progress-clock"

    @property
    def native_value(self) -> int | None:
        return self._tracker.progress


class ReadyAtSensor(_WarmUpSensor):
    """When the machine is expected to be ready, while it warms up."""

    _attr_translation_key = "ready_at"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:coffee-to-go-outline"

    @property
    def native_value(self) -> datetime | None:
        return self._tracker.ready_at


class LastWarmUpSensor(_WarmUpSensor, RestoreSensor):
    """How long the last complete warm-up took: the lead time for a wake automation."""

    _attr_translation_key = "last_warm_up"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:timer-outline"

    async def async_added_to_hass(self) -> None:
        """Bring back the duration measured before a restart."""
        await super().async_added_to_hass()
        restored = await self.async_get_last_sensor_data()
        if (
            self._tracker.last_duration is None
            and restored is not None
            and isinstance(restored.native_value, (int, float))
        ):
            self._tracker.last_duration = timedelta(seconds=restored.native_value)

    @property
    def native_value(self) -> int | None:
        duration = self._tracker.last_duration
        return round(duration.total_seconds()) if duration is not None else None


def warm_up_sensors(
    coordinator: SageCoffeeCoordinator, appliance: Any
) -> tuple[WarmUpTracker, list[SensorEntity]]:
    """Create the warm-up tracker for an appliance and the sensors that read it."""
    tracker = WarmUpTracker(coordinator, appliance.serial_number)
    return tracker, [
        WarmUpProgressSensor(coordinator, appliance, tracker),
        ReadyAtSensor(coordinator, appliance, tracker),
        LastWarmUpSensor(coordinator, appliance, tracker),
    ]
