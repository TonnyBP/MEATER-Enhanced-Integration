"""Probe entities and account diagnostics."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTemperature, UnitOfTime, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers import device_registry as dr
from .api import utcnow
from .const import DOMAIN

PROBE_FIELDS = {
    "internal": ("internal", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    "ambient": ("ambient", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    "cook_target_temp": ("target", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    "cook_peak_temp": ("peak", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    "cook_name": ("name", None, None),
    "cook_state": ("state", None, None),
    "cook_id": ("cook_id", None, None),
    "cook_elapsed": ("elapsed", SensorDeviceClass.DURATION, UnitOfTime.SECONDS),
    "cook_time_remaining": ("remaining", SensorDeviceClass.DURATION, UnitOfTime.SECONDS),
    "cook_finish": ("finish", SensorDeviceClass.TIMESTAMP, None),
    "cloud_updated_at": ("updated", SensorDeviceClass.TIMESTAMP, None),
    "connection_state": (None, SensorDeviceClass.ENUM, None),
}
HUB_FIELDS = {
    "api_status": SensorDeviceClass.ENUM, "http_status": None,
    "last_api_response": SensorDeviceClass.TIMESTAMP,
    "last_api_success": SensorDeviceClass.TIMESTAMP,
    "last_api_attempt": SensorDeviceClass.TIMESTAMP,
    "api_requests": None, "active_probes": None, "fresh_probes": None,
}

NAMES = {'internal': ('Internal temperature', 'Kernetemperatur'), 'ambient': ('Ambient temperature', 'Omgivelsestemperatur'), 'cook_target_temp': ('Target temperature', 'Måltemperatur'), 'cook_peak_temp': ('Peak temperature', 'Maksimal temperatur'), 'cook_name': ('Cook name', 'Tilberedning'), 'cook_state': ('Cook state', 'Tilberedningsstatus'), 'cook_id': ('Cook ID', 'Tilberednings-ID'), 'cook_elapsed': ('Elapsed time', 'Forløbet tid'), 'cook_time_remaining': ('Time remaining', 'Tid tilbage'), 'cook_finish': ('Estimated finish', 'Forventet sluttid'), 'cloud_updated_at': ('Probe updated in Cloud', 'Probe opdateret i Cloud'), 'connection_state': ('Connection state', 'Forbindelsesstatus'), 'api_status': ('API status', 'API-status'), 'http_status': ('HTTP status', 'HTTP-status'), 'last_api_response': ('Last API response', 'Seneste API-svar'), 'last_api_success': ('Last successful API update', 'Seneste vellykkede API-opdatering'), 'last_api_attempt': ('Last API attempt', 'Seneste API-forsøg'), 'api_requests': ('API requests', 'API-forespørgsler'), 'active_probes': ('Probes returned by Cloud', 'Prober returneret af Cloud'), 'fresh_probes': ('Probes with fresh data', 'Prober med aktuelle data')}

def entity_name(key, language):
    return NAMES[key][1 if language == 'da' else 0]

def hub_info(entry):
    return dr.DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name="MEATER Cloud", manufacturer="MEATER")

def connection(coordinator, probe_id):
    if not coordinator.last_update_success:
        return "unknown"
    probe = coordinator.data.get(probe_id)
    return probe.connection(utcnow()) if probe else "offline"

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    registry = dr.async_get(hass)
    prefix = entry.entry_id + ":"
    known = {identifier[len(prefix):] for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
             for domain, identifier in device.identifiers if domain == DOMAIN and identifier.startswith(prefix)}
    added = set()
    async_add_entities([HubSensor(coordinator, entry, key, hass.config.language) for key in HUB_FIELDS])
    def discover():
        ids = known | set(coordinator.known)
        new = ids - added
        if new:
            added.update(new)
            async_add_entities([ProbeSensor(coordinator, entry, probe_id, key, hass.config.language) for probe_id in sorted(new) for key in PROBE_FIELDS])
    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))

class HubSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry, key, language):
        super().__init__(coordinator)
        self.key = key
        self._attr_translation_key = key
        self._attr_name = entity_name(key, language)
        self._attr_unique_id = f"{entry.entry_id}:{key}"
        self._attr_device_info = hub_info(entry)
        self._attr_device_class = HUB_FIELDS[key]
        if key == "api_status":
            self._attr_options = ["ok", "unknown", "error", "auth_error", "rate_limited"]

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        c = self.coordinator.client
        values = {"api_status":c.status, "http_status":c.http_status,
                  "last_api_response":c.last_response, "last_api_success":c.last_success,
                  "last_api_attempt":c.last_attempt, "api_requests":c.requests,
                  "active_probes":len(c.probes) if c.status == "ok" else None,
                  "fresh_probes":sum(p.connection(utcnow()) == "online" for p in c.probes.values()) if c.status == "ok" else None}
        return values[self.key]

class ProbeSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, probe_id, key, language):
        super().__init__(coordinator)
        self.probe_id, self.key = probe_id, key
        self.field, self._attr_device_class, self._attr_native_unit_of_measurement = PROBE_FIELDS[key]
        self._attr_translation_key = key
        self._attr_name = entity_name(key, language)
        self._attr_unique_id = f"{entry.entry_id}:{probe_id}:{key}"
        self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, f"{entry.entry_id}:{probe_id}")},
            name=f"MEATER Probe {probe_id[-6:]}", manufacturer="MEATER", via_device=(DOMAIN, entry.entry_id))
        if key in ("connection_state", "cloud_updated_at", "cook_id"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if key == "connection_state":
            self._attr_options = ["online", "offline", "stale", "unknown"]
        if key in ("internal", "ambient"):
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self):
        return self.key in ("connection_state", "cloud_updated_at") or connection(self.coordinator, self.probe_id) == "online"

    @property
    def native_value(self):
        if self.key == "connection_state":
            return connection(self.coordinator, self.probe_id)
        if self.key == "cloud_updated_at":
            probe = self.coordinator.known.get(self.probe_id)
            return probe.updated if probe else None
        if not self.available:
            return None
        probe = self.coordinator.data.get(self.probe_id)
        value = getattr(probe, self.field) if probe else None
        if self.key in ("cook_elapsed", "cook_time_remaining") and value is not None and value < 0:
            return None
        return value

    @property
    def extra_state_attributes(self):
        if self.key != "connection_state":
            return None
        c = self.coordinator.client
        return {"api_status":c.status, "http_status":c.http_status,
                "last_api_response":c.last_response.isoformat() if c.last_response else None,
                "active_probes":len(c.probes) if c.status == "ok" else None,
                "request_count":c.requests}
