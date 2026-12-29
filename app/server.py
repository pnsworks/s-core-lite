#!/usr/bin/env python3
"""Local-only S Core CRUD backend. Python standard library only."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from datetime import datetime, timedelta, timezone
from collections import defaultdict, deque
from functools import lru_cache
from brand_config import DB_FILENAME
from contextlib import nullcontext
import tasks_api  # tab Công việc (bảng tasks, task_events)
from thong_bao import cau, van
import ai_start_api  # trang bắt đầu cho AI vào S Core (chỉ đọc)
import memory_access
import memory_core   # bộ nhớ cá nhân dùng chung cho mọi AI
import file_workspace_engine as fwe  # kiến trúc File-First Single Source of Truth
import item_suggestions  # gợi ý bài liên quan và nhãn

ROOT = Path(__file__).resolve().parent
PROCESS_STARTED = time.time()   # lúc tiến trình khởi động, để biết CHANGELOG mới hơn dịch vụ đang chạy
DATA = Path(os.environ["S_CORE_LITE_DATA"]) / "data"
FILES = DATA / "files"
TRASH = DATA / "trash"
BACKUPS = Path(os.environ["S_CORE_LITE_DATA"]) / "backups"
BACKUP_AUTO_DIR = BACKUPS / "tu-dong"      # bản CSDL tự động
BACKUP_MANUAL_DIR = BACKUPS / "thu-cong"   # bản CSDL thủ công
SKILL_DIRS = DATA / "skills"
WORKSPACE_ROOT = Path(os.environ["S_CORE_LITE_WORKSPACE_ROOT"]).resolve()
STATIC = ROOT / "static"
DB = DATA / DB_FILENAME
for folder in (DATA, FILES, TRASH, BACKUPS, BACKUP_AUTO_DIR, BACKUP_MANUAL_DIR, SKILL_DIRS, STATIC):
    folder.mkdir(parents=True, exist_ok=True)


import backup_system as _backup_system   # nhóm này đã tách ra backup_system.py
_backup_system.bind(sys.modules[__name__])
globals().update(_backup_system.EXPORTS)


migrate_backup_dirs()


# Agent and Project were removed from the app. The database CHECK constraint and validate_workspace_database()
# still accept them so that older backups can be verified and restored.
ALLOWED_TYPES = {"Skill", "Tool"}
MAX_BODY = 17_000_000
FLOW_ICON_DIR = DATA / "flow-icons"


def ai_activity_snapshot():
    """thời điểm hoạt động gần nhất của từng AI (nhật ký phiên của AI + sự kiện System Flow). Lỗi thì trả rỗng."""
    try:
        import ai_activity, ai_members
        return ai_activity.snapshot(ai_members.registry_members(), [])
    except Exception:
        return {}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")




import activity_core as _activity_core   # nhóm này đã tách ra activity_core.py
_activity_core.bind(sys.modules[__name__])
globals().update(_activity_core.EXPORTS)


# === BEGIN: tìm kiếm thông minh (Nhật ký hoạt động) và lịch sử tìm kiếm ===
import unicodedata


# === END ===

# === BEGIN: tình trạng thư mục nguồn cho nút trạng thái ở thanh bên ===
def source_health(settings):
    """Danh sách thư mục nguồn có vấn đề (không thấy hoặc không đọc được). Rỗng nghĩa là ổn."""
    problems = []
    if not settings.get("root_exists", True):
        problems.append({"name": van("server.thu_muc_goc"), "reason": van("server.khong_thay_thu_muc")})
    for sec, st in (settings.get("status") or {}).items():
        name = st.get("name") or sec
        path = st.get("abs_path") or st.get("rel_path") or ""
        if not st.get("exists"):
            problems.append({"name": name, "reason": van("server.khong_thay_thu_muc")})
            continue
        try:
            with os.scandir(path):
                pass
        except OSError:
            problems.append({"name": name, "reason": van("server.khong_doc_duoc")})
    return problems
# === END ===

def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.create_function("vi_match", 3, _vi_match, deterministic=True)
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    return con

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS items (
          id TEXT PRIMARY KEY,
          type TEXT NOT NULL CHECK(type IN ('Agent','Skill','Project','Tool')),
          name TEXT NOT NULL,
          description TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','archived','trashed')),
          content_file TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          deleted_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_items_type_status ON items(type,status);
        CREATE TABLE IF NOT EXISTS tags (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL COLLATE NOCASE UNIQUE,
          color TEXT NOT NULL DEFAULT '#64748b',
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS task_tags (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL COLLATE NOCASE UNIQUE,
          color TEXT NOT NULL DEFAULT '#8b5cf6',
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS item_tags (
          item_id TEXT NOT NULL,
          tag_id TEXT NOT NULL,
          created_at TEXT NOT NULL,
          PRIMARY KEY(item_id, tag_id),
          FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE,
          FOREIGN KEY(tag_id) REFERENCES tags(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_item_tags_tag ON item_tags(tag_id, item_id);
        CREATE TABLE IF NOT EXISTS item_links (source_id TEXT NOT NULL, target_id TEXT NOT NULL, relation TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(source_id,target_id,relation), FOREIGN KEY(source_id) REFERENCES items(id) ON DELETE CASCADE, FOREIGN KEY(target_id) REFERENCES items(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS item_dismissed_suggestions (item_id TEXT NOT NULL, dismissed_id TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(item_id, dismissed_id), FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE, FOREIGN KEY(dismissed_id) REFERENCES items(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS activity (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          action TEXT NOT NULL,
          item_id TEXT,
          item_name TEXT NOT NULL,
          detail TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL,
          metadata_json TEXT NOT NULL DEFAULT '{}',
          correlation_id TEXT,
          compact_hidden INTEGER NOT NULL DEFAULT 0,
          updated_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS flow_activity_events (
          event_key TEXT PRIMARY KEY,
          activity_id INTEGER NOT NULL,
          created_at TEXT NOT NULL,
          FOREIGN KEY(activity_id) REFERENCES activity(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_flow_activity_events_activity ON flow_activity_events(activity_id);
        CREATE INDEX IF NOT EXISTS idx_activity_action_id ON activity(action, id DESC);
        CREATE INDEX IF NOT EXISTS idx_activity_created_id ON activity(created_at DESC, id DESC);
        CREATE TABLE IF NOT EXISTS skill_versions (
          id TEXT PRIMARY KEY,
          skill_id TEXT NOT NULL,
          version_no INTEGER NOT NULL,
          created_at TEXT NOT NULL,
          reason TEXT NOT NULL DEFAULT 'updated',
          content_sha256 TEXT NOT NULL,
          content_snapshot TEXT NOT NULL,
          manifest_json TEXT NOT NULL DEFAULT '[]',
          meta_json TEXT NOT NULL DEFAULT '',
          UNIQUE(skill_id, version_no),
          FOREIGN KEY(skill_id) REFERENCES items(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_skill_versions_skill ON skill_versions(skill_id, version_no DESC);
        CREATE TABLE IF NOT EXISTS skill_version_files (
          version_id TEXT NOT NULL,
          path TEXT NOT NULL,
          size INTEGER NOT NULL,
          sha256 TEXT NOT NULL,
          payload TEXT NOT NULL,
          PRIMARY KEY(version_id, path),
          FOREIGN KEY(version_id) REFERENCES skill_versions(id) ON DELETE CASCADE
        );
        """)
        con.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)")
        memory_core.ensure_tables(con)
        memory_access.ensure_tables(con)
        columns = {r[1] for r in con.execute("PRAGMA table_info(items)").fetchall()}
        if "enabled" not in columns: con.execute("ALTER TABLE items ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1")
        if "config_json" not in columns: con.execute("ALTER TABLE items ADD COLUMN config_json TEXT NOT NULL DEFAULT '{}'")
        if "managed_dir" not in columns: con.execute("ALTER TABLE items ADD COLUMN managed_dir TEXT NOT NULL DEFAULT ''")
        if "meta_json" not in {r[1] for r in con.execute("PRAGMA table_info(skill_versions)")}: con.execute("ALTER TABLE skill_versions ADD COLUMN meta_json TEXT NOT NULL DEFAULT ''")   # bản lưu ghi thêm tiêu đề và mô tả
        if "pinned" not in columns: con.execute("ALTER TABLE items ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")   # ghim bài (đợt 18)
        if "pinned_at" not in columns: con.execute("ALTER TABLE items ADD COLUMN pinned_at TEXT")
        if "pin_locked" not in columns: con.execute("ALTER TABLE items ADD COLUMN pin_locked INTEGER NOT NULL DEFAULT 0")
        if "status_before_trash" not in columns: con.execute("ALTER TABLE items ADD COLUMN status_before_trash TEXT")   # nhớ trạng thái trước khi vào thùng rác
        if "pin_order" not in columns: con.execute("ALTER TABLE items ADD COLUMN pin_order INTEGER")
        if "manual_order" not in columns: con.execute("ALTER TABLE items ADD COLUMN manual_order INTEGER")
        if "created_by" not in columns: con.execute("ALTER TABLE items ADD COLUMN created_by TEXT NOT NULL DEFAULT ''")
        if "updated_by" not in columns: con.execute("ALTER TABLE items ADD COLUMN updated_by TEXT NOT NULL DEFAULT ''")
        if "history_json" not in columns: con.execute("ALTER TABLE items ADD COLUMN history_json TEXT NOT NULL DEFAULT '[]'")
        # Keep the existing newest-first order when adding explicit, draggable positions.
        missing_pin_order = con.execute("SELECT id FROM items WHERE type='Skill' AND status='active' AND pinned=1 AND pin_order IS NULL ORDER BY pinned_at DESC, id").fetchall()
        next_pin_order = con.execute("SELECT COALESCE(MAX(pin_order),-1)+1 FROM items WHERE type='Skill' AND status='active' AND pinned=1").fetchone()[0]
        for offset, pin_row in enumerate(missing_pin_order):
            con.execute("UPDATE items SET pin_order=? WHERE id=?", (next_pin_order + offset, pin_row["id"]))

# Additive migration: retain every history row and store compact-view classification once.
    columns = {r[1] for r in con.execute("PRAGMA table_info(activity)")}
    for name, decl in (("metadata_json", "TEXT NOT NULL DEFAULT '{}'"),
                       ("correlation_id", "TEXT"),
                       ("compact_hidden", "INTEGER NOT NULL DEFAULT 0"),
                       ("updated_at", "TEXT NOT NULL DEFAULT ''")):
        if name not in columns:
            con.execute(f"ALTER TABLE activity ADD COLUMN {name} {decl}")
            columns.add(name)
    if con.execute("PRAGMA user_version").fetchone()[0] < 1:
        con.execute("UPDATE activity SET compact_hidden = " + ACTIVITY_COMPACT_HIDDEN_SQL)
        con.execute("PRAGMA user_version=1")
    if con.execute("PRAGMA user_version").fetchone()[0] < 2:
        # Compact mode hides every PNS/System Flow row; records remain available when enabled.
        con.execute("UPDATE activity SET compact_hidden = " + ACTIVITY_COMPACT_HIDDEN_SQL)
        # Guard new/updated PNS records while an older backend process is still running.
        con.execute("""CREATE TRIGGER IF NOT EXISTS trg_activity_hide_pns_insert
            AFTER INSERT ON activity
            WHEN NEW.action IN ('pns_flow','pns_history_imported')
            BEGIN
              UPDATE activity SET compact_hidden=1 WHERE id=NEW.id;
            END""")
        con.execute("""CREATE TRIGGER IF NOT EXISTS trg_activity_hide_pns_update
            AFTER UPDATE OF action, metadata_json ON activity
            WHEN NEW.action IN ('pns_flow','pns_history_imported')
            BEGIN
              UPDATE activity SET compact_hidden=1 WHERE id=NEW.id;
            END""")
        con.execute("PRAGMA user_version=2")
    if con.execute("PRAGMA user_version").fetchone()[0] < 3:
        # kết nối/ngắt MCP là nhật ký kỹ thuật (ẩn mặc định); đổi chữ "Hoàn tất" của dòng System Flow cho khớp trang Flow.
        con.execute("UPDATE activity SET compact_hidden=1 WHERE action IN ('mcp_connected','mcp_disconnected')")
        con.execute("UPDATE activity SET detail=substr(detail,1,length(detail)-length(' · Hoàn tất'))||' · Đã chạy xong' WHERE action='pns_flow' AND detail LIKE '% · Hoàn tất'")
        for _name, _evt in (("trg_activity_hide_mcp_insert", "INSERT"), ("trg_activity_hide_mcp_update", "UPDATE OF action")):
            con.execute("CREATE TRIGGER IF NOT EXISTS " + _name + " AFTER " + _evt + " ON activity WHEN NEW.action IN ('mcp_connected','mcp_disconnected') BEGIN UPDATE activity SET compact_hidden=1 WHERE id=NEW.id; END")
        con.execute("PRAGMA user_version=3")
    con.execute("UPDATE activity SET updated_at=created_at WHERE updated_at=''")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_compact_id ON activity(compact_hidden, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_updated_id ON activity(updated_at DESC, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_action_updated_id ON activity(action, updated_at DESC, id DESC)")
    con.commit()
    con.close()


def redact_activity(value, depth=0):
    """Bound and redact secrets before persisting tool arguments/results."""
    sensitive = re.compile(r"(token|secret|password|passwd|authorization|api[_-]?key|private[_-]?key|credential|bearer|cookie)", re.I)
    if depth > 8: return "[truncated: nesting limit]"
    if isinstance(value, dict):
        out = {}
        for k, v in list(value.items())[:200]:
            key = str(k)
            out[key] = "[REDACTED]" if sensitive.search(key) else redact_activity(v, depth+1)
        return out
    if isinstance(value, (list, tuple)):
        return [redact_activity(v, depth+1) for v in value[:200]]
    if isinstance(value, str):
        value = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+", r"\1[REDACTED]", value)
        value = re.sub(r"(?i)(password|token|api[_-]?key|secret)(\s*[:=]\s*)[^\s,;]+", r"\1\2[REDACTED]", value)
        return value[:12000] + ("…[truncated]" if len(value)>12000 else "")
    if value is None or isinstance(value, (bool, int, float)): return value
    return str(value)[:1000]

def log(con, action, item_id, name, detail="", metadata=None, correlation_id=None):
    safe = redact_activity(metadata or {})
    created_at = now()
    con.execute("INSERT INTO activity(action,item_id,item_name,detail,created_at,metadata_json,correlation_id,compact_hidden,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (action, item_id, name, str(redact_activity(detail)), created_at,
                 json.dumps(safe, ensure_ascii=False)[:40000], correlation_id,
                 int(activity_is_compact_hidden(action, safe)), activity_now()))


def safe_content_path(filename):
    p = (FILES / filename).resolve()
    if p.parent != FILES.resolve():
        raise ValueError("Invalid managed file path")
    return p

# ---- Nhập Markdown hàng loạt: so trùng tên / nội dung (22/10/2026) ----
import zipfile, io as _io, difflib as _difflib
import import_md as _import_md   # nhóm này đã tách ra import_md.py
_import_md.bind(sys.modules[__name__])
globals().update(_import_md.EXPORTS)


import item_core as _item_core   # nhóm này đã tách ra item_core.py
_item_core.bind(sys.modules[__name__])
globals().update(_item_core.EXPORTS)

try:                                    # AI khai báo trong ai_registry.json tự có tên chuẩn ở đây
    import ai_members as _am_names
    for _m in _am_names.registry_members():
        AI_CANONICAL_NAMES.setdefault(_m["id"], _m["name"])
except Exception:
    pass




# ---- bản thủ công toàn hệ thống: nhớ nhiều thư mục, danh sách chung, đổi tên, xóa ----
SYS_FOLDERS_FILE = DATA / "system-backup-folders.json"


def move_file_to_macos_trash(path):
    """chuyển một tệp thường (không phải symlink) vào Thùng rác macOS (hỗ trợ S_CORE_LITE_TRASH_DIR khi thử)."""
    try:
        p = Path(str(path))
        if not p.is_file() or p.is_symlink():
            return False, van("server.khong_phai_tep_thuong_hoac_khong_con")
        rp = p.resolve()
        trash = Path(os.environ.get("S_CORE_LITE_TRASH_DIR") or (Path.home() / ".Trash"))
        trash.mkdir(parents=True, exist_ok=True)
        dest = trash / rp.name
        if dest.exists():
            stamp = datetime.now().strftime("%H.%M.%S")
            dest = trash / (rp.stem + " " + stamp + rp.suffix)
            idx = 2
            while dest.exists():
                dest = trash / f"{rp.stem} {stamp}-{idx}{rp.suffix}"
                idx += 1
        try:
            shutil.move(str(rp), str(dest))
            return True, str(dest)
        except PermissionError:
            # macOS có thể chặn ghi trực tiếp vào ~/.Trash: nhờ Finder chuyển giúp
            _r = subprocess.run(["/usr/bin/osascript", "-e", "on run argv", "-e", 'tell application "Finder" to delete (POSIX file (item 1 of argv))', "-e", "end run", str(rp)], capture_output=True, text=True, timeout=30)
            if _r.returncode == 0 and not rp.exists():
                return True, van("server.thung_rac_macos")
            return False, ((_r.stderr or "").strip() or van("server.khong_co_quyen_ghi_vao_thung"))[:120]
    except Exception as exc:
        return False, str(exc)[:120]


def _managed_source_dirs():
    """trả về (workspace_root, tập thư mục nguồn .md đã cấu hình)."""
    with connect() as c2:
        st = fwe.get_folder_settings(c2)
    base = Path(st.get("workspace_root") or WORKSPACE_ROOT)
    dirs = []
    for _sec, rel in (st.get("folders") or {}).items():
        if not rel:
            continue
        try:
            dirs.append((Path(rel) if Path(rel).is_absolute() else base / rel).resolve())
        except OSError:
            pass
    return base, dirs


def _is_managed_source_md(sf):
    """trả về Path đã resolve nếu sf là tệp .md thường nằm ngay trong một thư mục nguồn đã cấu hình."""
    try:
        p = Path(str(sf))
        if not p.is_file() or p.is_symlink() or p.suffix.lower() != ".md":
            return None
        rp = p.resolve()
        _base, dirs = _managed_source_dirs()
        if any(rp.parent == d for d in dirs):
            return rp
        return None
    except Exception:
        return None


def _move_source_to_app_trash(item_id, sf):
    """ (File-first): dời tệp .md nguồn ra khỏi thư mục chính vào data/trash/ khi đưa mục vào Thùng rác."""
    try:
        rp = _is_managed_source_md(sf)
        if rp is None:
            return False, ""
        TRASH.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(item_id or "item"))[:80] or "item"
        dest = TRASH / f"{safe_id}__{rp.name}"
        if dest.exists():
            dest = TRASH / f"{safe_id}__{uuid.uuid4().hex[:6]}__{rp.name}"
        if dest.resolve().parent != TRASH.resolve():
            return False, ""
        shutil.move(str(rp), str(dest))
        fwe._scan_cache.pop(str(rp), None)
        return True, dest.name
    except Exception as exc:
        print("TRASH_MOVE_ERR:", repr(exc))
        return False, ""


def _restore_source_from_app_trash(sf, trashed_name):
    """ (File-first): trả tệp .md từ data/trash/ về thư mục nguồn cũ; nếu trùng tệp mới thì tự đổi tên để không ghi đè."""
    try:
        tname = str(trashed_name or "").strip()
        if not tname or "/" in tname or "\\" in tname or tname in (".", ".."):
            return False, "", "", False
        src = (TRASH / tname).resolve()
        if src.parent != TRASH.resolve() or not src.is_file():
            return False, "", "", False
        orig = Path(str(sf or ""))
        if not orig.name or orig.suffix.lower() != ".md":
            return False, "", "", False
        base, dirs = _managed_source_dirs()
        try:
            parent_res = orig.parent.resolve()
        except OSError:
            return False, "", "", False
        if not parent_res.is_dir() or not any(parent_res == d for d in dirs):
            return False, "", "", False
        dest = parent_res / orig.name
        renamed = False
        if dest.exists():
            renamed = True
            suf = orig.suffix
            base_stem = re.sub(r"(?:-khoi-phuc(?:-\d+)?|\s*\(khôi phục(?:\s+\d+)?\))+$", "", orig.stem, flags=re.I).strip() or orig.stem
            idx = 1
            while True:
                cand_name = f"{base_stem}-khoi-phuc{suf}" if idx == 1 else f"{base_stem}-khoi-phuc-{idx}{suf}"
                cand = parent_res / cand_name
                if not cand.exists():
                    dest = cand
                    break
                idx += 1
        shutil.move(str(src), str(dest))
        dest_res = dest.resolve()
        fwe._scan_cache.pop(str(dest_res), None)
        try:
            rel = str(dest_res.relative_to(base.resolve()))
        except Exception:
            rel = str(dest_res)
        return True, str(dest_res), rel, renamed
    except Exception as exc:
        print("TRASH_RESTORE_ERR:", repr(exc))
        return False, "", "", False


def _purge_app_trashed_source(trashed_name):
    """ (File-first): đẩy tệp .md đã cất trong data/trash/ vào Thùng rác macOS khi xóa vĩnh viễn (không đụng thư mục chính)."""
    try:
        tname = str(trashed_name or "").strip()
        if not tname or "/" in tname or "\\" in tname or tname in (".", ".."):
            return False, van("server.khong_phai_tep_md_thuong_hoac")
        src = (TRASH / tname).resolve()
        if src.parent != TRASH.resolve() or not src.is_file() or src.is_symlink():
            return False, van("server.khong_phai_tep_md_thuong_hoac")
        return move_file_to_macos_trash(src)
    except Exception as exc:
        return False, str(exc)[:120]


def _trash_source_file(sf):
    """chuyển tệp .md nguồn vào Thùng rác macOS (lấy lại được). Chỉ làm với tệp .md thường nằm ngay trong một thư mục nguồn đã cấu hình."""
    try:
        p = Path(str(sf))
        if not p.is_file() or p.is_symlink() or p.suffix.lower() != ".md":
            return False, van("server.khong_phai_tep_md_thuong_hoac")
        rp = _is_managed_source_md(sf)
        if rp is None:
            return False, van("server.tep_khong_nam_trong_thu_muc")
        return move_file_to_macos_trash(rp)
    except Exception as exc:
        return False, str(exc)[:120]


def quick_file_scan():
    """quét nhanh (chỉ đọc thông tin tệp) trước khi AI hoặc cửa sổ đọc lấy nội dung, để luôn thấy tệp mới nhất."""
    try:
        with connect() as con:
            fwe.quick_scan(con, files_dir=FILES, now_fn=now, min_interval=0)
    except Exception as _qs_err:
        print("QUICK_SCAN_ERR:", _qs_err)


# ---------------------------------------------------------------------------
# Sao lưu tự động TOÀN HỆ THỐNG. Cùng nội dung với bản thủ công, lưu trong <thư mục sao lưu>/Tu-dong.


import mcp_core as _mcp_core   # nhóm này đã tách ra mcp_core.py
_mcp_core.bind(sys.modules[__name__])
globals().update(_mcp_core.EXPORTS)


atexit.register(close_all_mcp_sessions)


KEYCHAIN_HELPER = ROOT / "keychain_helper.swift"


def ai_item_stat(content_file):
    """Lấy nhanh (mtime_ns, size) của tệp nội dung để bộ máy tìm kiếm phát hiện thay đổi trực tiếp."""
    try:
        p = safe_content_path(str(content_file or ""))
        if p.is_file():
            st = p.stat()
            return (st.st_mtime_ns, st.st_size)
    except (OSError, ValueError):
        pass
    return None


def ai_item_text(content_file):
    """Đọc nội dung một mục (chỉ đọc) cho trang bắt đầu của AI."""
    try:
        p = safe_content_path(str(content_file or ""))
        return p.read_text(encoding="utf-8") if p.is_file() else ""
    except (OSError, ValueError, UnicodeDecodeError):
        return ""


ai_item_text.stat_file = ai_item_stat


import routes_static as _routes_static   # các nhóm đường dẫn đã tách ra routes_static.py
_routes_static.bind(sys.modules[__name__])

import routes_memory as _routes_memory           # bộ nhớ cá nhân cho mọi AI
_routes_memory.bind(sys.modules[__name__])

import routes_system as _routes_system   # các nhóm đường dẫn đã tách ra routes_system.py
_routes_system.bind(sys.modules[__name__])

import routes_activity as _routes_activity   # các nhóm đường dẫn đã tách ra routes_activity.py
_routes_activity.bind(sys.modules[__name__])

import routes_import as _routes_import   # các nhóm đường dẫn đã tách ra routes_import.py
_routes_import.bind(sys.modules[__name__])

import routes_content as _routes_content   # các nhóm đường dẫn đã tách ra routes_content.py
_routes_content.bind(sys.modules[__name__])


def is_local(handler):
    return handler.client_address[0] == "127.0.0.1"


class Handler(BaseHTTPRequestHandler):
    server_version = "s-core-local/1.0"

    def log_message(self, fmt, *args):
        # Giữ nhật ký dịch vụ gọn: bỏ qua các lần GET thành công (kiểm tra sức khỏe, thăm dò, trang, tệp tĩnh). Vẫn ghi
        # thao tác ghi (POST/PUT/DELETE), mọi lỗi (mã >= 400) và các lần AI đọc S Core.
        try:
            line, code = str(args[0]), int(args[1])
            if line.startswith("GET ") and code < 400 and not line.split(" ")[1].startswith(("/api/ai-start", "/api/ai-find", "/api/ai-read")):
                return
        except (IndexError, ValueError, TypeError):
            pass
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def send_json(self, data, status=200):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def send_file(self, path, content_type, extra_headers=None):
        self.send_file_bytes(path.read_bytes(), content_type, extra_headers)

    def send_file_bytes(self, raw, content_type, extra_headers=None):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        # This local UI changes during development; never let the browser reuse stale HTML/JS/CSS.
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        for hk, hv in (extra_headers or ()):
            self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(raw)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > MAX_BODY:
            raise ValueError("Request body too large (max 1 MB)")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            raise ValueError(cau("server.noi_dung_gui_len_khong_phai_json"))

    def ai_route(self, parsed):
        """/api/ai-start, /api/ai-find, /api/ai-read: văn bản thuần, chỉ đọc."""
        quick_file_scan()   # -
        base = "http://" + (self.headers.get("Host") or "127.0.0.1:18777")
        server = sys.modules[__name__]
        query_ai = (parse_qs(parsed.query or "").get("ai", [""])[0] or "").strip() if parsed.path == "/api/ai-start" else ""
        identity = memory_access.request_identity(self, server, query_ai=query_ai) if parsed.path == "/api/ai-start" else None
        profile_delivery = []
        status, text, kind = ai_start_api.handle(
            parsed.path, parsed.query, connect, ai_item_text, base, workspace_root=WORKSPACE_ROOT,
            profile_delivery=profile_delivery.append, language=getattr(self, "display_language", "vi"),
        )
        raw = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8" if kind == "json" else "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)
        if profile_delivery:
            outcome, items = profile_delivery[0]
            memory_access.record(self, server, identity, "profile", outcome, items)

    def ai_prompt_post(self, data):
        """Lưu chữ Chủ sở hữu sửa trong 'lời nhắc cho AI' (chỉ phần chữ giữa các lệnh). Chỉ từ giao diện (có Origin)."""
        if not self.headers.get("Origin"):
            return self.send_json({"error": cau("server.chi_sua_duoc_tu_giao_dien_ai")}, 403)
        texts = data.get("texts") if isinstance(data, dict) else None
        scope = "tasks" if isinstance(data, dict) and data.get("scope") == "tasks" else "ai"
        with connect() as con:
            try:
                result = ai_start_api.save_prompt(con, texts, scope)
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            log(con, "updated", None, van("server.loi_nhac_cho_ai_cong_viec") if scope == "tasks" else van("server.loi_nhac_cho_ai"),
                (van("server.da_luu_chu_tuy_chinh_trong") % len(result["texts"])) if result["texts"] else van("server.da_khoi_phuc_loi_nhac_mac"))
            con.commit()   # lưu xong rồi mới trả lời
        return self.send_json(result)

    def ai_lists_post(self, data):
        """Lưu danh sách bài Chủ sở hữu đã chọn (chỉ từ giao diện, có Origin) và trả mã ngắn để AI đọc bằng /api/ai-read?list=MÃ."""
        if not self.headers.get("Origin"):
            return self.send_json({"error": cau("server.chi_tao_duoc_tu_giao_dien_ai")}, 403)
        ids = data.get("ids") if isinstance(data, dict) else None
        if not isinstance(ids, list):
            return self.send_json({"error": cau("server.thieu_danh_sach_ids")}, 400)
        with connect() as con:
            try:
                code, n = ai_start_api.create_list(con, [str(x) for x in ids])
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
        return self.send_json({"code": code, "count": n}, 201)

    def tasks_route(self, method, parsed, data):
        """Tab Công việc: giao hết cho tasks_api; văn bản thuần khi ?format=text (cho AI đọc nhanh)."""
        import sys, lite_task_lease
        client = lite_task_lease.Client(self, sys.modules[__name__]) if method != "GET" else None
        status, payload, kind = tasks_api.handle(method, parsed.path, parsed.query, data, connect, now,
                                                 from_ui=client.ui if client else bool(self.headers.get("Origin")), client=client,
                                                 language=getattr(self, "display_language", "vi"),
                                                 base="http://" + (self.headers.get("Host") or "127.0.0.1:18777"), activity=log)
        if kind == "text":
            raw = str(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
            return
        return self.send_json(payload, status)

    def route_id(self):
        parts = [p for p in urlparse(self.path).path.split("/") if p]
        return parts[2] if len(parts) >= 3 and parts[0:2] == ["api","items"] else None

    def verify_origin(self):
        origin = self.headers.get("Origin")
        allowed = set()
        try:    # bản thử cổng riêng (tools/dung_ban_thu.py): chấp nhận thêm đúng cổng đang chạy của tiến trình này, không mở rộng gì khác
            _p = int(os.environ.get("S_CORE_PORT", "18777"))
            allowed |= {"http://127.0.0.1:%d" % _p, "http://localhost:%d" % _p}
        except ValueError:
            pass
        if origin and origin not in allowed:
            self.send_json({"error": "Cross-origin requests are not allowed"}, 403)
            return False
        return True

    def resolve_request_author(self, data=None):
        return resolve_author_from_request(self.headers, data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/tasks" or parsed.path.startswith("/api/tasks/"):
            return self.tasks_route("GET", parsed, {})
        _r = _routes_content.get_1(self)
        if _r is not _routes_content.NOT_HANDLED: return _r
        if parsed.path in ("/api/ai-start", "/api/ai-find", "/api/ai-read", "/api/ai-topics", "/api/ai-items", "/api/ai-prompt", "/api/search"):
            return self.ai_route(parsed)
        _r = _routes_static.get_1(self)
        if _r is not _routes_static.NOT_HANDLED: return _r
        _r = _routes_content.get_2(self)
        if _r is not _routes_content.NOT_HANDLED: return _r
        _r = _routes_static.get_2(self)
        if _r is not _routes_static.NOT_HANDLED: return _r
        _r = _routes_content.get_3(self)
        if _r is not _routes_content.NOT_HANDLED: return _r
        _r = _routes_memory.get_1(self)
        if _r is not _routes_memory.NOT_HANDLED: return _r
        _r = _routes_system.get_1(self)
        if _r is not _routes_system.NOT_HANDLED: return _r
        _r = _routes_content.get_4(self)
        if _r is not _routes_content.NOT_HANDLED: return _r
        _r = _routes_activity.get_1(self)
        if _r is not _routes_activity.NOT_HANDLED: return _r
        _r = _routes_import.get_1(self)
        if _r is not _routes_import.NOT_HANDLED: return _r
        return self.send_json({"error":"Not found"},404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if not self.verify_origin(): return
        try:
            data = self.read_json()
            if parsed.path == "/api/knowledge/overview":
                import lite_graph
                try:
                    return lite_graph.respond(sys.modules[__name__], self, data)
                except (BrokenPipeError, ConnectionResetError):
                    return  # Navigating away cancels the graph request.
            if parsed.path == "/api/tasks" or parsed.path.startswith("/api/tasks/"):
                return self.tasks_route("POST", parsed, data)
            _r = _routes_content.post_5(self, data)
            if _r is not _routes_content.NOT_HANDLED: return _r
            if parsed.path == "/api/ai-lists":
                return self.ai_lists_post(data)
            if parsed.path == "/api/ai-prompt":
                return self.ai_prompt_post(data)
            _r = _routes_content.post_6(self, data)
            if _r is not _routes_content.NOT_HANDLED: return _r
            _r = _routes_memory.post_1(self, data)
            if _r is not _routes_memory.NOT_HANDLED: return _r
            _r = _routes_system.post_2(self, data)
            if _r is not _routes_system.NOT_HANDLED: return _r
            _r = _routes_content.post_7(self, data)
            if _r is not _routes_content.NOT_HANDLED: return _r
            _r = _routes_import.post_2(self, data)
            if _r is not _routes_import.NOT_HANDLED: return _r
            _r = _routes_system.post_3(self, data)
            if _r is not _routes_system.NOT_HANDLED: return _r
            _r = _routes_content.post_8(self, data)
            if _r is not _routes_content.NOT_HANDLED: return _r
            _r = _routes_system.post_4(self)
            if _r is not _routes_system.NOT_HANDLED: return _r
            return self.send_json({"error":"Not found"},404)
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error":str(e)},400)
        except Exception as e:
            print("ERROR:",repr(e))
            return self.send_json({"error":"Internal error; check local server log"},500)

    def do_PUT(self):
        if not self.verify_origin(): return
        if urlparse(self.path).path.startswith("/api/tasks/"):
            try:
                body = self.read_json()
            except (ValueError, json.JSONDecodeError) as exc:
                return self.send_json({"error": str(exc)}, 400)
            return self.tasks_route("PUT", urlparse(self.path), body)
        _r = _routes_system.put_5(self)
        if _r is not _routes_system.NOT_HANDLED: return _r
        parsed = urlparse(self.path)
        _r = _routes_system.put_6(self)
        if _r is not _routes_system.NOT_HANDLED: return _r
        _r = _routes_content.put_10(self)
        if _r is not _routes_content.NOT_HANDLED: return _r
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        try:
            data = self.read_json()
            name = str(data.get("name","")).strip()
            desc = str(data.get("description","")).strip()
            body = str(data.get("content",""))
            config = data.get("config", None)
            enabled = data.get("enabled", None)
            if config is not None and not isinstance(config, dict): return self.send_json({"error":"Config must be an object"},400)
            if not name or len(name)>120: return self.send_json({"error":"Name is required (max 120 characters)"},400)
            if len(desc)>4000 or len(body)>800000: return self.send_json({"error":"Description or content is too long"},400)
            with connect() as con:
                row_check = con.execute("SELECT id, type, status FROM items WHERE id=?", (item_id,)).fetchone()
            if not row_check:
                return self.send_json({"error": "Item not found"}, 404)
            if row_check["status"] == "trashed":
                return self.send_json({"error": "Restore item before editing"}, 409)
            if row_check["type"] == "Tool" and config is not None:
                author = self.resolve_request_author(data)
                tool_entry = dict(config)
                tool_entry["description"] = desc
                if enabled is not None:
                    tool_entry["disabled"] = not bool(enabled)
                try:
                    res = apply_mcp_json_config({"mcpServers": {name: tool_entry}}, edit_item_id=item_id, author=author)
                    updated_item = res["items"][0]
                    if body:
                        try:
                            safe_content_path(updated_item["content_file"]).write_text(body, encoding="utf-8")
                        except Exception:
                            pass
                    return self.send_json({"item": updated_item})
                except LookupError as exc:
                    return self.send_json({"error": str(exc)}, 404)
                except PermissionError as exc:
                    return self.send_json({"error": str(exc)}, 409)
                except ValueError as exc:
                    msg = str(exc)
                    code = 409 if ("đã tồn tại" in msg.lower() or "bị trùng" in msg.lower()) else 400
                    return self.send_json({"error": msg}, code)
            with connect() as con:
                row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
                if not row: return self.send_json({"error":"Item not found"},404)
                if row["status"]=="trashed": return self.send_json({"error":"Restore item before editing"},409)
                if row["type"] == "Tool":
                    if is_mcp_template_name(name):
                        return self.send_json({"error": f"Tên MCP Server '{name}' còn là giá trị mẫu, hãy đặt tên thật"}, 400)
                    dup = con.execute(
                        "SELECT name FROM items WHERE type='Tool' AND status='active' AND id!=? AND lower(trim(name))=lower(trim(?))",
                        (item_id, name),
                    ).fetchone()
                    if dup:
                        return self.send_json({"error": f"MCP Server đã tồn tại: {dup['name']} (không cho nhập trùng)"}, 409)
                old_config = json.loads(row["config_json"] or "{}")
                # Kiểm tra quyền sửa mục thuộc nhóm Quy tắc (rules) và khóa chặt Quy tắc 0
                old_src_rel = str(old_config.get("source_rel") or "").replace("\\", "/").strip().lower()
                req_src_rel = str((config or {}).get("source_rel") or "").replace("\\", "/").strip().lower()
                req_src_file = str((config or {}).get("source_file") or "").replace("\\", "/").strip().lower()
                is_rule0_item = is_canonical_rule0_config(old_config)
                is_rule_item = (
                    is_rule0_item
                    or str(old_config.get("workspace_section") or "").strip().lower() == "rules"
                    or str((config or {}).get("workspace_section") or "").strip().lower() == "rules"
                    or old_src_rel.startswith("rules/")
                    or req_src_rel.startswith("rules/")
                    or ("/rules/" in req_src_file)
                )
                author = self.resolve_request_author(data)
                if is_rule0_item:
                    # Tuyệt đối KHÔNG dùng HTTP Origin hay X-SCM-AI-Token làm bằng chứng cấp phép sửa Quy tắc 0;
                    # bắt buộc có phiếu duyệt một lần gắn chặt với đúng nội dung (name, description, content) đã duyệt
                    r0_grant = str(data.get("rule0_grant") or self.headers.get("X-SCM-Rule0-Grant") or "").strip()
                    expected_digest = rule0_action_digest("edit", name=name, description=desc, content=body)
                    grant_info = consume_rule0_grant(con, r0_grant, item_id, "edit", expected_digest)
                    if not grant_info:
                        return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 403)
                    author = grant_info["approved_by"]
                    config = None
                    enabled = None
                else:
                    if is_rule_item and author == "Không xác định":
                        return self.send_json({"error": cau("routes_content.khong_co_quyen_sua_quy_tac")}, 403)
                    if req_src_rel == ai_start_api.RULE0_CANONICAL_REL or req_src_file.endswith("/" + ai_start_api.RULE0_CANONICAL_REL):
                        return self.send_json({"error": cau("routes_import.khong_cho_nhap_vao_rules")}, 403)
                content_path = safe_content_path(row["content_file"])
                skill_md = None
                managed_dir = str(row["managed_dir"] or "")
                if row["type"] == "Skill" and managed_dir:
                    skill_root = (SKILL_DIRS / managed_dir).resolve()
                    candidate = (skill_root / "SKILL.md").resolve()
                    if skill_root.parent == SKILL_DIRS.resolve() and skill_root.is_dir() and skill_root in candidate.parents:
                        skill_md = candidate
                transaction = (
                    rule0_write_transaction(con, content_path, FILES / f"{item_id}.md", skill_md)
                    if is_rule0_item else nullcontext()
                )
                try:
                    with transaction as canon_r0:
                        if row["type"] == "Skill":
                            record_skill_version(con,row,"before_update")
                        old_body = content_path.read_text(encoding="utf-8") if content_path.is_file() else ""
                        def audit_snapshot(item_name, item_desc, item_body, item_config, item_enabled, item_type):
                            return {"name":item_name, "type":item_type, "description_sha256":hashlib.sha256(str(item_desc or "").encode("utf-8")).hexdigest(), "content_sha256":hashlib.sha256(str(item_body or "").encode("utf-8")).hexdigest(), "config_sha256":hashlib.sha256(json.dumps(item_config or {},sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest(), "enabled":bool(item_enabled)}
                        before_snapshot = audit_snapshot(row["name"],row["description"],old_body,old_config,row["enabled"],row["type"])
                        content_path.write_text(body,encoding="utf-8")
                        if skill_md is not None:
                            skill_md.write_text(body, encoding="utf-8")
                        action_note = str(data.get("action_note") or van("server.chinh_sua_bai_viet")).strip()
                        columns_now = {r[1] for r in con.execute("PRAGMA table_info(items)").fetchall()}
                        has_author_cols = "created_by" in columns_now and "updated_by" in columns_now and "history_json" in columns_now
                        db_c_by = ""
                        cur_hist = []
                        if has_author_cols:
                            try:
                                db_c_by = row["created_by"] or ""
                                if row["history_json"]:
                                    cur_hist = json.loads(row["history_json"])
                            except Exception:
                                pass
                        if not isinstance(cur_hist, list):
                            cur_hist = []
                        current_config = json.loads(row["config_json"] or "{}")
                        # Nếu file .md trên đĩa có thêm lịch sử trong frontmatter thì gộp vào trước khi nối thêm
                        src_f = current_config.get("source_file") or current_config.get("source_rel")
                        if src_f:
                            sp = Path(src_f) if Path(src_f).is_absolute() else (WORKSPACE_ROOT / src_f)
                            if sp.is_file():
                                try:
                                    fm_m, _ = fwe.parse_frontmatter(sp.read_text(encoding="utf-8", errors="replace"))
                                    if isinstance(fm_m, dict):
                                        if not db_c_by and fm_m.get("created_by"):
                                            db_c_by = str(fm_m.get("created_by") or "")
                                        fm_h = fm_m.get("history")
                                        if isinstance(fm_h, list) and len(fm_h) > len(cur_hist):
                                            cur_hist = list(fm_h)
                                except Exception:
                                    pass
                        new_entry = {"at": now()[:16].replace("T", " "), "by": author, "action": action_note}
                        updated_hist = cur_hist + [new_entry]
                        c_by = db_c_by if (db_c_by and db_c_by != "Không xác định") else (db_c_by or author)
                        if row["type"] == "Skill":
                            merged_cfg = {**current_config, **(config if isinstance(config, dict) else {}), "edited_after_ingest": True}
                            # Giữ cố định nguồn gốc Quy tắc 0 để không bị gỡ liên kết nguồn khi cập nhật nội dung hợp lệ
                            if canon_r0 is not None:
                                merged_cfg["workspace_section"] = "rules"
                                merged_cfg["source_rel"] = ai_start_api.RULE0_CANONICAL_REL
                                merged_cfg["source_file"] = str(canon_r0)
                            if has_author_cols:
                                con.execute("UPDATE items SET name=?,description=?,config_json=?,enabled=?,updated_at=?,updated_by=?,created_by=?,history_json=? WHERE id=?",
                                            (name,desc,json.dumps(merged_cfg,ensure_ascii=False),row["enabled"] if enabled is None else (1 if enabled else 0),now(),author,c_by,json.dumps(updated_hist,ensure_ascii=False),item_id))
                            else:
                                con.execute("UPDATE items SET name=?,description=?,config_json=?,enabled=?,updated_at=? WHERE id=?",(name,desc,json.dumps(merged_cfg,ensure_ascii=False),row["enabled"] if enabled is None else (1 if enabled else 0),now(),item_id))
                        elif config is None and enabled is None:
                            if has_author_cols:
                                con.execute("UPDATE items SET name=?,description=?,updated_at=?,updated_by=?,created_by=?,history_json=? WHERE id=?",
                                            (name,desc,now(),author,c_by,json.dumps(updated_hist,ensure_ascii=False),item_id))
                            else:
                                con.execute("UPDATE items SET name=?,description=?,updated_at=? WHERE id=?",(name,desc,now(),item_id))
                        else:
                            final_cfg = config if config is not None else current_config
                            if row["type"] == "Tool" and isinstance(final_cfg, dict):
                                final_cfg, _ext_b, _ext_h, _ext_e = strip_mcp_secrets_from_config(final_cfg)
                                if _ext_b:
                                    final_cfg["has_bearer_token"] = True
                                    keychain_secret("set", item_id, _ext_b)
                                if _ext_h or _ext_e:
                                    _prev_ex = mcp_extra_secrets(item_id)
                                    _m_h = dict(_prev_ex.get("headers", {})); _m_h.update(_ext_h)
                                    _m_e = dict(_prev_ex.get("env", {})); _m_e.update(_ext_e)
                                    save_mcp_extra_secrets(item_id, _m_h, _m_e)
                            if has_author_cols:
                                con.execute("UPDATE items SET name=?,description=?,config_json=?,enabled=?,updated_at=?,updated_by=?,created_by=?,history_json=? WHERE id=?",
                                             (name,desc,json.dumps(final_cfg,ensure_ascii=False),row["enabled"] if enabled is None else (1 if enabled else 0),now(),author,c_by,json.dumps(updated_hist,ensure_ascii=False),item_id))
                            else:
                                con.execute("UPDATE items SET name=?,description=?,config_json=?,enabled=?,updated_at=? WHERE id=?",(name,desc,json.dumps(final_cfg,ensure_ascii=False),row["enabled"] if enabled is None else (1 if enabled else 0),now(),item_id))
                        updated = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
                        new_config = json.loads(updated["config_json"] or "{}")
                        after_snapshot = audit_snapshot(updated["name"],updated["description"],body,new_config,updated["enabled"],updated["type"])
                        log(con,"updated",item_id,name,"Metadata and managed content saved", metadata={"snapshot_version":1,"before_snapshot":before_snapshot,"after_snapshot":after_snapshot})
                        if row["type"]=="Tool":
                            old_config=json.loads(row["config_json"] or "{}")
                            new_config=json.loads(updated["config_json"] or "{}")
                            if mcp_config_signature(old_config)!=mcp_config_signature(new_config) or not updated["enabled"]:
                                close_mcp_session(item_id)
                        if updated["type"] == "Skill":
                            record_skill_version(con,updated,"updated")
                            try:
                                cfg_obj = json.loads(updated["config_json"] or "{}")
                                sec = cfg_obj.get("workspace_section", "skills")
                                tags = [r[0] for r in con.execute("SELECT t.name FROM item_tags it JOIN tags t ON it.tag_id=t.id WHERE it.item_id=?", (item_id,)).fetchall()]
                                fwe.write_item_to_disk(
                                    con, item_id, name, desc, body, sec, tags=tags, files_dir=FILES,
                                    now_fn=now, author=author, action=action_note, history=updated_hist, rule0_path=canon_r0,
                                )
                                if canon_r0 is not None:
                                    disk_body = ai_start_api._body(canon_r0.read_text(encoding="utf-8"))
                                    if not disk_body or disk_body != ai_start_api._body(body):
                                        raise OSError("Nội dung tệp Quy tắc 0 gốc không khớp sau khi ghi")
                                updated = con.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
                            except Exception as _w_err:
                                if canon_r0 is not None:
                                    raise
                                print("WRITE_ITEM_DISK_ERR:", _w_err)
                        result = item_dict(updated, True)
                except Exception as exc:
                    if not is_rule0_item:
                        raise
                    return self.send_json({"error": cau("routes_content.khong_ghi_duoc_tep_quy_tac_0_goc") % str(exc)[:180]}, 500)
                return self.send_json({"item": result})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error":str(e)},400)
        except Exception as e:
            print("ERROR:",repr(e))
            return self.send_json({"error":"Internal error; check local server log"},500)

    def do_DELETE(self):
        if not self.verify_origin(): return
        parsed=urlparse(self.path)
        _r = _routes_content.delete_11(self)
        if _r is not _routes_content.NOT_HANDLED: return _r
        _r = _routes_system.delete_7(self)
        if _r is not _routes_system.NOT_HANDLED: return _r
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        try:
            data = self.read_json()
            if data.get("confirm") is not True:
                return self.send_json({"error":"Permanent deletion requires confirm=true"},400)
            _sf_del = None
            with connect() as con:
                row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
                if not row: return self.send_json({"error":"Item not found"},404)
                if is_canonical_rule0_config(row["config_json"]):
                    return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 403)
                if row["status"]!="trashed" and row["type"]!="Tool":      # MCP Server xóa thẳng, không qua thùng rác (thùng rác chỉ của tệp)
                    return self.send_json({"error":"Move item to trash first"},409)
                filename = row["content_file"]
                name = row["name"]
                close_mcp_session(item_id)
                managed_dir = str(row["managed_dir"] or "")
                # Delete only app-managed paths; never follow an arbitrary DB path outside managed roots.
                p = safe_content_path(filename)
                if p.exists(): p.unlink()
                removed_dir = False
                if managed_dir:
                    skill_path = (SKILL_DIRS / managed_dir).resolve()
                    if skill_path.parent == SKILL_DIRS.resolve() and skill_path.exists():
                        shutil.rmtree(skill_path)
                        removed_dir = True
                try:
                    _cfg_del = json.loads(row["config_json"] or "{}")
                    _sf_del = _cfg_del.get("source_file")
                    _trashed_sf_del = _cfg_del.get("trashed_source_file")
                except Exception:
                    _sf_del = None
                    _trashed_sf_del = None
                try:
                    con.execute("DELETE FROM removed_item_state WHERE item_id=?", (item_id,))   # xóa vĩnh viễn thì không giữ phần đã cất
                except Exception:
                    pass
                con.execute("DELETE FROM items WHERE id=?",(item_id,))
                log(con,"permanently_deleted",item_id,name,"Managed content and record permanently deleted"+("; Skill folder removed" if removed_dir else ""))
            if row["type"] == "Tool":      # xóa toàn bộ bí mật MCP trong Keychain SAU khi đã xóa bản ghi thành công; lỗi khóa không làm hỏng việc xóa
                delete_mcp_all_secrets(item_id)
            _moved, _info = (False, "")
            if _trashed_sf_del:
                _moved, _info = _purge_app_trashed_source(_trashed_sf_del)
            elif _sf_del:
                _moved, _info = _trash_source_file(_sf_del)
            if _trashed_sf_del or _sf_del:
                try:
                    with connect() as c3:
                        log(c3, "permanently_deleted", item_id, name, (van("server.tep_nguon_da_chuyen_vao_thung") + _info) if _moved else (van("server.khong_chuyen_duoc_tep_nguon") + _info))
                except Exception:
                    pass
            return self.send_json({"ok":True,"deleted":item_id,"source_trashed":_moved,"source_info":_info if (_trashed_sf_del or _sf_del) else ""})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error":str(e)},400)
        except Exception as e:
            print("ERROR:",repr(e))
            return self.send_json({"error":"Internal error; check local server log"},500)


class LocalHTTPServer(ThreadingHTTPServer):
    """The default listen backlog is 5, so a burst of parallel requests (page load + System Flow polling) was refused
    and the browser reported "Failed to fetch". A deeper queue accepts them."""
    request_queue_size = 128

# ---------------------------------------------------------------------------
# Automatic backups. When the app is opened (service start or a page load) the content is compared with the newest
# backup; if it changed, one automatic backup is made. Only automatic backups made after "count_from" and never renamed
# are pruned, oldest first, down to the number chosen in the settings. Manual and renamed backups are never deleted.
# Settings: data/backup-settings.json. Custom names: data/backups/_names.json (never inside the ZIPs).
# ---------------------------------------------------------------------------
BACKUP_SETTINGS = DATA / "backup-settings.json"
BACKUP_NAMES = BACKUPS / "_names.json"


# ---------------------------------------------------------------------------
# Activity log cleanup. Technical rows (System Flow / PNS history, hidden by default) and normal rows are kept for
# two separate, adjustable numbers of days; older rows are deleted, oldest first. Runs at most once a day, right
# after the automatic-backup check when the app is opened. Only the activity log (and the System Flow de-duplication
# keys that point at deleted rows) is touched. Settings: data/activity-settings.json.
# ---------------------------------------------------------------------------
ACTIVITY_SETTINGS = DATA / "activity-settings.json"


import cuon_so as _cuon_so   # app tự cuốn CHANGELOG và nhật ký Tasks khi quá dài
_CUON_LAN_CUOI = {"t": 0.0}


def cuon_so_tu_dong(force=False):
    """chuyển mục cũ CHANGELOG sang trang cũ và mở trang mới cho nhật ký Tasks nếu vượt ngưỡng, chỉ khi tệp đã ghi git. Tối đa 10 phút một lần."""
    if os.environ.get("S_CORE_LITE_DISABLE_AUTO_BACKUP") == "1" or os.environ.get("S_CORE_LITE_DISABLE_AUTO_CUON") == "1": return []
    if not force and time.time() - _CUON_LAN_CUOI["t"] < 600: return []
    _CUON_LAN_CUOI["t"] = time.time()
    try:
        tasks_dir = WORKSPACE_ROOT / "tasks"
        try:
            with connect() as con: _t = (fwe.get_folder_settings(con).get("folders") or {}).get("tasks")
            if _t: tasks_dir = Path(_t) if Path(_t).is_absolute() else WORKSPACE_ROOT / _t
        except Exception: pass
        lam = _cuon_so.chay_tu_dong(ROOT, WORKSPACE_ROOT, tasks_dir)
        if lam: print("Cuốn sổ tự động:", "; ".join(lam))
        return lam
    except Exception as exc:
        print("Cuốn sổ tự động bỏ qua:", type(exc).__name__)
        return []


def kick_cuon_so():
    """Chạy ở luồng nền để trang không bị chậm."""
    if os.environ.get("S_CORE_LITE_DISABLE_AUTO_BACKUP") == "1" or os.environ.get("S_CORE_LITE_DISABLE_AUTO_CUON") == "1": return
    threading.Thread(target=cuon_so_tu_dong, daemon=True, name="cuon-so").start()


def start_auto_backup():
    """Check once shortly after the service starts (page loads trigger their own check)."""
    if os.environ.get("S_CORE_LITE_DISABLE_AUTO_BACKUP") == "1": return
    def run():
        time.sleep(25)
        try: print("Auto backup (start):", auto_backup_check("start"))
        except Exception as exc: print("Auto backup skipped:", type(exc).__name__)
        try: print("Activity cleanup (start):", activity_maintenance())
        except Exception as exc: print("Activity cleanup skipped:", type(exc).__name__)
        cuon_so_tu_dong(force=True)
    threading.Thread(target=run, daemon=True, name="auto-backup-start").start()


init_db()
try:
    _tasks_con = connect(); tasks_api.ensure(_tasks_con); _tasks_con.close()
except Exception as exc:
    print("Tasks table init skipped:", type(exc).__name__)
