"""Number platform for the Growatt portable power station (BLE)."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import GrowattVitaCoordinator
from .entity import GrowattVitaEntity

# Seen in a btsnoop capture of the official app (Infinity 2000 Pro): the app
# wrote 400, 700, 900 and 1800 W to holding register 44 with FC6.
CHARGE_LIMIT_MIN = 400
CHARGE_LIMIT_MAX = 1800
CHARGE_LIMIT_STEP = 100


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: GrowattVitaCoordinator = entry.runtime_data
    async_add_entities([GrowattChargeLimit(coordinator)])


class GrowattChargeLimit(GrowattVitaEntity, NumberEntity):
    """AC charging power limit."""

    _attr_name = "AC charging power limit"
    _attr_icon = "mdi:battery-charging-high"
    _attr_device_class = NumberDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_native_min_value = CHARGE_LIMIT_MIN
    _attr_native_max_value = CHARGE_LIMIT_MAX
    _attr_native_step = CHARGE_LIMIT_STEP
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: GrowattVitaCoordinator) -> None:
        super().__init__(coordinator, "charge_limit")

    @property
    def native_value(self) -> float | None:
        return self._data.get("charge_limit")

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_charge_limit(int(value))
