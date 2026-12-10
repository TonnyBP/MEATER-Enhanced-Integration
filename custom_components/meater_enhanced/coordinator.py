"""Share one API poll across every sensor."""
from datetime import timedelta
import logging
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .api import ApiError, INTERVAL
from .const import DOMAIN

class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, client):
        super().__init__(hass, logging.getLogger(__name__), name=DOMAIN,
                         config_entry=entry, update_interval=timedelta(seconds=INTERVAL))
        self.client = client
        self.known = {}

    async def _async_update_data(self):
        try:
            probes = await self.client.refresh()
        except ApiError as exc:
            if self.client.status == "auth_error":
                raise ConfigEntryAuthFailed("MEATER Cloud authentication expired") from None
            raise UpdateFailed(str(exc)) from None
        self.known.update(probes)
        return probes
