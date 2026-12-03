"""Vacuum platform for Jonr P20 Pro (StateVacuumEntity + HA 2026.12 segments)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.vacuum import (
    Segment,
    StateVacuumEntity,
    VacuumActivity,
    VacuumEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import FAN_MODE_FROM_CODE, FAN_MODE_TO_CODE, JonrAction, VacuumStatus

_ACTIVITY_MAP: dict[int, VacuumActivity] = {
    VacuumStatus.IDLE: VacuumActivity.DOCKED,
    VacuumStatus.CHARGING: VacuumActivity.DOCKED,
    VacuumStatus.CHARGED: VacuumActivity.DOCKED,
    VacuumStatus.STATION_WORKING: VacuumActivity.DOCKED,
    VacuumStatus.BREAK_CHARGING: VacuumActivity.DOCKED,
    VacuumStatus.WASH_BREAK: VacuumActivity.DOCKED,
    VacuumStatus.DELAY: VacuumActivity.IDLE,
    VacuumStatus.SLEEPING: VacuumActivity.IDLE,
    VacuumStatus.BUSY: VacuumActivity.CLEANING,
    VacuumStatus.MOPPING: VacuumActivity.CLEANING,
    VacuumStatus.SWEEPING_AND_MOPPING: VacuumActivity.CLEANING,
    VacuumStatus.SWEEPING: VacuumActivity.CLEANING,
    VacuumStatus.BUILDING_MAP: VacuumActivity.CLEANING,
    VacuumStatus.RELOCATION: VacuumActivity.CLEANING,
    VacuumStatus.PAUSED: VacuumActivity.PAUSED,
    VacuumStatus.MAPPING_PAUSE: VacuumActivity.PAUSED,
    VacuumStatus.GO_CHARGING: VacuumActivity.RETURNING,
    VacuumStatus.GO_WASH: VacuumActivity.RETURNING,
    VacuumStatus.GO_CHARGE_BREAK: VacuumActivity.RETURNING,
    VacuumStatus.GO_DUST: VacuumActivity.RETURNING,
    VacuumStatus.ERROR: VacuumActivity.ERROR,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr vacuum entity."""
    async_add_entities([JonrVacuumEntity(entry.runtime_data.coordinator)])


class JonrVacuumEntity(JonrEntity, StateVacuumEntity):
    """Main vacuum cleaner entity for Jonr P20 Pro."""

    _attr_translation_key = "vacuum"
    _attr_name = None
    _attr_fan_speed_list = list(FAN_MODE_FROM_CODE.values())
    _attr_supported_features = (
        VacuumEntityFeature.START
        | VacuumEntityFeature.PAUSE
        | VacuumEntityFeature.STOP
        | VacuumEntityFeature.RETURN_HOME
        | VacuumEntityFeature.FAN_SPEED
        | VacuumEntityFeature.LOCATE
        | VacuumEntityFeature.CLEAN_SPOT
        | VacuumEntityFeature.SEND_COMMAND
        | VacuumEntityFeature.CLEAN_AREA
    )

    def __init__(self, coordinator: JonrDataUpdateCoordinator) -> None:
        super().__init__(coordinator, "vacuum")

    @property
    def activity(self) -> VacuumActivity:
        """Return modern HA VacuumActivity."""
        if self.vacuum_state.robot_error_code != 0:
            return VacuumActivity.ERROR
        return _ACTIVITY_MAP.get(self.vacuum_state.status_code, VacuumActivity.IDLE)

    @property
    def fan_speed(self) -> str:
        """Return active suction level."""
        return self.vacuum_state.fan_mode

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose rich Jonr MIoT diagnostics on the vacuum entity."""
        st = self.vacuum_state
        return {
            "battery_level": st.battery_level,
            "detailed_status": st.status_key,
            "clean_type_status": st.clean_type_key,
            "clean_mode": st.clean_mode,
            "water_mode": st.water_mode,
            "clean_count": st.clean_count,
            "active_clean_ids": st.active_clean_ids,
            "robot_error_code": st.robot_error_code,
            "station_error_code": st.station_error_code,
            "message_code": st.message_code,
        }

    async def async_start(self) -> None:
        """Start full cleaning, or resume if paused."""
        if self.activity == VacuumActivity.PAUSED:
            await self.coordinator.async_resume()
        else:
            await self.coordinator.async_start_full_clean()

    async def async_pause(self) -> None:
        """Pause cleaning."""
        await self.coordinator.async_pause()

    async def async_stop(self, **kwargs: Any) -> None:
        """Stop and clear current cleaning task using 17.3 stop-clean."""
        await self.coordinator.async_stop_clean()

    async def async_return_to_base(self, **kwargs: Any) -> None:
        """Return robot to charging/washing station."""
        await self.coordinator.async_return_to_base()

    async def async_locate(self, **kwargs: Any) -> None:
        """Play audio prompt to locate the robot."""
        await self.coordinator.async_locate()

    async def async_clean_spot(self, **kwargs: Any) -> None:
        """Perform spot cleaning."""
        await self.coordinator.async_clean_spot()

    async def async_set_fan_speed(self, fan_speed: str, **kwargs: Any) -> None:
        """Set suction level ('quiet', 'standard', 'strong', 'turbo')."""
        code = FAN_MODE_TO_CODE.get(fan_speed.lower())
        if code is None:
            raise HomeAssistantError(f"Unsupported fan speed: {fan_speed}")
        await self.coordinator.async_call_action(JonrAction.SET_FAN_MODE, [code])

    async def async_get_segments(self) -> list[Segment]:
        """Return known rooms/segments for HA 2026.12 native area cleaning."""
        merged = dict(self.coordinator.last_known_rooms)
        merged.update(self.coordinator.configured_rooms)
        return [
            Segment(id=str(room_id), name=room_name)
            for room_id, room_name in sorted(merged.items())
        ]

    async def async_clean_segments(self, segment_ids: list[str], **kwargs: Any) -> None:
        """Clean selected room segments."""
        try:
            room_ids = [int(seg) for seg in segment_ids]
        except ValueError as err:
            raise HomeAssistantError(f"Invalid room segment IDs: {segment_ids}") from err
        await self.coordinator.async_clean_rooms(room_ids)

    async def async_send_command(
        self,
        command: str,
        params: dict[str, Any] | list[Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Handle custom vacuum.send_command payloads for Jonr P20 Pro."""
        cmd = command.strip().lower()
        payload = params if isinstance(params, dict) else {}

        if cmd == "clean_rooms":
            rooms = payload.get("room_ids") or (params if isinstance(params, list) else [])
            await self.coordinator.async_clean_rooms(
                [int(r) for r in rooms],
                clean_count=payload.get("clean_count"),
                stop_first=bool(payload.get("stop_first", True)),
            )
            return

        if cmd == "clean_zone":
            coords = payload.get("coordinates") or (params if isinstance(params, list) else [])
            await self.coordinator.async_clean_zone(
                [int(c) for c in coords],
                clean_count=payload.get("clean_count"),
                stop_first=bool(payload.get("stop_first", True)),
            )
            return

        if cmd == "clean_full":
            await self.coordinator.async_start_full_clean(
                clean_count=payload.get("clean_count"),
                stop_first=bool(payload.get("stop_first", False)),
            )
            return

        if cmd == "clean_spot":
            await self.coordinator.async_clean_spot(
                clean_count=payload.get("clean_count"),
                stop_first=bool(payload.get("stop_first", True)),
            )
            return

        if cmd == "stop_clean":
            await self.coordinator.async_stop_clean()
            return

        if cmd == "manual_control":
            direction = str(payload.get("direction") or "stop")
            await self.coordinator.async_manual_control(direction)
            return

        if cmd == "switch_map":
            map_id = payload.get("map_id")
            if map_id is None:
                raise HomeAssistantError("switch_map requires params.map_id")
            await self.coordinator.async_call_action(JonrAction.SWITCH_MAP, [str(map_id)])
            return

        if cmd == "delete_map":
            map_id = payload.get("map_id")
            if map_id is None:
                raise HomeAssistantError("delete_map requires params.map_id")
            await self.coordinator.async_call_action(JonrAction.DEL_MAP, [str(map_id)])
            return

        if cmd == "miot_action":
            siid = int(payload["siid"])
            aiid = int(payload["aiid"])
            raw_in = payload.get("in") or []
            action_params = [(int(item["piid"]), item["value"]) for item in raw_in]
            await self.coordinator.client.async_action(siid, aiid, action_params)
            await self.coordinator.async_request_refresh()
            return

        raise HomeAssistantError(f"Unsupported vacuum command: {command}")
