"""Jonr Vacuum (P20 Pro / xtl.vacuum.xm2216) integration for Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_SCAN_INTERVAL, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .cloud_map import XiaomiCloudMapClient
from .const import (
    CONF_CHUNK_SIZE,
    CONF_CLOUD_REGION,
    CONF_CLOUD_SERVICE_TOKEN,
    CONF_CLOUD_SSECURITY,
    CONF_CLOUD_USER_ID,
    CONF_MAP_POLL_INTERVAL,
    CONF_ROOMS_MAP,
    CONF_TOKEN,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_CLOUD_REGION,
    DEFAULT_MAP_POLL_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    SERVICE_CLEAN_ROOMS,
    SERVICE_CLEAN_SPOT,
    SERVICE_CLEAN_ZONE,
    SERVICE_MANUAL_CONTROL,
    SERVICE_RESET_CONSUMABLE,
    SERVICE_SET_DND_SCHEDULE,
    SERVICE_STOP_CLEAN,
)
from .coordinator import JonrDataUpdateCoordinator
from .miio_protocol import JonrMiIOClient

PLATFORMS: tuple[Platform, ...] = (
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.VACUUM,
)


@dataclass(slots=True)
class JonrRuntimeData:
    """Runtime data attached to a Jonr config entry."""

    coordinator: JonrDataUpdateCoordinator
    client: JonrMiIOClient


type JonrConfigEntry = ConfigEntry[JonrRuntimeData]


def _get_target_coordinators(
    hass: HomeAssistant, call: ServiceCall
) -> list[JonrDataUpdateCoordinator]:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    target_entry_id: str | None = call.data.get("entry_id")
    if target_entry_id:
        return [
            entry.runtime_data.coordinator
            for entry in entries
            if entry.entry_id == target_entry_id and hasattr(entry, "runtime_data")
        ]
    return [
        entry.runtime_data.coordinator
        for entry in entries
        if hasattr(entry, "runtime_data")
    ]


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_CLEAN_ROOMS):
        return

    async def handle_clean_rooms(call: ServiceCall) -> None:
        room_ids = [int(r) for r in call.data["room_ids"]]
        clean_count = call.data.get("clean_count")
        stop_first = bool(call.data.get("stop_first", True))
        for coord in _get_target_coordinators(hass, call):
            await coord.async_clean_rooms(
                room_ids,
                clean_count=int(clean_count) if clean_count is not None else None,
                stop_first=stop_first,
            )

    async def handle_clean_zone(call: ServiceCall) -> None:
        coords = [int(c) for c in call.data["coordinates"]]
        clean_count = call.data.get("clean_count")
        stop_first = bool(call.data.get("stop_first", True))
        for coord in _get_target_coordinators(hass, call):
            await coord.async_clean_zone(
                coords,
                clean_count=int(clean_count) if clean_count is not None else None,
                stop_first=stop_first,
            )

    async def handle_clean_spot(call: ServiceCall) -> None:
        clean_count = call.data.get("clean_count")
        stop_first = bool(call.data.get("stop_first", True))
        for coord in _get_target_coordinators(hass, call):
            await coord.async_clean_spot(
                clean_count=int(clean_count) if clean_count is not None else None,
                stop_first=stop_first,
            )

    async def handle_stop_clean(call: ServiceCall) -> None:
        for coord in _get_target_coordinators(hass, call):
            await coord.async_stop_clean()

    async def handle_reset_consumable(call: ServiceCall) -> None:
        ctype = str(call.data["consumable"])
        for coord in _get_target_coordinators(hass, call):
            await coord.async_reset_consumable(ctype)

    async def handle_manual_control(call: ServiceCall) -> None:
        direction = str(call.data["direction"])
        for coord in _get_target_coordinators(hass, call):
            await coord.async_manual_control(direction)

    async def handle_set_dnd(call: ServiceCall) -> None:
        for coord in _get_target_coordinators(hass, call):
            await coord.async_set_dnd_schedule(
                enabled=bool(call.data["enabled"]),
                start_hour=int(call.data["start_hour"]),
                start_minute=int(call.data["start_minute"]),
                end_hour=int(call.data["end_hour"]),
                end_minute=int(call.data["end_minute"]),
                not_dust=bool(call.data.get("not_dust", False)),
                not_dry=bool(call.data.get("not_dry", False)),
            )

    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAN_ROOMS,
        handle_clean_rooms,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("room_ids"): [vol.Coerce(int)],
                vol.Optional("clean_count"): vol.All(vol.Coerce(int), vol.In([1, 2])),
                vol.Optional("stop_first", default=True): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAN_ZONE,
        handle_clean_zone,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("coordinates"): [vol.Coerce(int)],
                vol.Optional("clean_count"): vol.All(vol.Coerce(int), vol.In([1, 2])),
                vol.Optional("stop_first", default=True): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAN_SPOT,
        handle_clean_spot,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Optional("clean_count"): vol.All(vol.Coerce(int), vol.In([1, 2])),
                vol.Optional("stop_first", default=True): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_STOP_CLEAN,
        handle_stop_clean,
        schema=vol.Schema({vol.Optional("entry_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RESET_CONSUMABLE,
        handle_reset_consumable,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("consumable"): vol.In(
                    [
                        "sideBrush",
                        "rollBrush",
                        "filter",
                        "mop",
                        "engineSensor",
                        "dustbag",
                        "mopCleaningTrough",
                    ]
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_MANUAL_CONTROL,
        handle_manual_control,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("direction"): vol.In(
                    ["stop", "forward", "backward", "left", "right", "up", "down"]
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_DND_SCHEDULE,
        handle_set_dnd,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("enabled"): cv.boolean,
                vol.Required("start_hour"): vol.All(vol.Coerce(int), vol.Range(min=0, max=23)),
                vol.Required("start_minute"): vol.All(vol.Coerce(int), vol.Range(min=0, max=59)),
                vol.Required("end_hour"): vol.All(vol.Coerce(int), vol.Range(min=0, max=23)),
                vol.Required("end_minute"): vol.All(vol.Coerce(int), vol.Range(min=0, max=59)),
                vol.Optional("not_dust", default=False): cv.boolean,
                vol.Optional("not_dry", default=False): cv.boolean,
            }
        ),
    )


async def async_setup_entry(hass: HomeAssistant, entry: JonrConfigEntry) -> bool:
    """Set up Jonr Vacuum from a config entry."""
    client = JonrMiIOClient(
        host=entry.data[CONF_HOST],
        token=entry.data[CONF_TOKEN],
        port=entry.data.get(CONF_PORT, DEFAULT_PORT),
    )

    options = entry.options
    cloud_uid = (options.get(CONF_CLOUD_USER_ID) or "").strip()
    cloud_sec = (options.get(CONF_CLOUD_SSECURITY) or "").strip()
    cloud_tok = (options.get(CONF_CLOUD_SERVICE_TOKEN) or "").strip()
    cloud_client: XiaomiCloudMapClient | None = None
    if cloud_uid and cloud_sec and cloud_tok:
        cloud_client = XiaomiCloudMapClient(
            async_get_clientsession(hass),
            options.get(CONF_CLOUD_REGION, DEFAULT_CLOUD_REGION),
            cloud_uid,
            cloud_sec,
            cloud_tok,
        )

    coordinator = JonrDataUpdateCoordinator(
        hass,
        entry,
        client,
        scan_interval=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        chunk_size=options.get(CONF_CHUNK_SIZE, DEFAULT_CHUNK_SIZE),
        rooms_map_raw=options.get(CONF_ROOMS_MAP, ""),
        cloud_client=cloud_client,
        map_poll_interval=options.get(CONF_MAP_POLL_INTERVAL, DEFAULT_MAP_POLL_INTERVAL),
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        raise ConfigEntryNotReady(f"Cannot connect to Jonr vacuum: {err}") from err

    entry.runtime_data = JonrRuntimeData(coordinator=coordinator, client=client)
    _register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: JonrConfigEntry) -> bool:
    """Unload a Jonr Vacuum config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    remaining = [
        e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id != entry.entry_id
    ]
    if not remaining:
        for service in (
            SERVICE_CLEAN_ROOMS,
            SERVICE_CLEAN_ZONE,
            SERVICE_CLEAN_SPOT,
            SERVICE_STOP_CLEAN,
            SERVICE_RESET_CONSUMABLE,
            SERVICE_MANUAL_CONTROL,
            SERVICE_SET_DND_SCHEDULE,
        ):
            hass.services.async_remove(DOMAIN, service)
    return unload_ok
