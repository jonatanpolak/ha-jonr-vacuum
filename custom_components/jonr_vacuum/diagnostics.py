"""Diagnostics support for Jonr Vacuum."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from . import JonrConfigEntry
from .const import (
    CONF_CLOUD_SERVICE_TOKEN,
    CONF_CLOUD_SSECURITY,
    CONF_CLOUD_USER_ID,
    CONF_TOKEN,
)

TO_REDACT = {
    CONF_HOST,
    CONF_TOKEN,
    CONF_CLOUD_USER_ID,
    CONF_CLOUD_SSECURITY,
    CONF_CLOUD_SERVICE_TOKEN,
    "mac",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: JonrConfigEntry
) -> dict[str, Any]:
    """Return diagnostics with all tokens, IPs, and cloud credentials redacted."""
    return {
        "entry": async_redact_data(entry.data, TO_REDACT),
        "options": async_redact_data(entry.options, TO_REDACT),
        "state": async_redact_data(asdict(entry.runtime_data.coordinator.data), TO_REDACT),
    }
