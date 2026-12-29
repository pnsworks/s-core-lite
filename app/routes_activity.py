from urllib.parse import urlparse, parse_qs, unquote
from thong_bao import doan, van

S = None   # module server, gắn bằng bind
NOT_HANDLED = object()   # hàm nhóm trả giá trị này khi không có đường dẫn nào khớp


def bind(server_module):
    global S
    S = server_module


def get_1(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/ai-activity":      # -
        return self.send_json({"ai": S.ai_activity_snapshot()})
    if parsed.path == "/api/activity/latest":
        # Lightweight polling cursor; no payload scan or JSON filtering.
        with S.connect() as con:
            row = con.execute("SELECT COALESCE(MAX(id),0) AS latest_id, COALESCE(MAX(updated_at),'') AS latest_updated_at FROM activity").fetchone()
        return self.send_json({"latest_id": int(row["latest_id"]), "latest_updated_at": row["latest_updated_at"] or ""})
    if parsed.path == "/api/activity/updates":
        # Incremental changes include new rows and rows (such as PNS starts) updated in place.
        qs = parse_qs(parsed.query)
        try: after_id = max(0, int(qs.get("after_id", ["0"])[0]))
        except (TypeError, ValueError): after_id = 0
        after_updated_at = str(qs.get("after_updated_at", [""])[0])[:80]
        try: requested_limit = max(1, int(qs.get("limit", ["100"])[0]))
        except (TypeError, ValueError): requested_limit = 100
        limit = min(requested_limit, 500)
        include_technical = qs.get("include_technical", ["0"])[0] == "1"
        visibility = "" if include_technical else " AND compact_hidden=0"
        with S.connect() as con:
            new_count = int(con.execute("SELECT COUNT(*) FROM activity WHERE id > ?" + visibility, (after_id,)).fetchone()[0])
            new_rows = con.execute("SELECT * FROM activity WHERE id > ?" + visibility + " ORDER BY id DESC LIMIT ?",
                                   (after_id, limit + 1)).fetchall()
            changed_rows = []
            if after_updated_at:
                changed_rows = con.execute(
                    "SELECT * FROM activity WHERE id <= ? AND action='pns_flow' AND updated_at > ?" + visibility + " ORDER BY updated_at DESC,id DESC LIMIT ?",
                    (after_id, after_updated_at, limit + 1)).fetchall()
            latest = con.execute("SELECT COALESCE(MAX(id),0) AS latest_id, COALESCE(MAX(updated_at),'') AS latest_updated_at FROM activity").fetchone()
            current_total = None
            if changed_rows:
                current_total = int(con.execute(
                    "SELECT COUNT(*) FROM activity" + ("" if include_technical else " WHERE compact_hidden=0")).fetchone()[0])
        has_more = new_count > limit or len(changed_rows) > limit
        return self.send_json({
            "activity": [dict(r) for r in new_rows[:limit]],
            "updated_activity": [dict(r) for r in changed_rows[:limit]],
            "new_count": new_count,
            "total": current_total,
            "latest_id": int(latest["latest_id"]),
            "latest_updated_at": latest["latest_updated_at"] or "",
            "has_more": has_more,
        })
    if parsed.path == "/api/activity/count":
        qs = parse_qs(parsed.query)
        search = qs.get("q", [""])[0].strip()
        action = qs.get("action", [""])[0].strip()
        include_technical = qs.get("include_technical", ["0"])[0] == "1"
        where = " WHERE 1=1"; args = []
        if action:
            where += " AND action=?"; args.append(action)
        extra_sql, extra_args = S.activity_extra_where(qs)
        where += extra_sql; args.extend(extra_args)
        if not include_technical:
            where += " AND compact_hidden=0"
        with S.connect() as con:
            if search:
                s_sql, s_args = S.act_search_clause(con, search, where, args)
                where += s_sql; args = args + s_args
            total = con.execute("SELECT COUNT(*) FROM activity"+where, args).fetchone()[0]
        return self.send_json({"total": total})
    if parsed.path == "/api/activity":
        qs = parse_qs(parsed.query)
        search = qs.get("q", [""])[0].strip()
        action = qs.get("action", [""])[0].strip()
        exporting = qs.get("all", ["0"])[0] == "1"
        include_technical = qs.get("include_technical", ["0"])[0] == "1"
        try: offset = max(0, int(qs.get("offset", ["0"])[0]))
        except (TypeError, ValueError): offset = 0
        try: before_id = max(0, int(qs.get("before_id", ["0"])[0]))
        except (TypeError, ValueError): before_id = 0
        try: requested_limit = max(1, int(qs.get("limit", ["100"])[0]))
        except (TypeError, ValueError): requested_limit = 100
        limit = min(requested_limit, 100000 if exporting else 500)
        where = " WHERE 1=1"; args = []
        if action:
            where += " AND action=?"; args.append(action)
        extra_sql, extra_args = S.activity_extra_where(qs)
        where += extra_sql; args.extend(extra_args)
        # compact_hidden is maintained when records are written or updated; all history stays in SQLite.
        if not include_technical:
            where += " AND compact_hidden=0"
        with S.connect() as con:
            if search:
                s_sql, s_args = S.act_search_clause(con, search, where, args)
                where += s_sql; args = args + s_args
            if before_id:
                where += " AND id < ?"; args.append(before_id)
            total = con.execute("SELECT COUNT(*) FROM activity"+where, args).fetchone()[0]
            latest = con.execute("SELECT COALESCE(MAX(id),0) AS latest_id, COALESCE(MAX(updated_at),'') AS latest_updated_at FROM activity").fetchone()
            if before_id:
                sql = "SELECT * FROM activity"+where+" ORDER BY id DESC LIMIT ?"
                rows = con.execute(sql, args+[limit+1 if not exporting else limit]).fetchall()
            else:
                sql = "SELECT * FROM activity"+where+" ORDER BY id DESC LIMIT ? OFFSET ?"
                rows = con.execute(sql, args+[limit+1 if not exporting else limit, offset]).fetchall()
            has_more = False if exporting else len(rows) > limit
            if has_more: rows = rows[:limit]
            return self.send_json({"activity":[dict(r) for r in rows], "total":total,
                                   "offset":offset, "limit":limit, "has_more":has_more,
                                   "latest_id":int(latest["latest_id"]),
                                   "latest_updated_at":latest["latest_updated_at"] or "",
                                   "exported_all":exporting})
    return NOT_HANDLED
