"""Tìm kiếm tiếng Việt, lịch sử tìm kiếm, bộ lọc và dọn Nhật ký hoạt động (tách từ server.py)."""
from datetime import datetime, timedelta, timezone
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
import unicodedata
from functools import lru_cache
from thong_bao import cau, doan, van

S = None   # module server, gắn bằng bind() để đọc đường dẫn và hàm dùng chung đúng lúc chạy (kể cả khi bài thử ghi đè)


def bind(server_module):
    global S
    S = server_module


ACTIVITY_COMPACT_HIDDEN_SQL = """CASE
    WHEN action IN ('pns_flow','pns_history_imported','mcp_connected','mcp_disconnected') THEN 1
    ELSE 0 END"""


def activity_is_compact_hidden(action, metadata):
    return action in ("pns_flow", "pns_history_imported", "mcp_connected", "mcp_disconnected")


def activity_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


ACTIVITY_GROUPS = {
    "create": ("created", "duplicated", "imported", "skill_imported", "task_created"),
    "edit": ("updated", "skill_version_created", "skill_version_restored",
             "enabled", "disabled", "link_created", "link_deleted", "pinned", "unpinned", "task_claimed", "task_handoff",
             "task_updated", "task_moved", "task_answered", "task_reopened",
             "linked", "unlinked", "pin_locked", "pin_unlocked"),   # bốn loại cũ trước đây không thuộc nhóm nào
    "remove": ("archived", "unarchived", "trashed", "restored", "permanently_deleted", "task_trashed", "task_restored", "task_purged"),
    "backup": ("backup", "full_backup", "backup_deleted", "backup_renamed", "backup_settings", "workspace_restored", "system_backup"),
    "mcp": ("mcp_tool_called", "mcp_connected", "mcp_disconnected", "connection_test"),
    "pns": ("pns_flow", "pns_history_imported"),
    "system": ("initialized", "activity_settings", "activity_purged"),
}


def activity_extra_where(qs):
    """Optional filters from the activity page: group of actions and a 'since' timestamp."""
    sql, args = "", []
    group = qs.get("group", [""])[0].strip()
    if group in ACTIVITY_GROUPS:
        acts = ACTIVITY_GROUPS[group]
        sql += " AND action IN (" + ",".join("?" * len(acts)) + ")"; args.extend(acts)
    since = qs.get("since", [""])[0].strip()
    if since:
        sql += " AND datetime(created_at) >= datetime(?)"; args.append(since)
    until = qs.get("until", [""])[0].strip()
    if until:
        sql += " AND datetime(created_at) < datetime(?)"; args.append(until)
    return sql, args


_VI_NON_ALNUM = re.compile(r"[^a-z0-9]+")


_VI_TELEX_V = re.compile(r"aa|ee|oo")


_VI_TELEX_W = re.compile(r"aw|ow|uw")


_VI_TELEX_TONE = re.compile(r"^[a-z]{3,}[sfrxjz1-5]$")


@lru_cache(maxsize=30000)
def _vi_norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower().replace("đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " " + _VI_NON_ALNUM.sub(" ", s).strip() + " "


@lru_cache(maxsize=256)
def _vi_tokens(q):
    return tuple(t for t in _vi_norm(q).split(" ") if t)


@lru_cache(maxsize=30000)
def _vi_words(n):
    return frozenset(n.split())


@lru_cache(maxsize=30000)
def _vi_compact(n):
    return n.replace(" ", "")


@lru_cache(maxsize=30000)
def _vi_initials(n):
    return "".join(w[0] for w in n[:240].split()[:16])


def _vi_telex_tok(t):
    if len(t) < 3: return t
    s = _VI_TELEX_V.sub(lambda m: m.group(0)[0], t)
    s = _VI_TELEX_W.sub(lambda m: m.group(0)[0], s)
    s = s.replace("dd", "d")
    if _VI_TELEX_TONE.match(s): s = s[:-1]
    return s


@lru_cache(maxsize=256)
def _vi_telex(q):
    return tuple(_vi_telex_tok(t) for t in _vi_tokens(q))


def _vi_within(a, b, d):
    """Khoảng cách sửa chữ (đảo hai chữ cạnh nhau tính một lỗi) nhỏ hơn hoặc bằng d."""
    la, lb = len(a), len(b)
    if abs(la - lb) > d: return False
    p2 = None; p1 = list(range(lb + 1)); min_prev = 0
    for i in range(1, la + 1):
        c = [i] + [0] * lb; lo = i
        for j in range(1, lb + 1):
            v = min(p1[j] + 1, c[j - 1] + 1, p1[j - 1] + (0 if a[i - 1] == b[j - 1] else 1))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                v = min(v, p2[j - 2] + 1)
            c[j] = v
            if v < lo: lo = v
        if min(lo, min_prev) > d: return False
        p2, p1, min_prev = p1, c, lo
    return p1[lb] <= d


def _vi_fuzzy_word(words, t, last):
    d = 0 if len(t) < 4 else (1 if len(t) < 7 else 2)
    if not d: return False
    for w in words:
        near = w[:1] == t[:1] or w[1:2] == t[1:2] or w[-1:] == t[-1:]
        if near and abs(len(w) - len(t)) <= d and _vi_within(w, t, d): return True
        if last and len(w) > len(t) and (w[:1] == t[:1] or w[1:2] == t[1:2]) and _vi_within(w[:len(t)], t, d): return True
    return False


def _vi_match(text, query, mode):
    """Các bậc tìm: 0 cụm liền nhau; 1 đủ các từ; 2 dính/tách chữ; 3 Telex/VNI chưa bỏ dấu; 4 viết tắt;
    5 chịu gõ sai; 6 từ khóa từ 3 từ trở lên được thiếu một từ."""
    toks = _vi_tokens(query)
    if not toks: return 1
    n = _vi_norm(text)
    if mode == 0: return 1 if " ".join(toks) in n else 0
    if mode == 1: return 1 if all(t in n for t in toks) else 0
    if mode == 2:
        qc = "".join(toks)
        return 1 if len(qc) >= 3 and qc in _vi_compact(n) else 0
    if mode == 3:
        tt = _vi_telex(query)
        return 1 if tt != toks and all(t in n for t in tt) else 0
    if mode == 4:
        qc = "".join(toks)
        return 1 if len(toks) == 1 and 2 <= len(qc) <= 8 and qc in _vi_initials(n) else 0
    words = _vi_words(n); last = len(toks) - 1
    ok = [(t in n) or _vi_fuzzy_word(words, t, i == last) for i, t in enumerate(toks)]
    if mode == 5: return 1 if all(ok) else 0
    return 1 if len(toks) >= 3 and sum(ok) >= len(toks) - 1 else 0


_ACT_TEXT = "COALESCE(item_name,'')||' '||COALESCE(detail,'')||' '||COALESCE(action,'')||' '||COALESCE(metadata_json,'')||' '||COALESCE(correlation_id,'')"


_ACT_MATCH = "vi_match(" + _ACT_TEXT + ", ?, ?)=1"


def act_search_clause(con, search, where_base, args_base):
    """Trả về (đoạn SQL, tham số) để lọc Nhật ký hoạt động theo từ khóa: thử từng bậc 0 đến 5, bậc nào có kết quả thì dùng, không có thì bậc 6."""
    if not _vi_tokens(search):
        return (" AND (item_name LIKE ? OR detail LIKE ? OR action LIKE ? OR metadata_json LIKE ? OR correlation_id LIKE ?)", ["%" + search + "%"] * 5)
    mode = 6
    for m in range(6):
        if con.execute("SELECT 1 FROM activity" + where_base + " AND " + _ACT_MATCH + " LIMIT 1", list(args_base) + [search, m]).fetchone():
            mode = m; break
    return (" AND " + _ACT_MATCH, [search, mode])


# ---- Lịch sử tìm kiếm (bảng search_history, không giới hạn số dòng, không ghi vào Nhật ký hoạt động) ----

def sh_ensure(con):
    con.execute("CREATE TABLE IF NOT EXISTS search_history (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, box TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)")


def sh_rows(con, limit=100, before_id=0):
    """Một trang lịch sử, mới nhất trước. before_id: chỉ lấy các dòng cũ hơn id đó (đọc tiếp trang sau)."""
    sh_ensure(con)
    limit = max(1, min(int(limit), 1000)); before_id = max(0, int(before_id))
    total = con.execute("SELECT COUNT(*) FROM search_history").fetchone()[0]
    if before_id:
        rows = con.execute("SELECT id, text, box, created_at FROM search_history WHERE id < ? ORDER BY id DESC LIMIT ?", (before_id, limit + 1)).fetchall()
    else:
        rows = con.execute("SELECT id, text, box, created_at FROM search_history ORDER BY id DESC LIMIT ?", (limit + 1,)).fetchall()
    has_more = len(rows) > limit
    return {"items": [{"id": r[0], "text": r[1], "box": r[2], "created_at": r[3]} for r in rows[:limit]], "total": total, "has_more": has_more}


def sh_add(con, text, box):
    """Ghi một lần tìm. Mỗi dòng gắn với ô đã tìm: cùng chữ ở ô khác vẫn là một dòng riêng.
    - Cùng ô, cùng chữ (không phân biệt dấu, hoa thường, dấu câu): không nhân đôi; dòng đó được đưa lên đầu và cập nhật giờ.
    - Cùng ô, chữ ngắn hơn dòng mới nhất và dòng đó mới ghi trong 60 giây: đang gõ lùi, bỏ qua.
    - Cùng ô, dòng cũ là phần đầu của chữ mới và mới ghi trong 120 giây: đang gõ dở, gộp (xóa dòng cũ)."""
    text = " ".join(str(text or "").split())[:200]; box = str(box or "").strip()[:40]
    nv = _vi_norm(text).strip()
    if len(nv) < 2: return False
    sh_ensure(con)
    con.create_function("vi_key", 1, lambda s: _vi_norm(s).strip(), deterministic=True)
    now = datetime.now(timezone.utc)
    cut_back = (now - timedelta(seconds=60)).isoformat(timespec="milliseconds")
    cut_prefix = (now - timedelta(seconds=120)).isoformat(timespec="milliseconds")
    last = con.execute("SELECT text, box, created_at FROM search_history ORDER BY id DESC LIMIT 1").fetchone()
    if last and last[1] == box:
        nl = _vi_norm(last[0]).strip()
        if nl == nv:
            con.execute("UPDATE search_history SET text=?, created_at=? WHERE id=(SELECT id FROM search_history ORDER BY id DESC LIMIT 1)", (text, now.isoformat(timespec="milliseconds")))
            return True
        if nl.startswith(nv) and last[2] >= cut_back: return False
    con.execute("DELETE FROM search_history WHERE box=? AND vi_key(text)=?", (box, nv))
    for r in con.execute("SELECT id, text FROM search_history WHERE box=? AND created_at>=? ORDER BY id DESC LIMIT 50", (box, cut_prefix)).fetchall():
        ns = _vi_norm(r[1]).strip()
        if ns and nv.startswith(ns):
            con.execute("DELETE FROM search_history WHERE id=?", (r[0],))
    con.execute("INSERT INTO search_history (text, box, created_at) VALUES (?,?,?)", (text, box, now.isoformat(timespec="milliseconds")))
    return True


def sh_delete(con, sid):
    sh_ensure(con); con.execute("DELETE FROM search_history WHERE id=?", (int(sid),))


def sh_clear(con):
    sh_ensure(con); con.execute("DELETE FROM search_history")


def sh_apply(con, data):
    """Xử lý một yêu cầu ghi: add, delete, clear. Trả về danh sách mới."""
    action = str(data.get("action") or "add")
    if action == "add": sh_add(con, data.get("text"), data.get("box"))
    elif action == "delete": sh_delete(con, data.get("id"))
    elif action == "clear": sh_clear(con)
    else: raise ValueError(cau("activity_core.hanh_dong_khong_hop_le"))
    return sh_rows(con)


ACTIVITY_DEFAULT_TECH_DAYS = 30


ACTIVITY_DEFAULT_KEEP_DAYS = 90


ACTIVITY_MAX_DAYS = 3650


_ACTIVITY_LOCK = threading.Lock()


def _days_or(value, default):
    return value if (isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= ACTIVITY_MAX_DAYS) else default


def activity_settings():
    try: data = json.loads(S.ACTIVITY_SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError): data = {}
    if not isinstance(data, dict): data = {}
    last = data.get("last_purge"); last = last if isinstance(last, str) else ""
    return {"tech_days": _days_or(data.get("tech_days"), ACTIVITY_DEFAULT_TECH_DAYS),
            "important_days": _days_or(data.get("important_days"), ACTIVITY_DEFAULT_KEEP_DAYS), "last_purge": last}


def _parse_days(raw, label):
    try: days = int(raw)
    except (TypeError, ValueError): raise ValueError(label + doan("activity_core.phai_la_so_nguyen_tu_1") % ACTIVITY_MAX_DAYS)
    if isinstance(raw, bool) or str(raw).strip() != str(days) or not 1 <= days <= ACTIVITY_MAX_DAYS:
        raise ValueError(label + doan("activity_core.phai_la_so_nguyen_tu_1") % ACTIVITY_MAX_DAYS)
    return days


def save_activity_settings(data):
    cur = activity_settings()
    tech = _parse_days(data.get("tech_days", cur["tech_days"]), van("activity_core.so_ngay_giu_dong_ky_thuat"))
    keep = _parse_days(data.get("important_days", cur["important_days"]), van("activity_core.so_ngay_giu_nhat_ky_quan"))
    # the next time the app is opened the cleanup runs with the new numbers
    S._write_json_atomic(S.ACTIVITY_SETTINGS, {"tech_days": tech, "important_days": keep, "last_purge": ""})
    with S.connect() as con: S.log(con, "activity_settings", None, van("activity_core.nhat_ky"), van("activity_core.giu_dong_ky_thuat_ngay_giu") % (tech, keep))
    return activity_status()


def _cutoff(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


def purge_activity(cfg=None):
    """Delete rows older than the chosen number of days. Returns the number of rows deleted per kind."""
    cfg = cfg or activity_settings()
    with S.connect() as con:
        merged = S.merge_version_activity(con)
        tech = con.execute("DELETE FROM activity WHERE compact_hidden=1 AND datetime(created_at) < ?", (_cutoff(cfg["tech_days"]),)).rowcount
        keep = con.execute("DELETE FROM activity WHERE compact_hidden=0 AND datetime(created_at) < ?", (_cutoff(cfg["important_days"]),)).rowcount
        con.execute("DELETE FROM flow_activity_events WHERE activity_id NOT IN (SELECT id FROM activity)")
        if tech or keep:
            S.log(con, "activity_purged", None, van("activity_core.nhat_ky"), van("activity_core.da_don_dong_ky_thuat_cu") % (tech, cfg["tech_days"], keep, cfg["important_days"]))
        con.commit()
    if tech + keep >= 500:
        try:                                    # give the freed space back to the disk; skipped quietly if the database is busy
            vc = sqlite3.connect(S.DB, timeout=3, isolation_level=None); vc.execute("VACUUM"); vc.close()
        except Exception: pass
    return {"technical": tech, "important": keep, "merged": merged}


def activity_maintenance(force=False):
    """At most once every 20 hours (or at once when the numbers were just changed)."""
    if not _ACTIVITY_LOCK.acquire(blocking=False): return {"result": "busy"}
    try:
        cfg = activity_settings()
        if cfg["last_purge"] and not force:
            try:
                last = datetime.fromisoformat(cfg["last_purge"])
                if last.tzinfo is None: last = last.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) - last < timedelta(hours=20): return {"result": "recent"}
            except ValueError: pass
        res = purge_activity(cfg)
        S._write_json_atomic(S.ACTIVITY_SETTINGS, {"tech_days": cfg["tech_days"], "important_days": cfg["important_days"],
                                               "last_purge": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        return dict(res, result="done")
    except Exception as exc:
        return {"result": "error", "error": type(exc).__name__}
    finally:
        _ACTIVITY_LOCK.release()


def activity_status():
    cfg = activity_settings()
    with S.connect() as con:
        rows = {r["compact_hidden"]: r for r in con.execute("SELECT compact_hidden, COUNT(*) AS n, MIN(created_at) AS oldest FROM activity GROUP BY compact_hidden").fetchall()}
    t, i = rows.get(1), rows.get(0)
    return dict(cfg, technical_count=t["n"] if t else 0, technical_oldest=(t["oldest"] if t else None),
                important_count=i["n"] if i else 0, important_oldest=(i["oldest"] if i else None))


EXPORTS = {n: globals()[n] for n in (
    'ACTIVITY_COMPACT_HIDDEN_SQL',
    'ACTIVITY_DEFAULT_KEEP_DAYS',
    'ACTIVITY_DEFAULT_TECH_DAYS',
    'ACTIVITY_GROUPS',
    'ACTIVITY_MAX_DAYS',
    '_ACTIVITY_LOCK',
    '_ACT_MATCH',
    '_ACT_TEXT',
    '_VI_NON_ALNUM',
    '_VI_TELEX_TONE',
    '_VI_TELEX_V',
    '_VI_TELEX_W',
    '_cutoff',
    '_days_or',
    '_parse_days',
    '_vi_compact',
    '_vi_fuzzy_word',
    '_vi_initials',
    '_vi_match',
    '_vi_norm',
    '_vi_telex',
    '_vi_telex_tok',
    '_vi_tokens',
    '_vi_within',
    '_vi_words',
    'act_search_clause',
    'activity_extra_where',
    'activity_is_compact_hidden',
    'activity_maintenance',
    'activity_now',
    'activity_settings',
    'activity_status',
    'purge_activity',
    'save_activity_settings',
    'sh_add',
    'sh_apply',
    'sh_clear',
    'sh_delete',
    'sh_ensure',
    'sh_rows',
)}
