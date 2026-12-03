"""Tests for the Solyx Energy Local sensor platform."""

from typing import TYPE_CHECKING

import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_load_json_object_fixture,
    snapshot_platform,
)
from solyx_energy_local_api.exceptions import SolyxEnergyDataError
from solyx_energy_local_api.models import LocalStatus

from homeassistant.components.solyx_energy_local.const import (
    DATA_INTERVAL_SECONDS,
    DOMAIN,
    STALE_AFTER_SECONDS,
)
from homeassistant.const import STATE_UNAVAILABLE

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from freezegun.api import FrozenDateTimeFactory
    from syrupy.assertion import SnapshotAssertion

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_registry import EntityRegistry


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_all_entities(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    entity_registry: EntityRegistry,
    init_integration: MockConfigEntry,
) -> None:
    """All sensors have the values, units and device classes of the cloud integration."""
    await snapshot_platform(hass, entity_registry, snapshot, init_integration.entry_id)


async def test_sensors_unavailable_when_unreachable(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api_client_class: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The sensors become unavailable when the Sensorbox stops answering."""
    mock_api_client_class.async_get_status.side_effect = SolyxEnergyDataError
    freezer.tick(DATA_INTERVAL_SECONDS)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.nymo_boiler_power")
    assert state is not None
    assert state.state == STATE_UNAVAILABLE


async def test_stale_sensors_unavailable(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api_client_class: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Values the Sensorbox read too long ago are unavailable; the others are kept."""
    data = await async_load_json_object_fixture(hass, "status.json", DOMAIN)
    data["nymo"]["age"] = STALE_AFTER_SECONDS + 1
    mock_api_client_class.async_get_status.return_value = LocalStatus.from_dict(data)
    freezer.tick(DATA_INTERVAL_SECONDS)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert (state := hass.states.get("sensor.nymo_boiler_power")) is not None
    assert state.state == STATE_UNAVAILABLE
    assert (state := hass.states.get("sensor.nymo_saved_today")) is not None
    assert state.state == "1200.0"
