# -*- coding: utf-8 -*-
"""Tool executors, tested against a spy HTTP transport that asserts on the
REAL url/payload sent -- not just that a mock was called. This is the exact
test class that would have caught session 226's bug (10/15 aqoe-* packages
silently hitting the wrong URL because their mocks only checked the body).
"""
import json

from shell.tools import admet_tool, pharma_screen_tool
from shell.tools.http_transport import PublicApiClient


class SpyTransport:
    def __init__(self, status=200, body=None):
        self.status = status
        self.body = body if body is not None else {}
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append({"method": method, "url": url, "headers": headers, "body": body})
        return self.status, json.dumps(self.body)


class TestScreenCompoundsTool:

    def test_hits_the_real_screen_smiles_endpoint(self):
        spy = SpyTransport(body={"hits": [{"smiles": "CCO", "IC50_nM": 100}]})
        client = PublicApiClient(base_url="https://api.realityforge.io", http_fn=spy)
        result = pharma_screen_tool.run(client, compounds=["CCO"], target_protein="EGFR", top_hits=5)

        assert len(spy.calls) == 1
        call = spy.calls[0]
        assert call["method"] == "POST"
        assert call["url"] == "https://api.realityforge.io/api/v1/pharma/screen-smiles"
        sent_payload = json.loads(call["body"])
        assert sent_payload == {"compounds": ["CCO"], "target_protein": "EGFR", "top_hits": 5}
        assert result == {"hits": [{"smiles": "CCO", "IC50_nM": 100}]}

    def test_default_top_hits_is_50(self):
        spy = SpyTransport(body={"hits": []})
        client = PublicApiClient(http_fn=spy)
        pharma_screen_tool.run(client, compounds=["CCO"], target_protein="EGFR")
        sent_payload = json.loads(spy.calls[0]["body"])
        assert sent_payload["top_hits"] == 50

    def test_license_key_sent_when_present(self):
        spy = SpyTransport(body={"hits": []})
        client = PublicApiClient(http_fn=spy, license_key="TEST-KEY-001")
        pharma_screen_tool.run(client, compounds=["CCO"], target_protein="EGFR")
        assert spy.calls[0]["headers"]["X-License-Key"] == "TEST-KEY-001"

    def test_http_error_raises_runtime_error(self):
        spy = SpyTransport(status=429, body={"detail": "rate limited"})
        client = PublicApiClient(http_fn=spy)
        try:
            pharma_screen_tool.run(client, compounds=["CCO"], target_protein="EGFR")
            assert False, "expected RuntimeError"
        except RuntimeError as exc:
            assert "429" in str(exc)


class TestAdmetTool:

    def test_hits_the_real_admet_smiles_endpoint(self):
        spy = SpyTransport(body={"bcs_class": "II", "herg_risk": "LOW"})
        client = PublicApiClient(base_url="https://api.realityforge.io", http_fn=spy)
        result = admet_tool.run(client, smiles="CC(=O)Oc1ccccc1C(=O)O")

        assert len(spy.calls) == 1
        call = spy.calls[0]
        assert call["url"] == "https://api.realityforge.io/api/v1/pharma/admet-smiles"
        sent_payload = json.loads(call["body"])
        assert sent_payload == {"smiles": "CC(=O)Oc1ccccc1C(=O)O"}
        assert result == {"bcs_class": "II", "herg_risk": "LOW"}
