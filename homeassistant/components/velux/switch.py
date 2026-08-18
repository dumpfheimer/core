"""Support for Velux switches."""

from typing import Any, override

from pyvlx import DualRollerShutter, OnOffSwitch, OpeningDevice, PyVLX

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import VeluxConfigEntry
from .const import DOMAIN
from .entity import VeluxEntity, wrap_pyvlx_call_exceptions

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: VeluxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up switch(es) for Velux platform."""
    pyvlx = config_entry.runtime_data.pyvlx
    entities: list[SwitchEntity] = [
        VeluxOnOffSwitch(hass, node, config_entry.entry_id)
        for node in pyvlx.nodes
        if isinstance(node, OnOffSwitch)
    ]
    entities.append(VeluxHouseStatusMonitor(config_entry.entry_id, pyvlx))
    entities.append(VeluxHeartbeat(config_entry.entry_id, pyvlx))
    entities.append(VeluxHeartbeatLoadAllStates(config_entry.entry_id, pyvlx))
    entities.extend(
        VeluxDefaultVelocityUsedSwitch(hass, node, config_entry.entry_id)
        for node in pyvlx.nodes
        if isinstance(node, OpeningDevice) and not isinstance(node, DualRollerShutter)
    )
    async_add_entities(entities)


class VeluxOnOffSwitch(VeluxEntity, SwitchEntity):
    """Representation of a Velux on/off switch."""

    _attr_name = None

    node: OnOffSwitch

    @property
    @override
    def is_on(self) -> bool:
        """Return true if switch is on."""
        return self.node.is_on()

    @wrap_pyvlx_call_exceptions
    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self.node.set_on()

    @wrap_pyvlx_call_exceptions
    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.node.set_off()


class VeluxDefaultVelocityUsedSwitch(VeluxEntity, SwitchEntity, RestoreEntity):
    """Representation of a Velux physical switch."""

    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG
    _attr_name = "Use Default Velocity"

    node: OpeningDevice

    def __init__(
        self, hass: HomeAssistant, node: OpeningDevice, config_entry_id: str
    ) -> None:
        """Initialize the switch."""
        super().__init__(hass, node, config_entry_id)
        self._attr_unique_id = f"{self._attr_unique_id}_use_default_velocity"

    async def async_added_to_hass(self) -> None:
        """Restore state from last state."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        self.node.use_default_velocity = (
            last_state is not None and last_state.state == "on"
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return self.node.use_default_velocity

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        self.node.use_default_velocity = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        self.node.use_default_velocity = False
        self.async_write_ha_state()



class VeluxHouseStatusMonitor(SwitchEntity):
    """Representation of a Velux HouseStatusMonitor switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG
    _attr_name = "House Status Monitor"

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the switch."""
        self.pyvlx: PyVLX = pyvlx
        self._attr_unique_id = f"{config_entry_id}_house-status-monitor"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return self.pyvlx.klf200.house_status_monitor_enabled

    @wrap_pyvlx_call_exceptions
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self.pyvlx.klf200.house_status_monitor_enable(pyvlx=self.pyvlx)
        self.async_write_ha_state()

    @wrap_pyvlx_call_exceptions
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.pyvlx.klf200.house_status_monitor_disable(pyvlx=self.pyvlx)
        self.async_write_ha_state()



class VeluxHeartbeat(SwitchEntity):
    """Representation of a Velux Heartbeat switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG
    _attr_name = "Heartbeat"

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the switch."""
        self.pyvlx: PyVLX = pyvlx
        self._attr_unique_id = f"{config_entry_id}_heartbeat"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return not self.pyvlx.heartbeat.stopped

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self.pyvlx.heartbeat.start()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.pyvlx.heartbeat.stop()
        self.async_write_ha_state()



class VeluxHeartbeatLoadAllStates(SwitchEntity):
    """Representation of a VeluxHeartbeatLoadAllStates switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG
    _attr_name = "Load all states on Heartbeat"

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the switch."""
        self.pyvlx = pyvlx
        self._attr_unique_id = f"{config_entry_id}_heartbeat-load-all-states"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return self.pyvlx.heartbeat.load_all_states

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        self.pyvlx.heartbeat.load_all_states = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        self.pyvlx.heartbeat.load_all_states = False
        self.async_write_ha_state()

