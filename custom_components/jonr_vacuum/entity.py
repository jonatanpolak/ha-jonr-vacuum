"""Base entity for Jonr Vacuum."""

from __future__ import annotations

from homeassistant.const import CONF_NAME
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import JonrDataUpdateCoordinator
from .spec import JonrState


class JonrEntity(CoordinatorEntity[JonrDataUpdateCoordinator]):
    """Common base entity for Jonr P20 Pro platforms."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: JonrDataUpdateCoordinator, key: str) -> None:
        super().__init__(coordinator)
        state = coordinator.data
        identifier = coordinator.config_entry.unique_id or state.mac or coordinator.client.host
        name = (
            coordinator.config_entry.data.get(CONF_NAME)
            or coordinator.config_entry.title
            or "Jonr P20 Pro"
        )
        connections = {(CONNECTION_NETWORK_MAC, state.mac)} if state.mac else set()
        self._attr_unique_id = f"{identifier}-{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            connections=connections,
            name=name,
            manufacturer="JONR",
            model=f"P20 Pro ({state.model})",
            sw_version=state.fw_ver or None,
            hw_version=state.hw_ver or None,
        )

    @property
    def vacuum_state(self) -> JonrState:
        """Return latest JonrState."""
        return self.coordinator.data
