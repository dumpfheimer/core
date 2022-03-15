"""Support for ZHA controls using the select platform."""
from __future__ import annotations

import enum
import functools
from enum import Enum

from zigpy.types.basic import _IntEnumMeta
from zigpy.zcl import foundation
from zigpy.zcl.clusters.security import IasWd
from zigpy.zcl.foundation import Status

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ENTITY_CATEGORY_CONFIG, STATE_UNKNOWN, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from .core import discovery
from .core.const import CHANNEL_IAS_WD, DATA_ZHA, SIGNAL_ADD_ENTITIES, Strobe
from .core.registries import ZHA_ENTITIES
from .core.typing import ChannelType, ZhaDeviceType
from .entity import ZhaEntity

MULTI_MATCH = functools.partial(ZHA_ENTITIES.multipass_match, Platform.SELECT)
GROUP_MATCH = functools.partial(ZHA_ENTITIES.group_match, Platform.SELECT)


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

    _attr_entity_category = ENTITY_CATEGORY_CONFIG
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
        if option is None:
            return None
        name = option.name if hasattr(option, "name") else option.__name__
        return name.replace("_", " ")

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


def dynamic_attribute_select_entity(attribute: foundation.ZCLAttributeDef, channel: ChannelType):
    class ZHADynamicEnumSelectEntity(ZHANonZCLSelectEntity):
        """Representation of a ZHA default siren strobe select entity."""

        _enum: Enum = None
        _display_name = None

        def __init__(self, unique_id, zha_device, channels, **kwargs):
            """Init this entity."""
            if attribute.type.__class__ == _IntEnumMeta:
                self._enum = attribute.type
                if self._enum.__name__ != "Bool":
                    self._display_name = self._enum.__name__
                else:
                    self._display_name = attribute.name
            else:
                values = {}
                attrs = vars(attribute.type)
                for attr in attrs:
                    if not attr.startswith("_"):
                        val = attrs[attr]
                        t = type(val)
                        if issubclass(t, int):
                            values[attr] = val
                self._enum = Enum(attribute.type.__name__, values)
                self._display_name = self._enum.__name__
            super().__init__(unique_id, zha_device, channels, **kwargs)

        async def async_select_option(self, option: str | int) -> None:
            """Change the selected option."""
            self._channel.data_cache[self._attr_name] = self._enum[option.replace(" ", "_")]

            response = await channel.cluster.write_attributes({attribute.id: self._enum[option].value})
            if response is not None:
                if len(response) > 0 and len(response[0]) > 0 and hasattr(response[0][0], "status"):
                    status = response[0][0].status
                    if status == Status.SUCCESS:
                        channel.cluster.update_attribute(attribute.id, self._enum[option])
                        self.async_write_ha_state()
                        return
                else:
                    raise Exception("Not set")

        async def async_update(self) -> None:
            """Retrieve latest state."""
            read_response = await channel.cluster.read_attributes([attribute.id])
            if len(read_response) > 0 and attribute.id in read_response[0]:
                try:
                    if read_response[0][attribute.id] in self._enum:
                        self._channel.data_cache[self._attr_name] = read_response[0][attribute.id]
                except TypeError:
                    self._channel.data_cache[self._attr_name] = self._enum(read_response[0][attribute.id])

        async def async_added_to_hass(self) -> None:
            await super().async_added_to_hass()
            if not self._attr_name in self._channel.data_cache:
                await self.async_update()

        @property
        def name(self) -> str | None:
            return self._display_name

    return ZHADynamicEnumSelectEntity
