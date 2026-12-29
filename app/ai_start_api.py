"""Trang bắt đầu cho AI vào S Core (CHỈ ĐỌC).

Các đường đọc:
  /api/ai-start   văn bản gọn: Quy tắc 0, cách làm việc, tên Quy tắc, tổng quan (số mục, nhãn), cách tìm/đọc, tóm tắt Công việc
                  (?mode=paste cho AI chỉ chat; ?topic=nhãn[&full=1] vẫn dùng được)
  /api/ai-find    văn bản: tìm mục theo từ khóa, nhãn hoặc phần
  /api/ai-read    văn bản: đọc một mục (?id=), nhiều mục đã chọn (?ids=a,b,c), hết một nhãn (?label=),
                  hoặc hết các mục khớp một tìm kiếm (?q=... và/hoặc ?section=...); đọc nhiều thì có lệnh ĐỌC TIẾP (&skip=)
  /api/ai-items   JSON: danh sách mục có tìm kiếm + phân trang, cho hộp "Chọn bài" ở giao diện
  /api/ai-topics  JSON: danh sách chủ đề (nhãn) kèm số mục
  /api/ai-prompt  JSON: chữ Chủ sở hữu đã sửa trong lời nhắc cho AI (POST từ giao diện để lưu; chỉ chữ, không có lệnh)

Các đường GET chỉ ĐỌC. Ngoại lệ duy nhất là create_list (lưu danh sách bài Chủ sở hữu chọn vào bảng riêng ai_lists, chỉ gọi từ giao diện). Chỉ lấy mục loại Skill đang hoạt động (không lấy Tool/MCP, mục lưu trữ, Thùng rác).
Trang bắt đầu KHÔNG liệt kê từng bài (có thể rất nhiều): chỉ số lượng, nhãn và cách tìm.
"""
import hashlib
import json
import re
import secrets
import sqlite3
import sys
import textwrap
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote
from contextvars import ContextVar
from thong_bao import cau, van as vi_text

_display = ContextVar("ai_display", default="vi")
_EN = json.loads((Path(__file__).parent / "locales/ai.en.json").read_text(encoding="utf-8"))


def van(key, **params):
    if _display.get() == "en" and key in _EN:
        return _EN[key].format(**params) if params else _EN[key]
    return vi_text(key, **params)


def section_label(section):
    return van(_section_keys[section])


_section_keys = {"projects":"ai_start_api.du_an", "knowledge":"ai_start_api.kien_thuc",
                 "guides":"ai_start_api.huong_dan", "rules":"ai_start_api.quy_tac", "skills":"ai_start_api.ky_nang"}

import search_engine

SECTION_LABEL = {key: section_label(key) for key in _section_keys}
RULE0_CANONICAL_REL = "rules/quy-tac-0-doc-truoc-va-chi-doc.md"
RULE0_CANONICAL_BASENAME = "quy-tac-0-doc-truoc-va-chi-doc.md"
PROFILE_DIR_NAME = "memory"
PROFILE_BASENAME = "owner-profile.md"
PROFILE_CORE_HASH_KEY = "memory_profile_core_hash"
PROFILE_CORE_MAX_CHARS = 1800   # trần mềm ~500-530 token tiếng Việt trộn Markdown (đo thực tế ~3,4 ký tự/token), chỉ cắt theo ranh giới dòng
PROFILE_CORE_RE = re.compile(r"<!--\s*CORE_START\s*-->(.*?)<!--\s*CORE_END\s*-->", re.S)
PASTE_TOTAL_CAP = 30000   # bản dán sẵn: tổng nội dung kèm tối đa
PASTE_ITEM_CAP = 10000    # mỗi mục kèm tối đa
MAX_IDS = 60              # số mục tối đa trong một lệnh ?ids=
MAX_LABELS_SHOWN = 40     # số nhãn hiện trong trang bắt đầu
_FOLD_CACHE = {}
LIST_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # bỏ chữ dễ nhầm (I, L, O, 0, 1)
MAX_LIST = 3000
MAX_LISTS_KEPT = 300


def _stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _fold(s):
    """Bỏ dấu, hạ chữ thường để tìm 'den hanh lang' ra 'đèn hành lang'."""
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").casefold()


def _section(cfg):
    try:
        value = (json.loads(cfg or "{}") or {}).get("workspace_section")
    except ValueError:
        value = None
    return value if value in SECTION_LABEL else "knowledge"


def _body(text):
    t = text or ""
    if t.startswith("---"):
        m = re.match(r"---\s*\n.*?\n---\s*\n", t, re.S)
        if m:
            t = t[m.end():]
    return t.strip()


def _one_line(text, limit=110):
    t = " ".join(str(text or "").split())
    return t if len(t) <= limit else t[:limit - 1] + "…"


def _snippet(text, name, limit=100):
    """Dòng đầu có nghĩa của nội dung (bỏ tiêu đề trùng tên) để thay mô tả vô nghĩa kiểu 'Ghi chú Apple · ...'."""
    nf = _fold(name)[:40]
    for line in _body(text).splitlines():
        t = re.sub(r"[*`_]{1,3}", "", line.strip().lstrip("#>-•| ")).strip()
        if len(t) < 14 or _fold(t)[:40] == nf or "|" in t or (re.match(r"^\d+[.)]\s", t) and len(t) < 32):
            continue   # bỏ dòng quá ngắn, trùng tên, dòng bảng, hoặc chỉ là tiêu đề đánh số như '1. Mục tiêu'
        return _one_line(t, limit)
    return ""


def _desc(item, read_text, limit):
    d = item["desc"].strip()
    if d and not d.startswith("Ghi chú Apple") and not d.startswith("Nhập Markdown từ"):
        return _one_line(d, limit)
    return _snippet(read_text(item["file"]), item["name"], limit) or _one_line(d, limit)


def _load(con, explicit=False):
    rows = con.execute("SELECT id,name,description,content_file,config_json,updated_at FROM items WHERE type='Skill' AND status='active'").fetchall()
    labels = {}
    for r in con.execute("SELECT it.item_id, t.name FROM item_tags it JOIN tags t ON t.id=it.tag_id"):
        labels.setdefault(r[0], []).append(r[1])
    items = []
    for r in rows:
        if not explicit and r["id"].startswith("lite_demo_v1_"):
            continue
        try:
            cfg = json.loads(r["config_json"] or "{}") or {}
        except ValueError:
            cfg = {}
        if not isinstance(cfg, dict):
            cfg = {}
        origin = str(cfg.get("origin") or "").strip().lower()
        items.append({
            "id": r["id"], "name": r["name"] or "", "desc": r["description"] or "", "file": r["content_file"],
            "section": _section(r["config_json"]), "labels": sorted(labels.get(r["id"], []), key=str.casefold),
            "updated": r["updated_at"] or "",
            "source_rel": str(cfg.get("source_rel") or "").replace("\\", "/").strip(),
            "source_file": str(cfg.get("source_file") or "").strip(),
            "origin": origin,
            "trust_level": str(cfg.get("trust_level") or "").strip().lower(),
        })
    items.sort(key=lambda i: _fold(i["name"]))
    return items


def _is_canonical_rule0(item):
    """Chỉ xác nhận đúng nguồn gốc Quy tắc 0 (rules/quy-tac-0-doc-truoc-va-chi-doc.md),
 không bao giờ chọn theo tiền tố tên hoặc mục nhập từ ngoài."""
    if not isinstance(item, dict) or item.get("section") != "rules":
        return False
    origin = str(item.get("origin") or "").strip().lower()
    trust = str(item.get("trust_level") or "").strip().lower()
    if origin.startswith("import_") or trust == "untrusted":
        return False
    src_rel = str(item.get("source_rel") or "").replace("\\", "/").lstrip("/").strip().lower()
    if src_rel == RULE0_CANONICAL_REL:
        return True
    src_file = str(item.get("source_file") or "").replace("\\", "/").strip().lower()
    if src_file.endswith("/" + RULE0_CANONICAL_REL) or src_file == RULE0_CANONICAL_REL:
        return True
    return False


def _resolve_rule0(rules):
    """Trả mục Quy tắc 0 duy nhất từ nguồn gốc được xác thực; None nếu thiếu hoặc không hợp lệ."""
    matches = [i for i in rules if _is_canonical_rule0(i)]
    if len(matches) != 1:
        return None
    return matches[0]


def _read_canonical_rule0_file(workspace_root):
    """Đọc TRỰC TIẾP đúng tệp Quy tắc 0 gốc (<workspace_root>/rules/quy-tac-0-doc-truoc-va-chi-doc.md).
 Từ chối symlink, thoát thư mục rules/, tệp thiếu, không đọc được UTF-8 hoặc nội dung rỗng."""
    if not workspace_root:
        return None, "missing_root"
    try:
        ws_root = Path(workspace_root)
        ws_res = ws_root.resolve()
        rules_dir = ws_root / "rules"
        if rules_dir.is_symlink() or not rules_dir.is_dir():
            return None, "missing_rules_dir"
        canon = rules_dir / RULE0_CANONICAL_BASENAME
        if canon.is_symlink() or not canon.is_file():
            return None, "missing_or_symlink"
        canon_res = canon.resolve()
        if canon_res.parent != (ws_res / "rules"):
            return None, "outside_rules"
        raw = _body(canon.read_text(encoding="utf-8"))
        if not raw:
            return None, "empty"
        return raw, ""
    except (OSError, UnicodeDecodeError, ValueError):
        return None, "unreadable"


def _normalize_profile_core(text):
    return str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def _profile_core_sha256(core_text):
    norm = _normalize_profile_core(core_text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _estimate_vi_tokens(text):
    """Ước lượng token tiếng Việt trộn Markdown/ASCII sát BPE (Claude/Gemini)."""
    s = str(text or "")
    non_ascii = sum(1 for c in s if ord(c) > 127)
    ascii_c = len(s) - non_ascii
    return max(1, round(ascii_c * 0.25 + non_ascii * 0.50)) if s else 0


def _read_profile_core_file(workspace_root):
    """Đọc khối CORE trong <workspace_root>/memory/owner-profile.md.
 Từ chối symlink hoặc đường dẫn thoát khỏi memory/. Thiếu tệp -> trả (None, 'missing') để bỏ qua êm."""
    if not workspace_root:
        return None, "missing_root"
    try:
        ws_root = Path(workspace_root)
        ws_res = ws_root.resolve()
        mem_dir = ws_root / PROFILE_DIR_NAME
        if mem_dir.is_symlink() or not mem_dir.is_dir():
            return None, "missing"
        prof = mem_dir / PROFILE_BASENAME
        if prof.is_symlink():
            return None, "symlink"
        if not prof.is_file():
            return None, "missing"
        if prof.resolve().parent != (ws_res / PROFILE_DIR_NAME):
            return None, "outside_memory"
        raw = prof.read_text(encoding="utf-8")
        m = PROFILE_CORE_RE.search(raw)
        if not m:
            return None, "missing_markers"
        core = _normalize_profile_core(m.group(1))
        if not core:
            return None, "empty"
        return core, ""
    except (OSError, UnicodeDecodeError, ValueError):
        return None, "unreadable"


def _get_approved_profile_hash(con):
    """Đọc mã băm SHA-256 khối CORE đã được Chủ sở hữu duyệt trong app_settings."""
    try:
        row = con.execute("SELECT value FROM app_settings WHERE key=?", (PROFILE_CORE_HASH_KEY,)).fetchone()
    except sqlite3.Error:
        return None
    if not row:
        return None
    raw_val = row[0] if not isinstance(row, sqlite3.Row) else row["value"]
    try:
        data = json.loads(raw_val or "{}")
        if isinstance(data, dict):
            h = str(data.get("sha256") or "").strip().lower()
            return h or None
    except ValueError:
        h = str(raw_val or "").strip().lower()
        return h if len(h) == 64 else None
    return None


def _trim_core_by_lines(core_text, max_chars=PROFILE_CORE_MAX_CHARS):
    """Cắt khối CORE theo ranh giới dòng hoàn chỉnh (không cắt giữa câu)."""
    norm = _normalize_profile_core(core_text)
    if len(norm) <= max_chars:
        return norm, False
    lines = norm.splitlines()
    kept = []
    used = 0
    for idx, line in enumerate(lines):
        add = len(line) + (1 if kept else 0)
        if kept and used + add > max_chars:
            return "\n".join(kept).rstrip(), True
        kept.append(line)
        used += add
        if idx == 0 and used >= max_chars and len(lines) > 1:
            return "\n".join(kept).rstrip(), True
    return "\n".join(kept).rstrip(), False


def approve_profile_core(con, workspace_root, approved_by="Chủ sở hữu"):
    """Lưu mã băm SHA-256 khối CORE sau khi Chủ sở hữu đã đọc và duyệt memory/owner-profile.md."""
    core, err = _read_profile_core_file(workspace_root)
    if not core:
        raise ValueError("Khong doc duoc khoi CORE (%s)" % (err or "empty"))
    sha = _profile_core_sha256(core)
    now = _stamp()
    payload = {
        "sha256": sha,
        "approved_by": str(approved_by or "Chủ sở hữu"),
        "approved_at": now,
        "chars": len(core),
        "est_tokens": _estimate_vi_tokens(core),
    }
    con.execute(
        "INSERT INTO app_settings(key, value, updated_at) VALUES(?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (PROFILE_CORE_HASH_KEY, json.dumps(payload, ensure_ascii=False), now),
    )
    con.commit()
    return payload


def _tasks_summary(con):
    try:
        rows = con.execute("SELECT status, COUNT(*) FROM tasks WHERE lite_sample=0 AND archived=0 AND deleted_at='' GROUP BY status").fetchall()
    except sqlite3.Error:
        return None
    c = {r[0]: r[1] for r in rows}
    return van("ai_start_api.cho_owner_duyet_lam_do_dang") % (
        c.get("cho_duyet", 0), c.get("lam_do", 0), c.get("dang_lam", 0), c.get("cho_lam", 0), c.get("xong", 0))


def _ref(item, paste):
    return "" if paste else van("ai_start_api.ma") + item["id"]


def _by_label(items, label):
    lf = _fold(label)
    return [i for i in items if i["section"] != "rules" and any(_fold(lb) == lf for lb in i["labels"])]


def _fmt_counts(k, g, s=0):
    """'5: 3 kiến thức, 1 hướng dẫn, 1 kỹ năng' — số tổng khớp với danh sách chủ đề."""
    parts = []
    if k:
        parts.append(van("ai_start_api.kien_thuc_2") % k)
    if g:
        parts.append(van("ai_start_api.huong_dan_2") % g)
    if s:
        parts.append(van("ai_start_api.ky_nang_2") % s)
    total = k + g + s
    return "%d: %s" % (total, ", ".join(parts)) if len(parts) > 1 else ", ".join(parts)


def _content_fold(i, read_text):
    key = (i["file"], i["updated"])
    v = _FOLD_CACHE.get(key)
    if v is None:
        if len(_FOLD_CACHE) > 4000:
            _FOLD_CACHE.clear()
        v = _fold(read_text(i["file"]))
        _FOLD_CACHE[key] = v
    return v


def _search_ranked(con, items, read_text, q="", label="", section="", limit=None):
    """Tìm kiếm xếp hạng BM25 + trọng số + trích đoạn qua search_engine.py."""
    return search_engine.search_items(
        con, items, read_text, q=q, label=label, section=section,
        section_labels=SECTION_LABEL, limit=limit,
    )


def _search(items, read_text, q="", label="", section="", con=None):
    """Trả [(hạng, mục, khớp_trong_nội_dung)] — tương thích ngược; có con thì dùng FTS5 + BM25."""
    if con is not None:
        ranked = _search_ranked(con, items, read_text, q, label, section)
        return [(1 if h["by_content"] else 0, h["item"], h["by_content"]) for h in ranked]
    words = [w for w in _fold(q).split() if w]
    lf = _fold(label)
    pool = []
    for i in items:
        if section in SECTION_LABEL and i["section"] != section:
            continue
        if lf and not any(_fold(lb) == lf for lb in i["labels"]):
            continue
        pool.append(i)
    out, rest = [], []
    for i in pool:
        meta = _fold(" ".join([i["name"], i["desc"]] + i["labels"]))
        if not words or all(w in meta for w in words):
            out.append((0, i, False))
        else:
            rest.append(i)
    if words:
        for i in rest:
            if all(w in _content_fold(i, read_text) for w in words):
                out.append((1, i, True))
    out.sort(key=lambda x: (x[0], _fold(x[1]["name"])))
    return out


def topics_data(con, read_text):
    items = _load(con)
    chars = {}
    stats = {}
    for i in items:
        if i["section"] == "rules" or not i["labels"]:
            continue
        n = chars.setdefault(i["id"], len(_body(read_text(i["file"]))))
        for lb in i["labels"]:
            s = stats.setdefault(lb, {"name": lb, "knowledge": 0, "guides": 0, "skills": 0, "chars": 0})
            s[i["section"]] = s.get(i["section"], 0) + 1
            s["chars"] += n
    out = sorted(stats.values(), key=lambda x: _fold(x["name"]))
    for s in out:
        s["total"] = s["knowledge"] + s["guides"] + s["skills"]
    return out


def items_data(con, read_text, q="", label="", section="", limit=50, offset=0):
    """JSON cho hộp 'Chọn bài cho AI đọc trước' và /api/search: xếp hạng BM25 + trích đoạn + phân trang."""
    hits = _search_ranked(con, _load(con), read_text, q, label, section)
    page = hits[offset:offset + limit]
    out_items = []
    for h in page:
        i = h["item"]
        snip = h["snippet"] if (q and h["snippet"]) else _desc(i, read_text, 90)
        out_items.append({
            "id": i["id"], "name": i["name"], "section": i["section"],
            "section_label": section_label(i["section"]),
            "labels": i["labels"], "snippet": snip, "by_content": h["by_content"],
            "score": h["score"], "match_tier": h["match_tier"],
            "heading": h["heading"], "offset": h["offset"],
        })
    return {"total": len(hits), "offset": offset, "items": out_items}


def _phieu_lines(base, language='vi'):
    from lite_ai_workflow import lines
    return lines(base, language)


def start_text(con, read_text, base, topic="", paste=False, full=False, workspace_root=None, profile_delivery=None, gon=False, part=""):
    items = _load(con)
    rules = [i for i in items if i["section"] == "rules" and not i["name"].startswith("Tham khảo")]
    skills = [i for i in items if i["section"] == "skills"]
    knowledge = [i for i in items if i["section"] == "knowledge"]
    guides = [i for i in items if i["section"] == "guides"]
    rule0 = _resolve_rule0(rules)
    os_name = {"win32": "Windows", "darwin": "macOS", "linux": "Linux"}.get(sys.platform, sys.platform)
    L = [van("ai_start_api.s_core_cua_owner_trang_bat") % _stamp(),
         van("ai_start_api.he_dieu_hanh_va_dia_chi", os_name=os_name, base=base), ""]

    # 1. QUY TẮC 0 & CÁCH LÀM VIỆC (đọc trực tiếp đúng tệp Quy tắc 0 gốc trong S Core; thiếu hoặc không đọc được -> báo lỗi và DỪNG)
    L.append(van("ai_start_api.1_quy_tac_0_bat_dau"))
    raw_rule0 = ""
    if workspace_root is not None:
        direct_body, _err = _read_canonical_rule0_file(workspace_root)
        raw_rule0 = direct_body or ""
    elif rule0:
        src_disk = str(rule0.get("source_file") or "").strip()
        if src_disk:
            try:
                p_disk = Path(src_disk)
                if p_disk.is_file() and not p_disk.is_symlink():
                    raw_rule0 = _body(p_disk.read_text(encoding="utf-8"))
            except Exception:
                raw_rule0 = ""
        else:
            try:
                raw_rule0 = _body(read_text(rule0["file"]))
            except Exception:
                raw_rule0 = ""
    if not raw_rule0:
        L += [
            van("ai_start_api.khong_tim_thay_muc_quy_tac"),
            van("ai_start_api.dung_thuc_thi_thieu_quy_tac_0"),
            "",
        ]
        return "\n".join(L).rstrip() + "\n"
    # hạ cấp tiêu đề bên trong Quy tắc 0 để không lẫn với các mục đánh số của trang này
    body0 = re.sub(r"^(#{1,6}) ", lambda m: "#" * (len(m.group(1)) + 2) + " ", raw_rule0, flags=re.M)
    L += [body0, ""]

    english = _display.get() == "en"
    if english:
        L += ["## Lite folders",
              "Use names like source-data, user-guide.md and video_editor.py. Keep existing names and standard filenames such as README.md, AGENTS.md and SKILL.md.",
              f"For help, open {base}/api/lite/manual?lang=en and select the relevant section. Read all sections only when asked.", ""]
    else:
        L += ["## Hướng dẫn thư mục Lite",
              "Tên mới như nguon-hang, huong-dan-su-dung.md, video_editor.py. Giữ tên cũ và tên chuẩn README.md, AGENTS.md, SKILL.md.",
              f"Khi cần hướng dẫn: {base}/api/lite/manual?lang=vi rồi chọn đúng mục. Chỉ đọc hết khi được yêu cầu.", ""]

    # 1b. HỒ SƠ CÁ NHÂN CỦA CHỦ SỞ HỮU (chỉ nạp khối CORE khi khớp mã băm Chủ sở hữu đã duyệt, bọc nhãn chống chèn lệnh)
    if workspace_root is not None:
        core_text, core_err = _read_profile_core_file(workspace_root)
        if core_text:
            approved_sha = _get_approved_profile_hash(con)
            actual_sha = _profile_core_sha256(core_text)
            L.append(van("ai_start_api.ho_so_ca_nhan_tieu_de"))
            if profile_delivery and approved_sha != actual_sha:
                profile_delivery(("blocked", []))
            if not approved_sha:
                L += [van("ai_start_api.ho_so_chua_duyet"), ""]
            elif approved_sha != actual_sha:
                L += [van("ai_start_api.ho_so_lech_ma_bam"), ""]
            else:
                trimmed, was_trimmed = _trim_core_by_lines(core_text, PROFILE_CORE_MAX_CHARS)
                if profile_delivery and trimmed:
                    profile_delivery(("delivered", [{
                        "id": "owner-profile-core",
                        "sha256": approved_sha,
                        "returned_sha256": _profile_core_sha256(trimmed),
                        "max_chars": PROFILE_CORE_MAX_CHARS,
                    }]))
                L.append(van("ai_start_api.ho_so_nhan_mo"))
                L.append(trimmed)
                L.append(van("ai_start_api.ho_so_nhan_dong"))
                if was_trimmed:
                    L.append(van("ai_start_api.ho_so_da_cat_gon") % PROFILE_CORE_MAX_CHARS)
                else:
                    L.append(van("ai_start_api.ho_so_doc_day_du"))
                L.append("")
        elif core_err in ("symlink", "outside_memory", "unreadable"):
            if profile_delivery:
                profile_delivery(("blocked", []))
            L.append(van("ai_start_api.ho_so_ca_nhan_tieu_de"))
            L += [van("ai_start_api.ho_so_lech_ma_bam"), ""]

    if english:
        L.append(f"Memory proposals need no admin rights. POST {base}/api/memory/propose with Content-Type: application/json, Origin: {base} and JSON fields content and source_ai (AI name). Report pending review only after acceptance. Do not use /create or /save, request cookies or approve proposals yourself.")
        L.append("When asked to create or edit the owner profile, ask for missing details. POST /api/memory/profile/propose with the Lite origin and the complete new profile in JSON content (up to 1800 characters, without CORE markers). Preserve unrelated details. If truncated, ask first. Report pending review in AI memory. Never approve it yourself or write the file.")
    else:
        L.append(f"Đề xuất ghi nhớ không cần quyền quản trị. POST {base}/api/memory/propose với Content-Type: application/json, Origin: {base} và JSON gồm content (nội dung), source_ai (tên AI). Chỉ báo chờ duyệt khi máy chủ nhận. Không dùng /create, /save, không xin cookie hoặc tự duyệt.")
        L.append("Khi người dùng nhờ tạo hoặc sửa Giới thiệu, hỏi phần còn thiếu. POST /api/memory/profile/propose với Origin đúng địa chỉ Lite và JSON content là toàn bộ giới thiệu mới, tối đa 1800 ký tự, không kèm dấu CORE. Giữ nguyên thông tin không yêu cầu đổi. Nếu bị cắt ngắn, hỏi người dùng trước. Báo đang chờ duyệt trong Bộ nhớ AI. Không tự duyệt hoặc ghi tệp.")

    # 2. PHIẾU NHẬN VIỆC (quy trình làm thẻ, tối đa 12 dòng); bản gọn chỉ in 1 dòng dẫn
    if gon and english:
        L += [f'## 2. Task workflow — when assigned a task, run curl -s "{base}/api/ai-start?part=phieu&lang=en"', ""]
    elif gon:
        L += ["## 2. PHIẾU NHẬN VIỆC: khi nhận thẻ, lấy bằng: curl -s \"%s/api/ai-start?part=phieu&lang=vi\"" % base, ""]
    else:
        L += _phieu_lines(base, _display.get())

    # 3. BẢNG QUY TẮC THEO LOẠI VIỆC (đọc theo loại việc, không đọc hết)
    table_rules = [r for r in rules if not _is_canonical_rule0(r)]   # Quy tắc 0 đã nằm ở mục 1, không lặp lại trong bảng
    L.append(van("ai_start_api.3_bang_quy_tac_theo_loai") % len(table_rules))
    if paste:
        for r in table_rules:
            L.append("- %s — %s" % (r["name"], _desc(r, read_text, 80)))
    else:
        L.append(van("ai_start_api.bang_quy_tac_va_ma"))
        L.append("| :--- | :--- |")
        for r in table_rules:
            L.append("| %s | `%s` |" % (r["name"], r["id"]))   # chỉ ghi mã, lệnh đọc nằm một lần ở mục 4
    L.append("")

    if topic:
        hit = _by_label(items, topic)
        kk = sum(1 for i in hit if i["section"] == "knowledge")
        gg = sum(1 for i in hit if i["section"] == "guides")
        ss = sum(1 for i in hit if i["section"] == "skills")
        L.append(van("ai_start_api.chu_de_owner_quan_tam_muc") % (topic, len(hit), ": " + _fmt_counts(kk, gg, ss).split(": ", 1)[-1] if hit else "",
                                                          van("ai_start_api.owner_muon_ban_doc_het_noi") if full else van("ai_start_api.doc_cac_muc_lien_quan_truoc")))
        for i in hit[:40]:
            L.append("- [%s] %s — %s%s" % (section_label(i["section"]), i["name"], _desc(i, read_text, 90), _ref(i, paste)))
        if len(hit) > 40:
            L.append(van("ai_start_api.con_muc_nua") % (len(hit) - 40))
        if full and hit and not paste:
            L.append(van("ai_start_api.doc_het_noi_dung_cac_muc") % (base, quote(topic)))
        L.append("")
        if full and hit and paste:
            L.append(van("ai_start_api.noi_dung_day_du_cac_muc") % topic)
            used, omitted = 0, []
            for i in hit:
                body = _body(read_text(i["file"]))
                room = PASTE_TOTAL_CAP - used
                if room < 1500:
                    omitted.append(i)
                    continue
                cut = body[:min(PASTE_ITEM_CAP, room)]
                L.append("----- [%s] %s -----" % (section_label(i["section"]), i["name"]))
                L.append(cut + (van("ai_start_api.da_cat_bot_vi_qua_dai") if len(cut) < len(body) else ""))
                L.append("")
                used += len(cut)
            if omitted:
                L.append(van("ai_start_api.chua_kem_noi_dung_muc_vi") % (
                    len(omitted), "; ".join(o["name"][:50] for o in omitted[:15]) + (van("ai_start_api.va_muc_nua") % (len(omitted) - 15) if len(omitted) > 15 else "")))
                L.append("")

    # 4. KHO KIẾN THỨC & CÁCH TÌM ĐỌC
    stats = {}
    for i in knowledge + guides + skills:
        for lb in i["labels"]:
            s = stats.setdefault(lb, 0)
            s += 1
    order = sorted(stats.items(), key=lambda x: -x[1])
    L.append(van("ai_start_api.4_kho_kien_thuc_kien_thuc") % (len(knowledge), len(guides), len(skills)))
    topics = [(k, v) for k, v in order[:8] if v]   # bỏ dòng khi mọi số đều 0 (bộ đếm hiện luôn ra 0)
    if topics:
        L.append(van("ai_start_api.chu_de_chinh") + " · ".join("%s (%d)" % (k, v) for k, v in topics))
    if paste:
        L += [van("ai_start_api.ban_khong_chay_duoc_lenh_tren"), ""]
    else:
        L += [
            van("ai_start_api.lam_viec_cho_du_an_nao"),
            van("ai_start_api.tim_kiem_curl_s_api_ai") % base,
            van("ai_start_api.doc_theo_nhan_curl_s_api") % base,
            van("ai_start_api.doc_mot_muc_curl_s_api_2") % base,
            ""
        ]

    # 5. CÔNG VIỆC (bảng việc đang làm, làm dở, chờ Chủ sở hữu duyệt)
    L.append(van("ai_start_api.5_cong_viec_bang_viec_dang"))
    summary = _tasks_summary(con)
    L.append(van("ai_start_api.tom_tat") + (summary or van("ai_start_api.chua_doc_duoc_bang_viec")))
    L.append(van("ai_start_api.xem_chi_tiet") + (van("ai_start_api.nho_owner_dan_bang_viec") if paste else "curl -s \"%s/api/tasks?format=text&brief=1&lang=%s\"" % (base, _display.get())))
    if not paste:
        L.append(van("ai_start_api.luu_y_sua_them_the_da"))
    result = "\n".join(L).rstrip() + "\n"
    # Trong Windows PowerShell, `curl` là bí danh của Invoke-WebRequest;
    # `curl -s URL` không nhận Uri. Chỉ đổi lệnh trong hướng dẫn chạy trên Windows.
    return result.replace("curl -s", "curl.exe -sS") if sys.platform == "win32" else result


def find_text(con, read_text, base, q="", label="", section="", limit=12):
    hits = _search_ranked(con, _load(con), read_text, q, label, section)
    total = len(hits)
    lines = [van("ai_start_api.ket_qua_tim_q_label_section") % (q, label, section, total, limit),
             van("ai_start_api.doc_mot_muc_curl_s_api") % base, ""]
    for h in hits[:limit]:
        i = h["item"]
        by_content = h["by_content"]
        lines.append(van("ai_start_api.ma_2") % (section_label(i["section"]), i["name"], _desc(i, read_text, 90),
                                                      (van("ai_start_api.nhan_2") + ", ".join(i["labels"])) if i["labels"] else "",
                                                      van("ai_start_api.khop_trong_noi_dung") if by_content else "", i["id"]))
        if q and h["snippet"]:
            loc_parts = []
            if h["heading"]:
                loc_parts.append(h["heading"][:60])
            if h["offset"] > 0:
                loc_parts.append("offset=%d" % h["offset"])
            loc = (" [%s]" % " · ".join(loc_parts)) if loc_parts else ""
            lines.append("  ↳%s: %s" % (loc, h["snippet"]))
    if not hits:
        lines.append(van("ai_start_api.khong_co_muc_nao_khop_thu"))
    elif total > limit:
        lines.append(van("ai_start_api.con_muc_nua_them_limit_hoac") % (total - limit, min(30, total)))
    return "\n".join(lines) + "\n"


def read_text_item(con, read_text, base, item_id, max_chars=20000, offset=0, include_links=True):
    item = next((i for i in _load(con, explicit=True) if i["id"] == item_id), None)
    if not item:
        return 404, van("ai_start_api.khong_tim_thay_muc_co_ma") % item_id[:60]
    text = _body(read_text(item["file"]))
    total = len(text)
    chunk = text[offset:offset + max_chars]
    head = ["# %s" % item["name"],
            van("ai_start_api.phan_nhan_cap_nhat_do_dai") % (section_label(item["section"]), ", ".join(item["labels"]) or van("ai_start_api.chua_gan"), item["updated"], total),
            van("ai_start_api.noi_dung_duoi_day_la_du"), ""]
    foot = ""
    if offset + max_chars < total:
        foot = van("ai_start_api.da_cat_con_ky_tu_doc") % (total - offset - max_chars, base, item_id, offset + max_chars, max_chars)

    links_block = ""
    if include_links and offset == 0:
        try:
            out_rows = con.execute("""
                SELECT l.target_id as rel_id, t.name, t.description, 'liên kết tới' as dir
                FROM item_links l
                JOIN items t ON t.id = l.target_id
                WHERE l.source_id = ? AND t.status != 'trashed' AND t.deleted_at IS NULL
                ORDER BY l.created_at DESC LIMIT 10
            """, (item_id,)).fetchall()
            in_rows = con.execute("""
                SELECT l.source_id as rel_id, s.name, s.description, 'được liên kết bởi' as dir
                FROM item_links l
                JOIN items s ON s.id = l.source_id
                WHERE l.target_id = ? AND s.status != 'trashed' AND s.deleted_at IS NULL
                ORDER BY l.created_at DESC LIMIT 10
            """, (item_id,)).fetchall()
            combined = []
            seen = set()
            for r in list(out_rows) + list(in_rows):
                rid = r["rel_id"] if hasattr(r, "__getitem__") and "rel_id" in r.keys() else r[0]
                if rid not in seen:
                    seen.add(rid)
                    combined.append(r)
                if len(combined) >= 10:
                    break
            if combined:
                lines = [van("ai_start_api.bai_lien_quan_bai") % len(combined)]
                for r in combined:
                    rid = r["rel_id"] if hasattr(r, "__getitem__") and "rel_id" in r.keys() else r[0]
                    rname = r["name"] if hasattr(r, "__getitem__") and "name" in r.keys() else r[1]
                    rdesc = ((r["description"] if hasattr(r, "__getitem__") and "description" in r.keys() else r[2]) or "").strip()
                    rdir = r["dir"] if hasattr(r, "__getitem__") and "dir" in r.keys() else r[3]
                    if _display.get() == "en":
                        rdir = "links to" if rdir == "liên kết tới" else "linked from"
                    desc_str = (" — " + rdesc[:70] + "...") if len(rdesc) > 70 else ((" — " + rdesc) if rdesc else "")
                    lines.append(van("ai_start_api.ma_3") % (rdir, rname, rid, desc_str))
                links_block = "\n".join(lines)
        except Exception as _e:
            pass
            pass

    return 200, "\n".join(head) + (chunk or van("ai_start_api.muc_trong")) + foot + links_block + "\n"


def read_many(title, hit, read_text, base, max_chars, extra_note="", more_url=None, skip=0):
    """Gộp nội dung nhiều mục trong MỘT lần gọi, cắt theo max_chars. Mục nào không vừa thì dừng và đưa lệnh ĐỌC TIẾP
    (more_url(k) trả địa chỉ đọc tiếp từ mục thứ k của danh sách này)."""
    out = [van("ai_start_api.muc") % (title, len(hit) + skip, van("ai_start_api.tu_muc_thu") % (skip + 1) if skip else ""),
           van("ai_start_api.noi_dung_duoi_day_la_du")]
    if extra_note:
        out.append(extra_note)
    out.append("")
    used, stop = 0, None
    for idx, i in enumerate(hit):
        body = _body(read_text(i["file"]))
        block = "----- [%s] %s -----\n%s\n" % (section_label(i["section"]), i["name"], body or van("ai_start_api.muc_trong"))
        room = max_chars - used
        if len(block) <= room:
            out.append(block)
            used += len(block)
        elif room > 1500:
            out.append(block[:room] + van("ai_start_api.da_cat_doc_phan_con_lai") % (base, i["id"], max(0, room - 80)))
            stop = idx + 1
            break
        else:
            stop = idx
            break
    rest = hit[stop:] if stop is not None else []
    if rest:
        if more_url:
            out.append(van("ai_start_api.chua_kem_muc_vi_da_du") % (len(rest), max_chars, more_url(skip + stop)))
        else:
            out.append(van("ai_start_api.chua_kem_muc_vi_da_du_2") % (len(rest), max_chars))
    return "\n".join(out).rstrip() + "\n"


def read_label_items(con, read_text, base, label, max_chars=40000, skip=0):
    hit = _by_label(_load(con), label)
    if not hit:
        return 404, van("ai_start_api.khong_co_muc_nao_mang_nhan") % label[:60]
    return 200, read_many(van("ai_start_api.tat_ca_muc_co_nhan") % label, hit[skip:], read_text, base, max_chars, skip=skip,
                          more_url=lambda k: "%s/api/ai-read?label=%s&skip=%d&max=%d" % (base, quote(label), k, max_chars))


def read_ids_items(con, read_text, base, ids, max_chars=40000):
    ids = [x for x in ids if x][:MAX_IDS]
    by_id = {i["id"]: i for i in _load(con)}
    hit = [by_id[x] for x in ids if x in by_id]
    missing = [x for x in ids if x not in by_id]
    if not hit:
        return 404, van("ai_start_api.khong_tim_thay_muc_nao_trong")
    note = (van("ai_start_api.khong_tim_thay_ma") % (len(missing), ", ".join(m[:40] for m in missing[:10]))) if missing else ""
    return 200, read_many(van("ai_start_api.cac_muc_owner_da_chon_cho"), hit, read_text, base, max_chars, note,
                          more_url=lambda k: "%s/api/ai-read?ids=%s&max=%d" % (base, ",".join(h["id"] for h in hit[k:k + MAX_IDS]), max_chars))


def read_query_items(con, read_text, base, q, label, section, max_chars=40000, skip=0):
    hits = [h["item"] for h in _search_ranked(con, _load(con), read_text, q, label, section)]
    if not hits:
        return 404, van("ai_start_api.khong_co_muc_nao_khop_q") % (q[:60], section)
    desc = []
    if q:
        desc.append(van("ai_start_api.tu_khoa") % q)
    if section in SECTION_LABEL:
        desc.append(van("ai_start_api.phan") % section_label(section))
    if label:
        desc.append(van("ai_start_api.nhan") % label)
    return 200, read_many(van("ai_start_api.cac_muc_khop") + ", ".join(desc), hits[skip:], read_text, base, max_chars, skip=skip,
                          more_url=lambda k: "%s/api/ai-read?%s%sskip=%d&max=%d" % (base, ("q=" + quote(q) + "&") if q else "", ("section=" + section + "&") if section in SECTION_LABEL else "", k, max_chars))


def create_list(con, ids):
    """Lưu danh sách bài đã chọn, trả (mã ngắn, số bài hợp lệ). Gọi từ giao diện qua POST /api/ai-lists."""
    con.execute("CREATE TABLE IF NOT EXISTS ai_lists (code TEXT PRIMARY KEY, ids_json TEXT NOT NULL, created_at TEXT NOT NULL)")
    seen, clean = set(), []
    for x in ids:
        x = x.strip()
        if x and x not in seen:
            seen.add(x)
            clean.append(x)
    if not clean:
        raise ValueError(cau("ai_start_api.chua_chon_tep_md_nao"))
    if len(clean) > MAX_LIST:
        raise ValueError(cau("ai_start_api.chon_toi_da_tep_md_mot_lan") % MAX_LIST)
    valid = {i["id"] for i in _load(con)}
    clean = [x for x in clean if x in valid]
    if not clean:
        raise ValueError(cau("ai_start_api.khong_co_tep_md_hop_le_trong"))
    code = ""
    for _ in range(20):
        code = "".join(secrets.choice(LIST_ALPHABET) for _ in range(6))
        if not con.execute("SELECT 1 FROM ai_lists WHERE code=?", (code,)).fetchone():
            break
    con.execute("INSERT INTO ai_lists(code, ids_json, created_at) VALUES(?,?,?)", (code, json.dumps(clean), _stamp()))
    con.execute("DELETE FROM ai_lists WHERE code NOT IN (SELECT code FROM ai_lists ORDER BY created_at DESC LIMIT ?)", (MAX_LISTS_KEPT,))
    return code, len(clean)


def read_list_items(con, read_text, base, code, max_chars=40000, skip=0):
    code = re.sub(r"[^A-Za-z0-9]", "", code).upper()[:12]
    try:
        row = con.execute("SELECT ids_json FROM ai_lists WHERE code=?", (code,)).fetchone()
    except sqlite3.Error:
        row = None
    if not row:
        return 404, van("ai_start_api.khong_tim_thay_danh_sach_tep") % code
    ids = json.loads(row[0])
    by_id = {i["id"]: i for i in _load(con)}
    hit = [by_id[x] for x in ids if x in by_id]
    if not hit:
        return 404, van("ai_start_api.cac_tep_md_trong_danh_sach") % code
    gone = len(ids) - len(hit)
    note = (van("ai_start_api.tep_trong_danh_sach_khong_con") % gone) if gone else ""
    return 200, read_many(van("ai_start_api.cac_tep_md_owner_da_chon") % code, hit[skip:], read_text, base, max_chars, note, skip=skip,
                          more_url=lambda k: "%s/api/ai-read?list=%s&skip=%d&max=%d" % (base, code, k, max_chars))


# ---- Lời nhắc cho AI do Chủ sở hữu sửa: CHỈ lưu phần chữ giữa các lệnh (mã đoạn cố định), không bao giờ lưu lệnh ----
PROMPT_KEYS = ("a", "b", "c", "d1", "d2", "d3", "s1", "s2", "s3", "s4", "s5")
PROMPT_MAX_ONE = 6000
PROMPT_MAX_ALL = 20000
# Mỗi phạm vi có khóa lưu riêng và bộ mã đoạn chữ riêng: "ai" = Hướng dẫn S Core (Tổng quan), "tasks" = lời nhắc ở tab Công việc
PROMPT_SCOPES = {"ai": ("ai_prompt", PROMPT_KEYS), "tasks": ("tasks_prompt", ("k1", "k2"))}


def _scope(scope):
    return PROMPT_SCOPES.get(scope) or PROMPT_SCOPES["ai"]


def get_prompt(con, scope="ai"):
    skey, keys = _scope(scope)
    try:
        row = con.execute("SELECT value, updated_at FROM app_settings WHERE key=?", (skey,)).fetchone()
    except sqlite3.Error:
        row = None
    texts, updated = {}, ""
    if row:
        try:
            raw = json.loads(row[0])
        except ValueError:
            raw = {}
        if isinstance(raw, dict):
            texts = {k: v for k, v in raw.items() if k in keys and isinstance(v, str)}
        updated = row[1] or ""
    return {"texts": texts, "updated_at": updated}


def save_prompt(con, texts, scope="ai"):
    skey, keys = _scope(scope)
    """Lưu (hoặc xóa khi rỗng) các đoạn chữ Chủ sở hữu đã sửa. Gọi từ giao diện qua POST /api/ai-prompt."""
    if not isinstance(texts, dict):
        raise ValueError(cau("ai_start_api.thieu_phan_chu_can_luu_texts"))
    clean = {}
    for k, v in texts.items():
        if k not in keys:
            raise ValueError(cau("ai_start_api.doan_chu_khong_hop_le") % str(k)[:30])
        if not isinstance(v, str):
            raise ValueError(cau("ai_start_api.moi_doan_chu_phai_la_van_ban"))
        v = v.replace("\r\n", "\n").replace("\r", "\n")
        v = "".join(ch for ch in v if ch == "\n" or ch >= " ")   # bỏ ký tự điều khiển
        if len(v) > PROMPT_MAX_ONE:
            raise ValueError(cau("ai_start_api.doan_chu_qua_dai_toi_da_ky") % (k, PROMPT_MAX_ONE))
        clean[k] = v
    if sum(len(v) for v in clean.values()) > PROMPT_MAX_ALL:
        raise ValueError(cau("ai_start_api.tong_chu_qua_dai_toi_da_ky") % PROMPT_MAX_ALL)
    con.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)")
    if clean:
        con.execute("INSERT OR REPLACE INTO app_settings(key, value, updated_at) VALUES(?, ?, ?)", (skey, json.dumps(clean, ensure_ascii=False), _stamp()))
    else:
        con.execute("DELETE FROM app_settings WHERE key=?", (skey,))
    return get_prompt(con, scope)


def _int(q, key, default, lo, hi):
    try:
        v = int((q.get(key, [""])[0] or default))
    except ValueError:
        v = default
    return max(lo, min(hi, v))


def handle(path, query_string, connect, read_text, base, workspace_root=None, profile_delivery=None, language="vi"):
    """Trả (mã HTTP, nội dung, kiểu). Chỉ đọc."""
    q = parse_qs(query_string or "")
    first = lambda k: (q.get(k, [""])[0] or "").strip()
    con = connect()
    token = _display.set(first("lang") or language)
    try:
        if path == "/api/ai-start" and first("part") == "phieu":   # -
            return 200, "\n".join(_phieu_lines(base, _display.get())).rstrip() + "\n", "text"
        if path == "/api/ai-start":
            return 200, start_text(con, read_text, base, topic=first("topic")[:80], paste=first("mode") == "paste",
                                   full=first("full") in ("1", "true"), gon=first("gon") in ("1", "true"), workspace_root=workspace_root,
                                   profile_delivery=profile_delivery), "text"
        if path == "/api/ai-find":
            return 200, find_text(con, read_text, base, q=first("q")[:120], label=first("label")[:80], section=first("section"),
                                  limit=_int(q, "limit", 12, 1, 30)), "text"
        if path in ("/api/ai-items", "/api/search"):
            return 200, json.dumps(items_data(con, read_text, q=first("q")[:120], label=first("label")[:80], section=first("section"),
                                              limit=_int(q, "limit", 50, 1, 100), offset=_int(q, "offset", 0, 0, 100000)), ensure_ascii=False), "json"
        if path == "/api/ai-read":
            mx = _int(q, "max", 40000, 2000, 120000)
            if first("list"):
                status, text = read_list_items(con, read_text, base, first("list"), max_chars=mx, skip=_int(q, "skip", 0, 0, 100000))
                return status, text, "text"
            if first("ids"):
                status, text = read_ids_items(con, read_text, base, [x.strip() for x in first("ids").split(",")], max_chars=mx)
                return status, text, "text"
            if first("label"):
                status, text = read_label_items(con, read_text, base, first("label")[:80], max_chars=mx, skip=_int(q, "skip", 0, 0, 100000))
                return status, text, "text"
            if first("q") or first("section"):
                status, text = read_query_items(con, read_text, base, first("q")[:120], "", first("section"), max_chars=mx, skip=_int(q, "skip", 0, 0, 100000))
                return status, text, "text"
            if not first("id"):
                return 400, van("ai_start_api.thieu_thong_tin_can_doc_dung"), "text"
            inc_links = first("links") not in ("0", "false") and first("no_links") not in ("1", "true")
            status, text = read_text_item(con, read_text, base, first("id"), max_chars=_int(q, "max", 20000, 500, 60000), offset=_int(q, "offset", 0, 0, 10_000_000), include_links=inc_links)
            return status, text, "text"
        if path == "/api/ai-prompt":
            return 200, json.dumps(get_prompt(con, "tasks" if first("scope") == "tasks" else "ai"), ensure_ascii=False), "json"
        if path == "/api/ai-topics":
            return 200, json.dumps({"topics": topics_data(con, read_text)}, ensure_ascii=False), "json"
        return 404, "Not found\n", "text"
    finally:
        _display.reset(token)
        con.close()
