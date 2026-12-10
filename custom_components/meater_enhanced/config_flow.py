"""Login and reauthentication without storing the password."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector
from .api import Client, ApiError
from .const import DOMAIN

SCHEMA = vol.Schema({
    vol.Required("email"): str,
    vol.Required("password"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
})

class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._login(user_input, "user")

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._login(user_input, "reauth_confirm")

    async def _login(self, user_input, step):
        errors = {}
        if user_input is not None:
            email = user_input["email"].strip().lower()
            if step == "user":
                await self.async_set_unique_id(email)
                self._abort_if_unique_id_configured()
            elif email != self._get_reauth_entry().unique_id:
                return self.async_abort(reason="wrong_account")
            try:
                token = await Client(async_get_clientsession(self.hass)).login(email, user_input["password"])
            except ApiError as exc:
                errors["base"] = "invalid_auth" if exc.status in (400,401,403) else "cannot_connect"
            else:
                data = {"email":email, "token":token}
                if step == "reauth_confirm":
                    return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates=data)
                return self.async_create_entry(title="MEATER Enhanced", data=data)
        return self.async_show_form(step_id=step, data_schema=SCHEMA, errors=errors)
