"""Support for Velux covers."""

from enum import StrEnum
import inspect
from typing import Any, override

import voluptuous as vol

from pyvlx.opening_device import (
    Awning,
    Blind,
    DualRollerShutter,
    GarageDoor,
    Gate,
    OpeningDevice,
    Position,
    RollerShutter,
    Window,
)

from homeassistant.components.cover import (
    ATTR_POSITION,
    ATTR_TILT_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.const import (
    SERVICE_CLOSE_COVER,
    SERVICE_OPEN_COVER,
    SERVICE_SET_COVER_POSITION,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VeluxConfigEntry
from .const import ATTR_VELOCITY
from .entity import VeluxEntity, wrap_pyvlx_call_exceptions

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: VeluxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up cover(s) for Velux platform."""
    pyvlx = config_entry.runtime_data.pyvlx

    entities: list[VeluxCover] = []
    for node in pyvlx.nodes:
        if isinstance(node, Blind):
            entities.append(VeluxBlind(hass, node, config_entry.entry_id))
        elif isinstance(node, DualRollerShutter):
            # add three entities, one for each part and the "dual" control
            entities.append(
                VeluxDualRollerShutter(
                    hass, node, config_entry.entry_id, VeluxDualRollerPart.DUAL
                )
            )
            entities.append(
                VeluxDualRollerShutter(
                    hass, node, config_entry.entry_id, VeluxDualRollerPart.UPPER
                )
            )
            entities.append(
                VeluxDualRollerShutter(
                    hass, node, config_entry.entry_id, VeluxDualRollerPart.LOWER
                )
            )
        elif isinstance(node, OpeningDevice):
            entities.append(VeluxCover(hass, node, config_entry.entry_id))

    async_add_entities(entities)

    platform = entity_platform.async_get_current_platform()

    platform.async_register_entity_service(
        SERVICE_OPEN_COVER,
        {
            vol.Optional(ATTR_VELOCITY): vol.All(vol.Coerce(int), vol.Range(min=0, max=100))
        },
        "async_open_cover"  # Name of the method on your entity class
    )

    platform.async_register_entity_service(
        SERVICE_CLOSE_COVER,
        {
            vol.Optional(ATTR_VELOCITY): vol.All(vol.Coerce(int), vol.Range(min=0, max=100))
        },
        "async_close_cover"  # Name of the method on your entity class
    )

    platform.async_register_entity_service(
        SERVICE_SET_COVER_POSITION,
        {
            vol.Required(ATTR_POSITION): vol.All(
                vol.Coerce(int), vol.Range(min=0, max=100)
            ),
            vol.Optional(ATTR_VELOCITY): vol.All(
                vol.Coerce(int), vol.Range(min=0, max=100)
            ),
        },
        "async_set_cover_position"  # Name of the method on your entity class
    )


class VeluxCover(VeluxEntity, CoverEntity):
    """Representation of a Velux cover."""

    node: OpeningDevice

    # Features common to all covers
    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.SET_POSITION
        | CoverEntityFeature.STOP
    )

    def __init__(
        self, hass: HomeAssistant, node: OpeningDevice, config_entry_id: str
    ) -> None:
        """Initialize VeluxCover."""
        super().__init__(hass, node, config_entry_id)
        match node:
            case Window():
                self._attr_device_class = CoverDeviceClass.WINDOW
            case Awning():
                self._attr_device_class = CoverDeviceClass.AWNING
            case GarageDoor():
                self._attr_device_class = CoverDeviceClass.GARAGE
            case Gate():
                self._attr_device_class = CoverDeviceClass.GATE
            case RollerShutter():
                self._attr_device_class = CoverDeviceClass.SHUTTER

    @property
    @override
    def current_cover_position(self) -> int | None:
        """Return the current position of the cover."""
        if not self.node.position.known:
            return None
        return 100 - self.node.position.position_percent

    @property
    @override
    def is_closed(self) -> bool | None:
        """Return if the cover is closed."""
        if not self.node.position.known:
            return None
        return self.node.position.closed

    @property
    @override
    def is_opening(self) -> bool:
        """Return if the cover is opening or not."""
        return self.node.is_opening

    @property
    @override
    def is_closing(self) -> bool:
        """Return if the cover is closing or not."""
        return self.node.is_closing

    @wrap_pyvlx_call_exceptions
    @override
    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the cover."""
        close_args: dict[str, Any] = {"wait_for_completion": False}
        if (
            "velocity" in kwargs
            and "velocity" in inspect.getfullargspec(self.node.close).args
        ):
            close_args["velocity"] = kwargs["velocity"]

        await self.node.close(**close_args)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the cover."""
        open_args: dict[str, Any] = {"wait_for_completion": False}
        if (
            "velocity" in kwargs
            and "velocity" in inspect.getfullargspec(self.node.open).args
        ):
            open_args["velocity"] = kwargs["velocity"]
        await self.node.open(**open_args)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Move the cover to a specific position."""
        position_percent: int = 100 - kwargs[ATTR_POSITION]
        position: Position = Position(position_percent=position_percent)
        set_pos_args: dict[str, Any] = {"wait_for_completion": False}
        if (
                "velocity" in kwargs
                and "velocity" in inspect.getfullargspec(self.node.set_position).args
        ):
            set_pos_args["velocity"] = kwargs["velocity"]
        await self.node.set_position(position, **set_pos_args)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the cover."""
        await self.node.stop(wait_for_completion=False)


class VeluxDualRollerPart(StrEnum):
    """Enum for the parts of a dual roller shutter."""

    UPPER = "upper"
    LOWER = "lower"
    DUAL = "dual"


class VeluxDualRollerShutter(VeluxCover):
    """Representation of a Velux dual roller shutter cover."""

    node: DualRollerShutter
    _attr_device_class = CoverDeviceClass.SHUTTER

    def __init__(
        self,
        hass: HomeAssistant,
        node: DualRollerShutter,
        config_entry_id: str,
        part: VeluxDualRollerPart,
    ) -> None:
        """Initialize VeluxDualRollerShutter."""
        super().__init__(hass, node, config_entry_id)
        if part == VeluxDualRollerPart.DUAL:
            self._attr_name = None
        else:
            self._attr_unique_id = f"{self._attr_unique_id}_{part}"
            self._attr_translation_key = f"dual_roller_shutter_{part}"
        self.part = part

    @property
    def _part_position(self) -> Position:
        """Return the pyvlx Position for this part of the shutter."""
        if self.part == VeluxDualRollerPart.UPPER:
            return self.node.position_upper_curtain
        if self.part == VeluxDualRollerPart.LOWER:
            return self.node.position_lower_curtain
        return self.node.position

    @property
    @override
    def current_cover_position(self) -> int | None:
        """Return the current position of the cover."""
        position = self._part_position
        if not position.known:
            return None
        return 100 - position.position_percent

    @property
    @override
    def is_closed(self) -> bool | None:
        """Return if the cover is closed."""
        position = self._part_position
        if not position.known:
            return None
        return position.closed

    @wrap_pyvlx_call_exceptions
    @override
    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the cover."""
        close_args: dict[str, Any] = {"wait_for_completion": False}
        if (
            "velocity" in kwargs
            and "velocity" in inspect.getfullargspec(self.node.close).args
        ):
            close_args["velocity"] = kwargs["velocity"]
        if self.subtype is not None:
            close_args["curtain"] = self.subtype
        await self.node.close(**close_args)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the cover."""
        open_args: dict[str, Any] = {"wait_for_completion": False}
        if (
            "velocity" in kwargs
            and "velocity" in inspect.getfullargspec(self.node.open).args
        ):
            open_args["velocity"] = kwargs["velocity"]
        if self.subtype is not None:
            open_args["curtain"] = self.subtype
        await self.node.open(**open_args)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Move the cover to a specific position."""
        position_percent: int = 100 - kwargs[ATTR_POSITION]
        position: Position = Position(position_percent=position_percent)
        set_pos_args: dict[str, Any] = {"wait_for_completion": False}
        if (
            "velocity" in kwargs
            and "velocity" in inspect.getfullargspec(self.node.set_position).args
        ):
            set_pos_args["velocity"] = kwargs["velocity"]
        if self.subtype is not None:
            set_pos_args["curtain"] = self.subtype
        await self.node.set_position(position, **set_pos_args)


class VeluxBlind(VeluxCover):
    """Representation of a Velux blind cover."""

    node: Blind
    _attr_device_class = CoverDeviceClass.BLIND

    def __init__(self, hass: HomeAssistant, node: Blind, config_entry_id: str) -> None:
        """Initialize VeluxBlind."""
        super().__init__(hass, node, config_entry_id)

        self._attr_supported_features |= (
            CoverEntityFeature.OPEN_TILT
            | CoverEntityFeature.CLOSE_TILT
            | CoverEntityFeature.SET_TILT_POSITION
            | CoverEntityFeature.STOP_TILT
        )

    @property
    @override
    def current_cover_tilt_position(self) -> int | None:
        """Return the current tilt position of the cover."""
        if not self.node.orientation.known:
            return None
        return 100 - self.node.orientation.position_percent

    @wrap_pyvlx_call_exceptions
    @override
    async def async_close_cover_tilt(self, **kwargs: Any) -> None:
        """Close cover tilt."""
        await self.node.close_orientation(wait_for_completion=False)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_open_cover_tilt(self, **kwargs: Any) -> None:
        """Open cover tilt."""
        await self.node.open_orientation(wait_for_completion=False)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_stop_cover_tilt(self, **kwargs: Any) -> None:
        """Stop cover tilt."""
        await self.node.stop_orientation(wait_for_completion=False)

    @wrap_pyvlx_call_exceptions
    @override
    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        """Move cover tilt to a specific position."""
        position_percent = 100 - kwargs[ATTR_TILT_POSITION]
        orientation = Position(position_percent=position_percent)
        await self.node.set_orientation(
            orientation=orientation, wait_for_completion=False
        )
