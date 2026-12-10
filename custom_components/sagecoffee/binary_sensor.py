"""Low-water fault sensor for the Sage Coffee integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from sagecoffee import LOW_WATER_CODES

from . import SageCoffeeConfigEntry, SageCoffeeCoordinator
from .entity import SageCoffeeEntity


def _low_water_state(state: dict[str, Any] | None) -> bool | None:
    """Whether a water fault is reported; None when the report can't tell."""
    errors = state.get("errors") if isinstance(state, dict) else None
    if not isinstance(errors, list):
        return None
    if any(error.code in LOW_WATER_CODES for error in errors):
        return True
    # An entry that couldn't be read might be a water fault.
    if not all(error.readable for error in errors):
        return None
    return False


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SageCoffeeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one low-water sensor for each appliance."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            SageCoffeeLowWaterSensor(coordinator, appliance)
            for appliance in coordinator.appliances
        ]
    )


class SageCoffeeLowWaterSensor(SageCoffeeEntity, BinarySensorEntity):
    """Report the machine's water fault without estimating its water level."""

    _attr_translation_key = "low_water"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:water-alert"

    def __init__(
        self, coordinator: SageCoffeeCoordinator, appliance: Any
    ) -> None:
        """Initialize the low-water sensor."""
        super().__init__(coordinator, appliance)
        self._attr_unique_id = f"{self._serial}_low_water"

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    @property
    def is_on(self) -> bool | None:
        return _low_water_state(self.coordinator.get_state(self._serial))