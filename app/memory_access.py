"""Lịch sử cấp dữ liệu Bộ nhớ AI. Chỉ lưu định danh và mã băm tại lúc trả."""
import hashlib
import json
import logging
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

import item_core

_PAGE_SIZE = 50
_AI_NAMES = {name.casefold(): name for name in item_core.AI_CANONICAL_NAMES.values()}
_GROK_ALIASES = ("grok", "grok build", "grok-build", "grok_build", "grokbuild")
_AI_NAMES.update(dict.fromkeys(_GROK_ALIASES, "Grok Build"))


def resolve_ai_name(raw):
    return _AI_NAMES.get(" ".join(str(raw or "").casefold().split()), "")


def display_actor(actor):
    # A stored Cursor attribution is ambiguous. Never infer another AI from it.
    return resolve_ai_name(actor) or actor


def ensure_tables(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS memory_access (
            id INTEGER PRIMARY KEY,
            at TEXT NOT NULL,
            actor TEXT NOT NULL,
            identity TEXT NOT NULL,
            channel TEXT NOT NULL,
            kind TEXT NOT NULL,
            outcome TEXT NOT NULL,
            item_count INTEGER NOT NULL,
            items TEXT NOT NULL,
            cv TEXT NOT NULL,
            session TEXT NOT NULL
        )
    """)
    con.execute("CREATE INDEX IF NOT EXISTS memory_access_at ON memory_access(at, id)")
    con.execute("CREATE INDEX IF NOT EXISTS memory_access_actor_at ON memory_access(actor, at, id)")


def is_admin(handler, server):
    """Dùng phiên giao diện S Core hiện có, cấp tự động khi mở trang cục bộ."""
    if (item_core.has_ai_auth_signal(handler.headers)
            or handler.headers.get('X-SCM-AI-Name')
            or handler.headers.get('X-SCM-Memory-Channel')):
        return False
    cookies = handler.headers.get("Cookie", "")
    if server.is_local(handler):
        return bool(server.verify_ui_session_cookie(cookies))
    return False


def request_identity(handler, server, query_ai=""):
    headers = handler.headers
    channel = {"mcp": "MCP"}.get(
        headers.get("X-SCM-Memory-Channel", "").strip().lower().replace(" ", "-"), "API"
    )
    if item_core.has_ai_auth_signal(headers):
        actor = server.resolve_author_from_request(headers)
        return (actor, "authenticated", channel) if actor in _AI_NAMES.values() else ("", "unknown", channel)
    declared = headers.get("X-SCM-AI-Name", "").strip()
    actor = resolve_ai_name(declared or query_ai)
    if actor:
        return actor, "declared", channel
    if is_admin(handler, server):
        return None
    return "", "unknown", channel


def entry_digest(entry):
    fields = ("id", "type", "project", "visibility", "updated_at", "content")
    raw = json.dumps([entry.get(key, "") for key in fields], ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def recall_items(entries):
    return [
        {"id": entry["id"], "type": entry["type"], "project": entry["project"],
         "visibility": entry["visibility"], "sha256": entry_digest(entry), "version": entry["updated_at"]}
        for entry in entries
    ]


def _is_test_request(handler):
    headers = getattr(handler, "headers", None) or {}
    if str(headers.get("X-SCM-Test", "")).strip().lower() in ("1", "true", "yes"):
        return True
    path = str(getattr(handler, "path", "") or "")
    if "?" in path:
        from urllib.parse import parse_qs
        qs = parse_qs(path.split("?", 1)[1])
        if (qs.get("test", [""])[0] or "").strip().lower() in ("1", "true", "yes"):
            return True
    return False


def record(handler, server, identity, kind, outcome, items):
    """Ghi danh tính đã kiểm tra sau khi máy chủ gửi phản hồi HTTP."""
    if identity is None or _is_test_request(handler):
        return
    actor, confidence, channel = identity
    try:
        cv = handler.headers.get("X-SCM-CV", "").strip().upper()
        cv = cv if re.fullmatch(r"CV-[1-9][0-9]{0,8}", cv) else ""
        session = handler.headers.get("X-SCM-Session", "").strip().lower()
        session = session if re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", session) else ""
        at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        with closing(server.connect()) as con, con:
            con.execute(
                "INSERT INTO memory_access(at,actor,identity,channel,kind,outcome,item_count,items,cv,session)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (at, actor, confidence, channel, kind, outcome, len(items),
                 json.dumps(items, ensure_ascii=False), cv, session),
            )
    except (OSError, sqlite3.Error):
        logging.getLogger(__name__).warning("Không ghi được lịch sử truy cập Bộ nhớ AI")


def _date_filter(value, timezone_minutes):
    if not value:
        return None
    local = timezone(timedelta(minutes=max(-840, min(840, timezone_minutes))))
    return datetime.combine(date.fromisoformat(value), datetime.min.time(), tzinfo=local).astimezone(timezone.utc)


def list_access(con, *, actor=None, date_from="", date_to="", timezone_minutes=0, page=1, query="", entry_type="", visibility=""):
    # Apply the same name before grouping, filtering and pagination.
    con.create_function("lite_actor", 1, display_actor, deterministic=True)
    if actor is not None:
        actor = display_actor(actor)
    clauses, params = [], []
    start = _date_filter(date_from, timezone_minutes)
    end = _date_filter(date_to, timezone_minutes)
    if start:
        clauses.append("at >= ?")
        params.append(start.isoformat(timespec="microseconds"))
    if end:
        clauses.append("at < ?")
        params.append((end + timedelta(days=1)).isoformat(timespec="microseconds"))
    if start and end and end < start:
        raise ValueError("invalid dates")
    if query:
        clauses.append("instr(lower(lite_actor(actor) || ' ' || channel || ' ' || cv), lower(?)) > 0")
        params.append(display_actor(query) if query.casefold() in _GROK_ALIASES[1:] else query)
    item_filters = []
    if entry_type:
        item_filters.append("json_extract(item.value, '$.type') = ?")
        params.append(entry_type)
    if visibility:
        item_filters.append("json_extract(item.value, '$.visibility') = ?")
        params.append(visibility)
    if item_filters:
        clauses.append(
            "kind = 'recall' AND EXISTS ("
            "SELECT 1 FROM json_each(memory_access.items) AS item "
            "WHERE " + " AND ".join(item_filters) + ")"
        )
    stats_where = " WHERE " + " AND ".join(clauses) if clauses else ""
    # Thống kê theo các bộ lọc hiện tại trước khi áp dụng lựa chọn AI.
    stats = [
        dict(row) for row in con.execute(
            "SELECT lite_actor(actor) AS actor, COUNT(*) AS total, MAX(at) AS last_at FROM memory_access"
            + stats_where + " GROUP BY lite_actor(actor) ORDER BY 1 COLLATE NOCASE", params
        )
    ]
    selected = next((stat for stat in stats if stat["actor"] == actor), {})
    total = sum(stat["total"] for stat in stats) if actor is None else selected.get("total", 0)
    last_at = max((stat["last_at"] for stat in stats), default="") if actor is None else selected.get("last_at", "")
    if actor is not None:
        clauses.append("lite_actor(actor) = ?")
        params.append(actor)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    page = min(max(1, page), max(1, (total + _PAGE_SIZE - 1) // _PAGE_SIZE))
    events = [
        dict(row) for row in con.execute(
            "SELECT id,at,lite_actor(actor) AS actor,identity,channel,kind,outcome,item_count,cv,session FROM memory_access"
            + where + " ORDER BY at DESC,id DESC LIMIT ? OFFSET ?",
            [*params, _PAGE_SIZE, (page - 1) * _PAGE_SIZE],
        )
    ]
    return {"events": events, "stats": stats, "total": total, "last_at": last_at,
            "page": page, "page_size": _PAGE_SIZE}


def get_access(con, event_id):
    row = con.execute("SELECT * FROM memory_access WHERE id=?", (event_id,)).fetchone()
    if not row:
        return None
    event = dict(row)
    event["actor"] = display_actor(event["actor"])
    event["items"] = json.loads(event["items"])
    return event
