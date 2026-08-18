"""Support for Velux exterior heating number entities."""

from typing import override

from pyvlx import ExteriorHeating, Intensity, OpeningDevice

from homeassistant.components.number import NumberEntity, NumberMode, RestoreNumber
from homeassistant.const import EntityCategory, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from pyvlx.opening_device import DualRollerShutter

from . import VeluxConfigEntry
from .const import DOMAIN
from .entity import VeluxEntity, wrap_pyvlx_call_exceptions

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: VeluxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up number entities for the Velux platform."""
    pyvlx = config_entry.runtime_data.pyvlx
    async_add_entities(
        VeluxExteriorHeatingNumber(node, config_entry.entry_id)
        for node in pyvlx.nodes
        if isinstance(node, ExteriorHeating)
    )
    entities: list = []
    entities.append(VeluxHeartbeatInterval(config_entry.entry_id, config_entry.runtime_data))
    for node in pyvlx.nodes:
        if isinstance(node, OpeningDevice) and not isinstance(node, DualRollerShutter):
            entities.append(VeluxDefaultVelocity(node, config_entry.entry_id))
    async_add_entities(entities)


class VeluxExteriorHeatingNumber(VeluxEntity, NumberEntity):
    """Representation of an exterior heating intensity control."""

    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_name = None

    node: ExteriorHeating

    @property
    @override
    def native_value(self) -> float | None:
        """Return the current heating intensity in percent."""
        return (
            self.node.intensity.intensity_percent if self.node.intensity.known else None
        )

    @wrap_pyvlx_call_exceptions
    @override
    async def async_set_native_value(self, value: float) -> None:
        """Set the heating intensity."""
        await self.node.set_intensity(
            Intensity(intensity_percent=round(value)),
            wait_for_completion=True,
        )


class VeluxDefaultVelocity(VeluxEntity, RestoreNumber):
    """Representation of a VeluxDefaultVelocity number."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_max_value = 100
    _attr_native_min_value = 0
    _attr_native_step = 1.0
    _attr_mode = NumberMode.SLIDER
    _number_option_unit_of_measurement = PERCENTAGE

    def __init__(self, node: OpeningDevice, config_entry_id: str) -> None:
        """Initialize the number."""
        super().__init__(node, config_entry_id)
        self.node: OpeningDevice = node
        self._attr_name = self.node.name + " Default Velocity"
        self._attr_unique_id = f"{self.node.node_id}_default_velocity"

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self.node.default_velocity = int(value)  # type: ignore[assignment]
        self._attr_native_value = self.node.default_velocity
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Restore number from last number data."""
        await super().async_internal_added_to_hass()

        value: NumberExtraStoredData | None = await self.async_get_last_number_data()
        if value is not None and value.native_value is not None:
            try:
                await self.async_set_native_value(value.native_value)
            except (TypeError, ValueError):
                await self.async_set_native_value(self.node.default_velocity)


class VeluxHeartbeatInterval(RestoreNumber):
    """Representation of a VeluxHeartbeatInterval number."""

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the number entity."""
        self.pyvlx = pyvlx
        self._attr_entity_category = EntityCategory.CONFIG
        self._attr_name = "Heartbeat interval (Default=30)"
        self._attr_native_max_value = 600
        self._attr_native_min_value = 30
        self._attr_native_step = 10
        self._attr_mode = NumberMode.SLIDER
        self._attr_unique_id = f"{config_entry_id}_velux_heartbeat_interval"
        self._number_option_unit_of_measurement = PERCENTAGE
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self.pyvlx.heartbeat.interval = int(value)
        self._attr_native_value = self.pyvlx.heartbeat.interval
        self.async_write_ha_state()

    async def async_internal_added_to_hass(self) -> None:
        """Restore number from last number data."""
        await super().async_internal_added_to_hass()

        value: NumberExtraStoredData | None = await self.async_get_last_number_data()
        if value is not None and value.native_value is not None:
            try:
                await self.async_set_native_value(value.native_value)
            except (TypeError, ValueError):
                await self.async_set_native_value(self.pyvlx.heartbeat.interval)
