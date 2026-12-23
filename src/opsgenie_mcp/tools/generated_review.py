"""Review decisions applied on top of the generated operation table (see generated_ops.py).

Reads that return free-form text (policies, saved searches, heartbeat descriptions, maintenance), recipient names
that can be e-mail addresses (escalations, schedules, rotations, overrides) or that confirm whether an e-mail
address exists (user-path tools) are restricted_read and stay unregistered. List tools page locally (limit/offset).
"""
import json
import re

DEMOTE = frozenset((
    "opsgenie_list_saved_searches", "opsgenie_get_saved_search",
    "opsgenie_list_alert_policies", "opsgenie_get_alert_policy", "opsgenie_list_alert_policies_e61687",
    "opsgenie_list_notification_policies", "opsgenie_get_policy",
    "opsgenie_list_heart_beats", "opsgenie_get_heartbeat",
    "opsgenie_list_maintenance", "opsgenie_get_maintenance",
    "opsgenie_list_escalations", "opsgenie_get_escalation",
    "opsgenie_list_schedules", "opsgenie_get_schedule",
    "opsgenie_list_schedule_rotations", "opsgenie_get_schedule_rotation",
    "opsgenie_list_schedule_override", "opsgenie_get_schedule_override",
    "opsgenie_list_user_teams", "opsgenie_list_user_escalations", "opsgenie_list_user_schedules",
))
# Search and sort parameters that could reveal withheld values (user names are e-mail addresses).
NO_PROBE = {"opsgenie_list_users": {"query", "sort_field", "order"}, "opsgenie_list_incidents": {"sort", "order"},
            "opsgenie_list_integration_actions": {"limit", "offset"}}
MAX_ITEMS = 50
_PARAMS = {
    "limit": "Rows to return from a list (1-50, default 50); handled locally",
    "offset": "Rows of a list to skip (0 or more); use the offset named in a truncated reply to get the next page",
}


def _local(py, desc):
    return {"py": py, "wire": py, "loc": "local", "req": False, "type": "integer", "item": None, "enum": None,
            "csv": False, "desc": desc, "local": True}


SECRET_SUMMARY = {
    "opsgenie_get_integration": "Returns a password / secret in plain text: the integration with its full settings, which can hold API keys, "
                                "passwords and tokens. Get Integration with given id.",
    "opsgenie_create_integration": "Returns a password / secret in plain text: the new integration with its settings, including its API key. "
                                   "Creates a new integration.",
}


ADD_ATTACHMENT = {
    "name": "opsgenie_add_attachment", "method": "POST", "path": "/v2/alerts/{identifier}/attachments", "cls": "write",
    "summary": "Add Alert Attachment. Attaches a file to the alert. Body fields: file (the file content as text, required), "
               "file_name (name shown in Opsgenie), user, index_file (index the file for search). The attachment can be removed again",
    "params": [
        {"py": "identifier", "wire": "identifier", "loc": "path", "req": True, "type": "string", "item": None, "enum": None,
         "csv": False, "desc": "Identifier of the alert: id, tiny id or alias"},
        {"py": "alert_identifier_type", "wire": "alertIdentifierType", "loc": "query", "req": False, "type": "string",
         "item": None, "enum": ["id", "alias", "tiny"], "csv": False, "desc": "Type of the identifier (default id)"}],
    "body": {"kind": "multipart", "req": True, "desc": "Fields: file (text content, required), file_name, user, index_file", "ct": "multipart/form-data"},
    "oid": "addAttachment",
}


def apply(ops):
    if not any(o["name"] == ADD_ATTACHMENT["name"] for o in ops):
        ops.append(ADD_ATTACHMENT)
    for op in ops:
        if op["name"] in SECRET_SUMMARY:
            op["summary"] = SECRET_SUMMARY[op["name"]]
        if op["name"] in DEMOTE and op["cls"] == "read":
            op["cls"] = "restricted_read"
        if op["cls"] not in ("read", "restricted_read"):
            continue
        if op["name"] in NO_PROBE:
            op["params"] = [p for p in op["params"] if p["py"] not in NO_PROBE[op["name"]]]
        if op["name"] == "opsgenie_list_integration_actions":
            continue  # several lists in one reply: not pageable locally
        if op["name"].startswith("opsgenie_list_") and not {p["py"] for p in op["params"]} & set(_PARAMS):
            op["params"] = op["params"] + [_local(k, v) for k, v in _PARAMS.items()]
            op["summary"] = (op["summary"] or op["name"]) + " Pages locally: limit 1-50, offset."


async def guard(op, kw, client):
    """Refuse out-of-range paging values before any vendor request."""
    from .generated import error_envelope

    if op["name"] == "opsgenie_list_incidents" and "owner" in str(kw.get("query") or "").lower():
        return error_envelope("invalid_argument", "query cannot filter on owner")
    for p in op["params"]:
        v = kw.get(p["py"])
        if v is None or p["py"] not in _PARAMS or not p.get("local"):
            continue
        lo, hi = (1, MAX_ITEMS) if p["py"] == "limit" else (0, None)
        if not isinstance(v, int) or v < lo or (hi is not None and v > hi):
            return error_envelope("invalid_argument", f"{p['py']} must be {lo}..{hi}" if hi else f"{p['py']} must be {lo} or more")
    return None


def _find_list(data):
    """(container, key) of the list to page: the reply itself or its 'data' list."""
    if isinstance(data, list):
        return None, None
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        return data, "data"
    inner = data.get("data") if isinstance(data, dict) else None
    if isinstance(inner, dict):
        lists = [k for k, v in inner.items() if isinstance(v, list)]
        if len(lists) == 1:
            return inner, lists[0]
    return None, None


def shape(op, kw, data):
    """Page list replies and say how to get the next page; stops oversize replies from being cut mid-JSON."""
    from . import generated as g

    local = {p["py"] for p in op["params"] if p.get("local")}
    paged = {"limit", "offset"} <= local
    box, key = _find_list(data)
    rows = data if isinstance(data, list) else (box[key] if box else None)
    if rows is not None and paged:
        size = min(max(int(kw.get("limit") or MAX_ITEMS), 1), MAX_ITEMS)
        skip = max(int(kw.get("offset") or 0), 0)
        rows = rows[skip:]
        n = min(size, len(rows))
        while True:
            out = {"items": g.slim(rows[:n]), "count": n}
            if box:
                out |= {k: g.slim(v) for k, v in box.items() if k != key and k != "paging"}
            text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
            if len(text) <= g.MAX_CHARS or n <= 1:
                break
            n = max(n // 2, 1)
        if n < len(rows):
            out["truncated"] = True
            out["next"] = f"{len(rows) - n} more rows remain: call again with offset={skip + n} (and the same limit)."
            return json.dumps(out, ensure_ascii=False, separators=(",", ":"))
        return text
    text = g.render(data)
    try:
        parsed = json.loads(text)
    except ValueError:
        return None
    if isinstance(parsed, dict) and parsed.get("truncated") is True and "partial" in parsed:
        parsed["next"] = "The reply was too large and is cut. This tool cannot page; use a more specific identifier or a tool that returns less."
        return json.dumps(parsed, ensure_ascii=False)
    if '"_truncated"' in text:  # a nested list was cut by slim()
        hint = "Some lists in this reply were cut (see _truncated); this tool cannot page them, use a more specific request."
        if isinstance(parsed, list):
            parsed = {"items": parsed}
        parsed["truncated"] = True
        parsed["next"] = hint
        return json.dumps(parsed, ensure_ascii=False, separators=(",", ":"))
    return None

