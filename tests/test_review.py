"""Review rules for the generated read tools and the one-shot write path (mock transport only)."""
import json

import httpx
import pytest
from starlette.testclient import TestClient

from opsgenie_mcp.__main__ import _build_http_app
from opsgenie_mcp.api_client import OpsgenieClient, OpsgenieError
from opsgenie_mcp.config import Settings
from opsgenie_mcp.server import create_mcp_server
from opsgenie_mcp.tools import explicit, generated as G
from opsgenie_mcp.tools.generated_ops import OPS

OPEN = {explicit.HEADER: "1"}
BY = {o["name"]: o for o in OPS}
DEMOTED = ("opsgenie_list_incidents", "opsgenie_get_incident", "opsgenie_get_schedule_timeline")


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    import asyncio

    async def fast(*a, **k):
        return None

    monkeypatch.setattr(asyncio, "sleep", fast)


@pytest.fixture
def rpc(monkeypatch):
    async def send(client, request, **kw):
        return httpx.Response(200, json={"data": []}, request=request)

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

        yield call


@pytest.mark.parametrize("name", DEMOTED)
def test_demoted_reads_are_restricted_and_listed_with_the_header(rpc, name):
    assert BY[name]["cls"] == "restricted_read"
    assert name in {t["name"] for t in rpc("tools/list", headers=OPEN)["tools"]}
    assert name not in {t["name"] for t in rpc("tools/list")["tools"]}


from opsgenie_mcp.tools.generated_notes import EXCLUDED as G_EXCLUDED  # noqa: E402


def test_all_classes_registered_with_the_header(rpc):
    listed = {t["name"] for t in rpc("tools/list", headers=OPEN)["tools"]}
    assert {o["name"] for o in OPS if o["name"] not in G_EXCLUDED} <= listed


def test_new_tools_hidden_and_uncallable_without_header(rpc):
    names = {o["name"] for o in OPS}
    assert names
    assert not names & {t["name"] for t in rpc("tools/list")["tools"]}
    for n in names:
        res = rpc("tools/call", {"name": n, "arguments": {}})
        assert res["isError"] and res["content"][0]["text"] == f"Unknown tool: {n}"
    missing = rpc("tools/call", {"name": "opsgenie_no_such_tool", "arguments": {}})
    assert missing["content"][0]["text"] == "Unknown tool: opsgenie_no_such_tool"


def test_opened_tools_are_marked_gated_and_untested(rpc):
    tools = rpc("tools/list", headers=OPEN)["tools"]
    new = [t for t in tools if t["name"] in BY]
    assert new
    for t in new:
        assert t["_meta"]["requiresExplicitGrant"] is True
        assert "[not yet tested with a live account]" in t["description"]
    assert len(json.dumps(tools)) < 1_000_000


def test_withheld_fields_are_dropped():
    data = {
        "data": {
            "name": "team a",
            "members": [{"user": {"id": "1", "username": "a@b.c"}, "role": "user"}],
            "ownerEmail": "x@y.z",
            "phoneNumber": "1",
            "attachmentUrl": "https://x",
            "link": "https://y",
            "token": "t",
            "apiKey": "k",
            "keep": "yes",
        }
    }
    out = json.dumps(G.slim(data))
    for bad in ("a@b.c", "x@y.z", "https://", '"t"', '"k"'):
        assert bad not in out
    assert "team a" in out and "yes" in out


def test_no_registered_read_takes_a_search_or_count_parameter():
    for o in OPS:
        if o["cls"] == "read":
            assert not {p["py"] for p in o["params"]} & {"query", "sort", "order", "count"}, o["name"]


def _client(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    shared = httpx.AsyncClient(transport=transport, follow_redirects=True)
    monkeypatch.setattr("opsgenie_mcp.api_client._http_client", shared)
    return OpsgenieClient("k", "https://x.example")


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [500, 502, 503, 504])
async def test_write_5xx_sent_once_and_ambiguous(monkeypatch, status):
    calls = []

    def h(req):
        calls.append(req)
        return httpx.Response(status, json={"message": "boom"})

    c = _client(monkeypatch, h)
    with pytest.raises(OpsgenieError) as e:
        await c.post("/v2/alerts", json_body={"message": "m"})
    assert len(calls) == 1
    assert "may have executed" in e.value.message and "Check the current state" in e.value.message
    assert json.loads(e.value.to_envelope())["error"]["retryable"] is False


@pytest.mark.asyncio
async def test_write_429_not_executed_and_retryable(monkeypatch):
    calls = []

    def h(req):
        calls.append(req)
        return httpx.Response(429, json={"message": "slow"})

    c = _client(monkeypatch, h)
    with pytest.raises(OpsgenieError) as e:
        await c.delete("/v2/alerts/1")
    assert len(calls) == 1
    err = json.loads(e.value.to_envelope())["error"]
    assert "Not executed" in err["message"] and err["retryable"] is True


@pytest.mark.asyncio
async def test_write_4xx_keeps_vendor_reason(monkeypatch):
    c = _client(monkeypatch, lambda req: httpx.Response(422, json={"message": "message is required"}))
    with pytest.raises(OpsgenieError) as e:
        await c.post("/v2/alerts", json_body={})
    assert "message is required" in e.value.message
    assert json.loads(e.value.to_envelope())["error"]["retryable"] is False


@pytest.mark.asyncio
async def test_write_redirect_not_followed(monkeypatch):
    seen = []

    def h(req):
        seen.append(req.url.path)
        if req.url.path == "/v2/alerts":
            return httpx.Response(307, headers={"location": "https://x.example/other"})
        return httpx.Response(200, json={"result": "ok"})

    c = _client(monkeypatch, h)
    with pytest.raises(OpsgenieError) as e:
        await c.post("/v2/alerts", json_body={"message": "m"})
    assert seen == ["/v2/alerts"]
    assert "may have executed" in e.value.message


@pytest.mark.asyncio
@pytest.mark.parametrize("exc", [httpx.ReadTimeout, httpx.ConnectError, httpx.RemoteProtocolError])
async def test_write_network_failure_sent_once_and_ambiguous(monkeypatch, exc):
    calls = []

    def h(req):
        calls.append(req)
        raise exc("x", request=req)

    c = _client(monkeypatch, h)
    with pytest.raises(OpsgenieError) as e:
        await c.put("/v2/alerts/1/priority", json_body={"priority": "P1"})
    assert len(calls) == 1 and "may have executed" in e.value.message


@pytest.mark.asyncio
async def test_write_empty_200_is_ambiguous_but_204_and_bodies_pass(monkeypatch):
    c = _client(monkeypatch, lambda req: httpx.Response(200))
    with pytest.raises(OpsgenieError) as e:
        await c.post("/v2/alerts", json_body={"message": "m"})
    assert "may have executed" in e.value.message
    c = _client(monkeypatch, lambda req: httpx.Response(202, json={"result": "Request will be processed", "requestId": "r"}))
    assert (await c.post("/v2/alerts", json_body={"message": "m"}))["requestId"] == "r"


@pytest.mark.asyncio
async def test_generated_style_write_sent_once_without_redirect(monkeypatch):
    calls = []

    def h(req):
        calls.append(req)
        return httpx.Response(302, headers={"location": "https://x.example/z"})

    c = _client(monkeypatch, h)
    with pytest.raises(OpsgenieError):
        await c.request("POST", "/v2/alerts", json_body={"message": "m"})
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_reads_are_still_retried(monkeypatch):
    calls = []

    def h(req):
        calls.append(req)
        return httpx.Response(503 if len(calls) < 2 else 200, json={"data": []})

    c = _client(monkeypatch, h)
    assert await c.get("/v2/alerts") == {"data": []}
    assert len(calls) == 2


# ---- second round: drop pattern, demotions, paging, error codes ----

from opsgenie_mcp.tools import generated_review as R  # noqa: E402


def test_drop_pattern_snake_camel_nested_pairs():
    data = {
        "cost": 1, "unit_cost": 1, "unitCost": 1, "hourlyRate": 2, "hourly_rate": 2, "price": 3, "margin": 4, "revenue": 5,
        "budget": 6, "customFields": [{"name": "x", "value": "secret-cf"}], "custom_fields": {"a": "b-cf"},
        "publishedId": "pid", "reportAccess": "ra", "request_body": "rb", "script": "s", "command": "c",
        "connection_string": "cs", "trace": "t", "log": "l", "logs": ["l"], "note": "n1", "notes": ["n2"], "output": "o",
        "nested": [{"deep": {"unitCost": 9, "ok": "fine"}}],
        "fields": [{"name": "Hourly Rate", "value": "99"}, {"name": "Region", "value": "eu"}],
    }
    out = json.dumps(G.slim(data))
    for bad in ("secret-cf", "b-cf", "pid", '"ra"', '"rb"', '"cs"', "n1", "n2", '"o"', "99", ":9,", "unit"):
        assert bad not in out, bad
    assert "fine" in out and "eu" in out


def test_drop_pattern_keeps_harmless_keys():
    keep = {"cost_centre": "cc", "costCenter": "cc2", "currency": "USD", "exchange_rate": 1.1, "tax_rate": 2,
            "notifyType": "all", "notificationRules": "r", "login_count_free": None, "catalog": "c", "name": "n", "timezone": "UTC",
            "enabled": True, "dialog": "d", "id": "1"}
    out = G.slim(keep)
    assert set(out) == {k for k, v in keep.items() if v is not None}


@pytest.mark.parametrize("name", sorted(R.DEMOTE))
def test_review_demoted(name):
    assert BY[name]["cls"] == "restricted_read"


def _run(op_name, kw, data, monkeypatch=None):
    import asyncio

    class C:
        calls = []

        async def request(self, method, path, **k):
            C.calls.append((path, k))
            return data

    fn = G._build_fn(BY[op_name], lambda: C(), lambda n: True, R.guard, R.shape)
    return asyncio.run(fn(**kw)), C.calls


def test_list_pages_locally_with_next_offset():
    rows = [{"id": str(i), "name": f"n{i}"} for i in range(120)]
    text, calls = _run("opsgenie_list_teams", {}, {"data": rows})
    out = json.loads(text)
    assert out["count"] == 50 and out["truncated"] is True and "offset=50" in out["next"]
    assert "limit" not in (calls[0][1].get("params") or {}) and "offset" not in (calls[0][1].get("params") or {})
    out = json.loads(_run("opsgenie_list_teams", {"offset": 100, "limit": 30}, {"data": rows})[0])
    assert out["count"] == 20 and "truncated" not in out and out["items"][0]["id"] == "100"
    out = json.loads(_run("opsgenie_list_teams", {"offset": 0, "limit": 10}, {"data": rows})[0])
    assert "offset=10" in out["next"]


@pytest.mark.parametrize("kw", [{"limit": 0}, {"limit": 51}, {"offset": -1}])
def test_list_paging_bounds_refused_before_request(kw):
    text, calls = _run("opsgenie_list_teams", kw, {"data": []})
    assert json.loads(text)["error"]["code"] == "invalid_argument" and not calls


def test_big_rows_are_halved_and_still_continue():
    rows = [{"id": str(i), "name": "x" * 590} for i in range(50)]
    out = json.loads(_run("opsgenie_list_teams", {}, {"data": rows})[0])
    assert out["count"] < 50 and out["truncated"] is True and f"offset={out['count']}" in out["next"]


def test_oversize_single_reply_says_it_is_cut():
    big = {"data": {f"k{i}": "y" * 500 for i in range(100)}}
    out = json.loads(_run("opsgenie_get_team", {"identifier": "t"}, big)[0])
    assert out["truncated"] is True and "next" in out


def test_nested_list_cut_is_flagged():
    out = json.loads(_run("opsgenie_get_team", {"identifier": "t"}, {"data": {"members": [{"id": str(i)} for i in range(80)]}})[0])
    assert out["truncated"] is True and "next" in out


@pytest.mark.asyncio
@pytest.mark.parametrize("handler", [
    lambda req: httpx.Response(408, json={"message": "t"}),
    lambda req: httpx.Response(302, headers={"location": "https://x.example/z"}),
    lambda req: httpx.Response(200),
])
async def test_ambiguous_write_code_is_upstream_error(monkeypatch, handler):
    c = _client(monkeypatch, handler)
    with pytest.raises(OpsgenieError) as e:
        await c.request("POST", "/v2/alerts", json_body={"message": "m"})
    err = json.loads(e.value.to_envelope())["error"]
    assert err["code"] == "upstream_error" and err["retryable"] is False
    assert json.loads(G.error_envelope(err["code"], "x"))["error"]["code"] == "upstream_error"


def test_408_is_upstream_error_on_old_path():
    err = json.loads(OpsgenieError(408, "slow").to_envelope())["error"]
    assert err["code"] == "upstream_error"


@pytest.mark.asyncio
async def test_write_non_json_200_is_unknown_but_read_still_works(monkeypatch):
    def h(req):
        return httpx.Response(200, text="<html>hi</html>", headers={"content-type": "text/html"})

    c = _client(monkeypatch, h)
    with pytest.raises(OpsgenieError) as e:
        await c.post("/v2/alerts", json_body={"message": "m"})
    assert "may have executed" in e.value.message and "Check the current state" in e.value.message
    env = json.loads(e.value.to_envelope())["error"]
    assert env["retryable"] is False
    assert await c.get("/v2/alerts") == {"raw_response": "<html>hi</html>"}


def test_contact_and_on_call_fields_are_dropped():
    from opsgenie_mcp.tools import generated as G

    out = json.loads(G.render({"data": [{"id": "1", "method": "sms", "to": "1-5551234567", "userAddress": {"line": "x"},
                                         "onCallRecipients": ["a@b.c"], "onCallParticipants": [{"name": "a@b.c"}]}]}))
    assert out == {"data": [{"id": "1", "method": "sms"}]}


def test_list_users_has_no_search_or_sort():
    assert not {"query", "sort_field", "order"} & {p["py"] for p in BY["opsgenie_list_users"]["params"]}


def test_restricted_lists_page_locally():
    for n in ("opsgenie_list_schedules", "opsgenie_list_escalations", "opsgenie_list_maintenance"):
        assert {"limit", "offset"} <= {p["py"] for p in BY[n]["params"]}


def test_calendar_exports_are_not_registered():
    from opsgenie_mcp.tools import generated as G

    assert {"opsgenie_export_schedule", "opsgenie_export_on_call_user"} <= set(G.EXCLUDED)


@pytest.mark.asyncio
async def test_add_attachment_sends_a_named_file():
    from opsgenie_mcp.api_client import OpsgenieClient

    seen = {}

    async def send(client, request, **kw):
        seen["body"] = b"".join([c async for c in request.stream])
        return httpx.Response(201, json={"result": "ok"}, request=request)

    mp = pytest.MonkeyPatch()
    mp.setattr(httpx.AsyncClient, "send", send)
    try:
        await OpsgenieClient("k", "https://x").request(
            "POST", "/v2/alerts/a/attachments", multipart_body={"file": "hello", "file_name": "n.txt", "user": "u"})
    finally:
        mp.undo()
    assert b'filename="n.txt"' in seen["body"] and b"hello" in seen["body"] and b'name="user"' in seen["body"]


def test_owner_and_user_name_keys_are_dropped():
    from opsgenie_mcp.tools import generated as G

    out = json.loads(G.render({"data": {"id": "1", "owner": "a@b.c", "source": "a@b.c", "report": {"acknowledgedBy": "a@b.c", "closedBy": "a@b.c"},
                                        "fromUser": "a@b.c"}}))
    assert out == {"data": {"id": "1"}}


def test_incident_query_cannot_filter_on_owner_and_has_no_sort():
    import asyncio
    from opsgenie_mcp.tools import generated_review as R

    assert not {"sort", "order"} & {p["py"] for p in BY["opsgenie_list_incidents"]["params"]}
    assert "invalid_argument" in asyncio.run(R.guard(BY["opsgenie_list_incidents"], {"query": "Owner:x"}, None))


def test_nested_list_pages_locally():
    from opsgenie_mcp.tools import generated_review as R

    rows = [{"name": f"h{i}"} for i in range(120)]
    out = json.loads(R.shape(BY["opsgenie_list_heart_beats"], {"limit": 10, "offset": 100}, {"data": {"heartbeats": rows}}))
    assert out["count"] == 10 and out["items"][0]["name"] == "h100"
