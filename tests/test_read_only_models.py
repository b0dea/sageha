"""Tests for models that report state but ignore commands (the Oracle Jet)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import MOCK_SERIAL


async def test_read_only_model_gets_sensors_but_no_controls(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: MagicMock,
    mock_appliance: SimpleNamespace,
) -> None:
    mock_appliance.model = "BES985"

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    entities = {
        (entity.domain, entity.unique_id.removeprefix(f"{MOCK_SERIAL}_"))
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), config_entry.entry_id
        )
    }
    domains = {domain for domain, _ in entities}

    assert domains.isdisjoint({"switch", "light", "number", "select"})
    assert ("sensor", "grind_size") in entities
    assert ("sensor", "state") in entities
    assert ("sensor", "brew_temp") not in entities
    assert ("sensor", "wake_schedule") not in entities


async def test_other_models_keep_their_controls(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: MagicMock,
) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    domains = {
        entity.domain
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), config_entry.entry_id
        )
    }

    assert {"switch", "light", "number", "select"} <= domains
