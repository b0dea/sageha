"""Select platform for Sage Coffee integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from sagecoffee.client import AUTO_OFF_MINUTES, TEMPERATURE_UNITS

from . import SageCoffeeConfigEntry, SageCoffeeCoordinator
from .const import STATE_ASLEEP
from .entity import SageCoffeeEntity

_LOGGER = logging.getLogger(__name__)

# Available themes based on Sage Coffee API
AVAILABLE_THEMES = ["dark", "light"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SageCoffeeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Sage Coffee select entities."""
    coordinator = entry.runtime_data

    entities = [
        SageCoffeeThemeSelect(coordinator, appliance)
        for appliance in coordinator.controllable_appliances
    ]

    async_add_entities([*entities, *_setting_selects(coordinator)])


class SageCoffeeThemeSelect(SageCoffeeEntity, SelectEntity):
    """Represents the color theme select."""

    _attr_translation_key = "color_theme"
    _attr_icon = "mdi:palette"
    _attr_options = AVAILABLE_THEMES

    def __init__(
        self,
        coordinator: SageCoffeeCoordinator,
        appliance: Any,
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, appliance)
        self._attr_unique_id = f"{self._serial}_color_theme"

    @property
    def current_option(self) -> str | None:
        """Return the current theme."""
        state = self.coordinator.get_state(self._serial)
        if state is None:
            return None
        theme = state.get("theme")
        if theme and theme in self._attr_options:
            return theme
        return None

    @property
    def available(self) -> bool:
        """Return if the entity is available."""
        if not super().available:
            return False
        state = self.coordinator.get_state(self._serial)
        if state is None:
            return False
        reported_state = (state.get("reported_state") or "").lower()
        return reported_state != STATE_ASLEEP

    async def async_select_option(self, option: str) -> None:
        """Set the color theme."""
        if option not in self._attr_options:
            raise ValueError(f"Invalid theme: {option}")

        try:
            await self.coordinator.client.set_color_theme(option, self._serial)
            # Update the state through coordinator
            state = self.coordinator.get_state(self._serial)
            if state:
                state["theme"] = option
                self.coordinator.async_set_updated_data(self.coordinator.data)
            self.async_write_ha_state()
        except Exception as err:
            _LOGGER.error("Failed to set color theme: %s", err)
            raise


AUTO_OFF_OPTIONS = [str(minutes) for minutes in AUTO_OFF_MINUTES]
TEMPERATURE_UNIT_OPTIONS = list(TEMPERATURE_UNITS)


class _SettingSelect(SageCoffeeEntity, SelectEntity):
    """A machine setting with a fixed list of values.

    Like the vendor app, it is offered only while the machine reports the
    setting and is awake: a sleeping machine does not apply settings.
    """

    _state_key: str

    def __init__(self, coordinator: SageCoffeeCoordinator, appliance: Any) -> None:
        super().__init__(coordinator, appliance)
        self._attr_unique_id = f"{self._serial}_{self._attr_translation_key}"

    def _reported(self) -> Any:
        state = self.coordinator.get_state(self._serial) or {}
        return state.get(self._state_key)

    @property
    def available(self) -> bool:
        state = self.coordinator.get_state(self._serial) or {}
        return (
            super().available
            and self._reported() is not None
            and state.get("reported_state") != STATE_ASLEEP
        )

    def _remember(self, value: Any) -> None:
        """Show the new value until the machine's next report confirms it."""
        state = self.coordinator.get_state(self._serial)
        if state is not None:
            state[self._state_key] = value
            self.coordinator.async_set_updated_data(self.coordinator.data)


class SageCoffeeAutoOffSelect(_SettingSelect):
    """How long the machine stays on untouched before switching itself off."""

    _attr_translation_key = "auto_off_after"
    _attr_icon = "mdi:timer-off-outline"
    _attr_options = AUTO_OFF_OPTIONS
    _state_key = "idle_time"

    @property
    def current_option(self) -> str | None:
        value = self._reported()
        return str(value) if value in AUTO_OFF_MINUTES else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.client.set_auto_off_minutes(int(option), self._serial)
        self._remember(int(option))


class SageCoffeeTemperatureUnitSelect(_SettingSelect):
    """The unit on the machine's own screen. Home Assistant's sensors stay in Celsius."""

    _attr_translation_key = "screen_temperature_unit"
    _attr_icon = "mdi:thermometer"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = TEMPERATURE_UNIT_OPTIONS
    _state_key = "temperature_unit"

    @property
    def current_option(self) -> str | None:
        reported = self._reported()
        return next(
            (name for name, number in TEMPERATURE_UNITS.items() if number == reported), None
        )

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.client.set_temperature_unit(option, self._serial)
        self._remember(TEMPERATURE_UNITS[option])


def _setting_selects(coordinator: SageCoffeeCoordinator) -> list[SelectEntity]:
    return [
        select(coordinator, appliance)
        for appliance in coordinator.controllable_appliances
        for select in (SageCoffeeAutoOffSelect, SageCoffeeTemperatureUnitSelect)
    ]
