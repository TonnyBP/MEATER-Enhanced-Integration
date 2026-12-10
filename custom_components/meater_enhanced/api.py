"""Read-only MEATER Cloud client and independent payload parsing."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
import asyncio
import math
import time
import aiohttp

BASE = "https://public-api.cloud.meater.com/v1"
INTERVAL = 30
MAX_AGE = 120

def utcnow():
    return datetime.now(timezone.utc)

def number(value):
    return value if type(value) in (float, int) and math.isfinite(value) else None

def timestamp(value):
    try:
        return datetime.fromtimestamp(value, timezone.utc) if number(value) is not None and value > 0 else None
    except (ValueError, OverflowError, OSError):
        return None

def mapping(value):
    return value if isinstance(value, dict) else {}

@dataclass(frozen=True)
class Probe:
    id: str
    updated: datetime | None
    internal: float | None
    ambient: float | None
    cook_id: str | None
    name: str | None
    state: str | None
    target: float | None
    peak: float | None
    elapsed: float | None
    remaining: float | None

    def connection(self, now):
        if self.updated is None:
            return "unknown"
        return "online" if abs((now - self.updated).total_seconds()) <= MAX_AGE else "stale"

    @property
    def finish(self):
        if self.updated and self.remaining is not None and 0 <= self.remaining <= 604800:
            return self.updated + timedelta(seconds=self.remaining)
        return None

class ApiError(Exception):
    def __init__(self, status=None):
        self.status = status
        super().__init__("MEATER Cloud request failed" + (f" (HTTP {status})" if status else ""))

def parse_devices(payload):
    data = mapping(mapping(payload).get("data")).get("devices")
    if not isinstance(data, list):
        raise ApiError()
    result = {}
    for item in data:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"] or item["id"] in result:
            raise ApiError()
        t = mapping(item.get("temperature"))
        c = mapping(item.get("cook"))
        ct, tm = mapping(c.get("temperature")), mapping(c.get("time"))
        result[item["id"]] = Probe(item["id"], timestamp(item.get("updated_at")),
            number(t.get("internal")), number(t.get("ambient")), c.get("id"),
            c.get("name"), c.get("state"), number(ct.get("target")), number(ct.get("peak")),
            number(tm.get("elapsed")), number(tm.get("remaining")))
    return result

class Client:
    def __init__(self, session, token=None):
        self.session, self.token = session, token
        self.last_attempt = self.last_response = self.last_success = None
        self.http_status = None
        self.status = "unknown"
        self.requests = 0
        self.next_request = 0.0
        self.probes = {}
        self.lock = asyncio.Lock()

    async def request(self, method, path, body=None):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        self.http_status = None
        self.last_attempt = utcnow()
        self.requests += 1
        self.status = "error"
        try:
            async with self.session.request(method, BASE + path, json=body, headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10), allow_redirects=False) as response:
                self.last_response = utcnow()
                self.http_status = response.status
                if response.status != 200:
                    self.status = {401:"auth_error", 403:"auth_error", 429:"rate_limited"}.get(response.status,"error")
                    if response.status == 429:
                        self.next_request = max(self.next_request, time.monotonic() + 60)
                    raise ApiError(response.status)
                payload = await response.json(content_type=None)
                if not isinstance(payload, dict) or payload.get("statusCode", 200) != 200:
                    raise ApiError(response.status)
                return payload
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise ApiError(self.http_status) from None

    async def login(self, email, password):
        payload = await self.request("POST", "/login", {"email":email, "password":password})
        token = mapping(payload.get("data")).get("token")
        if not isinstance(token, str) or not token:
            raise ApiError(self.http_status)
        return token

    async def poll(self):
        async with self.lock:
            if time.monotonic() < self.next_request:
                if self.status == "ok":
                    return self.probes
                raise ApiError(self.http_status)
            self.next_request = time.monotonic() + INTERVAL
            payload = await self.request("GET", "/devices")
            try:
                self.probes = parse_devices(payload)
            except ApiError:
                raise ApiError(self.http_status) from None
            self.last_success = utcnow()
            self.status = "ok"
            return self.probes

    async def refresh(self):
        return await self.poll()
