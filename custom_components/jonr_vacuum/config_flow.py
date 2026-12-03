"""Config flow for Jonr Vacuum."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers.device_registry import format_mac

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
    MAX_CHUNK_SIZE,
    MAX_SCAN_INTERVAL,
    MIN_CHUNK_SIZE,
    MIN_SCAN_INTERVAL,
    SUPPORTED_CLOUD_REGIONS,
)
from .miio_protocol import JonrMiIOClient, MiIOAuthError, MiIOError, MiIOTimeoutError

_LOGGER = logging.getLogger(__name__)


async def _validate_miio(host: str, token: str, port: int) -> dict[str, str]:
    client = JonrMiIOClient(host=host, token=token, port=port)
    info = await client.async_info()
    mac = str(info.get("mac") or "").strip()
    model = str(info.get("model") or "xtl.vacuum.xm2216").strip()
    unique_id = format_mac(mac) if mac else f"{model}_{host}"
    return {
        "unique_id": unique_id,
        "model": model,
    }


class JonrVacuumConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle config flow for Jonr Vacuum."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        """Return options flow."""
        return JonrVacuumOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle manual local host/token setup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            token = user_input[CONF_TOKEN].strip()
            port = int(user_input.get(CONF_PORT, DEFAULT_PORT))
            try:
                info = await _validate_miio(host, token, port)
            except MiIOAuthError:
                errors["base"] = "invalid_auth"
            except (MiIOTimeoutError, MiIOError):
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "invalid_token"
            except Exception:
                _LOGGER.exception("Unexpected error validating Jonr vacuum")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info["unique_id"])
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                title = user_input.get(CONF_NAME, "").strip() or "Jonr P20 Pro"
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_NAME: title,
                        CONF_HOST: host,
                        CONF_TOKEN: token,
                        CONF_PORT: port,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_TOKEN): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Optional(CONF_NAME, default="Jonr P20 Pro"): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow reconfiguring host, token, or port."""
        reconfigure_entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            token = user_input[CONF_TOKEN].strip()
            port = int(user_input.get(CONF_PORT, DEFAULT_PORT))
            try:
                info = await _validate_miio(host, token, port)
            except MiIOAuthError:
                errors["base"] = "invalid_auth"
            except (MiIOTimeoutError, MiIOError):
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "invalid_token"
            except Exception:
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info["unique_id"])
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    data_updates={
                        CONF_HOST: host,
                        CONF_TOKEN: token,
                        CONF_PORT: port,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOST, default=reconfigure_entry.data.get(CONF_HOST, "")
                ): str,
                vol.Required(
                    CONF_TOKEN, default=reconfigure_entry.data.get(CONF_TOKEN, "")
                ): str,
                vol.Optional(
                    CONF_PORT, default=reconfigure_entry.data.get(CONF_PORT, DEFAULT_PORT)
                ): int,
            }
        )
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
        )


class JonrVacuumOptionsFlow(OptionsFlowWithReload):
    """Handle options flow (polling, rooms map, optional Xiaomi Cloud map creds)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage vacuum options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        opt = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=opt.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                ),
                vol.Required(
                    CONF_CHUNK_SIZE,
                    default=opt.get(CONF_CHUNK_SIZE, DEFAULT_CHUNK_SIZE),
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_CHUNK_SIZE, max=MAX_CHUNK_SIZE),
                ),
                vol.Optional(
                    CONF_ROOMS_MAP, default=opt.get(CONF_ROOMS_MAP, "")
                ): str,
                vol.Optional(
                    CONF_CLOUD_REGION,
                    default=opt.get(CONF_CLOUD_REGION, DEFAULT_CLOUD_REGION),
                ): vol.In(SUPPORTED_CLOUD_REGIONS),
                vol.Optional(
                    CONF_CLOUD_USER_ID, default=opt.get(CONF_CLOUD_USER_ID, "")
                ): str,
                vol.Optional(
                    CONF_CLOUD_SSECURITY, default=opt.get(CONF_CLOUD_SSECURITY, "")
                ): str,
                vol.Optional(
                    CONF_CLOUD_SERVICE_TOKEN,
                    default=opt.get(CONF_CLOUD_SERVICE_TOKEN, ""),
                ): str,
                vol.Required(
                    CONF_MAP_POLL_INTERVAL,
                    default=opt.get(CONF_MAP_POLL_INTERVAL, DEFAULT_MAP_POLL_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=15, max=600)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
