"""Request a rate-limited refresh."""
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .sensor import hub_info

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RefreshButton(entry.runtime_data, entry, hass.config.language)])

class RefreshButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "refresh"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator, entry, language):
        super().__init__(coordinator)
        self._attr_name = 'Opdatér Cloud-data' if language == 'da' else 'Refresh Cloud data'
        self._attr_unique_id = f"{entry.entry_id}:refresh"
        self._attr_device_info = hub_info(entry)

    @property
    def available(self):
        return True

    async def async_press(self):
        await self.coordinator.async_request_refresh()
