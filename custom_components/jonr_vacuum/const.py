"""Constants for the Jonr Vacuum integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "jonr_vacuum"

CONF_TOKEN: Final = "token"
CONF_CHUNK_SIZE: Final = "chunk_size"
CONF_ROOMS_MAP: Final = "rooms_map"
CONF_CLOUD_REGION: Final = "cloud_region"
CONF_CLOUD_USER_ID: Final = "cloud_user_id"
CONF_CLOUD_SSECURITY: Final = "cloud_ssecurity"
CONF_CLOUD_SERVICE_TOKEN: Final = "cloud_service_token"
CONF_MAP_POLL_INTERVAL: Final = "map_poll_interval"

DEFAULT_PORT: Final = 54321
DEFAULT_SCAN_INTERVAL: Final = 10
DEFAULT_CHUNK_SIZE: Final = 8
DEFAULT_MAP_POLL_INTERVAL: Final = 60
DEFAULT_TIMEOUT: Final = 5.0
DEFAULT_CLOUD_REGION: Final = "de"

MIN_SCAN_INTERVAL: Final = 5
MAX_SCAN_INTERVAL: Final = 120
MIN_CHUNK_SIZE: Final = 1
MAX_CHUNK_SIZE: Final = 16

SUPPORTED_CLOUD_REGIONS: Final[tuple[str, ...]] = (
    "de",
    "sg",
    "us",
    "ru",
    "cn",
    "tw",
    "in",
    "i2",
)

SERVICE_CLEAN_ROOMS: Final = "clean_rooms"
SERVICE_CLEAN_ZONE: Final = "clean_zone"
SERVICE_CLEAN_SPOT: Final = "clean_spot"
SERVICE_STOP_CLEAN: Final = "stop_clean"
SERVICE_RESET_CONSUMABLE: Final = "reset_consumable"
SERVICE_MANUAL_CONTROL: Final = "manual_control"
SERVICE_SET_DND_SCHEDULE: Final = "set_dnd_schedule"
