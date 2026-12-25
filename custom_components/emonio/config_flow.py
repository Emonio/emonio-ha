import ipaddress
import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from pymodbus.client import ModbusTcpClient

from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .helpers import get_mac_address

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required("host"): str,
        vol.Required("port", default=502): int,
    }
)


class EmonioModbusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Emonio Modbus."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow handler."""
        return EmonioOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            try:
                ipaddress.ip_address(user_input["host"])
            except ValueError:
                errors["host"] = "invalid_ip"
            else:
                return await self._async_test_connection(user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors,
        )

    async def _async_test_connection(self, user_input):
        """Test the connection to the Modbus device."""
        errors = {}
        host = user_input["host"]
        port = user_input["port"]

        def connect_client():
            client = ModbusTcpClient(host, port=port)
            connected = client.connect()
            client.close()
            return connected

        connected = await self.hass.async_add_executor_job(connect_client)
        if connected:
            mac_address = await self.hass.async_add_executor_job(get_mac_address, host)
            if mac_address:
                mac_suffix = mac_address.replace(":", "")[-6:].upper()
                await self.async_set_unique_id(mac_suffix)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Emonio P3 {mac_suffix}", data=user_input
                )
            errors["base"] = "cannot_get_mac"
        else:
            errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors,
        )


class EmonioOptionsFlow(config_entries.OptionsFlow):
    """Handle Emonio options (polling interval)."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                        vol.Coerce(int),
                        vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                    ),
                }
            ),
        )
