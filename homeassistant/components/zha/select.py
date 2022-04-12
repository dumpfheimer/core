"""Support for ZHA controls using the select platform."""
from __future__ import annotations

from enum import Enum
import functools

from zigpy.zcl.clusters.security import IasWd
from zigpy.zcl.foundation import Status

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNKNOWN, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .core import discovery
from .core.const import CHANNEL_IAS_WD, CHANNEL_ON_OFF, DATA_ZHA, SIGNAL_ADD_ENTITIES, Strobe
from .core.registries import ZHA_ENTITIES
from .core.typing import ChannelType, ZhaDeviceType
from .entity import ZhaEntity

MULTI_MATCH = functools.partial(ZHA_ENTITIES.multipass_match, Platform.SELECT)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Zigbee Home Automation siren from config entry."""
    entities_to_create = hass.data[DATA_ZHA][Platform.SELECT]

    unsub = async_dispatcher_connect(
        hass,
        SIGNAL_ADD_ENTITIES,
        functools.partial(
            discovery.async_add_entities,
            async_add_entities,
            entities_to_create,
            update_before_add=False,
        ),
    )
    config_entry.async_on_unload(unsub)


class ZHAEnumSelectEntity(ZhaEntity, SelectEntity):
    """Representation of a ZHA select entity."""

    _attr_entity_category = EntityCategory.CONFIG
    _enum: Enum = None

    def __init__(
        self,
        unique_id: str,
        zha_device: ZhaDeviceType,
        channels: list[ChannelType],
        **kwargs,
    ) -> None:
        """Init this select entity."""
        self._attr_name = self._enum.__name__
        self._attr_options = [entry.name.replace("_", " ") for entry in self._enum]
        self._channel: ChannelType = channels[0]
        super().__init__(unique_id, zha_device, channels, **kwargs)

    @property
    def current_option(self) -> str | None:
        """Return the selected entity option to represent the entity state."""
        option = self._channel.data_cache.get(self._attr_name)
        if option is not None and hasattr(option, "name"):
            return option.name.replace("_", " ")
        else:
            return None

    async def async_select_option(self, option: str | int) -> None:
        """Change the selected option."""
        self._channel.data_cache[self._attr_name] = self._enum[option.replace(" ", "_")]
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Run when about to be added to hass."""
        await super().async_added_to_hass()
        if last_state := await self.async_get_last_state():
            self.async_restore_last_state(last_state)

    @callback
    def async_restore_last_state(self, last_state) -> None:
        """Restore previous state."""
        if last_state.state and last_state.state != STATE_UNKNOWN:
            self._channel.data_cache[self._attr_name] = self._enum[
                last_state.state.replace(" ", "_")
            ]


class ZHANonZCLSelectEntity(ZHAEnumSelectEntity):
    """Representation of a ZHA select entity with no ZCL interaction."""

    @property
    def available(self) -> bool:
        """Return entity availability."""
        return True


class ZHAEnumSelectConfigurationEntity(ZHANonZCLSelectEntity):
    """Representation of a ZHA default siren strobe select entity."""

    _enum: Enum = None

    def __init_subclass__(cls, **kwargs) -> None:
        cls._attr_name = kwargs["attribute_name"]
        super().__init_subclass__(id_suffix=cls._attr_name)

    def __init__(
        self,
        unique_id: str,
        zha_device: ZhaDeviceType,
        channels: list[ChannelType],
        **kwargs,
    ) -> None:
        self._zcl_attribute_def = channels[0].cluster.attributes_by_name[self._attr_name]
        self._enum = self._zcl_attribute_def.type
        super().__init__(unique_id, zha_device, channels)

    async def async_select_option(self, option: str | int) -> None:
        """Change the selected option."""
        response = await self._channel.cluster.write_attributes({self._zcl_attribute_def.id: self._enum[option]})
        if response is not None:
            if len(response) > 0 and len(response[0]) > 0 and hasattr(response[0][0], "status"):
                status = response[0][0].status
                if status == Status.SUCCESS:
                    self._channel.data_cache[self._attr_name] = self._enum[option.replace(" ", "_")]
                    self._channel.cluster.update_attribute(self._zcl_attribute_def.id, self._enum[option])
                    self.async_write_ha_state()
                    return

    async def async_update(self) -> None:
        """Retrieve latest state."""
        read_response = await self._channel.cluster.read_attributes([self._zcl_attribute_def.id])
        if len(read_response) > 0 and self._zcl_attribute_def.id in read_response[0] and read_response[0][
            self._zcl_attribute_def.id] in self._enum:
            self._channel.data_cache[self._attr_name] = self._enum

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if not self._attr_name in self._channel.data_cache:
            await self.async_update()


@MULTI_MATCH(channel_names=CHANNEL_IAS_WD)
class ZHADefaultToneSelectEntity(
    ZHANonZCLSelectEntity, id_suffix=IasWd.Warning.WarningMode.__name__
):
    """Representation of a ZHA default siren tone select entity."""

    _enum: Enum = IasWd.Warning.WarningMode


@MULTI_MATCH(channel_names=CHANNEL_IAS_WD)
class ZHADefaultSirenLevelSelectEntity(
    ZHANonZCLSelectEntity, id_suffix=IasWd.Warning.SirenLevel.__name__
):
    """Representation of a ZHA default siren level select entity."""

    _enum: Enum = IasWd.Warning.SirenLevel


@MULTI_MATCH(channel_names=CHANNEL_IAS_WD)
class ZHADefaultStrobeLevelSelectEntity(
    ZHANonZCLSelectEntity, id_suffix=IasWd.StrobeLevel.__name__
):
    """Representation of a ZHA default siren strobe level select entity."""

    _enum: Enum = IasWd.StrobeLevel


@MULTI_MATCH(channel_names=CHANNEL_IAS_WD)
class ZHADefaultStrobeSelectEntity(ZHANonZCLSelectEntity, id_suffix=Strobe.__name__):
    """Representation of a ZHA default siren strobe select entity."""

    _enum: Enum = Strobe


@MULTI_MATCH(channel_names=CHANNEL_ON_OFF)
class ZHADefaultStartUpOnOffSelectEntity(ZHAEnumSelectConfigurationEntity, attribute_name="start_up_on_off"):
    """Representation of a ZHA default start up on off select entity."""
