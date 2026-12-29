"""Lõi quản lý Bộ nhớ cá nhân cho mọi AI (P1).

Kiến trúc File-First:
- Nguồn gốc (Source of Truth): <workspace_root>/memory/entries/<id>.md
- Chỉ mục tìm kiếm: bảng `memory_entries` trong s_core.db (dựng lại được 100% từ thư mục tệp).
- Tuyệt đối không dùng memory.db hay chats.db của công cụ khác.
- AI chỉ được gọi `recall` và `propose` (mặc định status='de_xuat', visibility='rieng').
- Duyệt/sửa/bỏ và bật cờ cho phép đọc ký ức `rieng` chỉ thực hiện từ giao diện của Chủ sở hữu.
"""
import json
import math
import os
import re
import secrets
import sqlite3
import tempfile
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

import memory_numbers as gn
from functools import wraps

import ai_start_api as _ai_start

VALID_TYPES = ("so_thich", "su_kien", "quyet_dinh", "moi_quan_he")
VALID_VISIBILITY = ("chung", "rieng")
VALID_STATUS = ("de_xuat", "chinh_thuc", "luu_tru", "da_bo")

# bỏ mức ưu tiên chọn tay. Xếp hạng = độ khớp × hệ số dùng × độ mới (docs/thiet-ke-bo-nho-tu-tinh-uu-tien-cv962.md)
USE_WEIGHT_STEP = 0.25   # mỗi lần nhân đôi lượt dùng cộng 0,25 vào hệ số
USE_WEIGHT_CAP = 2.0     # trần hệ số dùng
NEW_BOOST = 1.3          # nhân thêm cho ký ức mới
NEW_BOOST_DAYS = 14      # số ngày đầu kể từ ngày tạo
# (half_life_days, floor) theo loại ký ức: sở thích/quyết định/mối quan hệ phai chậm, sự kiện phai nhanh
DECAY_BY_TYPE = {
    "so_thich": (180.0, 0.50),
    "quyet_dinh": (180.0, 0.50),
    "moi_quan_he": (180.0, 0.50),
    "su_kien": (30.0, 0.25),
}

ALLOW_PRIVATE_KEY = "memory_allow_private_recall"
ENTRIES_REL_DIR = ("memory", "entries")
RECALL_DEFAULT_LIMIT = 6
RECALL_MAX_LIMIT = 20
RECALL_MAX_CHARS = 1800   # ~500 token tiếng Việt trộn Markdown, luôn cắt theo nguyên mẩu
MAX_CONTENT_CHARS = 1200
MAX_PENDING_PROPOSALS = 30

ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{2,80}$")
TOKEN_RE = re.compile(r"[a-z0-9]+")
RAW_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
STOPWORDS_RECALL = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "that", "the", "to", "with",
    "bị", "các", "cho", "của", "cũng", "đã", "để", "đến", "đi", "đó",
    "được", "gì", "hay", "hoặc", "khi", "không", "là", "lại", "mà",
    "một", "này", "nên", "như", "những", "nó", "ở", "ra", "rất", "rồi",
    "sẽ", "ta", "thì", "tới", "trong", "và", "vào", "về", "với",
})

# Mẫu phát hiện bí mật (mật khẩu, token, khóa API, private key, JWT, Telegram token, số thẻ/tài khoản)
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:sk|pk)_(?:live|test)_[A-Za-z0-9]{12,}\b"),
    re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{15,}\b"),
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}\b", re.I),
    re.compile(r"(?:password|passwd|mat\s*khau|mật\s*khẩu|api[_\s-]?key|secret[_\s-]?key|access[_\s-]?token|bot[_\s-]?token|cookie|session[_\s-]?id|ma\s*pin|mã\s*pin)\s*[:=]\s*\S{4,}", re.I),
    re.compile(r"(?:cccd|cmnd|so\s*tai\s*khoan|số\s*tài\s*khoản|stk)\s*[:=]\s*[0-9\-\s]{8,}", re.I),
    re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
)


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_iso(val):
    s = str(val or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z") or s.endswith("z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def fold_vi(text):
    s = unicodedata.normalize("NFD", str(text or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").casefold()


def tokenize(text):
    return TOKEN_RE.findall(fold_vi(text))


def recall_keywords(q):
    """Tách từ khóa cho recall: lọc từ đệm trên dạng có dấu (trước khi bỏ dấu) và bỏ từ quá ngắn (< 2 ký tự)."""
    q_nfc = unicodedata.normalize("NFC", str(q or "")).casefold()
    raw_words = RAW_WORD_RE.findall(q_nfc)
    if not raw_words:
        return []
    kept = []
    for w in raw_words:
        if w in STOPWORDS_RECALL:
            continue
        for tok in tokenize(w):
            if len(tok) >= 2:
                kept.append(tok)
    return kept if kept else tokenize(q_nfc)


def detect_secret(text):
    """Trả về chuỗi mô tả lý do nếu phát hiện nội dung giống bí mật/token/mật khẩu; None nếu sạch."""
    s = str(text or "")
    for pat in SECRET_PATTERNS:
        if pat.search(s):
            return "Nội dung có dấu hiệu chứa khóa, token, mật khẩu hoặc số thẻ — bị chặn theo quy tắc bảo mật."
    return None


def _check_secrets_in_fields(content, project="", tags=None, links=None):
    for val in (content, project, *(tags or []), *(links or [])):
        sec_err = detect_secret(val)
        if sec_err:
            raise ValueError(sec_err)


def _normalize_for_dup(text):
    return " ".join(tokenize(text))


def _is_similar_content(norm_a, toks_a, content_b):
    norm_b = _normalize_for_dup(content_b)
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    toks_b = set(norm_b.split())
    if not toks_a or not toks_b:
        return False
    jaccard = len(toks_a & toks_b) / len(toks_a | toks_b)
    return jaccard >= 0.82 and SequenceMatcher(None, norm_a, norm_b).ratio() >= 0.92


_NUMBERED_ENTRIES = """
    SELECT e.*, 'GN-' || n.number AS short_id
    FROM memory_entries e JOIN memory_numbers n ON n.entry_id=e.id
"""


def _short_query(q):
    value = str(q or "").strip().upper()
    return value if re.fullmatch(r"GN-[0-9]+", value) else ""


def ensure_tables(con):
    """Tạo bảng chỉ mục `memory_entries` trong s_core.db (không đụng bảng khác)."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS memory_entries (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL DEFAULT 'so_thich',
            visibility TEXT NOT NULL DEFAULT 'rieng',
            status TEXT NOT NULL DEFAULT 'de_xuat',
            importance INTEGER NOT NULL DEFAULT 3,
            project TEXT NOT NULL DEFAULT '',
            tags_json TEXT NOT NULL DEFAULT '[]',
            links_json TEXT NOT NULL DEFAULT '[]',
            source_ai TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_used TEXT NOT NULL DEFAULT '',
            use_count INTEGER NOT NULL DEFAULT 0,
            content TEXT NOT NULL,
            content_fold TEXT NOT NULL DEFAULT '',
            file_path TEXT NOT NULL DEFAULT ''
        )
    """)
    cols = {r[1] for r in con.execute("PRAGMA table_info(memory_entries)").fetchall()}
    if "use_count" not in cols:
        con.execute("ALTER TABLE memory_entries ADD COLUMN use_count INTEGER NOT NULL DEFAULT 0")
    con.execute("CREATE INDEX IF NOT EXISTS idx_memory_status_vis ON memory_entries(status, visibility)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_entries(type)")
    con.execute("""CREATE TABLE IF NOT EXISTS memory_numbers (
        number INTEGER PRIMARY KEY AUTOINCREMENT, entry_id TEXT NOT NULL UNIQUE
    )""")
    con.commit()


def _entries_dir(workspace_root, create=False):
    ws = Path(workspace_root)
    ws_res = ws.resolve()
    mem_dir = ws / ENTRIES_REL_DIR[0]
    if mem_dir.is_symlink():
        raise ValueError("Thư mục memory/ không được là symlink")
    ent_dir = mem_dir / ENTRIES_REL_DIR[1]
    if ent_dir.is_symlink():
        raise ValueError("Thư mục memory/entries/ không được là symlink")
    if create:
        ent_dir.mkdir(parents=True, exist_ok=True)
    if ent_dir.exists() and ent_dir.resolve().parent != (ws_res / ENTRIES_REL_DIR[0]):
        raise ValueError("Đường dẫn memory/entries/ nằm ngoài workspace_root")
    return ent_dir


def _clean_list(raw):
    if isinstance(raw, str):
        raw = [x.strip() for x in raw.split(",") if x.strip()]
    if not isinstance(raw, list):
        return []
    out, seen = [], set()
    for item in raw:
        v = str(item or "").strip()
        if v and v not in seen:
            seen.add(v)
            out.append(v[:80])
    return out[:20]


def _serialize_entry_md(entry):
    """Xuất một ký ức ra tệp Markdown có front matter YAML đơn giản, dễ đọc và dễ parse lại."""
    lines = [
        "---",
        f"id: {json.dumps(entry['id'], ensure_ascii=False)}",
        f"short_id: {json.dumps(entry['short_id'])}",
        f"type: {json.dumps(entry['type'], ensure_ascii=False)}",
        f"visibility: {json.dumps(entry['visibility'], ensure_ascii=False)}",
        f"status: {json.dumps(entry['status'], ensure_ascii=False)}",
        f"importance: {int(entry['importance'])}",
        f"project: {json.dumps(entry.get('project') or '', ensure_ascii=False)}",
        f"tags: {json.dumps(entry.get('tags') or [], ensure_ascii=False)}",
        f"links: {json.dumps(entry.get('links') or [], ensure_ascii=False)}",
        f"source_ai: {json.dumps(entry.get('source_ai') or '', ensure_ascii=False)}",
        f"created: {json.dumps(entry.get('created_at') or '', ensure_ascii=False)}",
        f"updated: {json.dumps(entry.get('updated_at') or '', ensure_ascii=False)}",
        "---",
        "",
        str(entry.get("content") or "").strip(),
        "",
    ]
    return "\n".join(lines)


def _parse_entry_md(text, fallback_id=""):
    raw = str(text or "").replace("\r\n", "\n")
    meta = {}
    body = raw.strip()
    if raw.startswith("---\n"):
        m = re.match(r"^---\n(.*?)\n---\s*\n?(.*)$", raw, re.S)
        if m:
            fm_block, body = m.group(1), m.group(2).strip()
            for line in fm_block.splitlines():
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                k = k.strip()
                v = v.strip()
                if k == "short_id" and (k in meta or not re.fullmatch(r'(?:"GN-[1-9][0-9]{0,18}"|GN-[1-9][0-9]{0,18})', v)):
                    raise ValueError("Số GN bị trùng hoặc sai định dạng trong phần đầu Markdown.")
                if not k:
                    continue
                try:
                    meta[k] = json.loads(v)
                except ValueError:
                    meta[k] = v.strip("\"'")
    eid = str(meta.get("id") or fallback_id).strip()
    if not eid or not ID_RE.match(eid):
        return None
    etype = str(meta.get("type") or "so_thich").strip()
    if etype not in VALID_TYPES:
        etype = "so_thich"
    vis = str(meta.get("visibility") or "rieng").strip()
    if vis not in VALID_VISIBILITY:
        vis = "rieng"
    st = str(meta.get("status") or "de_xuat").strip()
    if st not in VALID_STATUS:
        st = "de_xuat"
    try:
        imp = int(meta.get("importance", 3))
    except (TypeError, ValueError):
        imp = 3
    imp = max(1, min(5, imp))
    created = str(meta.get("created") or meta.get("created_at") or _now_iso()).strip()
    updated = str(meta.get("updated") or meta.get("updated_at") or created).strip()
    last_used = str(meta.get("last_used") or "").strip()
    return {
        "id": eid,
        "short_id": meta.get("short_id", ""),
        "type": etype,
        "visibility": vis,
        "status": st,
        "importance": imp,
        "project": str(meta.get("project") or "").strip()[:80],
        "tags": _clean_list(meta.get("tags")),
        "links": _clean_list(meta.get("links")),
        "source_ai": str(meta.get("source_ai") or "").strip()[:60],
        "created_at": created,
        "updated_at": updated,
        "last_used": last_used,
        "content": body,
    }


def _write_entry_file(workspace_root, entry):
    ent_dir = _entries_dir(workspace_root, create=True)
    target = ent_dir / f"{entry['id']}.md"
    if target.is_symlink():
        raise ValueError("Tệp ký ức không được là symlink")
    payload = _serialize_entry_md(entry)
    fd, tmp_name = tempfile.mkstemp(prefix=".mem-", suffix=".tmp-safe", dir=str(ent_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return f"memory/entries/{entry['id']}.md"


def _upsert_db(con, entry, rel_path=""):
    fold_src = " ".join([
        entry.get("content") or "",
        entry.get("project") or "",
        " ".join(entry.get("tags") or []),
    ])
    con.execute(
        """
        INSERT INTO memory_entries (
            id, type, visibility, status, importance, project,
            tags_json, links_json, source_ai, created_at, updated_at,
            last_used, content, content_fold, file_path, use_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            type=excluded.type,
            visibility=excluded.visibility,
            status=excluded.status,
            importance=excluded.importance,
            project=excluded.project,
            tags_json=excluded.tags_json,
            links_json=excluded.links_json,
            source_ai=excluded.source_ai,
            created_at=excluded.created_at,
            updated_at=excluded.updated_at,
            content=excluded.content,
            content_fold=excluded.content_fold,
            file_path=excluded.file_path
        """,
        (
            entry["id"],
            entry["type"],
            entry["visibility"],
            entry["status"],
            int(entry["importance"]),
            entry.get("project") or "",
            json.dumps(entry.get("tags") or [], ensure_ascii=False),
            json.dumps(entry.get("links") or [], ensure_ascii=False),
            entry.get("source_ai") or "",
            entry.get("created_at") or _now_iso(),
            entry.get("updated_at") or _now_iso(),
            entry.get("last_used") or "",
            entry.get("content") or "",
            fold_vi(fold_src),
            rel_path or f"memory/entries/{entry['id']}.md",
            int(entry.get("use_count") or 0),
        ),
    )
    number = int(entry["short_id"][3:])
    con.execute("""INSERT INTO memory_numbers(number, entry_id) VALUES (?, ?)
        ON CONFLICT(entry_id) DO UPDATE SET number=excluded.number""", (number, entry["id"]))


def _row_to_entry(row):
    def _jlist(s):
        try:
            v = json.loads(s or "[]")
            return v if isinstance(v, list) else []
        except ValueError:
            return []
    return {
        "id": row["id"],
        "short_id": row["short_id"],
        "type": row["type"],
        "visibility": row["visibility"],
        "status": row["status"],
        "importance": int(row["importance"]),
        "project": row["project"] or "",
        "tags": _jlist(row["tags_json"]),
        "links": _jlist(row["links_json"]),
        "source_ai": row["source_ai"] or "",
        "created_at": row["created_at"] or "",
        "updated_at": row["updated_at"] or "",
        "last_used": row["last_used"] or "",
        "use_count": int(row["use_count"] or 0),
        "content": row["content"] or "",
        "file_path": row["file_path"] or f"memory/entries/{row['id']}.md",
    }


def _locked_files(func):
    @wraps(func)
    def wrapped(con, workspace_root, *args, **kwargs):
        directory = _entries_dir(workspace_root, create=True).parent
        with gn.locked(directory):
            return func(con, workspace_root, *args, **kwargs)
    return wrapped


@_locked_files
def sync_from_files(con, workspace_root):
    return _sync_locked(con, workspace_root)


def _sync_locked(con, workspace_root):
    """Dựng lại hoàn toàn chỉ mục `memory_entries` từ thư mục `memory/entries/*.md`."""
    ensure_tables(con)
    ent_dir = _entries_dir(workspace_root, create=False)
    disk_ids = set()
    synced = 0
    pending = []
    if ent_dir.is_dir():
        for md in sorted(ent_dir.glob("*.md")):
            if md.is_symlink() or not md.is_file():
                continue
            raw = md.read_bytes()
            txt = raw.decode("utf-8")
            entry = _parse_entry_md(txt, fallback_id=md.stem)
            if not entry:
                continue
            if entry["id"] in disk_ids:
                raise ValueError("Trùng mã dài ghi nhớ.")
            disk_ids.add(entry["id"])
            pending.append((entry, md, raw))

    numbers = dict(con.execute("SELECT entry_id, number FROM memory_numbers"))
    owners = {n: eid for eid, n in numbers.items()}
    directory = ent_dir.parent
    stored = gn.high_water(directory)
    highest = max(stored or 0, max(owners, default=0))
    # Validate all mappings before reserving numbers or changing any file.
    for entry, md, raw in pending:
        code = entry["short_id"]
        if code == "":
            continue
        if not isinstance(code, str) or not re.fullmatch(r"GN-[1-9][0-9]{0,18}", code):
            raise ValueError("Số GN trong Markdown không hợp lệ.")
        number = int(code[3:])
        eid = entry["id"]
        if owners.get(number, eid) != eid or numbers.get(eid, number) != number:
            raise ValueError("Số GN bị trùng hoặc khác chỉ mục.")
        if stored is None or number > stored:
            raise ValueError("Thiếu sổ cấp số GN hoặc sổ thấp hơn số trong Markdown.")
        numbers[eid] = number
        owners[number] = eid

    ordered = sorted(pending, key=lambda item: (_parse_iso(item[0]["created_at"]) or datetime.min.replace(tzinfo=timezone.utc), item[0]["id"]))
    updates = []
    for entry, md, raw in ordered:
        if entry["short_id"]:
            continue
        eid = entry["id"]
        if eid not in numbers:
            highest += 1
            numbers[eid] = highest
        entry["short_id"] = f"GN-{numbers[eid]}"
        newline = b"\r\n" if raw.startswith(b"---\r\n") else b"\n"
        field = f'short_id: "{entry["short_id"]}"'.encode() + newline
        if raw.startswith(b"---" + newline):
            end = raw.find(newline + b"---", 3)
            if end < 0:
                raise ValueError("Phần đầu Markdown chưa đóng.")
            match = re.search(rb"(?m)^id:[^\r\n]*\r?\n", raw[:end + len(newline)])
            offset = match.end() if match else 3 + len(newline)
            payload = raw[:offset] + field + raw[offset:]
        else:
            payload = b"---" + newline + field + b"---" + newline + raw
        updates.append((md, payload))
    if stored != highest:
        gn.record(directory, highest)
    for md, payload in updates:
        gn.atomic_write(md, payload)
    for entry, md, raw in ordered:
        name = md.name
        _upsert_db(con, entry, rel_path=f"memory/entries/{name}")
        synced += 1
    existing = [r[0] for r in con.execute("SELECT id FROM memory_entries").fetchall()]
    removed = 0
    for old_id in existing:
        if old_id not in disk_ids:
            con.execute("DELETE FROM memory_entries WHERE id=?", (old_id,))
            removed += 1
    con.commit()
    return {"synced": synced, "removed": removed}


def _ensure_synced_if_empty(con, workspace_root):
    ensure_tables(con)
    cnt = con.execute("SELECT COUNT(*) FROM memory_entries").fetchone()[0]
    if cnt == 0:
        ent_dir = _entries_dir(workspace_root, create=False)
        if ent_dir.is_dir() and any(ent_dir.glob("*.md")):
            sync_from_files(con, workspace_root)


def get_allow_private(con):
    try:
        row = con.execute("SELECT value FROM app_settings WHERE key=?", (ALLOW_PRIVATE_KEY,)).fetchone()
    except sqlite3.Error:
        return False
    if not row:
        return False
    raw = row[0] if not isinstance(row, sqlite3.Row) else row["value"]
    try:
        val = json.loads(raw)
        if isinstance(val, dict):
            return bool(val.get("allow"))
        return bool(val)
    except ValueError:
        return str(raw).strip().lower() in ("1", "true", "yes")


def set_allow_private(con, allow):
    now = _now_iso()
    payload = json.dumps({"allow": bool(allow), "updated_at": now}, ensure_ascii=False)
    con.execute(
        "INSERT INTO app_settings(key, value, updated_at) VALUES(?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (ALLOW_PRIVATE_KEY, payload, now),
    )
    con.commit()
    return bool(allow)


def get_settings_summary(con, workspace_root):
    """Trả trạng thái cờ riêng tư + trạng thái mã băm khối CORE cho giao diện Chủ sở hữu."""
    core_text, core_err = _ai_start._read_profile_core_file(workspace_root)
    approved_sha = _ai_start._get_approved_profile_hash(con)
    actual_sha = _ai_start._profile_core_sha256(core_text) if core_text else ""
    if not core_text:
        core_state = core_err or "missing"
    elif not approved_sha:
        core_state = "unapproved"
    elif approved_sha != actual_sha:
        core_state = "mismatch"
    else:
        core_state = "approved"
    return {
        "allow_private_recall": get_allow_private(con),
        "profile_core": {
            "state": core_state,
            "chars": len(core_text) if core_text else 0,
            "max_chars": _ai_start.PROFILE_CORE_MAX_CHARS,
            "est_tokens": _ai_start._estimate_vi_tokens(core_text) if core_text else 0,
            "actual_sha256": actual_sha,
            "approved_sha256": approved_sha or "",
        },
    }


def propose_entry(
    con,
    workspace_root,
    *,
    content,
    entry_type="so_thich",
    importance=3,
    project="",
    tags=None,
    links=None,
    source_ai="",
    created_at=None,
):
    """AI đề xuất một ký ức mới: luôn ép status='de_xuat' và visibility='rieng'."""
    _ensure_synced_if_empty(con, workspace_root)
    text = str(content or "").strip()
    if not text:
        raise ValueError("Nội dung ký ức không được để trống.")
    if len(text) > MAX_CONTENT_CHARS:
        raise ValueError(f"Nội dung ký ức quá dài (tối đa {MAX_CONTENT_CHARS} ký tự).")

    etype = str(entry_type or "so_thich").strip()
    if etype not in VALID_TYPES:
        raise ValueError(f"Loại ký ức không hợp lệ (chấp nhận: {', '.join(VALID_TYPES)}).")
    imp = 3  # mức ưu tiên đã bỏ; tham số importance chỉ giữ để tương thích, bị bỏ qua

    proj_clean = str(project or "").strip()[:80]
    tags_clean = _clean_list(tags)
    links_clean = _clean_list(links)
    _check_secrets_in_fields(text, project=proj_clean, tags=tags_clean, links=links_clean)

    pending_cnt = con.execute("SELECT COUNT(*) FROM memory_entries WHERE status='de_xuat'").fetchone()[0]
    if pending_cnt >= MAX_PENDING_PROPOSALS:
        raise ValueError(
            f"Hàng chờ duyệt đã đạt giới hạn ({MAX_PENDING_PROPOSALS} mục). "
            "Nhờ Chủ sở hữu duyệt hoặc bỏ bớt trước khi đề xuất thêm."
        )

    norm_new = _normalize_for_dup(text)
    toks_new = set(norm_new.split())
    existing_rows = con.execute(
        "SELECT content FROM memory_entries WHERE status IN ('chinh_thuc', 'de_xuat', 'luu_tru', 'da_bo')"
    ).fetchall()
    for row in existing_rows:
        row_content = row["content"] if isinstance(row, sqlite3.Row) else row[0]
        if _is_similar_content(norm_new, toks_new, row_content):
            raise ValueError("Ghi nhớ tương tự đã từng được ghi nhận trước đây, không cần đề xuất trùng.")

    now = _now_iso()
    created_iso = str(created_at or "").strip() or now
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    eid = f"mem-{stamp}-{secrets.token_hex(2)}"
    entry = {
        "id": eid,
        "type": etype,
        "visibility": "rieng",    # MẶC ĐỊNH rieng; chỉ Chủ sở hữu đổi khi duyệt
        "status": "de_xuat",      # AI không bao giờ tự duyệt
        "importance": imp,
        "project": proj_clean,
        "tags": tags_clean,
        "links": links_clean,
        "source_ai": str(source_ai or "AI").strip()[:60],
        "created_at": created_iso,
        "updated_at": now,
        "last_used": "",
        "content": text,
    }
    return _save_new_entry(con, workspace_root, entry)


def create_entry_by_user(
    con,
    workspace_root,
    *,
    content,
    entry_type="so_thich",
    visibility="rieng",
    importance=4,
    source_ai="Chủ sở hữu",
):
    """Chủ sở hữu tạo trực tiếp một mục bộ nhớ qua giao diện UI: vào thẳng status='chinh_thuc'."""
    ensure_tables(con)
    text = str(content or "").strip()
    if not text:
        raise ValueError("Nội dung bộ nhớ không được để trống")
    if len(text) > MAX_CONTENT_CHARS:
        raise ValueError(f"Nội dung bộ nhớ quá dài (tối đa {MAX_CONTENT_CHARS} ký tự)")
    sec_err = detect_secret(text)
    if sec_err:
        raise ValueError(sec_err)

    etype = str(entry_type or "so_thich").strip()
    if etype not in VALID_TYPES:
        raise ValueError(f"Loại bộ nhớ không hợp lệ (chấp nhận: {', '.join(VALID_TYPES)})")
    vis = str(visibility or "rieng").strip()
    if vis not in VALID_VISIBILITY:
        vis = "rieng"
    imp = 3  # mức ưu tiên đã bỏ; tham số importance chỉ giữ để tương thích, bị bỏ qua

    now = _now_iso()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    eid = f"mem-{stamp}-{secrets.token_hex(2)}"
    entry = {
        "id": eid,
        "type": etype,
        "visibility": vis,
        "status": "chinh_thuc",
        "importance": imp,
        "project": "",
        "tags": [],
        "links": [],
        "source_ai": str(source_ai or "Chủ sở hữu").strip()[:60],
        "created_at": now,
        "updated_at": now,
        "last_used": "",
        "content": text,
    }
    return _save_new_entry(con, workspace_root, entry)


@_locked_files
def _save_new_entry(con, workspace_root, entry):
    directory = _entries_dir(workspace_root).parent
    highest = gn.high_water(directory)
    if highest is None:
        _sync_locked(con, workspace_root)
        highest = gn.high_water(directory)
    if (directory / "entries" / (entry["id"] + ".md")).exists() or con.execute(
        "SELECT 1 FROM memory_numbers WHERE entry_id=?", (entry["id"],)
    ).fetchone():
        raise ValueError("Trùng mã dài ghi nhớ, vui lòng thử lại.")
    db_high = con.execute("SELECT COALESCE(MAX(number), 0) FROM memory_numbers").fetchone()[0]
    if highest < db_high:
        raise ValueError("Sổ cấp số GN thấp hơn chỉ mục.")
    gn.record(directory, highest + 1)
    entry["short_id"] = f"GN-{highest + 1}"
    rel = _write_entry_file(workspace_root, entry)
    _upsert_db(con, entry, rel_path=rel)
    con.commit()
    entry["file_path"] = rel
    return entry


def get_entry(con, entry_id):
    ensure_tables(con)
    con.row_factory = sqlite3.Row
    row = con.execute(_NUMBERED_ENTRIES + " WHERE e.id=?", (str(entry_id or "").strip(),)).fetchone()
    return _row_to_entry(row) if row else None


def list_entries(con, workspace_root, *, status=None, entry_type=None, visibility=None, q=""):
    _ensure_synced_if_empty(con, workspace_root)
    con.row_factory = sqlite3.Row
    conds, params = [], []
    if status and status in VALID_STATUS:
        conds.append("status=?")
        params.append(status)
    if entry_type and entry_type in VALID_TYPES:
        conds.append("type=?")
        params.append(entry_type)
    if visibility and visibility in VALID_VISIBILITY:
        conds.append("visibility=?")
        params.append(visibility)
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    rows = con.execute(
        _NUMBERED_ENTRIES + where + " ORDER BY updated_at DESC, created_at DESC",
        params,
    ).fetchall()
    out = [_row_to_entry(r) for r in rows]
    _now = datetime.now(timezone.utc)
    for _e in out:
        _e["diem"] = score_breakdown(_e, _now)  # chỉ để hiển thị, không ghi vào tệp/DB
    qf = fold_vi(q).strip()
    if _short_query(q):
        return [e for e in out if e["short_id"] == _short_query(q)]
    if qf:
        toks = tokenize(qf)
        filtered = []
        for e in out:
            hay = fold_vi(" ".join([e["content"], e["project"], " ".join(e["tags"]), e["source_ai"]]))
            if all(t in hay for t in toks):
                filtered.append(e)
        out = filtered
    return out


@_locked_files
def approve_entry(
    con,
    workspace_root,
    entry_id,
    *,
    visibility="chung",
    importance=None,
    content=None,
    entry_type=None,
    project=None,
    tags=None,
    links=None,
):
    """Chỉ Chủ sở hữu gọi từ giao diện: duyệt ký ức đề xuất thành `chinh_thuc` và chọn `chung`/`rieng`."""
    cur = get_entry(con, entry_id)
    if not cur:
        raise LookupError("Không tìm thấy ký ức.")
    vis = str(visibility or "chung").strip()
    if vis not in VALID_VISIBILITY:
        raise ValueError("Mức hiển thị phải là 'chung' hoặc 'rieng'.")
    if content is not None:
        text = str(content).strip()
        if not text:
            raise ValueError("Nội dung ký ức không được để trống.")
        if len(text) > MAX_CONTENT_CHARS:
            raise ValueError(f"Nội dung ký ức quá dài (tối đa {MAX_CONTENT_CHARS} ký tự).")
        sec_err = detect_secret(text)
        if sec_err:
            raise ValueError(sec_err)
        cur["content"] = text
    if entry_type is not None:
        et = str(entry_type).strip()
        if et not in VALID_TYPES:
            raise ValueError("Loại ký ức không hợp lệ.")
        cur["type"] = et
    if project is not None:
        cur["project"] = str(project).strip()[:80]
    if tags is not None:
        cur["tags"] = _clean_list(tags)
    if links is not None:
        cur["links"] = _clean_list(links)
    cur["visibility"] = vis
    cur["status"] = "chinh_thuc"
    cur["updated_at"] = _now_iso()
    rel = _write_entry_file(workspace_root, cur)
    _upsert_db(con, cur, rel_path=rel)
    con.commit()
    cur["file_path"] = rel
    return cur


@_locked_files
def edit_entry(con, workspace_root, entry_id, **fields):
    """Chỉ Chủ sở hữu gọi từ giao diện: chỉnh sửa một ký ức bất kỳ (giữ nguyên status hiện tại trừ khi chỉ định hợp lệ)."""
    cur = get_entry(con, entry_id)
    if not cur:
        raise LookupError("Không tìm thấy ký ức.")
    if "content" in fields and fields["content"] is not None:
        text = str(fields["content"]).strip()
        if not text:
            raise ValueError("Nội dung ký ức không được để trống.")
        if len(text) > MAX_CONTENT_CHARS:
            raise ValueError(f"Nội dung ký ức quá dài (tối đa {MAX_CONTENT_CHARS} ký tự).")
        sec_err = detect_secret(text)
        if sec_err:
            raise ValueError(sec_err)
        cur["content"] = text
    if "type" in fields and fields["type"] is not None:
        et = str(fields["type"]).strip()
        if et not in VALID_TYPES:
            raise ValueError("Loại ký ức không hợp lệ.")
        cur["type"] = et
    if "visibility" in fields and fields["visibility"] is not None:
        vis = str(fields["visibility"]).strip()
        if vis not in VALID_VISIBILITY:
            raise ValueError("Mức hiển thị phải là 'chung' hoặc 'rieng'.")
        cur["visibility"] = vis
    if "project" in fields and fields["project"] is not None:
        cur["project"] = str(fields["project"]).strip()[:80]
    if "tags" in fields and fields["tags"] is not None:
        cur["tags"] = _clean_list(fields["tags"])
    if "links" in fields and fields["links"] is not None:
        cur["links"] = _clean_list(fields["links"])
    cur["updated_at"] = _now_iso()
    rel = _write_entry_file(workspace_root, cur)
    _upsert_db(con, cur, rel_path=rel)
    con.commit()
    cur["file_path"] = rel
    return cur


@_locked_files
def archive_entry(con, workspace_root, entry_id, *, visibility=None):
    """Chỉ Chủ sở hữu gọi từ giao diện: chuyển ký ức `chinh_thuc` hoặc `de_xuat` sang `luu_tru` (AI không đọc)."""
    cur = get_entry(con, entry_id)
    if not cur:
        raise LookupError("Không tìm thấy ký ức.")
    if cur["status"] == "da_bo":
        raise ValueError("Mục đang ở Thùng rác GN, hãy khôi phục trước khi lưu trữ.")
    if visibility is not None:
        vis = str(visibility).strip()
        if vis not in VALID_VISIBILITY:
            raise ValueError("Mức hiển thị phải là 'chung' hoặc 'rieng'.")
        cur["visibility"] = vis
    cur["status"] = "luu_tru"
    cur["updated_at"] = _now_iso()
    rel = _write_entry_file(workspace_root, cur)
    _upsert_db(con, cur, rel_path=rel)
    con.commit()
    cur["file_path"] = rel
    return cur


@_locked_files
def restore_entry(con, workspace_root, entry_id):
    """Chỉ Chủ sở hữu gọi từ giao diện: khôi phục ký ức từ `luu_tru` hoặc `da_bo` về `chinh_thuc`."""
    cur = get_entry(con, entry_id)
    if not cur:
        raise LookupError("Không tìm thấy ký ức.")
    if cur["status"] not in ("luu_tru", "da_bo"):
        raise ValueError("Chỉ khôi phục được mục đang lưu trữ hoặc trong Thùng rác GN.")
    cur["status"] = "chinh_thuc"
    cur["updated_at"] = _now_iso()
    rel = _write_entry_file(workspace_root, cur)
    _upsert_db(con, cur, rel_path=rel)
    con.commit()
    cur["file_path"] = rel
    return cur


@_locked_files
def reject_entry(con, workspace_root, entry_id):
    """Chỉ Chủ sở hữu gọi từ giao diện: đánh dấu ký ức là `da_bo` (không xóa mất dấu vết)."""
    cur = get_entry(con, entry_id)
    if not cur:
        raise LookupError("Không tìm thấy ký ức.")
    cur["status"] = "da_bo"
    cur["updated_at"] = _now_iso()
    rel = _write_entry_file(workspace_root, cur)
    _upsert_db(con, cur, rel_path=rel)
    con.commit()
    cur["file_path"] = rel
    return cur


@_locked_files
def delete_entry(con, workspace_root, entry_id):
    """Chỉ Chủ sở hữu gọi từ giao diện (sau khi xác nhận): xóa vĩnh viễn mục đang ở trạng thái `luu_tru` hoặc `da_bo`."""
    cur = get_entry(con, entry_id)
    if not cur:
        raise LookupError("Không tìm thấy mục bộ nhớ.")
    if cur["status"] not in ("luu_tru", "da_bo"):
        raise ValueError("Chỉ được xóa vĩnh viễn các mục đang ở Lưu trữ GN hoặc Thùng rác GN.")
    ent_dir = _entries_dir(workspace_root, create=False)
    target = ent_dir / f"{cur['id']}.md"
    if target.exists() and not target.is_symlink() and target.resolve().parent == ent_dir.resolve():
        try:
            target.unlink()
        except OSError as exc:
            raise OSError(f"Không thể xóa tệp {target.name}: {exc}") from exc
    con.execute("DELETE FROM memory_entries WHERE id=?", (cur["id"],))
    con.commit()
    return cur


@_locked_files
def purge_rejected_entries(con, workspace_root):
    """Chỉ Chủ sở hữu gọi từ giao diện (sau khi xác nhận): xóa vĩnh viễn toàn bộ mục đang ở trạng thái `da_bo`."""
    rows = con.execute("SELECT id FROM memory_entries WHERE status='da_bo'").fetchall()
    ids = [r[0] for r in rows]
    if not ids:
        return {"deleted": 0, "ids": []}
    ent_dir = _entries_dir(workspace_root, create=False)
    ent_dir_resolved = ent_dir.resolve() if ent_dir.exists() else None
    deleted_ids = []
    errors = []
    for entry_id in ids:
        if ent_dir_resolved is not None:
            target = ent_dir / f"{entry_id}.md"
            if target.exists() and not target.is_symlink() and target.resolve().parent == ent_dir_resolved:
                try:
                    target.unlink()
                except OSError as exc:
                    errors.append(f"{target.name}: {exc}")
                    continue
        deleted_ids.append(entry_id)
    if deleted_ids:
        placeholders = ",".join("?" for _ in deleted_ids)
        con.execute(f"DELETE FROM memory_entries WHERE status='da_bo' AND id IN ({placeholders})", deleted_ids)
        con.commit()
    if errors:
        raise OSError("Không thể xóa tệp: " + "; ".join(errors))
    return {"deleted": len(deleted_ids), "ids": deleted_ids}


def use_weight(use_count):
    """Hệ số dùng: càng được gọi lại càng cao nhưng chậm và có trần."""
    try:
        n = max(0, int(use_count))
    except (TypeError, ValueError):
        n = 0
    return min(USE_WEIGHT_CAP, 1.0 + USE_WEIGHT_STEP * math.log2(1 + n))


def recency_decay(entry_type, days, importance=3):
    """Tính độ giảm theo thời gian khác nhau theo `type`.
 - so_thich / quyet_dinh / moi_quan_he: phai chậm (half_life=180 ngày, sàn 0.50).
 - Tham số importance giữ để tương thích, không còn tác dụng.
 - su_kien: phai nhanh (half_life=30 ngày, sàn 0.25).
 """
    half_life, floor = DECAY_BY_TYPE.get(entry_type, (180.0, 0.50))
    d = max(0.0, float(days))
    val = 1.0 / (1.0 + d / half_life)
    return max(floor, val)


def score_breakdown(entry, now=None):
    """điểm nền để hiện trên thẻ = hệ số dùng × độ mới × cộng thêm mục mới.
 KHÔNG gồm độ khớp từ khóa (chỉ có khi AI hỏi). Dùng đúng các hàm và hằng số của recall, không đổi công thức."""
    now = now or datetime.now(timezone.utc)
    ref_dt = _parse_iso(entry.get("last_used")) or _parse_iso(entry.get("created_at")) or now
    days = max(0.0, (now - ref_dt).total_seconds() / 86400.0)
    created_dt = _parse_iso(entry.get("created_at")) or now
    age_days = max(0.0, (now - created_dt).total_seconds() / 86400.0)
    use_w = use_weight(entry.get("use_count"))
    dec = recency_decay(entry.get("type"), days)
    boost = NEW_BOOST if age_days <= NEW_BOOST_DAYS else 1.0
    return {
        "score": round(use_w * dec * boost, 2),
        "use_weight": round(use_w, 2),
        "recency": round(dec, 2),
        "boost": boost,
    }


def has_private_recall_match(con, q, project):
    """Kiểm tra lý do trả rỗng cho nhật ký quản trị, không đổi tập xếp hạng."""
    exact = _short_query(q)
    if exact:
        return con.execute(_NUMBERED_ENTRIES + """
            WHERE ('GN-' || n.number)=? AND status='chinh_thuc' AND visibility='rieng'
        """, (exact,)).fetchone() is not None
    q_tokens = set(recall_keywords(q))
    proj_fold = fold_vi(project).strip()
    rows = con.execute(
        "SELECT content, tags_json, project FROM memory_entries "
        "WHERE status='chinh_thuc' AND visibility='rieng'"
    )
    for content, tags_json, project_name in rows:
        if not q_tokens:
            return True
        content_fold = fold_vi(content)
        project_fold = fold_vi(project_name)
        if proj_fold and (proj_fold in project_fold or proj_fold in content_fold):
            return True
        try:
            tags = json.loads(tags_json or "[]")
        except ValueError:
            tags = []
        tags = [tag for tag in tags if isinstance(tag, str)] if isinstance(tags, list) else []
        if q_tokens.intersection(tokenize(content) + tokenize(project_name) + tokenize(" ".join(tags))):
            return True
    return False


def read_current_entry(con, workspace_root, entry_id):
    """Đọc tệp gốc hiện tại theo chỉ mục, không lấy bản nội dung cũ từ SQLite."""
    row = con.execute("SELECT file_path FROM memory_entries WHERE id=?", (entry_id,)).fetchone()
    if not row:
        return None
    try:
        entries_dir = _entries_dir(workspace_root)
        path = entries_dir / (Path(row[0] or "").name or f"{entry_id}.md")
        if path.is_symlink() or not path.is_file():
            return None
        current = _parse_entry_md(path.read_text(encoding="utf-8"), fallback_id=path.stem)
    except (OSError, ValueError):
        return None
    return current if current and current["id"] == entry_id else None


def recall_entries(
    con,
    workspace_root,
    *,
    q="",
    project="",
    limit=RECALL_DEFAULT_LIMIT,
    max_chars=RECALL_MAX_CHARS,
    allow_private=None,
    now_dt=None,
    update_last_used=True,
):
    """Gọi lại ký ức chính thức theo công thức:
 score = relevance * use_weight(use_count) * recency_decay(type, days) * boost_ký_ức_mới.

 Cập nhật `last_used` và `use_count` (tối đa 1 lần mỗi mục mỗi ngày) CHỈ trong DB, không ghi lại tệp .md.
 Ký ức `visibility=rieng` KHÔNG bao giờ được trả trừ khi Chủ sở hữu bật cờ cho phép từ giao diện.
 """
    _ensure_synced_if_empty(con, workspace_root)
    if allow_private is None:
        allow_private = get_allow_private(con)
    try:
        lim = max(1, min(RECALL_MAX_LIMIT, int(limit or RECALL_DEFAULT_LIMIT)))
    except (TypeError, ValueError):
        lim = RECALL_DEFAULT_LIMIT
    try:
        cap = max(200, int(max_chars or RECALL_MAX_CHARS))
    except (TypeError, ValueError):
        cap = RECALL_MAX_CHARS

    con.row_factory = sqlite3.Row
    if allow_private:
        rows = con.execute(_NUMBERED_ENTRIES + " WHERE status='chinh_thuc'").fetchall()
    else:
        rows = con.execute(_NUMBERED_ENTRIES + " WHERE status='chinh_thuc' AND visibility='chung'").fetchall()

    candidates = [_row_to_entry(r) for r in rows]
    if str(project or '').strip():
        candidates = [e for e in candidates if e.get('project')==str(project).strip()]
    exact = _short_query(q)
    if exact:
        candidates = [e for e in candidates if e["short_id"] == exact]
    if not candidates:
        return {"items": [], "total_matched": 0, "allow_private": bool(allow_private), "trimmed": False}

    now = now_dt or datetime.now(timezone.utc)
    q_tokens = [] if exact else recall_keywords(q)
    q_fold = fold_vi(q).strip()
    proj_fold = fold_vi(project).strip()

    # Bước 1: tiền xử lý tập ứng viên, đếm tần suất xuất hiện (df) để giảm trọng số từ quá phổ biến
    cand_data = []
    doc_freq = {}
    for e in candidates:
        c_fold = fold_vi(e["content"])
        c_tokens = set(tokenize(e["content"]))
        t_tokens = set(tokenize(" ".join(e["tags"])))
        p_tokens = set(tokenize(e["project"]))
        for tok in (c_tokens | t_tokens | p_tokens):
            doc_freq[tok] = doc_freq.get(tok, 0) + 1
        cand_data.append((e, c_fold, c_tokens, t_tokens, p_tokens, fold_vi(e["project"])))

    n_docs = len(candidates)
    tok_weights = {}
    for tok in q_tokens:
        if n_docs >= 3:
            df = doc_freq.get(tok, 0)
            ratio = (n_docs - df) / max(1, n_docs)
            w = 0.20 + 0.80 * math.sqrt(max(0.0, ratio))
            if df > n_docs * 0.6:
                w *= 0.6
            tok_weights[tok] = w
        else:
            tok_weights[tok] = 1.0
    total_tok_weight = sum(tok_weights.values()) or 1.0

    # Bước 1b: tính độ liên quan trực tiếp (từ khóa khớp theo từ nguyên có trọng số + dự án)
    base_rel = {}
    for e, c_fold, c_tokens, t_tokens, p_tokens, p_fold in cand_data:
        rel = 0.0
        if q_tokens:
            hits = 0.0
            for tok in q_tokens:
                w = tok_weights[tok]
                if tok in c_tokens:
                    hits += 1.0 * w
                elif tok in t_tokens:
                    hits += 0.9 * w
                elif tok in p_tokens:
                    hits += 0.7 * w
            if hits > 0:
                rel = hits / total_tok_weight
                # Thưởng khớp đủ cụm (ranh giới từ nguyên)
                if q_fold and re.search(r"(?<![a-z0-9])" + re.escape(q_fold) + r"(?![a-z0-9])", c_fold):
                    rel += 0.35
        else:
            rel = 0.5  # không truyền từ khóa -> xếp hạng theo dự án, quan trọng và độ mới

        if proj_fold:
            if p_fold == proj_fold:
                rel += 0.5 if (rel > 0 or not q_tokens) else 0.35
            elif proj_fold in p_fold or proj_fold in c_fold:
                rel += 0.25

        if rel > 0:
            base_rel[e["id"]] = rel

    # Bước 2: cộng thưởng liên kết (`links`) nếu liên kết tới ký ức đang khớp mạnh
    for e in candidates:
        if e["id"] not in base_rel:
            continue
        link_boost = 0.0
        for lid in e["links"]:
            if lid in base_rel and lid != e["id"]:
                link_boost += min(0.25, base_rel[lid] * 0.2)
        if link_boost > 0:
            base_rel[e["id"]] += min(0.4, link_boost)

    # Bước 3: tính tổng điểm score = relevance * use_weight * recency_decay * boost
    scored = []
    for e in candidates:
        rel = base_rel.get(e["id"], 0.0)
        if rel <= 0:
            continue
        ref_dt = _parse_iso(e["last_used"]) or _parse_iso(e["created_at"]) or now
        days = max(0.0, (now - ref_dt).total_seconds() / 86400.0)
        dec = recency_decay(e["type"], days)
        use_w = use_weight(e["use_count"])
        created_dt = _parse_iso(e["created_at"]) or now
        age_days = max(0.0, (now - created_dt).total_seconds() / 86400.0)
        boost = NEW_BOOST if age_days <= NEW_BOOST_DAYS else 1.0
        score = round(rel * use_w * dec * boost, 4)
        e_copy = dict(e)
        e_copy["score"] = score
        e_copy["recency_decay"] = round(dec, 4)
        scored.append(e_copy)

    scored.sort(key=lambda x: (-x["score"], -x["use_count"], x["created_at"]))

    # Bước 4: cắt gọn theo giới hạn số lượng và ngân sách ký tự (luôn cắt nguyên mẩu)
    chosen = []
    used_chars = 0
    trimmed = False
    for e in scored[:lim]:
        clen = len(e["content"]) + 40
        if chosen and used_chars + clen > cap:
            trimmed = True
            break
        chosen.append(e)
        used_chars += clen

    # Bước 5: cập nhật `last_used` và `use_count` chỉ trong DB (không ghi lại tệp .md), và chỉ khi recall có q hoặc project
    if update_last_used and chosen and (q_fold or proj_fold):
        used_now = _now_iso()
        today = used_now[:10]
        for e in chosen:
            inc = 0 if str(e.get("last_used") or "")[:10] == today else 1
            e["last_used"] = used_now
            e["use_count"] = int(e.get("use_count") or 0) + inc
            con.execute(
                "UPDATE memory_entries SET last_used=?, use_count=use_count+? WHERE id=?",
                (used_now, inc, e["id"]),
            )
        con.commit()

    return {
        "items": chosen,
        "total_matched": len(scored),
        "allow_private": bool(allow_private),
        "trimmed": trimmed or (len(scored) > len(chosen)),
    }
