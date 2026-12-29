"""
file_workspace_engine.py - Kiến trúc File-First (Single Source of Truth) cho S Core.
Toàn bộ bài viết được lưu trữ và đọc trực tiếp từ các thư mục Markdown gốc trên MacBook.
Cơ sở dữ liệu SQLite đóng vai trò bộ đệm (Index Lens) phục vụ tìm kiếm, ghim và lọc nhanh.
"""

import os
import re
import json
import uuid
import sqlite3
import hashlib
import unicodedata
import mau_nhan
import subprocess
import stat
import tempfile
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from thong_bao import cau, van

DEFAULT_WORKSPACE_ROOT = os.environ["S_CORE_LITE_WORKSPACE_ROOT"]

DEFAULT_SETTINGS = {
    "workspace_root": DEFAULT_WORKSPACE_ROOT,
    "folders": {
        "projects": "projects",
        "rules": "rules",
        "knowledge": "knowledge",
        "guides": "guides",
        "skills": "skills",
        "tasks": "tasks"
    }
}

# A persisted mapping always wins, including intentionally removed extra rules.
if Path(DEFAULT_WORKSPACE_ROOT) == Path(os.environ.get('S_CORE_LITE_DATA', '')):
    import lite_layout
    DEFAULT_SETTINGS['folders']['projects'] = 'projects/md'
    DEFAULT_SETTINGS['extra_rules'] = lite_layout.project_rules()

SECTION_NAMES = {
    "projects": van("file_workspace_engine.du_an"),
    "rules": van("file_workspace_engine.quy_tac"),
    "knowledge": van("file_workspace_engine.kien_thuc"),
    "guides": van("file_workspace_engine.huong_dan"),
    "skills": van("file_workspace_engine.ky_nang"),
    "tasks": van("file_workspace_engine.nhat_ky_cong_viec_ai")
}

EXTRA_RULE_SECTIONS = ("projects", "guides", "skills", "tasks", "knowledge")

_scan_cache = {}  # path -> (mtime, size)


_SCAN_LOCK = threading.RLock()
_last_scan_end = 0.0


def _parse_iso(v):
    """đọc chuỗi ngày giờ ISO (có thể thiếu múi giờ, có Z, hoặc chỉ ngày). Trả về datetime có múi giờ hoặc None."""
    try:
        t = str(v).strip()
        if not t:
            return None
        if t.endswith("Z") or t.endswith("z"):
            t = t[:-1] + "+00:00"
        d = datetime.fromisoformat(t)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d
    except Exception:
        return None


def _later_iso(a, b):
    """Trả về chuỗi ngày muộn hơn trong hai chuỗi (so theo thời điểm, không so chuỗi)."""
    pa, pb = _parse_iso(a), _parse_iso(b)
    if pa is not None and pb is not None:
        return a if pa >= pb else b
    return a if str(a) >= str(b) else b


def _iso_diff_seconds(a, b):
    pa, pb = _parse_iso(a), _parse_iso(b)
    if pa is None or pb is None:
        return 0 if str(a) == str(b) else 10**9
    return abs((pa - pb).total_seconds())


def _dir_readable(fp):
    """thư mục có đọc được không (ổ ngoài rút ra, mất quyền...)."""
    try:
        with os.scandir(fp) as it:
            next(it, None)
        return True
    except OSError:
        return False


def _body_sha(text):
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def _recent_file_update(con, item_id, now_str, minutes=10):
    """đã ghi một dòng nhật ký 'cập nhật từ tệp' cho mục này trong vài phút gần đây chưa (tránh ghi dồn dập)."""
    pn = _parse_iso(now_str)
    if pn is None:
        return False
    ago = (pn - timedelta(minutes=minutes)).isoformat()
    r = con.execute(
        "SELECT 1 FROM activity WHERE item_id=? AND action='updated' AND metadata_json LIKE '%file_sync%' AND created_at > ? LIMIT 1",
        (item_id, ago)).fetchone()
    return bool(r)


def _find_duplicate_folders(folders, root_p):
    """các mục đang trỏ vào cùng một thư mục. Trả về danh sách nhóm mã mục, ví dụ [["projects", "rules"]]."""
    seen = {}
    for sec, rel in folders.items():
        rel = str(rel or "").strip()
        if not rel:
            continue
        fp = Path(rel) if Path(rel).is_absolute() else root_p / rel
        try:
            key = str(fp.resolve())
        except OSError:
            key = str(fp)
        seen.setdefault(key, []).append(sec)
    return [v for v in seen.values() if len(v) > 1]


def _section_files(sec, fp):
    """Các file .md sẽ được nạp cho một mục (quét phẳng: chỉ ngay trong thư mục, không vào thư mục con).
 Riêng mục Nhật ký công việc AI (tasks), nạp thêm .md ở thư mục con MỘT cấp (tasks/<ai>/ chứa trang nhật ký cũ đã cuốn)."""
    out = []
    try:
        ngu = [fp]
        if sec == "tasks":
            ngu += sorted((d for d in fp.iterdir() if d.is_dir() and not d.name.startswith(".")), key=lambda d: d.name.lower())
        for thu_muc in ngu:
            for f in thu_muc.glob("*.md"):
                if f.name.startswith("."):
                    continue
                if sec == "tasks" and (f.name.lower().startswith("cv-") or f.name.lower().startswith("cong-viec-cv") or f.name.lower().startswith("readme")):
                    continue
                out.append(f)
    except OSError:
        pass
    return out


def _bad_extra_name(fn):
    return (not fn) or "/" in fn or "\\" in fn or fn in (".", "..")


def _extra_names(rule):
    """Danh sách tên tệp của một nguồn nạp thêm: nhận 'filenames' (danh sách) hoặc 'filename' kiểu cũ (một tên, hoặc nhiều tên cách nhau dấu phẩy, chấm phẩy, xuống dòng). Bỏ tên trùng không phân biệt hoa thường."""
    raw = rule.get("filenames")
    if raw is None:
        raw = re.split(r"[,;\n]", str(rule.get("filename") or ""))
    elif not isinstance(raw, list):
        raw = [raw]
    out, seen = [], set()
    for x in raw:
        n = str(x or "").strip()
        if n and n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out


def _normalize_extra_rules(raw_rules, strict=False):
    """Chuẩn hóa danh sách nguồn nạp thêm. Mỗi nguồn: {source, filenames: [tên tệp], target_section}. Tuyệt đối không cho phép đích là 'rules'. Mỗi mục chỉ nhận một nguồn (khi lưu)."""
    if raw_rules is None:
        return []
    if not isinstance(raw_rules, list):
        if strict:
            raise ValueError(van("file_workspace_engine.luat_muc_dich_khong_hop_le"))
        return []
    out = []
    seen_targets = set()
    for r in raw_rules:
        if not isinstance(r, dict):
            continue
        src = str(r.get("source") or "").strip()
        names = _extra_names(r)
        tgt = str(r.get("target_section") or "").strip()
        if not src and not names:
            if strict:
                continue
            out.append({"source": "", "filenames": [], "target_section": tgt if tgt in EXTRA_RULE_SECTIONS else "projects"})
            continue
        if strict:
            if not src or not names:
                raise ValueError(van("file_workspace_engine.luat_thieu_nguon_hoac_ten"))
            if any(_bad_extra_name(n) for n in names):
                raise ValueError(van("file_workspace_engine.luat_ten_tep_khong_hop_le"))
            if tgt not in EXTRA_RULE_SECTIONS:
                raise ValueError(van("file_workspace_engine.luat_muc_dich_khong_hop_le"))
            if tgt in seen_targets:
                raise ValueError(van("file_workspace_engine.luat_trung_muc_dich"))
            seen_targets.add(tgt)
        else:
            names = [n for n in names if not _bad_extra_name(n)]
            if tgt not in EXTRA_RULE_SECTIONS:
                tgt = ""
        out.append({"source": src, "filenames": names, "target_section": tgt})
    return out


def _extra_rule_files(source_p, filenames):
    """Quét đúng 1 lớp thư mục con dưới source_p, chỉ lấy tệp khớp một trong các tên (không phân biệt hoa thường). Một tệp chỉ trả một lần."""
    out = []
    names = _extra_names({"filenames": filenames if isinstance(filenames, (list, tuple)) else None, "filename": filenames if isinstance(filenames, str) else ""})
    wanted = {n.lower() for n in names if not _bad_extra_name(n)}
    if not wanted:
        return out
    try:
        if not source_p.is_dir() or not _dir_readable(source_p):
            return out
        subdirs = sorted(
            (e for e in os.scandir(source_p) if not e.name.startswith(".") and e.is_dir(follow_symlinks=False)
             and not (e.name.lower()=="md" and source_p == Path(os.environ.get("S_CORE_LITE_DATA", "")) / "projects")
             and not getattr(Path(e.path), "is_junction", lambda:False)()),
            key=lambda e: e.name.lower()
        )
        for sub in subdirs:
            try:
                for entry in sorted(os.scandir(sub.path), key=lambda e: e.name.lower()):
                    if entry.is_file(follow_symlinks=False) and not entry.name.startswith(".") and entry.name.lower() in wanted:
                        out.append((Path(entry.path), sub.name))
            except OSError:
                pass
    except OSError:
        pass
    return out


def preview_folder_change(con, data):
    """Xem trước (không ghi gì): số tệp sẽ nạp từng mục, số bài sẽ rời khỏi app, số bài sẽ chuyển sang mục khác và các mục trùng thư mục."""
    cur = get_folder_settings(con)
    new_root = str(data.get("workspace_root", cur["workspace_root"])).strip() or cur["workspace_root"]
    new_folders = dict(cur["folders"])
    if isinstance(data.get("folders"), dict):
        for k, v in data["folders"].items():
            if k in SECTION_NAMES:
                new_folders[k] = str(v).strip()
    root_p = Path(new_root)
    sections, valid, owner = {}, set(), {}
    for sec, rel in new_folders.items():
        fp = Path(rel) if Path(rel).is_absolute() else root_p / rel
        exists = fp.is_dir()
        files = _section_files(sec, fp) if exists else []
        sections[sec] = {"exists": exists, "abs_path": str(fp), "md_count": len(files)}
        for f in files:
            rf = f.resolve()
            valid.add(rf)
            owner[rf] = sec   # mục quét sau ghi đè mục quét trước, giống lúc nạp thật
    raw_rules = data.get("extra_rules", cur.get("extra_rules", []))
    norm_rules = _normalize_extra_rules(raw_rules, strict=False)
    extra_rules_preview = []
    raw_dicts = [x for x in (raw_rules if isinstance(raw_rules, list) else []) if isinstance(x, dict)]
    for idx, r in enumerate(norm_rules):
        src, fn, tgt = r["source"], r["filenames"], r["target_section"]
        fp = (Path(src) if Path(src).is_absolute() else root_p / src) if src else None
        exists = bool(fp and fp.is_dir())
        valid_target = tgt in EXTRA_RULE_SECTIONS
        bad_name = any(_bad_extra_name(n) for n in _extra_names(raw_dicts[idx])) if idx < len(raw_dicts) else False
        matched = _extra_rule_files(fp, fn) if (exists and fn and valid_target) else []
        for f, _sub in matched:
            rf = f.resolve()
            valid.add(rf)
            owner[rf] = tgt
        extra_rules_preview.append({
            "exists": exists,
            "abs_path": str(fp) if fp else "",
            "md_count": len(matched),
            "valid_target": valid_target,
            "bad_name": bad_name
        })
    removed, moved = [], []
    for r in con.execute("SELECT id, name, config_json FROM items WHERE type='Skill'").fetchall():
        try:
            cfg = json.loads(r[2] or "{}")
        except Exception:
            cfg = {}
        sf = cfg.get("source_file")
        if not sf or not Path(sf).exists() or Path(sf).resolve() not in valid:
            removed.append(r[1])
        else:
            new_sec = owner.get(Path(sf).resolve())
            old_sec = cfg.get("workspace_section")
            if old_sec and new_sec and old_sec != new_sec:
                moved.append(r[1])
    dups = [[SECTION_NAMES.get(x, x) for x in g] for g in _find_duplicate_folders(new_folders, root_p)]
    return {"sections": sections, "extra_rules": extra_rules_preview, "removed_count": len(removed), "removed_sample": removed[:6],
            "moved_count": len(moved), "moved_sample": moved[:6], "duplicates": dups}


def get_now_iso():
    return datetime.now(timezone.utc).isoformat()


def get_folder_settings(con):
    """Lấy cấu hình đường dẫn thư mục từ SQLite app_settings."""
    row = con.execute("SELECT value FROM app_settings WHERE key='folder_mappings'").fetchone()
    cfg = json.loads(row[0]) if row else dict(DEFAULT_SETTINGS)

    root_str = cfg.get("workspace_root", DEFAULT_WORKSPACE_ROOT)
    root_p = Path(root_str)

    folders_status = {}
    for sec, rel in cfg.get("folders", {}).items():
        # Cho phép đường dẫn tuyệt đối hoặc tương đối
        fp = Path(rel) if Path(rel).is_absolute() else root_p / rel
        exists = fp.exists()
        md_count = len(_section_files(sec, fp)) if exists else 0   # đếm đúng số bài sẽ nạp (quét phẳng)
        folders_status[sec] = {
            "name": SECTION_NAMES.get(sec, sec),
            "rel_path": rel,
            "abs_path": str(fp.resolve()) if exists else str(fp),
            "exists": exists,
            "md_count": md_count
        }

    extra_rules = _normalize_extra_rules(cfg.get("extra_rules", []), strict=False)
    extra_rules_status = []
    for r in extra_rules:
        src, fn, tgt = r["source"], r["filenames"], r["target_section"]
        fp = (Path(src) if Path(src).is_absolute() else root_p / src) if src else None
        exists = bool(fp and fp.is_dir())
        valid_target = tgt in EXTRA_RULE_SECTIONS
        md_count = len(_extra_rule_files(fp, fn)) if (exists and fn and valid_target) else 0
        extra_rules_status.append({
            "source": src,
            "filenames": fn,
            "target_section": tgt,
            "abs_path": str(fp.resolve()) if exists else (str(fp) if fp else ""),
            "exists": exists,
            "valid_target": valid_target,
            "md_count": md_count
        })

    return {
        "workspace_root": str(root_p),
        "root_exists": root_p.exists(),
        "folders": cfg.get("folders", {}),
        "status": folders_status,
        "extra_rules": extra_rules,
        "extra_rules_status": extra_rules_status
    }


def save_folder_settings(con, data, now_fn=None):
    """Lưu cấu hình đường dẫn thư mục mới vào SQLite app_settings."""
    now_str = (now_fn() if callable(now_fn) else get_now_iso())
    cur = get_folder_settings(con)

    new_root = str(data.get("workspace_root", cur["workspace_root"])).strip()
    new_folders = dict(cur["folders"])
    if isinstance(data.get("folders"), dict):
        for k, v in data["folders"].items():
            if k in SECTION_NAMES:
                new_folders[k] = str(v).strip()

    _dups = _find_duplicate_folders(new_folders, Path(new_root))
    if _dups:
        raise ValueError("; ".join(van("file_workspace_engine.va").join(SECTION_NAMES.get(x, x) for x in g) + van("file_workspace_engine.dang_dung_cung_mot_thu_muc") for g in _dups))
    if "extra_rules" in data:
        new_extra_rules = _normalize_extra_rules(data.get("extra_rules"), strict=True)
    else:
        new_extra_rules = _normalize_extra_rules(cur.get("extra_rules", []), strict=False)
    payload = {
        "workspace_root": new_root,
        "folders": new_folders,
        "extra_rules": new_extra_rules
    }

    con.execute(
        "INSERT INTO app_settings (key, value, updated_at) VALUES ('folder_mappings', ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (json.dumps(payload, ensure_ascii=False), now_str)
    )
    con.commit()
    # Xóa cache quét để lần gọi kế tiếp quét lại theo thư mục mới
    _scan_cache.clear()
    return get_folder_settings(con)


def _fm_scalar(v):
    v = v.strip()
    if (v.startswith('"') and v.endswith('"') and len(v) >= 2) or (v.startswith("'") and v.endswith("'") and len(v) >= 2):
        return v[1:-1].replace('\\"', '"')
    return v


def parse_frontmatter(text):
    """Phân tích YAML frontmatter không cần phụ thuộc thư viện ngoài.
 chịu được BOM đầu tệp, dòng đóng --- tách theo dòng (không cắt nhầm ở '---' trong giá trị), danh sách nhiều dòng (- a), khối | và >."""
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.split("\n")
    extra = []
    if not lines:
        return {}, text
    if lines[0].strip() != "---":
        # tệp thật có dạng ---title: "..." (thiếu xuống dòng sau dấu mở): vẫn đọc dòng đầu như một dòng của phần đầu tệp
        if lines[0].startswith("---") and not lines[0].startswith("----") and ":" in lines[0][3:]:
            extra = [lines[0][3:]]
        else:
            return {}, text
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        return {}, text
    header_lines = extra + lines[1:end]
    body = "\n".join(lines[end + 1:]).lstrip("\r\n")
    meta = {}
    n = len(header_lines)
    i = 0
    while i < n:
        line = header_lines[i].rstrip("\r").strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v in ("|", ">", "|-", ">-", "|+", ">+"):
            block = []
            while i < n and (header_lines[i].startswith((" ", "\t")) or not header_lines[i].strip()):
                block.append(header_lines[i].rstrip("\r").strip())
                i += 1
            meta[k] = ("\n" if v.startswith("|") else " ").join(block).strip()
            continue
        if v == "":
            items = []
            j = i
            while j < n and (header_lines[j].strip().startswith("- ") or header_lines[j].strip() == "-"):
                items.append(_fm_scalar(header_lines[j].strip()[1:]))
                j += 1
            if items:
                meta[k] = items
                i = j
            else:
                meta[k] = ""
            continue
        if v.startswith("[") and v.endswith("]"):
            try:
                meta[k] = json.loads(v)
            except Exception:
                meta[k] = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        elif (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            meta[k] = v[1:-1].replace('\\"', '"')
        elif v.lower() == "true":
            meta[k] = True
        elif v.lower() == "false":
            meta[k] = False
        elif v.isdigit():
            meta[k] = int(v)
        else:
            meta[k] = v
    return meta, body


def serialize_frontmatter(meta, body):
    """Tạo nội dung Markdown kèm YAML frontmatter chuẩn."""
    lines = ["---"]
    for k, v in meta.items():
        if isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        elif isinstance(v, (int, float)):
            lines.append(f"{k}: {v}")
        elif isinstance(v, list):
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
        else:
            s = str(v or "").replace('"', '\\"')
            lines.append(f'{k}: "{s}"')
    lines.append("---")
    lines.append("")
    lines.append(body.lstrip("\r\n"))
    return "\n".join(lines)


def safe_filename(name):
    s = re.sub(r'[/\\?%*:|"<>]', '-', str(name or ''))
    s = re.sub(r'\s+', ' ', s).strip()
    return (s[:110] or "untitled") + ".md"


def _sv_co_meta(con):
    """bảng skill_versions đã có cột meta_json (tiêu đề, mô tả của bản lưu) chưa."""
    try: return "meta_json" in {r[1] for r in con.execute("PRAGMA table_info(skill_versions)")}
    except Exception: return False


def _stash_item_state(con, item_id, now_str, body_sha=None, section=None):
    """cất ghim, thứ tự, trạng thái, nhãn, lịch sử chỉnh sửa của mục sắp rời khỏi app để trả lại khi tệp quay về."""
    cols_exist = {c[1] for c in con.execute("PRAGMA table_info(items)").fetchall()}
    has_author = "created_by" in cols_exist and "updated_by" in cols_exist and "history_json" in cols_exist
    if has_author:
        r = con.execute("SELECT pinned, pinned_at, pin_locked, pin_order, manual_order, status, deleted_at, status_before_trash, created_at, config_json, created_by, updated_by, history_json FROM items WHERE id=?", (item_id,)).fetchone()
    else:
        r = con.execute("SELECT pinned, pinned_at, pin_locked, pin_order, manual_order, status, deleted_at, status_before_trash, created_at, config_json FROM items WHERE id=?", (item_id,)).fetchone()
    if not r:
        return
    tags = [x[0] for x in con.execute("SELECT t.name FROM item_tags it JOIN tags t ON t.id=it.tag_id WHERE it.item_id=?", (item_id,)).fetchall()]
    cols = ["id", "version_no", "created_at", "reason", "content_sha256", "content_snapshot", "manifest_json"] + (["meta_json"] if _sv_co_meta(con) else [])   # bản lưu có thể chưa có cột meta_json (bảng cũ)
    vers = [dict(zip(cols, v)) for v in con.execute("SELECT " + ", ".join(cols) + " FROM skill_versions WHERE skill_id=?", (item_id,)).fetchall()]
    worth = True   # luôn cất (kể cả ngày tạo) để quay về y như cũ
    if not worth:
        return False
    try:
        _old_c = json.loads(r[9] or "{}")
    except Exception:
        _old_c = {}
    state = {"pinned": r[0], "pinned_at": r[1], "pin_locked": r[2], "pin_order": r[3], "manual_order": r[4], "status": r[5], "deleted_at": r[6], "status_before_trash": r[7], "created_at": r[8], "tags": tags, "versions": vers, "body_sha": body_sha, "section": section, "ingested_at": _old_c.get("ingested_at"), "edited_after_ingest": _old_c.get("edited_after_ingest"), "ingested_mtime": _old_c.get("ingested_mtime"), "ingested_size": _old_c.get("ingested_size")}
    if has_author and len(r) > 10:
        state["created_by"] = r[10]
        state["updated_by"] = r[11]
        state["history_json"] = r[12]
    con.execute("INSERT OR REPLACE INTO removed_item_state (item_id, state_json, stashed_at) VALUES (?,?,?)", (item_id, json.dumps(state, ensure_ascii=False), now_str))
    return True


def _khoa_nhan(ten):
    """khóa so khớp nhãn: bỏ hoa thường, dấu, đ và mọi ký tự không phải chữ số, để huong-dan, Hướng dẫn, Hướng Dẫn là một."""
    t = unicodedata.normalize("NFD", str(ten or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("đ", "d")
    return re.sub(r"[^a-z0-9]+", "", t)


_NHAN_LA_DA_BAO = set()


def _bao_nhan_la(item_id, ten):
    """nhãn trong tệp mà chưa có trong danh sách thì bỏ qua (không tự tạo), chỉ ghi nhật ký máy chủ một lần."""
    k = (str(item_id), _khoa_nhan(ten))
    if k not in _NHAN_LA_DA_BAO:
        _NHAN_LA_DA_BAO.add(k)
        print(f"Nhãn chưa có, bỏ qua (không tự tạo): {ten!r} ở tệp {item_id}")


def _restore_item_state(con, item_id, now_str, tag_id_by_name, src_id=None):
    """trả lại phần đã cất khi tệp quay về (cùng mã mục)."""
    row = con.execute("SELECT state_json FROM removed_item_state WHERE item_id=?", (src_id or item_id,)).fetchone()
    if not row:
        return
    st = json.loads(row[0])
    cols_exist = {c[1] for c in con.execute("PRAGMA table_info(items)").fetchall()}
    has_author = "created_by" in cols_exist and "updated_by" in cols_exist and "history_json" in cols_exist
    if has_author:
        con.execute(
            "UPDATE items SET pinned=?, pinned_at=?, pin_locked=?, pin_order=?, manual_order=?, status=?, deleted_at=?, status_before_trash=?, created_at=COALESCE(?, created_at), created_by=COALESCE(?, created_by), updated_by=COALESCE(?, updated_by), history_json=COALESCE(?, history_json) WHERE id=?",
            (st.get("pinned") or 0, st.get("pinned_at") or "", st.get("pin_locked") or 0, st.get("pin_order"), None,
             st.get("status") or "active", st.get("deleted_at"), st.get("status_before_trash"), st.get("created_at"),
             st.get("created_by") or "", st.get("updated_by") or "", st.get("history_json") or "[]", item_id))
    else:
        con.execute(
            "UPDATE items SET pinned=?, pinned_at=?, pin_locked=?, pin_order=?, manual_order=?, status=?, deleted_at=?, status_before_trash=?, created_at=COALESCE(?, created_at) WHERE id=?",
            (st.get("pinned") or 0, st.get("pinned_at") or "", st.get("pin_locked") or 0, st.get("pin_order"), None,
             st.get("status") or "active", st.get("deleted_at"), st.get("status_before_trash"), st.get("created_at"), item_id))
    try:
        cur_c_row = con.execute("SELECT config_json FROM items WHERE id=?", (item_id,)).fetchone()
        if cur_c_row:
            cur_c = json.loads(cur_c_row[0] or "{}")
            for _k in ("ingested_at", "edited_after_ingest", "ingested_mtime", "ingested_size"):
                if _k in st and st[_k] is not None:
                    cur_c[_k] = st[_k]
            con.execute("UPDATE items SET config_json=? WHERE id=?", (json.dumps(cur_c, ensure_ascii=False), item_id))
    except Exception:
        pass
    for t_name in st.get("tags") or []:
        t_str = str(t_name).strip()
        if not t_str:
            continue
        t_id = tag_id_by_name.get(_khoa_nhan(t_str))
        if not t_id:   # không tự tạo nhãn mới
            _bao_nhan_la(item_id, t_str)
            continue
        con.execute("INSERT OR IGNORE INTO item_tags (item_id, tag_id, created_at) VALUES (?, ?, ?)", (item_id, t_id, now_str))
    co_meta = _sv_co_meta(con)
    for v in st.get("versions") or []:
        if co_meta:
            con.execute(
                "INSERT OR IGNORE INTO skill_versions (id, skill_id, version_no, created_at, reason, content_sha256, content_snapshot, manifest_json, meta_json) VALUES (?,?,?,?,?,?,?,?,?)",
                (v["id"], item_id, v["version_no"], v["created_at"], v["reason"], v["content_sha256"], v["content_snapshot"], v["manifest_json"], v.get("meta_json") or ""))
        else:
            con.execute(
                "INSERT OR IGNORE INTO skill_versions (id, skill_id, version_no, created_at, reason, content_sha256, content_snapshot, manifest_json) VALUES (?,?,?,?,?,?,?,?)",
                (v["id"], item_id, v["version_no"], v["created_at"], v["reason"], v["content_sha256"], v["content_snapshot"], v["manifest_json"]))
    con.execute("DELETE FROM removed_item_state WHERE item_id=?", (src_id or item_id,))


def _scan_and_index_files_impl(con, files_dir=None, force=False, now_fn=None, *, prune=True):
    """
    Quét toàn bộ file .md trong các thư mục gốc đã cấu hình.
    Đồng bộ siêu tốc vào SQLite (chỉ parse file mới hoặc có mtime thay đổi).
    """
    now_str = (now_fn() if callable(now_fn) else get_now_iso())
    settings = get_folder_settings(con)
    root_p = Path(settings["workspace_root"])

    if files_dir:
        files_p = Path(files_dir)
        files_p.mkdir(parents=True, exist_ok=True)
    else:
        files_p = None

    stats = {"scanned": 0, "indexed": 0, "skipped": 0, "errors": 0}

    # Đảm bảo các cột tác giả và lịch sử tồn tại trong items
    try:
        item_cols = {c[1] for c in con.execute("PRAGMA table_info(items)").fetchall()}
        if "created_by" not in item_cols: con.execute("ALTER TABLE items ADD COLUMN created_by TEXT NOT NULL DEFAULT ''")
        if "updated_by" not in item_cols: con.execute("ALTER TABLE items ADD COLUMN updated_by TEXT NOT NULL DEFAULT ''")
        if "history_json" not in item_cols: con.execute("ALTER TABLE items ADD COLUMN history_json TEXT NOT NULL DEFAULT '[]'")
    except Exception:
        pass

    # Lấy danh sách ID hiện có trong SQLite để giữ cấu hình pin/order
    existing_items = {}
    cols_exist = {r[1] for r in con.execute("PRAGMA table_info(items)").fetchall()}
    has_author_cols = "created_by" in cols_exist and "updated_by" in cols_exist and "history_json" in cols_exist
    sql_cols = "id, name, pinned, pinned_at, pin_locked, pin_order, manual_order, content_file, status, updated_at, config_json" + (", created_by, updated_by, history_json" if has_author_cols else "")
    col_names = ["id", "name", "pinned", "pinned_at", "pin_locked", "pin_order", "manual_order", "content_file", "status", "updated_at", "config_json"] + (["created_by", "updated_by", "history_json"] if has_author_cols else [])
    for r in con.execute("SELECT " + sql_cols + " FROM items"):
        existing_items[r[0]] = dict(zip(col_names, r))
    # tệp nguồn hiện tại của từng mục, để nhận ra hai tệp cùng id
    # ánh xạ ngược source_file -> id cho các mục đang sống (không ở Thùng rác) để tệp mới dán trùng tên không đụng bản trong Thùng rác
    src_by_id = {}
    active_id_by_src = {}
    trashed_file_first_ids = set()
    for r in con.execute("SELECT id, status, config_json FROM items WHERE type='Skill'"):
        try:
            _c0 = json.loads(r[2] or "{}")
            _sf0 = _c0.get("source_file")
        except Exception:
            _c0, _sf0 = {}, None
        if r[1] == "trashed" and _c0.get("trashed_source_file"):
            trashed_file_first_ids.add(r[0])
            continue
        if _sf0:
            src_by_id[r[0]] = _sf0
            if r[1] != "trashed":
                active_id_by_src[_sf0] = r[0]
    claimed_in_scan = {}
    new_items_this_scan = []
    removed_this_scan = []

    # phần đã cất của các mục rời khỏi app (để trả khi tệp quay về)
    con.execute("CREATE TABLE IF NOT EXISTS removed_item_state (item_id TEXT PRIMARY KEY, state_json TEXT NOT NULL, stashed_at TEXT NOT NULL)")
    stash_ids = {r[0] for r in con.execute("SELECT item_id FROM removed_item_state").fetchall()}

    # Lấy danh sách tag
    tag_id_by_name = {}
    for r in con.execute("SELECT id, name FROM tags"):
        tag_id_by_name[_khoa_nhan(r[1])] = r[0]   # khóa bỏ dấu, hoa thường, gạch

    valid_file_paths = set()
    active_item_ids = set()


    section_plan = []
    missing_secs = set()
    missing_rule_sources = []
    all_resolved = set()
    for sec, rel in settings["folders"].items():
        fp = Path(rel) if Path(rel).is_absolute() else root_p / rel
        if not fp.exists() or not _dir_readable(fp):
            missing_secs.add(sec)   # thư mục tạm mất/không đọc được thì giữ nguyên các mục của mục này
            continue
        # Quét phẳng: CHỈ quét file .md ở cấp gốc của từng thư mục, không quét đệ quy
        files_to_scan = _section_files(sec, fp)
        section_plan.append((sec, fp, [(f, None) for f in files_to_scan], False))
        for _pf in files_to_scan:
            try:
                all_resolved.add(_pf.resolve())
            except OSError:
                pass

    _extra_seen = set()
    for rule in settings.get("extra_rules", []):
        sec = rule.get("target_section")
        if sec not in EXTRA_RULE_SECTIONS:
            continue
        src = str(rule.get("source") or "").strip()
        fn = _extra_names(rule)
        if not src or not fn:
            continue
        fp = Path(src) if Path(src).is_absolute() else root_p / src
        if not fp.exists() or not _dir_readable(fp):
            missing_rule_sources.append(str(fp.resolve()) if fp.exists() else str(fp))
            continue
        rule_files = []
        for _f, _s in _extra_rule_files(fp, fn):
            try:
                _k = (sec, _f.resolve())
            except OSError:
                continue
            if _k in _extra_seen:      # một tệp khớp nhiều nguồn cùng mục thì chỉ tính một mục
                continue
            _extra_seen.add(_k)
            rule_files.append((_f, _s))
        section_plan.append((sec, fp, rule_files, True))
        for _pf, _sub in rule_files:
            try:
                all_resolved.add(_pf.resolve())
            except OSError:
                pass

    for sec, fp, files_to_scan, is_extra in section_plan:
        for f, sub_name in files_to_scan:
            valid_file_paths.add(f.resolve())
            stats["scanned"] += 1

            try:
                f_stat = f.stat()
                f_key = str(f.resolve())
            except OSError:
                continue   # tệp vừa biến mất giữa chừng thì bỏ qua, không làm hỏng cả lần quét
            mtime = f_stat.st_mtime
            size = f_stat.st_size

            _cached = _scan_cache.get(f_key)
            if not force and _cached and _cached[0] == (mtime, size) and _cached[1] in existing_items and _cached[1] not in trashed_file_first_ids:   # chỉ bỏ qua khi app còn bản ghi sống
                stats["skipped"] += 1
                continue

            try:
                raw_text = f.read_text(encoding="utf-8", errors="replace")
                meta, body = parse_frontmatter(raw_text)

                # Xác định ID
                if is_extra:
                    _path_id = f"{sec}__ext_{hashlib.md5(str(f.resolve()).encode('utf-8')).hexdigest()[:12]}"
                else:
                    _path_id = f"{sec}__{hashlib.md5(str(f.relative_to(fp)).encode('utf-8')).hexdigest()[:12]}"
                item_id = str(meta.get("id") or "").strip()
                if not item_id:
                    item_id = active_id_by_src.get(f_key) or _path_id   # ưu tiên id đang sống của đúng đường dẫn, rồi mới dùng deterministic ID
                else:
                    # hai tệp cùng dòng id thì tệp đến sau lấy mã riêng theo tên tệp (không gộp thành một mục)
                    _own = src_by_id.get(item_id)
                    if _own and _own != f_key:
                        try:
                            _own_res = Path(_own).resolve()
                        except OSError:
                            _own_res = None
                        if _own_res is not None and _own_res in all_resolved and str(_own_res) != f_key:
                            item_id = _path_id
                    _claimant = claimed_in_scan.get(item_id)
                    if _claimant and _claimant != f_key:
                        item_id = _path_id
                # nếu trùng id của bản cũ đã dời sang data/trash/, tệp ở thư mục chính là bản MỚI -> cấp id riêng ổn định theo đường dẫn
                if item_id in trashed_file_first_ids:
                    item_id = active_id_by_src.get(f_key) or f"{sec}__{uuid.uuid4().hex[:12]}"
                claimed_in_scan.setdefault(item_id, f_key)
                active_item_ids.add(item_id)

                # Tiêu đề
                title = str(meta.get("title") or "").strip()
                if not title:
                    # Lấy heading 1 đầu tiên hoặc tên file
                    h1_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
                    if h1_match:
                        title = h1_match.group(1).strip()
                    else:
                        title = f.name if is_extra else f.stem.replace("-", " ").replace("_", " ").strip()
                if is_extra and sub_name and sub_name.lower() not in title.lower():
                    title = f"{title} ({sub_name})"
                if sec == "tasks" and ("claude" in f.stem.lower()) and title.startswith("Backups"):
                    title = van("file_workspace_engine.cap_nhat_cong_viec_claude")

                # Mô tả
                desc = str(meta.get("description") or "").strip()
                if not desc:
                    lines = [l.strip() for l in body.splitlines() if l.strip() and not l.startswith("#")]
                    desc = lines[0][:220] if lines else ""

                status = str(meta.get("status") or "active").strip()
                if status not in ("active", "archived", "trashed"):
                    status = "active"

                # Giữ nguyên ghim & sắp xếp nếu người dùng đã tùy chỉnh trong DB
                ex = existing_items.get(item_id, {})
                pinned = 1 if (ex.get("pinned") if "pinned" in ex else meta.get("pinned")) else 0
                pinned_at = ex.get("pinned_at") or meta.get("pinned_at") or (now_str if pinned else "")
                pin_locked = 1 if (ex.get("pin_locked") if "pin_locked" in ex else meta.get("pin_locked")) else 0
                pin_order = ex.get("pin_order") if ex.get("pin_order") is not None else meta.get("pin_order")
                manual_order = None   # thứ tự thủ công đã bỏ, cột manual_order luôn rỗng

                # tệp chưa có created_at hoặc chỉ ghi ngày YYYY-MM-DD (không có giờ) thì dùng giờ tạo thật của tệp (macOS: st_birthtime), không dùng ctime
                _birth = getattr(f_stat, "st_birthtime", None) or f_stat.st_ctime
                _meta_c = str(meta.get("created_at") or "").strip()
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", _meta_c):
                    _meta_c = ""
                c_time = _meta_c or datetime.fromtimestamp(_birth, tz=timezone.utc).isoformat()
                _mtime_iso = datetime.fromtimestamp(f_stat.st_mtime, tz=timezone.utc).isoformat()
                u_time = meta.get("updated_at") or _mtime_iso
                # tệp được sửa ngoài app (AI ghi thêm, Chủ sở hữu sửa tay) thì ngày cập nhật theo lúc sửa tệp nếu mới hơn dòng updated_at trong đầu tệp
                u_time = _later_iso(_mtime_iso, u_time)
                if item_id not in existing_items:
                    u_time = _later_iso(u_time, c_time)

                # File nội dung lưu vào data/files/ (chỉ ghi khi nội dung thực sự thay đổi để tránh chạm mtime)
                content_filename = item_id + ".md"
                body_changed = False
                if files_p:
                    cp = files_p / content_filename
                    try:
                        if not cp.exists():
                            cp.write_text(body, encoding="utf-8")
                            body_changed = True
                        elif cp.read_text(encoding="utf-8", errors="replace") != body:
                            cp.write_text(body, encoding="utf-8")
                            body_changed = True
                    except Exception:
                        pass

                # Kiểm tra bài viết mới hay cập nhật để ghi nhật ký hoạt động đầy đủ
                is_new_item = item_id not in existing_items
                old_updated_at = ex.get("updated_at") if ex else None
                old_cfg = {}
                if ex and ex.get("config_json"):
                    try:
                        old_cfg = json.loads(ex.get("config_json") or "{}")
                    except Exception:
                        old_cfg = {}

                if is_new_item:
                    ingested_at = now_str
                    ingested_mtime = mtime
                    ingested_size = size
                    edited_after_ingest = False
                else:
                    ingested_at = old_cfg.get("ingested_at") or ""
                    ingested_mtime = old_cfg.get("ingested_mtime")
                    ingested_size = old_cfg.get("ingested_size")
                    edited_after_ingest = bool(old_cfg.get("edited_after_ingest"))
                    if not edited_after_ingest:
                        if body_changed or (ex.get("name") and ex.get("name") != title) or (old_updated_at and _iso_diff_seconds(old_updated_at, u_time) > 2):
                            edited_after_ingest = True
                        elif ingested_mtime is not None and (abs(float(mtime) - float(ingested_mtime)) > 1.0 or (ingested_size is not None and int(size) != int(ingested_size))):
                            edited_after_ingest = True

                cfg_obj = {
                    "workspace_section": sec,
                    "source_file": str(f.resolve()),
                    "source_rel": str(f.relative_to(root_p)) if root_p in f.parents else str(f),
                    "ingested_at": ingested_at,
                    "edited_after_ingest": edited_after_ingest
                }
                if is_extra:
                    cfg_obj["extra_rule"] = True
                    if sub_name:
                        cfg_obj["extra_project"] = sub_name
                if ingested_mtime is not None:
                    cfg_obj["ingested_mtime"] = ingested_mtime
                if ingested_size is not None:
                    cfg_obj["ingested_size"] = ingested_size

                # mục MỚI có dòng status: archived hoặc trashed trong đầu tệp thì vào đúng chỗ đó (mục đã có thì giữ trạng thái đang có)
                _status_new = status if (is_new_item and status in ("archived", "trashed")) else "active"
                _deleted_new = now_str if _status_new == "trashed" else None

                # Tác giả tạo, tác giả sửa lần cuối và lịch sử sửa đổi
                _meta_ok = author_meta_trusted(con, meta, item_id)   # chỉ tin tác giả tự khai trong đầu tệp khi có chữ ký đúng của server
                c_by = (meta.get("created_by") if _meta_ok else "") or (ex.get("created_by") if ex else "") or ""
                u_by = (meta.get("updated_by") if _meta_ok else "") or (ex.get("updated_by") if ex else "") or ""
                hist_raw = meta.get("history") if _meta_ok else None
                if isinstance(hist_raw, list):
                    history_json = json.dumps(hist_raw, ensure_ascii=False)
                elif ex and ex.get("history_json"):
                    history_json = ex.get("history_json")
                else:
                    history_json = "[]"

                if is_new_item and not c_by:
                    c_by = "Không xác định"
                if not u_by:
                    u_by = c_by or "Không xác định"

                # Upsert vào bảng items (nếu file tồn tại trên đĩa, khôi phục status='active' và deleted_at=NULL)
                con.execute(
                    "INSERT INTO items (id, type, name, description, status, content_file, "
                    "created_at, updated_at, deleted_at, enabled, config_json, managed_dir, "
                    "pinned, pinned_at, pin_locked, pin_order, manual_order, created_by, updated_by, history_json) "
                    "VALUES (?, 'Skill', ?, ?, ?, ?, ?, ?, ?, 1, ?, '', ?, ?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET "
                    "name=excluded.name, description=excluded.description, "
                    "status=CASE WHEN items.status IN ('trashed','archived') THEN items.status ELSE 'active' END, "
                    "deleted_at=CASE WHEN items.status IN ('trashed','archived') THEN items.deleted_at ELSE NULL END, "
                    "created_at=CASE WHEN length(items.created_at)=10 AND items.created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN excluded.created_at ELSE items.created_at END, "
                    "updated_at=excluded.updated_at, config_json=excluded.config_json, "
                    "content_file=excluded.content_file, "
                    "created_by=CASE WHEN items.created_by != '' AND items.created_by != 'Không xác định' THEN items.created_by ELSE excluded.created_by END, "
                    "updated_by=CASE WHEN excluded.updated_by != '' AND excluded.updated_by != 'Không xác định' THEN excluded.updated_by ELSE CASE WHEN items.updated_by != '' THEN items.updated_by ELSE excluded.updated_by END END, "
                    "history_json=CASE WHEN excluded.history_json != '[]' THEN excluded.history_json ELSE items.history_json END",
                    (
                        item_id, title, desc, _status_new, content_filename,
                        c_time, u_time, _deleted_new, json.dumps(cfg_obj, ensure_ascii=False),
                        pinned, pinned_at, pin_locked, pin_order, manual_order,
                        c_by, u_by, history_json
                    )
                )

                if is_new_item and _status_new == "trashed":
                    con.execute("UPDATE items SET status_before_trash='active' WHERE id=?", (item_id,))

                # Ghi nhận hoạt động vào bảng activity (không bỏ sót bất kỳ log nào)
                try:
                    if is_new_item and not item_id.startswith("lite_demo_v1_"):
                        con.execute(
                            "INSERT INTO activity (action, item_id, item_name, detail, created_at, updated_at, metadata_json) "
                            "VALUES ('created', ?, ?, ?, ?, ?, ?)",
                            (
                                item_id, title, van("file_workspace_engine.phat_hien_tep_md_moi_ngoai", sec=sec, p2=f.name),
                                now_str, now_str, json.dumps({"source": "file_sync", "file": str(f.resolve()), "section": sec}, ensure_ascii=False)
                            )
                        )
                    elif old_updated_at and _iso_diff_seconds(old_updated_at, u_time) > 5 and not _recent_file_update(con, item_id, now_str):
                        con.execute(
                            "INSERT INTO activity (action, item_id, item_name, detail, created_at, updated_at, metadata_json) "
                            "VALUES ('updated', ?, ?, ?, ?, ?, ?)",
                            (
                                item_id, title, van("file_workspace_engine.cap_nhat_noi_dung_tep_md", sec=sec, p2=f.name),
                                now_str, now_str, json.dumps({"source": "file_sync", "file": str(f.resolve()), "section": sec}, ensure_ascii=False)
                            )
                        )
                except Exception as log_err:
                    print(f"Activity log warning: {log_err}")

                # Xử lý tags
                tags = meta.get("tags", [])
                if sec == "tasks" and not tags:
                    fn_low = f.stem.lower()
                    for ai_k, ai_lbl in [("antigravity", "Antigravity"), ("chatgpt", "ChatGPT"), ("claude", "Claude"), ("codex", "Codex"), ("grok", "Grok Build"), ("gemini", "Gemini"), ("deepseek", "DeepSeek"), ("cursor", "Cursor"), ("copilot", "Copilot")]:
                        if ai_k in fn_low:
                            tags = [ai_lbl]
                            break
                if isinstance(tags, str):
                    tags = [x for x in re.split(r"[,;]", tags)]   # tags: a, b (dạng chuỗi)
                if isinstance(tags, list):
                    for t_name in tags:
                        t_str = str(t_name).strip()
                        if not t_str:
                            continue
                        t_id = tag_id_by_name.get(_khoa_nhan(t_str))
                        if not t_id:   # không tự tạo nhãn mới, chỉ gắn vào nhãn đã có
                            _bao_nhan_la(item_id, t_str)
                            continue
                        con.execute(
                            "INSERT OR IGNORE INTO item_tags (item_id, tag_id, created_at) VALUES (?, ?, ?)",
                            (item_id, t_id, now_str)
                        )

                _restored = False
                if is_new_item and item_id in stash_ids:   # tệp quay về thì trả ghim, trạng thái, nhãn, lịch sử
                    _restore_item_state(con, item_id, now_str, tag_id_by_name)
                    stash_ids.discard(item_id)
                    _restored = True
                if is_new_item and not _restored:
                    new_items_this_scan.append((item_id, sec, _body_sha(body)))
                _scan_cache[f_key] = ((mtime, size), item_id)
                stats["indexed"] += 1
            except Exception as e:
                stats["errors"] += 1
                print(f"Error indexing {f}: {e}")

    if not prune:
        con.commit()
        return stats

    # Auto Clean-up: Tự động dọn dẹp các bài quét thừa từ code repo hoặc file bị xóa ngoài đĩa
    cleaned_count = 0
    for r in con.execute("SELECT id, status, config_json FROM items WHERE type='Skill'").fetchall():
        it_id, it_status, it_cfg_raw = r[0], r[1], r[2]
        try:
            cfg = json.loads(it_cfg_raw or "{}")
            # (File-first): mục đã dời tệp gốc sang data/trash/ thì giữ nguyên bản ghi trong Thùng rác cho tới khi khôi phục hoặc xóa vĩnh viễn
            if it_status == "trashed" and cfg.get("trashed_source_file"):
                continue
            sf = cfg.get("source_file")
            if cfg.get("workspace_section") in missing_secs and not cfg.get("extra_rule"):
                continue   # thư mục của mục này tạm mất/không đọc được thì giữ nguyên các mục
            if cfg.get("extra_rule") and sf and missing_rule_sources:
                _sf_str = str(sf)
                if any(_sf_str == m or _sf_str.startswith(m.rstrip("/") + "/") for m in missing_rule_sources):
                    continue
            # Nếu không có source_file, hoặc file không tồn tại, hoặc không nằm trong danh mục quét hợp lệ:
            if not sf or not Path(sf).exists() or Path(sf).resolve() not in valid_file_paths:
                _bsha = None
                if files_p:
                    try:
                        _bsha = _body_sha((files_p / (it_id + ".md")).read_text(encoding="utf-8", errors="replace"))
                    except Exception:
                        _bsha = None
                if _stash_item_state(con, it_id, now_str, _bsha, cfg.get("workspace_section")):   # -
                    removed_this_scan.append((it_id, cfg.get("workspace_section"), _bsha))
                con.execute("DELETE FROM item_tags WHERE item_id=?", (it_id,))
                con.execute("DELETE FROM skill_versions WHERE skill_id=?", (it_id,))
                con.execute("DELETE FROM items WHERE id=?", (it_id,))
                if files_p:
                    (files_p / (it_id + ".md")).unlink(missing_ok=True)
                cleaned_count += 1
        except Exception:
            pass
    if cleaned_count:
        stats["cleaned"] = cleaned_count

    # đổi tên tệp (tệp không có dòng id) thì mục mới có nội dung y hệt mục vừa rời đi sẽ nhận lại ghim, nhãn, lịch sử
    if new_items_this_scan and removed_this_scan:
        for _nid, _nsec, _nsha in new_items_this_scan:
            if not _nsha:
                continue
            _news = [x for x in new_items_this_scan if x[1] == _nsec and x[2] == _nsha]
            _olds = [x for x in removed_this_scan if x[1] == _nsec and x[2] == _nsha]
            if len(_news) == 1 and len(_olds) == 1:
                try:
                    _restore_item_state(con, _nid, now_str, tag_id_by_name, src_id=_olds[0][0])
                    stats["renamed"] = stats.get("renamed", 0) + 1
                except Exception as _re_err:
                    print(f"Rename restore warning: {_re_err}")

    # phần đã cất của mục không quay lại sau 180 ngày thì dọn
    try:
        _pn = _parse_iso(now_str)
        if _pn is not None:
            con.execute("DELETE FROM removed_item_state WHERE stashed_at < ?", ((_pn - timedelta(days=180)).isoformat(),))
    except Exception:
        pass

    con.commit()
    return stats


def scan_and_index_files(con, files_dir=None, force=False, now_fn=None, *, prune=True):
    """mỗi lần chỉ một lần quét chạy (tránh hai yêu cầu quét chồng nhau)."""
    global _last_scan_end
    with _SCAN_LOCK:
        try:
            return _scan_and_index_files_impl(con, files_dir=files_dir, force=force, now_fn=now_fn, prune=prune)
        finally:
            _last_scan_end = time.monotonic()


def quick_scan(con, files_dir=None, now_fn=None, min_interval=1.0):
    """quét nhanh (chỉ đọc thông tin tệp, tệp không đổi thì bỏ qua) trước khi AI đọc; bỏ qua nếu vừa quét xong chưa quá min_interval giây."""
    with _SCAN_LOCK:
        if time.monotonic() - _last_scan_end < min_interval:
            return None
        return scan_and_index_files(con, files_dir=files_dir, force=False, now_fn=now_fn)


def open_in_finder(con, path=None, section=None, reveal=False):
    """
    Mở thư mục hoặc tệp trong Finder macOS (không chặn tiến trình).
    """
    settings = get_folder_settings(con)
    root_p = Path(settings["workspace_root"])

    target = None
    if section:
        if section == "root":
            target = root_p
        else:
            rel = settings["folders"].get(section)
            if rel:
                target = Path(rel) if Path(rel).is_absolute() else root_p / rel
    elif path:
        target = Path(path)
        if not target.is_absolute():
            target = root_p / path

    if not target or not target.exists():
        raise FileNotFoundError(cau("file_workspace_engine.khong_tim_thay_duong_dan", p1=target or path or section))

    resolved = target.resolve()
    if os.name == "nt":
        os.startfile(str(resolved.parent if resolved.is_file() else resolved))
        return str(resolved)
    cmd = ["open", "-R", str(resolved)] if (reveal or resolved.is_file()) else ["open", str(resolved)]
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return str(resolved)


# ===== chữ ký tác giả. Chỉ tin created_by, updated_by, history trong đầu tệp khi chính server đã ký =====
def _author_key(con):
    """Khóa ký nằm cạnh cơ sở dữ liệu (data/author_sign.key, quyền 600), tạo lần đầu khi cần."""
    import secrets
    try:
        db_file = con.execute("PRAGMA database_list").fetchone()[2]
        if not db_file:  # database không có tệp (:memory:) thì không ghi khóa vào thư mục đang đứng
            return b""
        kp = Path(db_file).parent / "author_sign.key"
    except Exception:
        return b""
    try:
        if kp.exists():
            k = kp.read_text(encoding="utf-8").strip()
            if k:
                return k.encode("utf-8")
        k = secrets.token_hex(32)
        kp.write_text(k, encoding="utf-8")
        try: os.chmod(kp, 0o600)
        except Exception: pass
        return k.encode("utf-8")
    except Exception:
        return b""


def author_sig(con, item_id, created_by, updated_by, history):
    import hmac
    key = _author_key(con)
    if not key:
        return ""
    payload = json.dumps([str(item_id), str(created_by or ""), str(updated_by or ""), history if isinstance(history, list) else []], ensure_ascii=False, sort_keys=True)
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def author_meta_trusted(con, meta, item_id):
    """True nếu đầu tệp có chữ ký tác giả do server ký và khớp đúng id, tác giả tạo, tác giả sửa, lịch sử."""
    import hmac
    if not isinstance(meta, dict):
        return False
    sig = str(meta.get("author_sig") or "").strip()
    if not sig:
        return False
    want = author_sig(con, item_id, meta.get("created_by"), meta.get("updated_by"), meta.get("history"))
    return bool(want) and hmac.compare_digest(sig, want)


def write_item_to_disk(con, item_id, title, desc, body, sec, tags=None, files_dir=None, now_fn=None, author=None, action=None, history=None, rule0_path=None):
    """
 Khi người dùng tạo/sửa trên Web hoặc qua công cụ AI:
 Ghi trực tiếp vào file .md trong thư mục gốc tương ứng kèm tác giả và lịch sử đầy đủ, không cắt.
 """
    now_str = (now_fn() if callable(now_fn) else get_now_iso())
    settings = get_folder_settings(con)
    root_p = Path(settings["workspace_root"])

    sec_rel = settings["folders"].get(sec, sec.capitalize())
    sec_p = Path(sec_rel) if Path(sec_rel).is_absolute() else root_p / sec_rel

    # Kiểm tra xem file đã có trên đĩa chưa (dựa theo config_json cũ)
    existing_file = None
    row = con.execute("SELECT config_json, created_at, pinned, pinned_at, pin_locked FROM items WHERE id=?", (item_id,)).fetchone()
    if row:
        try:
            old_cfg = json.loads(row[0] or "{}")
            sf = old_cfg.get("source_file")
            if sf and Path(sf).exists():
                existing_file = Path(sf)
            elif old_cfg.get("source_rel"):
                sr = root_p / old_cfg.get("source_rel")
                if sr.exists():
                    existing_file = sr
        except Exception:
            pass

    if rule0_path is not None:
        target_file = rule0_path
    else:
        if existing_file is None:
            sec_p.mkdir(parents=True, exist_ok=True)
        target_file = existing_file or (sec_p / safe_filename(title))

    # Đọc frontmatter hiện có nếu file đã tồn tại trên đĩa để giữ lại thông tin
    existing_meta = {}
    if target_file.exists():
        try:
            existing_meta, _ = parse_frontmatter(target_file.read_text(encoding="utf-8"))
        except Exception:
            existing_meta = {}
        if existing_meta and not author_meta_trusted(con, existing_meta, item_id):   # đầu tệp chưa ký thì không tin tác giả và lịch sử tự khai
            existing_meta = {k: v for k, v in existing_meta.items() if k not in ("created_by", "updated_by", "history")}

    author_cols = {c[1] for c in con.execute("PRAGMA table_info(items)").fetchall()}
    has_author = "created_by" in author_cols and "updated_by" in author_cols and "history_json" in author_cols
    db_created_by = ""
    db_updated_by = ""
    db_history = []
    if has_author:
        r_author = con.execute("SELECT created_by, updated_by, history_json FROM items WHERE id=?", (item_id,)).fetchone()
        if r_author:
            db_created_by = r_author[0] or ""
            db_updated_by = r_author[1] or ""
            if r_author[2]:
                try:
                    db_history = json.loads(r_author[2])
                except Exception:
                    db_history = []

    resolved_author = (author or "").strip() or "Không xác định"
    ex_c = (existing_meta.get("created_by") or "").strip()
    db_c = (db_created_by or "").strip()
    if ex_c and ex_c != "Không xác định":
        c_by = ex_c
    elif db_c and db_c != "Không xác định":
        c_by = db_c
    else:
        c_by = ex_c or db_c or resolved_author

    if author is not None and str(author).strip():
        u_by = str(author).strip()
    else:
        u_by = (existing_meta.get("updated_by") or "").strip() or (db_updated_by or "").strip() or c_by or "Không xác định"

    # Lưu đầy đủ lịch sử vào YAML frontmatter (không cắt bớt các lần sửa cũ)
    if isinstance(history, list):
        hist = list(history)
    else:
        disk_hist = existing_meta.get("history")
        if isinstance(disk_hist, list) and len(disk_hist) >= len(db_history if isinstance(db_history, list) else []):
            hist = list(disk_hist)
        elif isinstance(db_history, list):
            hist = list(db_history)
        else:
            hist = []
        if action or author:
            new_entry = {
                "at": now_str[:16].replace("T", " "),
                "by": u_by,
                "action": action or van("file_workspace_engine.chinh_sua_bai_viet")
            }
            hist = hist + [new_entry]

    meta = {
        "id": item_id,
        "title": title,
        "type": "Skill",
        "section": sec,
        "status": "active",
        "description": desc,
        "tags": tags or [],
        "pinned": bool(row[2]) if row else False,
        "pinned_at": row[3] if row and row[3] else "",
        "pin_locked": bool(row[4]) if row else False,
        "created_at": row[1] if row and row[1] else now_str,
        "created_by": c_by,
        "updated_at": now_str,
        "updated_by": u_by,
        "history": hist
    }
    meta["author_sig"] = author_sig(con, item_id, c_by, u_by, hist)   # -

    full_md = serialize_frontmatter(meta, body)
    if rule0_path is None:
        target_file.write_text(full_md, encoding="utf-8")
    else:
        staged = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=".scm-rule0-", dir=target_file.parent, delete=False,
        )
        try:
            with staged:
                os.fchmod(staged.fileno(), stat.S_IMODE(target_file.stat().st_mode))
                staged.write(full_md)
                staged.flush()
                os.fsync(staged.fileno())
            os.replace(staged.name, target_file)
        finally:
            Path(staged.name).unlink(missing_ok=True)

    # Đồng bộ vào data/files/ để tương thích
    if files_dir:
        files_p = Path(files_dir)
        files_p.mkdir(parents=True, exist_ok=True)
        (files_p / f"{item_id}.md").write_text(body, encoding="utf-8")

    # Cập nhật cache quét
    f_stat = target_file.stat()
    _scan_cache[str(target_file.resolve())] = ((f_stat.st_mtime, f_stat.st_size), item_id)
    try:
        cur_cfg = json.loads(row[0] or "{}") if row else {}
        cur_cfg["workspace_section"] = "rules" if rule0_path is not None else sec
        cur_cfg["source_file"] = str(target_file.resolve())
        source_root = rule0_path.parent.parent if rule0_path is not None else root_p
        cur_cfg["source_rel"] = str(target_file.relative_to(source_root)) if source_root in target_file.parents else str(target_file)
        if not cur_cfg.get("ingested_at"):
            cur_cfg["ingested_at"] = now_str
            cur_cfg["ingested_mtime"] = f_stat.st_mtime
            cur_cfg["ingested_size"] = f_stat.st_size
            cur_cfg.setdefault("edited_after_ingest", False)
        con.execute("UPDATE items SET config_json=? WHERE id=?", (json.dumps(cur_cfg, ensure_ascii=False), item_id))
        if has_author:
            con.execute("UPDATE items SET created_by=?, updated_by=?, history_json=? WHERE id=?",
                        (c_by, u_by, json.dumps(hist, ensure_ascii=False), item_id))
    except Exception:
        pass
    return str(target_file.resolve())
