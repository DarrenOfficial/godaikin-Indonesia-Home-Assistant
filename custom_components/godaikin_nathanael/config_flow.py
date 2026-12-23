"""Config flow for GO DAIKIN integration."""

from __future__ import annotations

import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError

from .api import ApiClient
from .auth import AuthClient, AuthError
from .const import (
    CONF_ENERGY_CURRENCY,
    CONF_ENERGY_RATE,
    CONF_LOCAL_HOSTS,
    CONF_MOLD_PROOF_DURATION,
    DEFAULT_ENERGY_CURRENCY,
    DEFAULT_ENERGY_RATE,
    DEFAULT_MOLD_PROOF_DURATION,
    DOMAIN,
)
from .local_first import parse_hosts

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect.

    Data has the keys from STEP_USER_DATA_SCHEMA with values provided by the user.
    """
    auth = AuthClient(username=data[CONF_USERNAME], password=data[CONF_PASSWORD])

    try:
        # Try to authenticate
        await auth.async_login()

        # Try to fetch air conditioners
        api = ApiClient(auth)
        airconds = await api.get_airconds()

        if not airconds:
            raise NoAirConditionersFound()

    except AuthError as err:
        raise InvalidAuth() from err
    except NoAirConditionersFound:
        raise
    except Exception as err:
        _LOGGER.exception("Unexpected error during authentication")
        raise CannotConnect() from err
    finally:
        await auth.session.close()

    # Return info that you want to store in the config entry.
    return {"title": f"GO DAIKIN ({data[CONF_USERNAME]})"}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for GO DAIKIN."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except NoAirConditionersFound:
                errors["base"] = "no_airconds"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                # Create unique ID from username
                await self.async_set_unique_id(user_input[CONF_USERNAME])
                self._abort_if_unique_id_configured()

                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry):
        """Get the options flow for this handler."""
        return OptionsFlowHandler()


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""


class NoAirConditionersFound(HomeAssistantError):
    """Error to indicate no air conditioners were found."""


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for GO DAIKIN."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                parse_hosts(user_input.get(CONF_LOCAL_HOSTS, ""))
            except ValueError:
                errors[CONF_LOCAL_HOSTS] = "invalid_ip"
            currency = user_input[CONF_ENERGY_CURRENCY].strip().upper()
            if not re.fullmatch(r"[A-Z]{3}", currency):
                errors[CONF_ENERGY_CURRENCY] = "invalid_currency"
            if not errors:
                return self.async_create_entry(
                    title="", data={**user_input, CONF_ENERGY_CURRENCY: currency}
                )

        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema(
                {
                    # suggested_value rather than default, so it can be cleared
                    vol.Optional(
                        CONF_LOCAL_HOSTS,
                        description={
                            "suggested_value": (user_input or {}).get(
                                CONF_LOCAL_HOSTS,
                                self.config_entry.options.get(CONF_LOCAL_HOSTS, ""),
                            )
                        },
                    ): str,
                    vol.Optional(
                        CONF_MOLD_PROOF_DURATION,
                        default=self.config_entry.options.get(
                            CONF_MOLD_PROOF_DURATION, DEFAULT_MOLD_PROOF_DURATION
                        ),
                    ): vol.All(vol.Coerce(int), vol.Range(min=1, max=180)),
                    vol.Optional(
                        CONF_ENERGY_RATE,
                        default=self.config_entry.options.get(
                            CONF_ENERGY_RATE, DEFAULT_ENERGY_RATE
                        ),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0)),
                    vol.Optional(
                        CONF_ENERGY_CURRENCY,
                        default=self.config_entry.options.get(
                            CONF_ENERGY_CURRENCY, DEFAULT_ENERGY_CURRENCY
                        ),
                    ): str,
                }
            ),
        )
