"""Support for Velux switches."""

from typing import Any, override

from pyvlx import OnOffSwitch, OpeningDevice

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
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
    """Set up switch(es) for Velux platform."""
    pyvlx = config_entry.runtime_data.pyvlx
    async_add_entities(
        VeluxOnOffSwitch(hass, node, config_entry.entry_id)
        for node in pyvlx.nodes
        if isinstance(node, OnOffSwitch)
    )
    entities: list = []
    entities.append(VeluxHouseStatusMonitor(config_entry.entry_id, config_entry.runtime_data))
    entities.append(VeluxHeartbeat(config_entry.entry_id, config_entry.runtime_data))
    entities.append(VeluxHeartbeatLoadAllStates(config_entry.entry_id, config_entry.runtime_data))
    for node in pyvlx.nodes:
        if isinstance(node, OpeningDevice) and not isinstance(node, DualRollerShutter):
            entities.append(VeluxDefaultVelocityUsedSwitch(node, config_entry.entry_id))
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

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, node: OpeningDevice, config_entry_id: str) -> None:
        """Initialize the cover."""
        self.node: OpeningDevice = node
        super().__init__(node, config_entry_id)
        self._attr_unique_id = f"{self._attr_unique_id}_use_default_velocity"
        self._attr_name = self.node.name + " Use Default Velocity"

    async def async_added_to_hass(self) -> None:
        """Restore state from last state."""
        await super().async_added_to_hass()
        s = await self.async_get_last_state()

        if s is not None and s.state is not None and s.state == "on":
            self.turn_on()
        else:
            self.turn_off()

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return self.node.use_default_velocity

    def turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        self.node.use_default_velocity = True

    def turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        self.node.use_default_velocity = False

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        return self.node.use_default_velocity



class VeluxHouseStatusMonitor(SwitchEntity):
    """Representation of a Velux HouseStatusMonitor switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the switch."""
        self.pyvlx: PyVLX = pyvlx
        self._attr_unique_id = f"{config_entry_id}_house-status-monitor"
        self._attr_name = "House Status Monitor"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return self.pyvlx.klf200.house_status_monitor_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self.pyvlx.klf200.house_status_monitor_enable(pyvlx=self.pyvlx)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.pyvlx.klf200.house_status_monitor_disable(pyvlx=self.pyvlx)

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        return self.pyvlx.klf200.house_status_monitor_enabled



class VeluxHeartbeat(SwitchEntity):
    """Representation of a Velux Heartbeat switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the cover."""
        self.pyvlx: PyVLX = pyvlx
        self._attr_unique_id = f"{config_entry_id}_heartbeat"
        self._attr_name = "Heartbeat"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return not self.pyvlx.heartbeat.stopped

    def turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        self.pyvlx.heartbeat.start()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.pyvlx.heartbeat.stop()

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        return not self.pyvlx.heartbeat.stopped



class VeluxHeartbeatLoadAllStates(SwitchEntity):
    """Representation of a VeluxHeartbeatLoadAllStates switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, config_entry_id: str, pyvlx: PyVLX) -> None:
        """Initialize the number entity."""
        self.pyvlx = pyvlx
        self._attr_unique_id = f"{config_entry_id}_heartbeat-load-all-states"
        self._attr_name = "Load all states on Heartbeat"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{config_entry_id}")},
        )

    @property
    def is_on(self) -> bool:
        """Return true if on."""
        return self.pyvlx.heartbeat.load_all_states

    def turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        self.pyvlx.heartbeat.load_all_states = True

    def turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        self.pyvlx.heartbeat.load_all_states = False

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        return self.pyvlx.heartbeat.load_all_states

