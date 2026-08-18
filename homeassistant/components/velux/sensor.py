"""Support for VELUX sensors."""

from pyvlx import PyVLX

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VeluxConfigEntry
from .const import DOMAIN

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: VeluxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensor(s) for Velux platform."""
    async_add_entities(
        [
            VeluxConnectionCounter(
                config_entry.entry_id, config_entry.runtime_data.pyvlx
            )
        ]
    )


class VeluxConnectionCounter(SensorEntity):
    """Representation of the gateway connection counter."""

    _attr_has_entity_name = True
    _attr_name = "Connection Counter"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the sensor."""
        self.pyvlx: PyVLX = pyvlx
        self._attr_unique_id = f"{config_entry_id}_connection_counter"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def native_value(self) -> int:
        """Return the number of connections since start."""
        return self.pyvlx.connection.connection_counter
