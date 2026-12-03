"""DataUpdateCoordinator for Jonr P20 Pro."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import json
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util.dt import utcnow

from .cloud_map import ParsedXTLMap, XiaomiCloudMapClient
from .const import DEFAULT_CHUNK_SIZE, DEFAULT_MAP_POLL_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .miio_protocol import JonrMiIOClient, MiIOAuthError, MiIOError
from .spec import (
    ALL_READABLE_PROPERTIES,
    FAST_POLLING_PROPERTIES,
    JonrAction,
    JonrState,
    MANUAL_DIRECTIONS,
    ROBOT_SET_STATUS,
    decode_str,
    expand_zone_coordinates,
    parse_rooms_map,
)

_LOGGER = logging.getLogger(__name__)


class JonrDataUpdateCoordinator(DataUpdateCoordinator[JonrState]):
    """Coordinate local UDP/54321 polling, actions, and optional cloud map refresh."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: JonrMiIOClient,
        *,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        rooms_map_raw: str = "",
        cloud_client: XiaomiCloudMapClient | None = None,
        map_poll_interval: int = DEFAULT_MAP_POLL_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_{client.host}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.chunk_size = chunk_size
        self.configured_rooms: dict[int, str] = parse_rooms_map(rooms_map_raw)
        self.cloud_client = cloud_client
        self.map_poll_interval = max(15, map_poll_interval)
        self._poll_count = 0
        self._last_info_at = 0.0
        self._last_map_at = 0.0
        self.map_png: bytes | None = None
        self.parsed_map: ParsedXTLMap | None = None
        self.map_updated_at: datetime | None = None
        self.last_known_rooms: dict[int, str] = dict(self.configured_rooms)

    async def _async_update_data(self) -> JonrState:
        """Poll fast or full property set and refresh optional cloud map periodically."""
        state = self.data if self.data is not None else JonrState()
        include_full = self._poll_count % 4 == 0
        self._poll_count += 1
        props_to_read = (
            list(ALL_READABLE_PROPERTIES)
            if include_full
            else list(FAST_POLLING_PROPERTIES)
        )

        try:
            now = time.monotonic()
            if now - self._last_info_at > 120 or not state.fw_ver:
                info = await self.client.async_info()
                state.apply_miio_info(info)
                self._last_info_at = now

            props = await self.client.async_get_properties(
                props_to_read, chunk_size=self.chunk_size
            )
            state.apply_properties(props)
        except MiIOAuthError as err:
            raise UpdateFailed(f"miIO authentication failed: {err}") from err
        except MiIOError as err:
            raise UpdateFailed(f"Error communicating with Jonr vacuum: {err}") from err

        if self.cloud_client is not None:
            effective_interval = (
                min(25, self.map_poll_interval)
                if state.status_code in {2, 4, 5, 7, 14, 17}
                else self.map_poll_interval
            )
            if time.monotonic() - self._last_map_at >= effective_interval:
                await self._try_refresh_map_quietly()

        return state

    async def _try_refresh_map_quietly(self) -> None:
        if self.cloud_client is None:
            return
        self._last_map_at = time.monotonic()
        try:
            data_obj_res, info_obj_res = await asyncio.gather(
                self.client.async_action(JonrAction.GET_MAP_DATA.siid, JonrAction.GET_MAP_DATA.aiid),
                self.client.async_action(JonrAction.GET_MAP_INFOS.siid, JonrAction.GET_MAP_INFOS.aiid),
            )
            data_obj = self._extract_action_string(data_obj_res, preferred_piid=38)
            info_obj = self._extract_action_string(info_obj_res, preferred_piid=37)
            parsed, png = await self.cloud_client.async_fetch_and_render(data_obj, info_obj)
            if parsed is not None and png is not None:
                self.parsed_map = parsed
                self.map_png = png
                self.map_updated_at = utcnow()
                merged = {r.room_id: r.name for r in parsed.rooms}
                merged.update(self.configured_rooms)
                self.last_known_rooms = merged
        except Exception as err:
            _LOGGER.debug("Cloud map refresh skipped: %s", err)

    @staticmethod
    def _extract_action_string(
        res: Any, *, preferred_piid: int | None = None
    ) -> str | None:
        if isinstance(res, str):
            return res
        if isinstance(res, list) and res:
            if preferred_piid is not None:
                for entry in res:
                    if isinstance(entry, dict) and entry.get("piid") == preferred_piid:
                        return decode_str(entry.get("value"))
            first = res[0]
            if isinstance(first, dict) and "value" in first:
                return decode_str(first["value"])
            return decode_str(first)
        if isinstance(res, dict):
            if "value" in res:
                return decode_str(res["value"])
            if "out" in res and isinstance(res["out"], list) and res["out"]:
                out_list = res["out"]
                if preferred_piid is not None:
                    for item in out_list:
                        if isinstance(item, dict) and item.get("piid") == preferred_piid:
                            return decode_str(item.get("value"))
                first_out = out_list[0]
                if isinstance(first_out, dict):
                    return decode_str(first_out.get("value"))
                return decode_str(first_out)
        return None

    async def async_refresh_map(self) -> None:
        """Force immediate cloud map refresh."""
        if self.cloud_client is None:
            raise HomeAssistantError("Xiaomi Cloud credentials are not configured for map rendering")
        self._last_map_at = 0.0
        await self._try_refresh_map_quietly()
        self.async_update_listeners()

    async def async_call_action(
        self, action: JonrAction, values: list[Any] | None = None
    ) -> Any:
        """Execute a MIoT action and schedule state refresh."""
        params = action.build_params(values or [])
        try:
            result = await self.client.async_action(action.siid, action.aiid, params)
        except MiIOError as err:
            raise HomeAssistantError(f"Action {action.name} failed: {err}") from err
        await self.async_request_refresh()
        return result

    async def async_start_full_clean(
        self, clean_count: int | None = None, *, stop_first: bool = False
    ) -> None:
        """Start full home clean (clean-type=1)."""
        if stop_first:
            await self.async_stop_clean()
            await asyncio.sleep(1.5)
        if clean_count is not None:
            await self.async_call_action(
                JonrAction.SET_CLEAN_COUNT, [max(1, min(2, clean_count))]
            )
        await self.async_call_action(JonrAction.START_CLEAN, [1, "[]"])

    async def async_clean_rooms(
        self,
        room_ids: list[int],
        clean_count: int | None = None,
        *,
        stop_first: bool = True,
    ) -> None:
        """Start selective room cleaning (clean-type=3, clean_values=[room_ids])."""
        if not room_ids:
            raise HomeAssistantError("At least one room ID is required")
        if stop_first:
            await self.async_stop_clean()
            await asyncio.sleep(1.5)
        if clean_count is not None:
            await self.async_call_action(
                JonrAction.SET_CLEAN_COUNT, [max(1, min(2, clean_count))]
            )
        clean_values = json.dumps([int(r) for r in room_ids], separators=(",", ":"))
        await self.async_call_action(JonrAction.START_CLEAN, [3, clean_values])

    async def async_clean_zone(
        self,
        coordinates: list[int],
        clean_count: int | None = None,
        *,
        stop_first: bool = True,
    ) -> None:
        """Start zone cleaning (clean-type=4, 4 or 8 coordinates)."""
        expanded = expand_zone_coordinates([int(c) for c in coordinates])
        if stop_first:
            await self.async_stop_clean()
            await asyncio.sleep(1.5)
        if clean_count is not None:
            await self.async_call_action(
                JonrAction.SET_CLEAN_COUNT, [max(1, min(2, clean_count))]
            )
        clean_values = json.dumps(expanded, separators=(",", ":"))
        await self.async_call_action(JonrAction.START_CLEAN, [4, clean_values])

    async def async_clean_spot(
        self,
        clean_count: int | None = None,
        *,
        stop_first: bool = True,
    ) -> None:
        """Start spot clean around current robot position (clean-type=6)."""
        if stop_first:
            await self.async_stop_clean()
            await asyncio.sleep(1.5)
        if clean_count is not None:
            await self.async_call_action(
                JonrAction.SET_CLEAN_COUNT, [max(1, min(2, clean_count))]
            )
        await self.async_call_action(JonrAction.START_CLEAN, [6, ""])

    async def async_pause(self) -> None:
        """Pause active work (2.7 pause-sweeping)."""
        await self.async_call_action(JonrAction.PAUSE_SWEEPING)

    async def async_resume(self) -> None:
        """Resume paused work (2.1 start-sweep)."""
        await self.async_call_action(JonrAction.START_SWEEP)

    async def async_pause_continue_work(self, status_code: int) -> None:
        """Send 17.2 pause-continue-work with robot-set-status (1..14)."""
        await self.async_call_action(JonrAction.PAUSE_CONTINUE_WORK, [int(status_code)])

    async def async_stop_clean(self) -> None:
        """Stop and clear current cleaning task (17.3 stop-clean)."""
        await self.async_call_action(JonrAction.STOP_CLEAN)

    async def async_return_to_base(self) -> None:
        """Return robot to base station (16.1 start-charge)."""
        await self.async_call_action(JonrAction.START_CHARGE)

    async def async_locate(self) -> None:
        """Play voice prompt to locate robot (17.4 seek-robot)."""
        await self.async_call_action(JonrAction.SEEK_ROBOT)

    async def async_fast_mapping(self) -> None:
        """Start quick map building (17.10)."""
        await self.async_call_action(JonrAction.FAST_BUILDING)

    async def async_manual_control(self, direction: str) -> None:
        """Send manual remote control direction command (17.49)."""
        code = MANUAL_DIRECTIONS.get(direction.lower())
        if code is None:
            raise HomeAssistantError(f"Unsupported manual control direction: {direction}")
        await self.async_call_action(JonrAction.MANUAL_CONTROL, [code])

    async def async_reset_consumable(self, consumable_type: str) -> None:
        """Reset wear counter for specified consumable (17.20)."""
        await self.async_call_action(JonrAction.RESET_CONSUMABLE, [consumable_type])

    async def async_set_dnd_schedule(
        self,
        *,
        enabled: bool,
        start_hour: int,
        start_minute: int,
        end_hour: int,
        end_minute: int,
        not_dust: bool,
        not_dry: bool,
    ) -> None:
        """Update DND switch and schedule JSON on robot."""
        payload = json.dumps(
            {
                "startHour": start_hour,
                "startMin": start_minute,
                "endHour": end_hour,
                "endMin": end_minute,
                "notDust": 1 if not_dust else 0,
                "notDry": 1 if not_dry else 0,
            },
            separators=(",", ":"),
        )
        await self.async_call_action(JonrAction.SET_DISTURB_SWITCH, [enabled])
        await self.async_call_action(JonrAction.SET_DISTURB_TIME, [payload])
