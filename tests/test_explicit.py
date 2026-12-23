# Copyright 2026 MSPbots.ai
# SPDX-License-Identifier: Apache-2.0
"""Generated tools shipped switched off, over HTTP as a gateway or the Context Engine calls this server (mock transport only)."""
import httpx
import pytest
from starlette.testclient import TestClient

from opsgenie_mcp.__main__ import _build_http_app
from opsgenie_mcp.config import Settings
from opsgenie_mcp.server import create_mcp_server
from opsgenie_mcp.tools import explicit
from opsgenie_mcp.tools.generated_ops import OPS

OPEN = {explicit.HEADER: "1"}
READS = {op["name"] for op in OPS if op["cls"] == "read"}


@pytest.fixture
def rpc(monkeypatch):
    sent = []

    async def send(client, request, **kw):
        sent.append(request)
        return httpx.Response(200, json={"data": [], "requestId": "r", "took": 0.1}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    settings = Settings()
    app = _build_http_app(create_mcp_server(settings, check_grant=explicit.opened), settings)
    with TestClient(app) as client:

        def call(method, params=None, headers=None):
            r = client.post(
                "/mcp",
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                headers={"Accept": "application/json, text/event-stream", "X-Opsgenie-Api-Key": "k", **(headers or {})},
            )
            assert r.status_code == 200, r.text
            return r.json()["result"]

        call.sent = sent
        yield call


def tools(result):
    return {t["name"]: t for t in result["tools"]}


def _original_list():
    """The tool list as it was before any generated tool was wired in (no check_grant -> none registered)."""
    import asyncio

    mcp = create_mcp_server(Settings())
    return {t.name: t for t in asyncio.run(mcp.list_tools())}


def test_listing_without_the_header_is_unchanged(rpc):
    before = tools(rpc("tools/list"))
    original = _original_list()
    assert set(before) == set(original)
    assert not READS & set(before)


def test_listed_only_with_the_header(rpc):
    before = tools(rpc("tools/list"))
    after = tools(rpc("tools/list", headers=OPEN))
    new = set(after) - set(before)
    assert new == READS and new
    assert all(after[n]["_meta"][explicit.MARK] is True for n in new)
    assert {n: after[n] for n in before} == before
    assert set(tools(rpc("tools/list"))) == set(before)


def test_a_generated_tool_is_refused_without_the_header(rpc):
    name = sorted(READS)[0]
    res = rpc("tools/call", {"name": name, "arguments": {}})
    assert res["isError"] and "Unknown tool" in res["content"][0]["text"]
    assert not rpc.sent


@pytest.mark.parametrize("cls", ["write", "high_risk", "restricted_read"])
def test_the_header_does_not_open_writes_or_secrets(rpc, cls):
    names = [op["name"] for op in OPS if op["cls"] == cls]
    assert names
    for name in names:
        assert rpc("tools/call", {"name": name, "arguments": {"confirm": True}}, OPEN)["isError"]
        assert name not in tools(rpc("tools/list", headers=OPEN))
    assert not rpc.sent
