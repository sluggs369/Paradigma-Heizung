"""Config flow and options flow for Paradigma SystaSmartC (Read-Only)."""
from __future__ import annotations

from typing import Any
import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_INCLUDE_ALL_PARAMS,
    CONF_SCAN_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .etp_client import (
    ParadigmaAuthError,
    ParadigmaConnectionError,
    ParadigmaReadOnlyClient,
)

_LOGGER = logging.getLogger(__name__)


class ParadigmaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Paradigma SystaSmartC."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            password = user_input[CONF_PASSWORD]
            port = user_input[CONF_PORT]

            client = ParadigmaReadOnlyClient(host=host, password=password, port=port)
            try:
                params = await self.hass.async_add_executor_job(client.fetch_all)
            except ParadigmaAuthError:
                errors["base"] = "invalid_auth"
            except ParadigmaConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception(
                    "Unexpected error connecting to Paradigma controller %s:%s",
                    host,
                    port,
                )
                errors["base"] = "unknown"
            else:
                # Extract controller title from ParamId 24620 and prefer MAC (ParamId 139) as unique_id
                controller_name = (
                    str(params[24620].value)
                    if 24620 in params and params[24620].value
                    else f"Paradigma SystaSmartC ({host})"
                )
                unique_id = (
                    str(params[139].value).strip()
                    if 139 in params and params[139].value
                    else controller_name
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=controller_name,
                    data={
                        CONF_HOST: host,
                        CONF_PASSWORD: password,
                        CONF_PORT: port,
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                        CONF_INCLUDE_ALL_PARAMS: user_input[CONF_INCLUDE_ALL_PARAMS],
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
                vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                ),
                vol.Optional(CONF_INCLUDE_ALL_PARAMS, default=True): bool,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return ParadigmaOptionsFlow()


class ParadigmaOptionsFlow(OptionsFlow):
    """Handle options flow for Paradigma SystaSmartC."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        current_include_all = self.config_entry.options.get(
            CONF_INCLUDE_ALL_PARAMS,
            self.config_entry.data.get(CONF_INCLUDE_ALL_PARAMS, True),
        )

        schema = vol.Schema(
            {
                vol.Optional(CONF_SCAN_INTERVAL, default=current_interval): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                ),
                vol.Optional(
                    CONF_INCLUDE_ALL_PARAMS, default=current_include_all
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
