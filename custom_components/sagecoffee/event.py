"""Event entity for the Sage Coffee integration: what the machine just did."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SageCoffeeConfigEntry, SageCoffeeCoordinator
from .entity import SageCoffeeEntity
from .machine_events import EVENT_TYPES, MachineEventTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SageCoffeeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one event entity for each appliance."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            SageCoffeeMachineEvent(coordinator, appliance)
            for appliance in coordinator.appliances
        ]
    )


class SageCoffeeMachineEvent(SageCoffeeEntity, EventEntity):
    """Fires when the machine becomes ready, is switched, or reports a fault."""

    _attr_translation_key = "machine_event"
    _attr_event_types = EVENT_TYPES
    _attr_icon = "mdi:coffee-maker-check-outline"

    def __init__(
        self, coordinator: SageCoffeeCoordinator, appliance: Any
    ) -> None:
        """Initialize the event entity."""
        super().__init__(coordinator, appliance)
        self._attr_unique_id = f"{self._serial}_event"
        self._tracker = MachineEventTracker()

    async def async_added_to_hass(self) -> None:
        """Take the state the machine is in now as the starting point."""
        await super().async_added_to_hass()
        self._track()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Fire an event for each thing the newest report changed."""
        self._track()
        super()._handle_coordinator_update()

    def _track(self) -> None:
        state = self.coordinator.get_state(self._serial)
        if state is None:
            return
        for event in self._tracker.update(self._serial, state):
            details: dict[str, Any] = {}
            if event.fault:
                details["fault"] = event.fault
            if event.warm_up_seconds is not None:
                details["warm_up_seconds"] = round(event.warm_up_seconds)
            self._trigger_event(event.type, details or None)
