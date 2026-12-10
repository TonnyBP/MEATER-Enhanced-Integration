import importlib.util
import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("meater_api", Path(__file__).parents[1]/"custom_components/meater_enhanced/api.py")
api = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = api
spec.loader.exec_module(api)
NOW = datetime(2026,12,10,9,tzinfo=timezone.utc)

def payload(age=0):
    return {"statusCode":200,"data":{"devices":[{"id":"probe1","updated_at":int(NOW.timestamp())-age,
        "temperature":{"internal":23.5,"ambient":24.0},"cook":{"id":"cook1","name":"Other","state":"Started",
        "temperature":{"target":30,"peak":24},"time":{"remaining":180,"elapsed":20}}}]}}

class Parsing(unittest.TestCase):
    def test_fresh(self):
        p=api.parse_devices(payload())["probe1"]
        self.assertEqual(p.connection(NOW),"online")
        self.assertEqual(p.internal,23.5)
        self.assertEqual(p.finish,NOW+timedelta(seconds=180))
    def test_stale(self):
        self.assertEqual(api.parse_devices(payload(121))["probe1"].connection(NOW),"stale")
    def test_future(self):
        self.assertEqual(api.parse_devices(payload(-121))["probe1"].connection(NOW),"stale")
    def test_empty(self):
        self.assertEqual(api.parse_devices({"data":{"devices":[]}}),{})
    def test_missing_timestamp(self):
        p=payload()
        del p["data"]["devices"][0]["updated_at"]
        self.assertEqual(api.parse_devices(p)["probe1"].connection(NOW),"unknown")
    def test_malformed(self):
        for p in ({}, {"data":{"devices":None}}, {"data":{"devices":[{}]}}):
            with self.assertRaises(api.ApiError):
                api.parse_devices(p)
    def test_no_cook(self):
        p=payload()
        p["data"]["devices"][0]["cook"]=None
        self.assertIsNone(api.parse_devices(p)["probe1"].target)

class Response:
    def __init__(self,status,body):
        self.status,self.body=status,body
    async def __aenter__(self): return self
    async def __aexit__(self,*args): pass
    async def json(self,**kwargs): return self.body

class Session:
    def __init__(self,*responses): self.responses=list(responses)
    def request(self,*args,**kwargs): return self.responses.pop(0)

class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_poll_throttle_and_offline(self):
        c=api.Client(Session(Response(200,payload()),Response(200,{"data":{"devices":[]}})), "fake")
        with patch.object(api.time,"monotonic",return_value=100):
            self.assertEqual(len(await c.refresh()),1)
            await c.refresh()
            self.assertEqual(c.requests,1)
        with patch.object(api.time,"monotonic",return_value=131):
            self.assertEqual(await c.refresh(),{})
            self.assertEqual(c.http_status,200)
    async def test_429(self):
        c=api.Client(Session(Response(429,{})), "fake")
        with patch.object(api.time,"monotonic",return_value=100):
            with self.assertRaises(api.ApiError): await c.refresh()
            self.assertEqual(c.status,"rate_limited")
            self.assertEqual(c.next_request,160)
            self.assertEqual(c.http_status,429)
    async def test_failed_poll_preserves_last_success(self):
        c=api.Client(Session(Response(200,payload()),Response(500,{})), "fake")
        with patch.object(api.time,"monotonic",return_value=100):
            await c.refresh()
        stamp=c.last_success
        with patch.object(api.time,"monotonic",return_value=131):
            with self.assertRaises(api.ApiError): await c.refresh()
        self.assertEqual(c.status,"error")
        self.assertEqual(c.last_success,stamp)
        self.assertEqual(c.http_status,500)
    async def test_bad_payload_not_offline(self):
        c=api.Client(Session(Response(200,{})), "fake")
        with self.assertRaises(api.ApiError): await c.refresh()
        self.assertEqual(c.status,"error")
