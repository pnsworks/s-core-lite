"""Tab Công việc cho S Core Lite.

Lưu các công việc đang làm / làm dở / chờ duyệt để AI này làm tiếp việc của AI khác.
Chỉ dùng thư viện chuẩn. Chỉ thêm bảng mới (tasks, task_events), không sửa bảng cũ.
AI không được xóa việc: xóa, khôi phục, xóa vĩnh viễn chỉ chạy khi gọi từ giao diện (Thùng rác của tab).
Việc xong hoặc không cần nữa thì chuyển sang "Xong" hoặc "Đã lưu trữ".

server.py gọi handle(...) và trả kết quả ra HTTP; module này không tự mở cổng nào.
"""
import os
import json
import functools
import re
import hashlib
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic as _mono
from urllib.parse import parse_qs
from thong_bao import cau, doan, van
from lite_i18n import EVENTS_EN
try:
    import git_view as _git_view  # xem lịch sử git CHỈ ĐỌC; lỗi nhập không làm hỏng tab Công việc
except Exception:  # pragma: no cover
    _git_view = None
try:
    import ai_members as _ai_members  # Đội AI chỉ đọc; lỗi nhập không làm hỏng tab Công việc
except Exception:  # pragma: no cover
    _ai_members = None

STATUSES = ("cho_lam", "dang_lam", "lam_do", "cho_duyet", "xong")
STATUS_LABEL = {
    "cho_lam": van("tasks_api.cho_lam"),
    "dang_lam": van("tasks_api.dang_lam"),
    "lam_do": van("tasks_api.lam_do"),
    "cho_duyet": van("tasks_api.cho_owner_duyet"),
    "xong": "Xong",
}
PRIORITIES = ("cao", "thuong", "thap")
PRIORITY_LABEL = {"cao": "Cao", "thuong": van("tasks_api.thuong"), "thap": van("tasks_api.thap")}
PRIORITY_ORDER = {"cao": 0, "thuong": 1, "thap": 2}

MAX_STEPS = 60
XONG_CHI_OWNER = van("tasks_api.chi_owner_chot_xong_duoc_bang")
MAX_LINKS = 30
HANDOFF_EVENT = van("tasks_api.ban_giao_nhat_ky")
OLD_HANDOFF = van("tasks_api.luu_ban_giao_cu")  # giữ nguyên ghi chú bàn giao trước khi bị bàn giao mới thay thế

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  goal TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT '',
  priority TEXT NOT NULL DEFAULT 'thuong',
  status TEXT NOT NULL DEFAULT 'cho_lam',
  assignee TEXT NOT NULL DEFAULT '',
  claimed_at TEXT NOT NULL DEFAULT '',
  handoff TEXT NOT NULL DEFAULT '',
  steps_json TEXT NOT NULL DEFAULT '[]',
  links_json TEXT NOT NULL DEFAULT '[]',
  archived INTEGER NOT NULL DEFAULT 0,
  created_by TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  closed_at TEXT NOT NULL DEFAULT '',
  deleted_at TEXT NOT NULL DEFAULT '',
  question TEXT NOT NULL DEFAULT '',
  ai_do TEXT NOT NULL DEFAULT '',
  ai_review TEXT NOT NULL DEFAULT '',
  pending_sua_them TEXT NOT NULL DEFAULT '',
  applied_commit TEXT NOT NULL DEFAULT '',
  post_check_warning TEXT NOT NULL DEFAULT '',
  system_notice TEXT NOT NULL DEFAULT '',
  project TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(archived, status, updated_at DESC);
CREATE TABLE IF NOT EXISTS task_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL,
  at TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT '',
  action TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_task_events_task ON task_events(task_id, id DESC);
CREATE TABLE IF NOT EXISTS task_tags (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL COLLATE NOCASE UNIQUE,
  color TEXT NOT NULL DEFAULT '#8b5cf6',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


_last_stamp = ""


def _stamp():
    """Giờ UTC có mili giây: để phát hiện hai nơi sửa cùng một việc gần như đồng thời.
    Đảm bảo luôn tăng đơn điệu để mọi thay đổi liên tiếp không bao giờ trùng mili-giây."""
    global _last_stamp
    now = datetime.now(timezone.utc)
    s = now.isoformat(timespec="milliseconds")
    if s <= _last_stamp:
        try:
            prev = datetime.fromisoformat(_last_stamp)
            from datetime import timedelta
            s = (prev + timedelta(milliseconds=1)).isoformat(timespec="milliseconds")
        except Exception:
            pass
    _last_stamp = s
    return s



def _format_local_time(iso_str, short=False):
    """Đổi chuỗi ISO UTC sang giờ địa phương kiểu Nhật ký (17:56:52 4/11/2026 hoặc 17:56 khi ngắn).
 TUYỆT ĐỐI không hiện chuỗi ISO có chữ T và +00:00."""
    if not iso_str:
        return ""
    try:
        s = str(iso_str).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s).astimezone()
        if short:
            return "%02d:%02d" % (dt.hour, dt.minute)
        return "%02d:%02d:%02d %d/%d/%04d" % (dt.hour, dt.minute, dt.second, dt.day, dt.month, dt.year)
    except Exception:
        return str(iso_str).replace("T", " ")


class TaskError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


# ---------------------------------------------------------------- helpers
def ensure(con):
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(tasks)")}
    if "deleted_at" not in cols:  # bảng tạo từ bản cũ: thêm cột mới, không đụng dữ liệu cũ
        con.execute("ALTER TABLE tasks ADD COLUMN deleted_at TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "question" not in cols:  # câu hỏi AI để lại cho Chủ sở hữu (cột Chờ Chủ sở hữu duyệt)
        con.execute("ALTER TABLE tasks ADD COLUMN question TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "ai_do" not in cols:  # AI làm
        con.execute("ALTER TABLE tasks ADD COLUMN ai_do TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "ai_review" not in cols:  # AI rà soát
        con.execute("ALTER TABLE tasks ADD COLUMN ai_review TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "pending_sua_them" not in cols:  # Yêu cầu sửa thêm chưa xử lý của Đội AI
        con.execute("ALTER TABLE tasks ADD COLUMN pending_sua_them TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "applied_commit" not in cols:  # Mã commit gộp trên bản chính để Hoàn tác
        con.execute("ALTER TABLE tasks ADD COLUMN applied_commit TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "post_check_warning" not in cols:  # Cảnh báo đỏ kiểm tra sức khỏe sau gộp
        con.execute("ALTER TABLE tasks ADD COLUMN post_check_warning TEXT NOT NULL DEFAULT ''")
        con.commit()
    if "system_notice" not in cols:  # Lưu ý của hệ thống khi dừng điều phối (tách khỏi câu hỏi AI)
        con.execute("ALTER TABLE tasks ADD COLUMN system_notice TEXT NOT NULL DEFAULT ''")
        con.commit()
    import lite_task_lease
    if "lite_sample" not in cols:
        con.execute("ALTER TABLE tasks ADD COLUMN lite_sample INTEGER NOT NULL DEFAULT 0")
    if "revision" not in cols:
        con.execute("ALTER TABLE tasks ADD COLUMN revision INTEGER NOT NULL DEFAULT 0")
    lite_task_lease.ensure(con)
    if "project" not in cols:  # Id dự án trong sổ dự án (tùy chọn, mặc định rỗng)
        con.execute("ALTER TABLE tasks ADD COLUMN project TEXT NOT NULL DEFAULT ''")
        con.commit()


def _text(value, limit, name="", required=False):
    if value is None:
        value = ""
    if not isinstance(value, str):
        value = str(value)
    value = value.replace("\r\n", "\n").strip()
    if required and not value:
        raise TaskError(doan("tasks_api.thieu") + (name or doan("tasks_api.noi_dung")))
    return value[:limit]


def tao_slug_tu_tieu_de(title, max_len=40):
    """Tạo slug an toàn không dấu cho tên tệp đặc tả ( Bước G)."""
    s = (title or "").strip().lower()
    dau = {
        'à':'a','á':'a','ả':'a','ã':'a','ạ':'a','ă':'a','ằ':'a','ắ':'a','ẳ':'a','ẵ':'a','ặ':'a',
        'â':'a','ầ':'a','ấ':'a','ẩ':'a','ẫ':'a','ậ':'a',
        'đ':'d',
        'è':'e','é':'e','ẻ':'e','ẽ':'e','ẹ':'e','ê':'e','ề':'e','ế':'e','ể':'e','ễ':'e','ệ':'e',
        'ì':'i','í':'i','ỉ':'i','ĩ':'i','ị':'i',
        'ò':'o','ó':'o','ỏ':'o','õ':'o','ọ':'o','ô':'o','ồ':'o','ố':'o','ổ':'o','ỗ':'o','ộ':'o',
        'ơ':'o','ờ':'o','ớ':'o','ở':'o','ỡ':'o','ợ':'o',
        'ù':'u','ú':'u','ủ':'u','ũ':'u','ụ':'u','ư':'u','ừ':'u','ứ':'u','ử':'u','ữ':'u','ự':'u',
        'ỳ':'y','ý':'y','ỷ':'y','ỹ':'y','ỵ':'y'
    }
    for c, r in dau.items():
        s = s.replace(c, r)
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s[:max_len].strip('-') or "the"


def xu_ly_muc_tieu_dac_ta(goal, title, repo_path=None, task_code=""):
    """Nếu mục tiêu dài hơn 2.000 ký tự ( Bước G):
 Tự động ghi toàn bộ nội dung đặc tả vào projects/md/dac-ta-<mã hoặc slug>.md
 Rút gọn mục tiêu còn <= 2.000 ký tự kèm đường dẫn tới tệp đặc tả.
 Trả về (goal_rut_gon, spec_rel_path_or_None).
 """
    if not goal or len(goal) <= 2000:
        return goal, None

    repo_dir = Path(repo_path or os.environ.get("S_CORE_LITE_WORKSPACE_ROOT") or Path(__file__).resolve().parent.parent)
    md_dir = repo_dir / "projects" / "MD"
    try:
        md_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    slug = (task_code.lower() + "-" if task_code else "") + tao_slug_tu_tieu_de(title)
    filename = f"dac-ta-{slug}.md"
    target_file = md_dir / filename

    header = van("tasks_api.title_dac_ta", title=title)
    try:
        target_file.write_text(header + goal.strip() + "\n", encoding="utf-8")
    except Exception:
        pass

    rel_path = f"projects/md/{filename}"

    # Rút gọn goal: lấy phần đầu ~1400 ký tự và gắn liên kết
    cut = goal[:1400].rsplit("\n", 1)[0] if "\n" in goal[:1400] else goal[:1400]
    goal_rut_gon = van("tasks_api.dac_ta_day_du", p1=cut.strip(), rel_path=rel_path)

    return goal_rut_gon, rel_path


def _fold(text):
    """Chữ thường, bỏ dấu tiếng Việt: để tìm 'toi uu' ra 'Tối ưu' (giống ô tìm kiếm trên giao diện)."""
    s = unicodedata.normalize("NFD", str(text or "").casefold())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").replace("đ", "d")


def _auto_register_task_tag(con, category_name, from_ui=True):
    """Chỉ Chủ sở hữu từ giao diện mới tự đăng ký nhãn mới. AI qua API chỉ được dùng nhãn đã có sẵn."""
    cat = str(category_name or "").strip()
    if not cat:
        return ""
    try:
        row = con.execute("SELECT name FROM task_tags WHERE LOWER(name) = LOWER(?)", (cat,)).fetchone()
        if row:
            return row["name"]
        if not from_ui:
            rows = con.execute("SELECT name FROM task_tags ORDER BY name").fetchall()
            if rows:
                names = ", ".join(r["name"] for r in rows)
                raise TaskError(cau("tasks_api.nhan_phan_loai_khong_ton_tai") + f" (đang có: {names})", 400)
            return cat
        import uuid
        import mau_nhan
        tag_id = str(uuid.uuid4())
        stamp = _stamp()
        con.execute("INSERT INTO task_tags(id, name, color, created_at, updated_at) VALUES(?, ?, ?, ?, ?)",
                    (tag_id, cat, mau_nhan.chon_mau_it_dung(con, "task_tags"), stamp, stamp))
        return cat
    except TaskError:
        raise
    except Exception:
        return cat


def _validate_task_project(project_val, from_ui=True):
    """Chuẩn hóa mã dự án theo sổ dự án; khi AI gọi API (not from_ui), chặn mã dự án lạ không có trong sổ."""
    proj = str(project_val or "").strip()
    if not proj:
        return ""
    try:
        import projects_registry
        projects = projects_registry.load_registry(auto_discover=False).get("projects") or []
        low = proj.casefold()
        for p in projects:
            pid = str(p.get("id") or "").strip()
            pname = str(p.get("ten") or "").strip()
            if low == pid.casefold() or (pname and low == pname.casefold()):
                return pid
        if not from_ui and projects:
            ids = ", ".join(str(p.get("id") or "") for p in projects if p.get("id"))
            raise TaskError(cau("tasks_api.du_an_khong_ton_tai") + f" (đang có: {ids})", 400)
        return proj
    except TaskError:
        raise
    except Exception:
        return proj


def is_team_assignee(val):
    """Kiểm tra xem người giữ việc có phải là Đội AI (tự chọn) hay không."""
    if not val:
        return False
    folded = _fold(str(val))
    return "doi ai" in folded or "team ai" in folded


def tinh_ma_bam_the(task):
    """Tính mã băm cố định của (tiêu đề, mục tiêu, các bước, tệp đặc tả nếu có).
    Dùng để phát hiện nội dung thẻ bị thay đổi sau khi Chủ sở hữu giao cho Đội AI."""
    title = str(task.get("title") or "").strip()
    goal = str(task.get("goal") or "").strip()
    steps_raw = task.get("steps")
    if steps_raw is None and "steps_json" in task:
        try:
            steps_raw = json.loads(task.get("steps_json") or "[]")
        except Exception:
            steps_raw = []
    if not steps_raw:
        steps_raw = []
    steps_list = []
    if isinstance(steps_raw, list):
        for s in steps_raw:
            if isinstance(s, dict):
                steps_list.append(str(s.get("t") or "").strip())
            else:
                steps_list.append(str(s or "").strip())

    spec_hash = ""
    m = re.search(r"(?:" + re.escape(str(Path(__file__).resolve().parent.parent)) + r"/|/example/s-core-lite/|Projects/MD/)([^\s\)]+\.md)", goal)
    if m:
        dac_ta_rel = "projects/md/" + m.group(1).split("projects/md/")[-1]
        ws_root = Path(__file__).resolve().parent.parent
        spec_path = ws_root / dac_ta_rel
        if spec_path.is_file():
            try:
                spec_hash = hashlib.sha256(spec_path.read_bytes()).hexdigest()
            except Exception:
                spec_hash = dac_ta_rel
        else:
            spec_hash = dac_ta_rel

    payload = json.dumps({
        "title": title,
        "goal": goal,
        "steps": steps_list,
        "spec_hash": spec_hash
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _actor(data):
    return _text((data or {}).get("actor"), 40) or "Không rõ"


def _ai_member_names(con=None):
    default_roster = [("Claude", []), ("Antigravity", []), ("Codex", []), ("ChatGPT", []), ("Gemini", [])]
    names = [n for n, _ in getattr(_ai_members, "ROSTER", default_roster)]
    if _ai_members is not None and con is not None:
        try:
            for m in _ai_members.custom_members(con):
                nm = str(m.get("name") or "").strip()
                if nm and nm not in names:
                    names.append(nm)
        except Exception:
            pass
    return names


def _valid_ai_member(con, value, label="AI"):
    s = _text(value, 40)
    if not s:
        return ""
    kfn = getattr(_ai_members, "key", _fold)
    sk = kfn(s)
    for nm in _ai_member_names(con):
        if kfn(nm) == sk:
            return nm
    raise TaskError(cau("tasks_api.khong_co_trong_doi_ai") % (label, s), 400)


def _pick_ai_field(data, primary, alias):
    if primary in data:
        return True, data.get(primary)
    if alias in data:
        return True, data.get(alias)
    return False, ""


def _enum(value, allowed, default, name):
    if value is None or value == "":
        return default
    if value not in allowed:
        raise TaskError(doan("tasks_api.gia_tri") + name + doan("tasks_api.khong_hop_le") + str(value)[:40] + doan("tasks_api.chon_mot_trong") + ", ".join(allowed))
    return value


def _steps(raw):
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise TaskError(cau("tasks_api.steps_phai_la_danh_sach"))
    out = []
    for item in raw[:MAX_STEPS]:
        if isinstance(item, str):
            title, done = item, False
        elif isinstance(item, dict):
            title, done = item.get("t", item.get("title", "")), bool(item.get("done"))
        else:
            continue
        title = _text(title, 300)
        if title:
            out.append({"t": title, "done": done})
    return out


def _links(raw):
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise TaskError(cau("tasks_api.links_phai_la_danh_sach"))
    out = []
    for item in raw[:MAX_LINKS]:
        if isinstance(item, str):
            if "|" in item:
                label, target = item.split("|", 1)
            else:
                label, target = "", item
        elif isinstance(item, dict):
            label, target = item.get("label", ""), item.get("target", item.get("path", ""))
        else:
            continue
        label, target = _text(label, 80), _text(target, 500)
        if target:
            out.append({"label": label, "target": target})
    return out


def _load_list(raw):
    try:
        value = json.loads(raw or "[]")
        return value if isinstance(value, list) else []
    except (ValueError, TypeError):
        return []


def _row(row):
    d = dict(row)
    d["steps"] = _load_list(d.pop("steps_json", "[]"))
    d["links"] = _load_list(d.pop("links_json", "[]"))
    d["steps_total"] = len(d["steps"])
    d["steps_done"] = sum(1 for s in d["steps"] if isinstance(s, dict) and s.get("done"))
    d["archived"] = bool(d.get("archived"))
    d["deleted"] = bool(d.get("deleted_at"))
    d["question"] = d.get("question") or ""
    d["ai_do"] = d.get("ai_do") or ""
    d["ai_review"] = d.get("ai_review") or ""
    d["handoff_blank"] = _handoff_is_blank(d.get("handoff"))
    d["steps_all_done"] = bool(d["steps_total"]) and d["steps_done"] == d["steps_total"]
    d["code"] = "CV-" + str(d["id"])
    d["agent_running"] = False
    d["agent_running_mode"] = ""
    d["pending_sua_them"] = d.get("pending_sua_them") or ""
    d["applied_commit"] = d.get("applied_commit") or ""
    d["post_check_warning"] = d.get("post_check_warning") or ""
    d["system_notice"] = d.get("system_notice") or ""
    d["project"] = d.get("project") or ""
    d["status_label"] = STATUS_LABEL.get(d.get("status"), d.get("status"))
    d["priority_label"] = PRIORITY_LABEL.get(d.get("priority"), d.get("priority"))
    return d


def _event(con, now, task_id, actor, action, detail="", limit=600):
    con.execute("INSERT INTO task_events(task_id,at,actor,action,detail) VALUES(?,?,?,?,?)",
                (task_id, _stamp(), actor, action, str(detail)[:limit]))


# QUY TẮC MÃ CV (Chủ sở hữu chốt 28/10/2026): mã = "CV-" + id của bảng tasks (AUTOINCREMENT) nên chạy vô tận và KHÔNG BAO GIỜ đặt lại về
# kể cả khi xóa hết việc và Thùng rác, Lưu trữ trống hẳn. Không được xóa dòng 'tasks' khỏi sqlite_sequence, không được tính mã bằng MAX(id)+1.
# Bộ thử giữ quy tắc: tests/test_task_code_never_resets.py


def _alog(activity, con, action, result, data, detail=""):
    """Ghi vào Nhật ký hoạt động chung của app; lỗi ghi nhật ký không bao giờ làm hỏng thao tác công việc."""
    if not activity:
        return
    try:
        name = (str(result.get("code", "")) + " — " + str(result.get("title", ""))).strip(" —")[:200]
        text = van("tasks_api.nguoi_thuc_hien") + _actor(data) + (("; " + detail) if detail else "")
        activity(con, action, None, name, text[:500])
    except Exception:
        pass


def _get(con, task_id):
    row = con.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        raise TaskError(doan("tasks_api.khong_tim_thay_cong_viec_cv") + str(task_id), 404)
    return row


def _events(con, task_id, limit=40):
    rows = con.execute("SELECT at,actor,action,detail FROM task_events WHERE task_id=? AND action<>? ORDER BY id DESC LIMIT ?",
                       (task_id, OLD_HANDOFF, limit)).fetchall()
    return [dict(r) for r in rows]


def _old_handoffs(con, task_id, limit=5):
    """Các ghi chú bàn giao trước đây (mới nhất trước), để không mất khi có bàn giao mới."""
    rows = con.execute("SELECT at,actor,detail FROM task_events WHERE task_id=? AND action=? ORDER BY id DESC LIMIT ?",
                       (task_id, OLD_HANDOFF, limit)).fetchall()
    return [dict(r) for r in rows]


CONFIRM_FROM = "2026-10-28T06:30:00"   # việc AI đóng sau mốc này thì hiện "chờ Chủ sở hữu xác nhận"; trước mốc chỉ ghi "AI đóng"


def the_thuoc_doi_ai(con, task_id):
    """Kiểm tra thẻ có thuộc quyền sở hữu của Đội AI không (Quy tắc sở hữu ).
 Đội chỉ đụng thẻ khi sự kiện đặt người giữ GẦN NHẤT là 'Chủ sở hữu giao cho Đội AI'.
 Đổi người giữ sang AI cụ thể hay làm tay sau đó thì đội buông ngay."""
    ev = con.execute("""
        SELECT action FROM task_events
        WHERE task_id = ? AND action IN (
            'Chủ sở hữu giao cho Đội AI',
            'Đổi người giữ việc',
            'Thôi giữ việc',
            'Nhận việc',
            'Mở lại / Sửa tiếp'
        )
        ORDER BY id DESC LIMIT 1
    """, (task_id,)).fetchone()
    if not ev:
        return False
    return ev[0] == "Chủ sở hữu giao cho Đội AI"


def co_ban_lam_viec(con, task_id, code):
    """Kiểm tra thẻ này trong CSDL hiện tại có bản làm việc riêng thật sự không.
 Thẻ có agent_runs (mode='lam') chưa hoàn tất/chưa bỏ (applied=0), hoặc có worktree trên đĩa."""
    try:
        row_t = con.execute("SELECT archived, deleted_at FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row_t and (row_t[0] or (row_t[1] and str(row_t[1]).strip())):
            return False

        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "agent_runs" in tables:
            if con.execute("SELECT 1 FROM agent_runs WHERE task_id=? AND mode='lam' AND applied=0 LIMIT 1", (task_id,)).fetchone():
                return True
            if con.execute("SELECT 1 FROM agent_runs WHERE task_id=? AND mode='lam' LIMIT 1", (task_id,)).fetchone():
                return False

        if "task_events" in tables:
            last_ev = con.execute("SELECT action FROM task_events WHERE task_id=? AND action IN ('Bỏ bản làm việc', 'Hoàn tất bản làm việc') ORDER BY id DESC LIMIT 1", (task_id,)).fetchone()
            if last_ev and last_ev[0] == "Bỏ bản làm việc":
                return False
            if con.execute("""
                SELECT 1 FROM task_events
                WHERE task_id=? AND (action LIKE '%bản làm việc%' OR detail LIKE '%bản làm việc%' OR detail LIKE '%ai/CV-%')
                LIMIT 1
            """, (task_id,)).fetchone():
                return True
        return False
    except Exception:
        return False


def _attach_ownership(con, tasks):
    """Gắn thông tin sở hữu (Đội AI vs Thủ công) và trạng thái worktree cho các thẻ."""
    for t in tasks:
        is_t = the_thuoc_doi_ai(con, t["id"])
        t["is_team"] = is_t
        t["ownership"] = "doi_ai" if is_t else "thu_cong"
        t["ownership_label"] = "Đội AI" if is_t else van("tasks_api.thu_cong")
        t["has_worktree"] = co_ban_lam_viec(con, t["id"], t.get("code") or "")


def _attach_closed_by(con, tasks):
    """Thêm closed_by, closed_label, closed_pending cho việc ở cột Xong: ai đã đưa việc sang Xong gần nhất
    (Chủ sở hữu bấm Chốt Xong hoặc kéo thả, AI bàn giao xong, hay Chủ sở hữu xác nhận sau khi AI đóng)."""
    ids = [t["id"] for t in tasks if t.get("status") == "xong"]
    who = {}
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        rows = con.execute("SELECT task_id, actor FROM task_events WHERE task_id IN (" + ",".join("?" * len(chunk)) + ") AND "
                           "((action='Chuyển trạng thái' AND detail LIKE '%→ Xong') OR (action=? AND detail LIKE 'Xong:%') OR action IN ('Xác nhận chốt', 'Chốt Xong')) ORDER BY id",
                           [*chunk, HANDOFF_EVENT]).fetchall()
        for r in rows:
            who[r[0]] = r[1]
    for t in tasks:
        if t.get("status") != "xong":
            continue
        a = who.get(t["id"], "")
        t["closed_by"] = a
        t["closed_pending"] = False
        if a == "Chủ sở hữu":
            t["closed_label"] = van("tasks_api.owner_da_chot_xong")
        elif a and a != "Không rõ":
            t["closed_pending"] = (t.get("closed_at") or "") >= CONFIRM_FROM
            t["closed_label"] = van("tasks_api.ai_dong") + a + ")" + (van("tasks_api.cho_owner_chot_xong") if t["closed_pending"] else "")
        else:
            t["closed_label"] = ""


def _sort_tasks(items):
    """Ưu tiên cao trước; cùng mức thì việc sửa gần đây nhất lên trước.
    Trong cột Chờ Chủ sở hữu duyệt, việc có câu hỏi (đang chặn AI) đứng trước việc chờ nghiệm thu."""
    items.sort(key=lambda t: t["updated_at"], reverse=True)
    items.sort(key=lambda t: PRIORITY_ORDER.get(t["priority"], 1))
    items.sort(key=lambda t: 0 if (t["status"] == "cho_duyet" and t.get("question")) else 1)


# ---------------------------------------------------------------- list / detail
def list_tasks(con, query):
    status = (query.get("status", [""])[0] or "").strip()
    category = (query.get("category", [""])[0] or "").strip()
    project = (query.get("project", [""])[0] or "").strip()
    q = _fold((query.get("q", [""])[0] or "").strip())
    archived = (query.get("archived", ["0"])[0] or "0").strip()
    wanted = {s.strip() for s in status.split(",") if s.strip()}   # nhiều trạng thái: status=a,b
    want_deleted = (query.get("deleted", ["0"])[0] or "0").strip() == "1"
    # số đếm, nhóm và thùng rác lấy bằng truy vấn gộp; chỉ đọc đầy đủ những thẻ cần hiện (trước đây đọc cả bảng rồi lọc bằng Python)
    counts = {s: 0 for s in STATUSES}
    for st, n in con.execute("SELECT status, COUNT(*) FROM tasks WHERE lite_sample=0 AND deleted_at = '' AND archived = 0 GROUP BY status"):
        counts[st] = counts.get(st, 0) + n
    categories = {r[0] for r in con.execute("SELECT DISTINCT category FROM tasks WHERE lite_sample=0 AND deleted_at = '' AND category != ''")}
    trash_count = con.execute("SELECT COUNT(*) FROM tasks WHERE lite_sample=0 AND deleted_at != ''").fetchone()[0]
    where = ["deleted_at != ''" if want_deleted else "deleted_at = ''"]
    if query.get("samples") != ["1"]:
        where.append("lite_sample=0")
    if archived == "0":
        where.append("archived = 0")
    elif archived == "1":
        where.append("archived != 0")
    rows = [_row(r) for r in con.execute("SELECT * FROM tasks WHERE " + " AND ".join(where) + " ORDER BY id").fetchall()]
    out = []
    for t in rows:
        if t["deleted"] != want_deleted:
            continue
        if archived == "0" and t["archived"]:
            continue
        if archived == "1" and not t["archived"]:
            continue
        if wanted and t["status"] not in wanted:
            continue
        if category == "__none__":
            if t["category"].strip():
                continue
        elif category and t["category"].casefold() != category.casefold():
            continue
        if project:
            t_proj = (t.get("project") or "").strip()
            # Nếu thẻ chưa có project, fallback qua get_project_by_category để lọc đúng thẻ cũ
            if not t_proj:
                try:
                    import projects_registry
                    p = projects_registry.get_project_by_category(t.get("category"))
                    t_proj = (p.get("id") if p else "") or ""
                except Exception:
                    t_proj = ""
            if t_proj.casefold() != project.casefold():
                continue
        if q:
            steps_txt = " ".join(s.get("t", "") for s in t["steps"] if isinstance(s, dict))
            hay = _fold(" ".join([t["title"], t["description"], t["goal"], t.get("project", ""), t["category"], t["assignee"], t["handoff"], t["code"],
                                  t["question"], steps_txt]))
            if q not in hay:
                continue
        out.append(t)
    try:
        _act = con.execute("SELECT task_id, mode FROM agent_runs WHERE status='dang_chay' ORDER BY id").fetchall()
        active_ids = {r[0] for r in _act}
        active_mode = {r[0]: (r[1] or 'ra_soat') for r in _act}   # chip Kanban phân biệt đang làm hay đang rà soát
    except Exception:
        active_ids = set()
        active_mode = {}
    try:
        pending_review_ids = set()
        p_runs = con.execute("SELECT id, task_id, finished_at, agent FROM agent_runs WHERE applied=1 AND (handled_at='' OR handled_at IS NULL)").fetchall()
        for prid, ptid, pfin, pagent in p_runs:
            has_ev = False
            if pfin:
                ev = con.execute(
                    "SELECT 1 FROM task_events WHERE task_id=? AND action IN (?, 'Ghi chú', 'Đổi trạng thái') AND at > ? AND actor != ? LIMIT 1",
                    (ptid, HANDOFF_EVENT, pfin, pagent or "Codex")
                ).fetchone()
                if ev:
                    has_ev = True
            if not has_ev:
                pending_review_ids.add(ptid)
    except Exception:
        pending_review_ids = set()
    try:
        latest_events = {r[0]: (r[1], r[2]) for r in con.execute("""
            SELECT task_id, action, detail FROM task_events
            WHERE id IN (SELECT MAX(id) FROM task_events GROUP BY task_id)
        """).fetchall()}
    except Exception:
        latest_events = {}
    for t in out:
        t["agent_running"] = t["id"] in active_ids
        t["agent_running_mode"] = active_mode.get(t["id"], "")
        t["has_pending_review"] = (t["id"] in pending_review_ids) and (t.get("status") in ("cho_lam", "dang_lam", "cho_duyet", "lam_do"))
        lev = latest_events.get(t["id"])
        if lev and lev[0] == "Chờ lượt" and t.get("status") in ("cho_lam", "dang_lam"):
            t["waiting_turn"] = True
            t["waiting_reason"] = lev[1]
    _attach_ownership(con, out)
    _sort_tasks(out)
    if want_deleted:
        out.sort(key=lambda t: t["deleted_at"], reverse=True)
    elif archived == "1":
        out.sort(key=lambda t: t["updated_at"], reverse=True)   # Lưu trữ CV xếp thao tác mới nhất lên đầu, giống Thùng rác CV (không theo ưu tiên)
    return out, counts, sorted(categories, key=str.casefold), trash_count


_BLANK_WORDS = sorted([van("tasks_api.da_lam"), van("tasks_api.dung_o_2"), van("tasks_api.buoc_ke_tiep_2"), van("tasks_api.file_da_sua_tao"), van("tasks_api.file_da_sua_2"), van("tasks_api.ban_sao_luu_cach_hoan_tac"),
                       van("tasks_api.ban_sao_luu"), van("tasks_api.chua_ghi")], key=len, reverse=True)
_PLACEHOLDERS = ("na", "none", "null", "tbd", "todo", van("tasks_api.chuaghi"), van("tasks_api.chuaco"), van("tasks_api.khongco"))


def _meaningful(text, min_chars=3):
    """Có chữ thật (không chỉ dấu gạch, chấm, 'N/A'...)."""
    alnum = re.sub(r"[\W_]+", "", text or "").lower()
    return len(alnum) >= min_chars and alnum not in _PLACEHOLDERS


_BLANK_RES = [re.compile(re.escape(w), re.I) for w in _BLANK_WORDS]   # biên dịch sẵn, trước đây dịch lại 9 lần cho mỗi thẻ
_NON_WORD = re.compile(r"[\W_]+")


@functools.lru_cache(maxsize=1024)
def _blank_cached(t):
    for rx in _BLANK_RES:
        t = rx.sub("", t)
    return len(_NON_WORD.sub("", t)) < 5


def _handoff_is_blank(text):
    """Ghi chú bàn giao chỉ là khung mẫu trống (các nhãn 'Đã làm:', 'Dừng ở:'... và dấu gạch). Hàm thuần nên nhớ kết quả theo chữ."""
    return _blank_cached(text or "")


def _last_answer(handoff):
    found = list(re.finditer(r"Chủ sở hữu trả lời \([^)]*\):", handoff or ""))
    if not found:
        return ""
    return _one_line((handoff or "")[found[-1].end():].strip(), 220)


def _is_stale(t):
    """Đang làm quá 4 giờ, hoặc Làm dở quá 7 ngày mà chưa ai cập nhật."""
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(t["updated_at"])).total_seconds()
    except (ValueError, TypeError):
        return False
    return (t["status"] == "dang_lam" and age > 4 * 3600) or (t["status"] == "lam_do" and age > 7 * 86400)


def _one_line(text, limit=170):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


_PEND_CACHE = {"t": -100.0, "v": []}
GIT_LENH = van("tasks_api.python3_lite_git_guide")


def _git_handoff_warning(con, now, task_id, declared):
    """AI bàn giao sang Chờ Chủ sở hữu duyệt mà còn tệp chưa ghi git. Trả các câu cảnh báo cho AI. Tệp CHÍNH AI khai (files_changed) mà chưa ghi
 thì để dấu 'Cảnh báo git' (người thực hiện Hệ thống) trong Nhật ký thẻ để Chủ sở hữu thấy. Nhật ký làm việc tasks/nhat-ky-* luôn đổi nên không tính.
 Tệp thuộc projects/<dự án>/... (trừ projects/md) được kiểm tra ở kho của dự án đó."""
    if _git_view is None:
        return []
    try:
        files = _git_view.pending() if _git_view.available() else []
    except Exception:
        return []
    paths = [f["path"] for f in files if not f["path"].startswith("tasks/nhat-ky-") and not (f["path"].startswith("projects/") and not f["path"].startswith("projects/md/"))]
    ws_prefix = ""
    if hasattr(_git_view, "REPO") and _git_view.REPO:
        ws_prefix = str(Path(_git_view.REPO).resolve()).rstrip("/") + "/"
    decl = []
    projs = []
    for d in declared if isinstance(declared, list) else []:
        d = str(d or "").strip()
        if ws_prefix and d.startswith(ws_prefix):
            d = d[len(ws_prefix):]
        d = d.replace(str(Path(__file__).resolve().parent.parent) + "/", "").replace("/example/s-core-lite/", "").lstrip("./")
        if d:
            decl.append(d)
            parts = d.split("/")
            if len(parts) >= 3 and parts[0] == "projects" and parts[1] not in ("MD", "backup-before-editing") and not parts[1].startswith("."):
                if parts[1] not in projs:
                    projs.append(parts[1])
    for proj in projs:
        try:
            if _git_view.available(proj):
                for f in _git_view.pending(proj):
                    p_rel = "projects/" + proj + "/" + f["path"]
                    if p_rel not in paths:
                        paths.append(p_rel)
            elif ws_prefix:
                p_dir = Path(ws_prefix) / "projects" / proj
                if p_dir.is_dir() and not (p_dir / ".git").exists():
                    for d in decl:
                        if d.startswith("projects/" + proj + "/") and (Path(ws_prefix) / d).exists() and d not in paths:
                            paths.append(d)
        except Exception:
            pass
    if not paths:
        return []
    own = [x for x in paths if any(x == d or x.endswith("/" + d) or d.endswith("/" + x) for d in decl)]
    ten = lambda ls: ", ".join(ls[:5]) + (" ..." if len(ls) > 5 else "")
    out = []
    if own:
        out.append(van("tasks_api.tep_ban_khai_da_sua_nhung") % (len(own), ten(own), GIT_LENH % task_id))
        _event(con, now, task_id, van("tasks_api.he_thong"), van("tasks_api.canh_bao_git"), van("tasks_api.ban_giao_khi_con_tep_ai") % (len(own), ten(own)))
        con.commit()
    rest = [x for x in paths if x not in own]
    if rest:
        out.append(van("tasks_api.con_tep_khac_chua_ghi_git") % (len(rest), ten(rest)))
    return out


TASK_EN = json.loads((Path(__file__).parent / "locales/tasks.en.json").read_text(encoding="utf-8"))
STATUS_EN = {"cho_lam":"To do", "dang_lam":"In progress", "lam_do":"Incomplete", "cho_duyet":"Awaiting review", "xong":"Done"}
PRIORITY_EN = {"cao":"High", "thuong":"Normal", "thap":"Low"}


def _pending_warning(language="vi"):
    """báo tệp đang sửa chưa ghi (git) để AI không sửa đè. Không có thay đổi, lỗi hoặc không có kho git thì trả rỗng (không tốn chữ)."""
    label_text = TASK_EN.__getitem__ if language == "en" else van
    if _git_view is None:
        return []
    now = _mono()
    if now - _PEND_CACHE["t"] > 3:          # nhớ 3 giây để đọc bảng nhiều lần không chạy git liên tục
        try:
            _PEND_CACHE["v"] = _git_view.pending() if _git_view.available() else []
        except Exception:
            _PEND_CACHE["v"] = []
        _PEND_CACHE["t"] = now
    files = _PEND_CACHE["v"]
    if not files:
        return []
    names = [f["path"] for f in files[:10]]
    more = len(files) - len(names)
    return [label_text("tasks_api.dang_sua_chua_ghi_tep_co")
            % (len(files), ", ".join(names), (label_text("tasks_api.va_tep_nua") % more) if more > 0 else "")]


def text_list(tasks, now, base="http://127.0.0.1:18777", full=False, brief=False, language="vi"):
    label_text = TASK_EN.__getitem__ if language == "en" else van
    groups = [("cho_duyet", label_text("tasks_api.cho_owner_duyet_can_owner_tra")),
              ("lam_do", label_text("tasks_api.lam_do_can_nguoi_khac_lam")),
              ("dang_lam", label_text("tasks_api.dang_lam_dang_co_ai_giu")),
              ("cho_lam", label_text("tasks_api.cho_lam_2"))]
    def _n(st):
        return sum(1 for t in tasks if t["status"] == st)
    lines = [label_text("tasks_api.cong_viec_s_core_cap_nhat") + _format_local_time(_stamp()) + ")",
             label_text("tasks_api.tom_tat_can_owner_lam_do") % (_n("cho_duyet"), _n("lam_do"), _n("dang_lam"), _n("cho_lam"), _n("xong")),
             ""]
    workflow = base + "/api/ai-start?part=phieu&lang=" + language
    instruction = "Read the task workflow before making changes" if language == "en" else "Đọc phiếu nhận việc trước khi thay đổi"
    if brief:
        lines += [instruction + ": " + workflow, ""]
    else:
        from lite_ai_workflow import lines as workflow_lines
        lines += workflow_lines(base, language)
    shown = 0
    for status, title in groups:
        items = [t for t in tasks if t["status"] == status]
        if not items:
            continue
        lines.append("## " + title + " (" + str(len(items)) + ")")
        cap = None if full else (12 if status == "cho_lam" else 30)
        gon = (not full) and status == "cho_duyet"      # thẻ Chờ Chủ sở hữu duyệt chỉ một dòng mỗi thẻ cho đỡ tốn ngữ cảnh của AI
        for t in (items if cap is None else items[:cap]):
            bits = [t["code"], "[" + (PRIORITY_EN[t["priority"]] if language == "en" else t["priority_label"]) + "]", t["title"]]
            if t["category"]:
                bits.append("— " + t["category"])
            if t["assignee"]:
                bits.append("— " + (("assigned to: " if language == "en" else "giao cho: ") if status in ("lam_do", "cho_lam") else label_text("tasks_api.dang_giu_2")) + t["assignee"])
            if t["steps_total"]:
                bits.append(label_text("tasks_api.buoc_2") + str(t["steps_done"]) + "/" + str(t["steps_total"]))
            if _is_stale(t):
                bits.append(label_text("tasks_api.lau_chua_cap_nhat_co_the"))
            lines.append("- " + " ".join(bits))
            if t["question"]:
                lines.append(label_text("tasks_api.cau_hoi_cho_owner") + _one_line(t["question"], 300))
            elif status == "cho_duyet" and not gon:
                lines.append(label_text("tasks_api.trang_thai_da_lam_xong_dang"))
            answer = _last_answer(t["handoff"])
            if status == "lam_do" and answer:
                lines.append(label_text("tasks_api.owner_da_tra_loi") + answer)
            if t["handoff"] and not t["handoff_blank"] and status in ("lam_do", "dang_lam", "cho_duyet") and not gon:
                lines.append(label_text("tasks_api.ban_giao") + _one_line(t["handoff"]))
            elif status == "lam_do":
                lines.append(label_text("tasks_api.chua_co_ghi_chu_ban_giao"))
            if t["steps_all_done"] and status not in ("xong", "cho_duyet"):
                lines.append(label_text("tasks_api.da_tick_het_cac_buoc_can"))
            shown += 1
        if cap is not None and len(items) > cap:
            lines.append(label_text("tasks_api.con_viec_nua_o_nhom_nay") % (len(items) - cap, base, status))
        if gon:
            lines.append(label_text("tasks_api.cho_duyet_gon_xem_chi_tiet") % base)
        lines.append("")
    if not shown:
        lines.append(label_text("tasks_api.khong_co_viec_nao_dang_mo"))
        lines.append("")
    done_items = sorted([t for t in tasks if t["status"] == "xong"], key=lambda x: x.get("closed_at") or x.get("updated_at") or "", reverse=True)
    if done_items:
        lines.append(label_text("tasks_api.vua_xong_gan_day_viec_neu") % len(done_items))
        for t in done_items[:5]:
            bits = [t["code"], t["title"]]
            if t["category"]:
                bits.append("— " + t["category"])
            if t["assignee"]:
                bits.append(label_text("tasks_api.nguoi_lam") + t["assignee"])
            if t["steps_total"]:
                bits.append(label_text("tasks_api.buoc_2") + str(t["steps_done"]) + "/" + str(t["steps_total"]))
            if t.get("closed_label"):
                bits.append("— " + t["closed_label"])
            lines.append("- " + " ".join(bits))
        if len(done_items) > 5:
            lines.append(label_text("tasks_api.con_viec_da_xong_khac_xem") % (len(done_items) - 5))
    lines[2:2] = _pending_warning(language)   # chen ngay sau dòng Tóm tắt (rỗng nếu không có gì để báo)
    return "\n".join(lines).rstrip() + "\n"

def text_recent(tasks, n, base="http://127.0.0.1:18777", language="vi"):
    """Việc gần đây: mỗi việc một dòng, mới nhất theo mã CV. Tự sinh, thay cho việc AI ghi tay tóm tắt."""
    label_text = TASK_EN.__getitem__ if language == "en" else van
    n = max(1, min(int(n), 50))
    def _num(t):
        try:
            return int(str(t["code"]).split("-")[-1])
        except (ValueError, TypeError):
            return 0
    items = sorted(tasks, key=_num, reverse=True)[:n]
    lines = [label_text("tasks_api.viec_gan_day_viec_moi_nhat") % (len(items), _format_local_time(_stamp())),
             label_text("tasks_api.moi_dong_ma_nguoi_lam_trang") + base + label_text("tasks_api.api_tasks_so_format_text"), ""]
    for t in items:
        try:
            d = datetime.fromisoformat(t["updated_at"]).astimezone().strftime("%b %d" if language == "en" else "%d/%m")
        except (ValueError, TypeError):
            d = ""
        lines.append("%s | %s | %s | %s | %s" % (t["code"], t["assignee"] or "-", (STATUS_EN[t["status"]] if language == "en" else t["status_label"]), d, _one_line(t["title"], 95)))
    return "\n".join(lines) + "\n"


def _agent_extra(con, task_id):
    return []


def _is_step_done_event(ev):
    act = str((ev or {}).get("action") or "")
    prefix = van("tasks_api.buoc")
    suffix = van("tasks_api.da_xong")
    if not (act.startswith(prefix) and act.endswith(suffix)):
        return False
    mid = act[len(prefix):-len(suffix)].strip()
    return mid.isdigit()


def _handoff_event_status(detail):
    # Nhật ký đã lưu theo dạng "<trạng thái>: <ghi chú>" và có thể kèm hậu tố câu hỏi.
    status, _, note = detail.partition(":")
    review = STATUS_LABEL["cho_duyet"]
    needs_decision = van("tasks_api.can_owner_quyet")
    if status == review and van("tasks_api.cau_hoi_2") in note:
        return needs_decision
    if status in (review, STATUS_LABEL["lam_do"], STATUS_LABEL["xong"], needs_decision):
        return status
    return ""


def text_detail(t, events, old_handoffs=None, extra=None, full=False, language="vi"):
    label_text = TASK_EN.__getitem__ if language == "en" else van
    who_label = ("Assigned to" if language == "en" else "Giao cho") if t["status"] in ("lam_do", "cho_lam") else (label_text("tasks_api.phu_trach") if t["status"] in ("xong", "cho_duyet") else label_text("tasks_api.dang_giu"))
    category = t["category"] or ""
    status = label_text("tasks_api.trang_thai") + (STATUS_EN[t["status"]] if language == "en" else t["status_label"]) + label_text("tasks_api.uu_tien_2") + (PRIORITY_EN[t["priority"]] if language == "en" else t["priority_label"])
    if full or category.strip():
        status += label_text("tasks_api.phan_loai") + (category or label_text("tasks_api.chua_co"))
    lines = ["# " + t["code"] + " — " + t["title"], status,
             who_label + ": " + (t["assignee"] or label_text("tasks_api.chua_ai")) + ((label_text("tasks_api.tu_2") + _format_local_time(t["claimed_at"])) if t["assignee"] and t["claimed_at"] else "") +
             ((label_text("tasks_api.chot_xong") + t["closed_label"]) if t.get("closed_label") else "")]
    for key, label in (("ai_do", "tasks_api.ai_lam_2"), ("ai_review", "tasks_api.ai_ra_soat_2")):
        value = t.get(key) or ""
        if full or value.strip():
            lines.append(label_text(label) + (value or label_text("tasks_api.chua_chon")))
    lines.append(label_text("tasks_api.tao") + _format_local_time(t["created_at"]) + label_text("tasks_api.boi") + (t["created_by"] or "?") + label_text("tasks_api.sua_gan_nhat") + _format_local_time(t["updated_at"]) + (label_text("tasks_api.da_luu_tru") if t["archived"] else ""))
    if t["description"]:
        lines += ["", label_text("tasks_api.mo_ta_2"), t["description"]]
    if t["goal"]:
        lines += ["", label_text("tasks_api.muc_tieu"), t["goal"]]
    if t["steps"]:
        lines += ["", label_text("tasks_api.cac_buoc_2") + str(t["steps_done"]) + "/" + str(t["steps_total"]) + ")"]
        for i, s in enumerate(t["steps"]):
            lines.append("%d. [%s] %s" % (i, "x" if s.get("done") else " ", s.get("t", "")))
    if t["question"]:
        lines += ["", label_text("tasks_api.cau_hoi_cho_owner_dang_cho"), t["question"]]
    lines += ["", label_text("tasks_api.ghi_chu_ban_giao_2"), t["handoff"] or label_text("tasks_api.chua_co")]
    if old_handoffs and not full:
        current_handoff = (t["handoff"] or "").strip()
        old_handoffs = [o for o in old_handoffs if o["detail"].strip() != current_handoff]
    if old_handoffs:
        lines += ["", label_text("tasks_api.ban_giao_truoc_day_moi_nhat")]
        oh_cap = 3 if full else 2
        oh_lim = 700 if full else 450
        for o in old_handoffs[:oh_cap]:
            lines.append("- " + _format_local_time(o["at"]) + " · " + o["actor"] + ": " + _one_line(o["detail"], oh_lim))
    if t["links"]:
        lines += ["", label_text("tasks_api.lien_ket_tep_lien_quan")]
        for l in t["links"]:
            lines.append("- " + ((l.get("label") + ": ") if l.get("label") else "") + l.get("target", ""))
    if extra:
        lines += [""] + list(extra)
    if events:
        lines += ["", label_text("tasks_api.nhat_ky_gan_day")]
        if full:
            shown_events = events[:15]
            hidden_ticks = 0
        else:
            shown_events = []
            hidden_ticks = 0
            check_action = van("kiem_tra_gan_nhat.nhan_nhat_ky")
            seen_check = False
            for e in events:
                if _is_step_done_event(e):
                    hidden_ticks += 1
                    continue
                if e["action"] == check_action:
                    if seen_check:
                        continue
                    seen_check = True
                if len(shown_events) < 8:
                    shown_events.append(e)
        for e in shown_events:
            detail = e["detail"]
            if not full and e["action"] == HANDOFF_EVENT:
                detail = _handoff_event_status(detail)
            actor, action = e["actor"], e["action"]
            if language == "en":
                if actor in ("Chủ sở hữu", "Hệ thống", "Đội AI"):
                    actor = EVENTS_EN[actor]
                action = EVENTS_EN.get(action, action)
            lines.append("- " + _format_local_time(e["at"]) + " · " + actor + " · " + action + ((" — " + detail) if detail else ""))
        if hidden_ticks:
            lines.append(label_text("tasks_api.da_an_dong_tick_buoc") % hidden_ticks)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- writes
def create(con, now, data, from_ui=False):
    actor = _actor(data)
    title = _text(data.get("title"), 160, "tiêu đề", required=True)
    warns = []
    if len(str(data.get("title") or "").strip()) > 160:
        warns.append(van("tasks_api.tieu_de_dai_hon_160_ky"))
    if isinstance(data.get("steps"), list) and len(data["steps"]) > MAX_STEPS:
        warns.append(van("tasks_api.chi_giu_buoc_dau_cac_buoc") % MAX_STEPS)
    status = _enum(data.get("status"), STATUSES, "cho_lam", "status")
    if status == "xong" and not from_ui:
        raise TaskError(XONG_CHI_OWNER, 403)
    priority = _enum(data.get("priority"), PRIORITIES, "thuong", "priority")
    steps = _steps(data.get("steps")) or []
    links = _links(data.get("links")) or []
    assignee = _text(data.get("assignee"), 40)
    if is_team_assignee(assignee) and not from_ui:
        raise TaskError(cau("tasks_api.chi_owner_giao_cho_doi_ai_tu"), 403)
    _, raw_do = _pick_ai_field(data, "ai_do", "ai_lam")
    _, raw_rev = _pick_ai_field(data, "ai_review", "ai_ra_soat")
    ai_do = _valid_ai_member(con, raw_do, van("tasks_api.ai_lam"))
    ai_review = _valid_ai_member(con, raw_rev, van("tasks_api.ai_ra_soat"))
    if (ai_do or ai_review) and not is_team_assignee(assignee):
        raise TaskError(cau("tasks_api.chi_chon_ai_khi_giao_doi_ai"), 400)
    stamp = _stamp()
    if status == "dang_lam" and not assignee:
        assignee = actor if actor != "Không rõ" else ""
    raw_goal = str(data.get("goal") or "")
    if len(raw_goal) > 2000:
        goal_text, spec_path = xu_ly_muc_tieu_dac_ta(raw_goal, title)
        warns.append(van("tasks_api.muc_tieu_dai_hon_2_000") % spec_path)
        if spec_path and not any(l.get("target") == spec_path for l in links):
            links.append({"label": van("tasks_api.dac_ta_chi_tiet"), "target": spec_path})
    else:
        goal_text = _text(raw_goal, 2000)
    project = _validate_task_project(_text(data.get("project"), 60), from_ui=from_ui)
    category_val = _auto_register_task_tag(con, _text(data.get("category"), 60), from_ui=from_ui)
    cur = con.execute(
        "INSERT INTO tasks(title,description,goal,category,priority,status,assignee,claimed_at,handoff,steps_json,links_json,"
        "archived,created_by,created_at,updated_at,closed_at,ai_do,ai_review,project) VALUES(?,?,?,?,?,?,?,?,?,?,?,0,?,?,?,?,?,?,?)",
        (title, _text(data.get("description"), 4000), goal_text, category_val,
         priority, status, assignee, stamp if assignee and status == "dang_lam" else "", _text(data.get("handoff"), 8000),
         json.dumps(steps, ensure_ascii=False), json.dumps(links, ensure_ascii=False), actor, stamp, stamp,
         stamp if status == "xong" else "", ai_do, ai_review, project))
    task_id = cur.lastrowid
    _event(con, now, task_id, actor, van("tasks_api.tao_viec"), title)
    result = _row(_get(con, task_id))
    if is_team_assignee(assignee) and from_ui:
        mb = tinh_ma_bam_the(result)
        _event(con, now, task_id, "Chủ sở hữu", "Chủ sở hữu giao cho Đội AI", "hash:" + mb)
    _attach_ownership(con, [result])
    if warns:
        result["warnings"] = warns
    return result


def dem_vong_sua(con, task_id):
    """Số vòng làm đã chạy của thẻ (không tính lần bị Dừng hoặc lỗi). Một nơi duy nhất để đếm,
 dùng cho update, sua_them và nhịp điều phối."""
    first_rev_id = con.execute("SELECT MIN(id) FROM agent_runs WHERE task_id=? AND mode='ra_soat'", (task_id,)).fetchone()[0]
    if first_rev_id is not None:
        return con.execute("""
            SELECT COUNT(*) FROM agent_runs
            WHERE task_id=? AND mode='lam' AND id > ? AND status NOT IN ('da_dung', 'loi')
        """, (task_id, first_rev_id)).fetchone()[0]
    return con.execute("""
        SELECT COUNT(*) FROM agent_runs
        WHERE task_id=? AND mode='lam' AND status NOT IN ('da_dung', 'loi')
    """, (task_id,)).fetchone()[0]


def _so_sanh_buoc(cu, moi):
    """mô tả ngắn thay đổi giữa hai danh sách bước. Trả (mô tả, lệch). 'lệch' = làm đổi số bước của AI đang làm
 (đổi chỗ, xóa, thêm giữa, tick hoặc bỏ tick); chỉ thêm ở cuối hoặc sửa chữ thì không lệch."""
    import difflib
    t_cu, t_moi = [s.get("t", "") for s in cu], [s.get("t", "") for s in moi]
    rut = lambda t: (t[:28] + "…") if len(t) > 28 else t
    if t_cu == t_moi:
        ds = [i for i in range(len(cu)) if bool(cu[i].get("done")) != bool(moi[i].get("done"))]
        if not ds:
            return "", False
        return "; ".join((van("tasks_api.doi_buoc_tick") if moi[i].get("done") else van("tasks_api.doi_buoc_bo_tick")) + " " + str(i + 1) for i in ds), True
    if len(t_cu) == len(t_moi):
        for i in range(len(t_cu)):                      # một bước được kéo đi nơi khác, các bước còn lại giữ nguyên thứ tự
            con = t_cu[:i] + t_cu[i + 1:]
            for j in range(len(t_cu)):
                if j != i and con[:j] + [t_cu[i]] + con[j:] == t_moi:
                    return van("tasks_api.doi_buoc_mot_buoc").format(i=i + 1, t=rut(t_cu[i]), huong=van("tasks_api.doi_buoc_xuong") if j > i else van("tasks_api.doi_buoc_len"), j=j + 1), True
        if sorted(t_cu) == sorted(t_moi):
            return van("tasks_api.doi_buoc_nhieu_buoc"), True
    mo, lech = [], False
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, t_cu, t_moi, autojunk=False).get_opcodes():
        if tag == "delete":
            mo.append(van("tasks_api.doi_buoc_xoa") + " " + ", ".join(str(i + 1) for i in range(i1, i2))); lech = True
        elif tag == "insert" and i1 < len(t_cu):
            mo.append(van("tasks_api.doi_buoc_them_giua") + " " + str(j1 + 1)); lech = True
        elif tag == "replace":
            mo.append(van("tasks_api.doi_buoc_sua_chu") + " " + ", ".join(str(i + 1) for i in range(i1, i2)))
            if (i2 - i1) != (j2 - j1):
                lech = True
    return "; ".join(mo)[:300], lech


def _canh_bao_doi_buoc(con, task_id, actor):
    """nhắc AI MỘT LẦN sau khi người khác đổi các bước lúc AI đang làm (dòng 'Đổi bước lúc đang làm' mới hơn mọi dòng của chính AI này)."""
    if not actor or actor == "Chủ sở hữu":
        return ""
    mk = con.execute("SELECT id, actor, detail FROM task_events WHERE task_id=? AND action=? ORDER BY id DESC LIMIT 1", (task_id, van("tasks_api.doi_buoc_luc_dang_lam"))).fetchone()
    if not mk or mk["actor"] == actor:
        return ""
    if con.execute("SELECT 1 FROM task_events WHERE task_id=? AND actor=? AND id>? LIMIT 1", (task_id, actor, mk["id"])).fetchone():
        return ""
    return van("tasks_api.doi_buoc_nhac_ai").format(ten=mk["actor"], chi_tiet=mk["detail"])


def update(con, now, task_id, data, from_ui=False):
    actor = _actor(data)
    raw = dict(_get(con, task_id))
    old = _row(raw)
    guard = _text(data.get("if_updated_at"), 40)
    if guard and guard != old["updated_at"]:
        raise TaskError(doan("tasks_api.cong_viec_nay_vua_duoc_sua_o") + _format_local_time(old["updated_at"]) +
                        doan("tasks_api.hay_tai_lai_roi_sua_tiep_de"), 409)
    fields, notes = {}, []
    if "title" in data:
        fields["title"] = _text(data.get("title"), 160, "tiêu đề", required=True)
    if "description" in data:
        fields["description"] = _text(data.get("description"), 4000)
    if "goal" in data:
        raw_goal = str(data.get("goal") or "")
        if len(raw_goal) > 2000:
            goal_text, spec_path = xu_ly_muc_tieu_dac_ta(raw_goal, fields.get("title") or old["title"], task_code=old.get("code") or f"CV-{task_id}")
            fields["goal"] = goal_text
            if spec_path:
                cur_links = old.get("links") or []
                if not any(l.get("target") == spec_path for l in cur_links):
                    cur_links.append({"label": van("tasks_api.dac_ta_chi_tiet"), "target": spec_path})
                    fields["links_json"] = json.dumps(cur_links, ensure_ascii=False)
        else:
            fields["goal"] = _text(raw_goal, 2000)
    if "category" in data:
        fields["category"] = _auto_register_task_tag(con, _text(data.get("category"), 60), from_ui=from_ui)
    if "project" in data:
        fields["project"] = _validate_task_project(_text(data.get("project"), 60), from_ui=from_ui)
        if fields["project"] != old.get("project", ""):
            notes.append((van("tasks_api.doi_du_an"), (old.get("project") or van("tasks_api.chua_chon")) + " → " + (fields["project"] or van("tasks_api.chua_chon"))))
    if "priority" in data:
        fields["priority"] = _enum(data.get("priority"), PRIORITIES, old["priority"], "priority")
        if fields["priority"] != old["priority"]:
            notes.append((van("tasks_api.doi_uu_tien"), PRIORITY_LABEL[old["priority"]] + " → " + PRIORITY_LABEL[fields["priority"]]))
    if "handoff" in data:
        fields["handoff"] = _text(data.get("handoff"), 8000)
        if fields["handoff"] != old["handoff"]:
            notes.append((van("tasks_api.cap_nhat_ghi_chu_ban_giao"), _one_line(fields["handoff"], 160)))
    _doi_buoc_mo_ta, _doi_buoc_lech = "", False
    if "steps" in data:
        steps = _steps(data.get("steps"))
        fields["steps_json"] = json.dumps(steps, ensure_ascii=False)
        done = sum(1 for s in steps if s["done"])
        if steps != old["steps"]:
            _doi_buoc_mo_ta, _doi_buoc_lech = _so_sanh_buoc(old["steps"], steps)
            notes.append((van("tasks_api.cap_nhat_cac_buoc"), van("tasks_api.da_xong_2") % (done, len(steps)) + (("; " + _doi_buoc_mo_ta) if _doi_buoc_mo_ta else "")))
    if "links" in data:
        fields["links_json"] = json.dumps(_links(data.get("links")), ensure_ascii=False)
    if "archived" in data:
        fields["archived"] = 1 if data.get("archived") else 0
        if bool(fields["archived"]) != old["archived"]:
            notes.append((van("tasks_api.luu_tru_2") if fields["archived"] else van("tasks_api.bo_luu_tru"), ""))
    has_do, raw_do = _pick_ai_field(data, "ai_do", "ai_lam")
    if has_do:
        fields["ai_do"] = _valid_ai_member(con, raw_do, van("tasks_api.ai_lam"))
        if fields["ai_do"] != old.get("ai_do", ""):
            notes.append((van("tasks_api.doi_ai_lam"), (old.get("ai_do") or van("tasks_api.chua_chon")) + " → " + (fields["ai_do"] or van("tasks_api.chua_chon"))))
    has_rev, raw_rev = _pick_ai_field(data, "ai_review", "ai_ra_soat")
    if has_rev:
        fields["ai_review"] = _valid_ai_member(con, raw_rev, van("tasks_api.ai_ra_soat"))
        if fields["ai_review"] != old.get("ai_review", ""):
            notes.append((van("tasks_api.doi_ai_ra_soat"), (old.get("ai_review") or van("tasks_api.chua_chon")) + " → " + (fields["ai_review"] or van("tasks_api.chua_chon"))))
    new_status = old["status"]
    if "status" in data:
        new_status = _enum(data.get("status"), STATUSES, old["status"], "status")
    if "question" in data:
        fields["question"] = _text(data.get("question"), 1500)
    if "system_notice" in data:
        fields["system_notice"] = _text(data.get("system_notice"), 1500)
    answer = _text(data.get("answer"), 2000)
    if answer:  # Chủ sở hữu trả lời câu hỏi: ghi vào ghi chú bàn giao, gỡ câu hỏi và lưu ý
        base_note = fields.get("handoff", old["handoff"])
        fields["handoff"] = (base_note.rstrip() + "\n\n" if base_note.strip() else "") + van("tasks_api.owner_tra_loi_2") + _format_local_time(_stamp()) + "): " + answer
        fields["question"] = ""
        fields["system_notice"] = ""
        has_wt = co_ban_lam_viec(con, task_id, old["code"])
        is_team = the_thuoc_doi_ai(con, task_id)
        if (is_team or has_wt) and not data.get("yeu_cau"):
            # Thẻ Đội AI / có bản làm việc riêng: đưa câu trả lời thành yêu cầu sửa thêm và giữ thẻ ở dang_lam để Đội AI tự làm tiếp
            new_status = "dang_lam"
            fields["pending_sua_them"] = answer
            vong_da_chay = dem_vong_sua(con, task_id)
            try:
                import projects_registry, worktree_manager
                proj = projects_registry.get_project_for_task(old)
                proj_id = proj.get("id") if proj else None
                repo_path = proj.get("duong_dan") if proj else None
                worktree_manager.ghi_moc_vong_sua(old["code"], vong_sua=vong_da_chay + 1, repo_path=repo_path, project_id=proj_id)
            except Exception:
                pass
            notes.append((van("tasks_api.owner_tra_loi_sua_them_vong") % (vong_da_chay + 1), _one_line(answer, 200)))
        else:
            if "status" not in data and old["status"] == "cho_duyet":
                new_status = "lam_do"
            notes.append((van("tasks_api.owner_tra_loi"), _one_line(answer, 200)))
    yeu_cau_sua = _text(data.get("yeu_cau"), 400)
    if yeu_cau_sua:
        has_wt = co_ban_lam_viec(con, task_id, old["code"])
        if the_thuoc_doi_ai(con, task_id) or has_wt:
            st_code, res_st = sua_them(con, now, task_id, yeu_cau_sua, from_ui=from_ui, actor=actor)
            return res_st["task"]
    new_step_txt = _text(data.get("new_step") or data.get("reopen_reason"), 300)
    if new_step_txt:  # Mở lại / Yêu cầu sửa thêm kèm bước mới
        cur_steps = _steps(data.get("steps")) if "steps" in data else list(old["steps"])
        if len(cur_steps) < MAX_STEPS and not any(s.get("t") == new_step_txt and not s.get("done") for s in cur_steps):
            cur_steps.append({"t": new_step_txt, "done": False})
            fields["steps_json"] = json.dumps(cur_steps, ensure_ascii=False)
        base_note = fields.get("handoff", old["handoff"])
        fields["handoff"] = (base_note.rstrip() + "\n\n" if base_note.strip() else "") + van("tasks_api.yeu_cau_sua_them_3") + _format_local_time(_stamp()) + "): " + new_step_txt
        notes.append((van("tasks_api.mo_lai_can_sua_them"), _one_line(new_step_txt, 200)))
    if new_status != "cho_duyet" and (old["question"] or fields.get("question")):
        if old["question"] and not answer:
            notes.append((van("tasks_api.go_cau_hoi_cho_owner"), _one_line(old["question"], 200)))
        fields["question"] = ""
    assignee = old["assignee"]
    claimed_at = old["claimed_at"]
    if "assignee" in data:
        assignee = _text(data.get("assignee"), 40)
        if is_team_assignee(assignee) and not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_giao_cho_doi_ai_tu"), 403)
        if not is_team_assignee(assignee) and is_team_assignee(old["assignee"]):
            fields["pending_sua_them"] = ""
            con.execute("DELETE FROM task_events WHERE task_id=? AND action='Chờ lượt'", (task_id,))
    was_team_task = is_team_assignee(old["assignee"]) or the_thuoc_doi_ai(con, task_id)
    switching_off_team = ("assignee" in data) and (not is_team_assignee(assignee)) and was_team_task
    is_team_target = is_team_assignee(assignee) or (("assignee" not in data) and was_team_task)
    if switching_off_team:
        if old.get("ai_do", "") or fields.get("ai_do", ""):
            if old.get("ai_do", "") and (not has_do or fields.get("ai_do", "") != ""):
                notes.append((van("tasks_api.doi_ai_lam"), old.get("ai_do") + " → " + van("tasks_api.chua_chon")))
            fields["ai_do"] = ""
        if old.get("ai_review", "") or fields.get("ai_review", ""):
            if old.get("ai_review", "") and (not has_rev or fields.get("ai_review", "") != ""):
                notes.append((van("tasks_api.doi_ai_ra_soat"), old.get("ai_review") + " → " + van("tasks_api.chua_chon")))
            fields["ai_review"] = ""
    elif not is_team_target:
        if (has_do and fields.get("ai_do")) or (has_rev and fields.get("ai_review")):
            raise TaskError(cau("tasks_api.chi_chon_ai_khi_giao_doi_ai"), 400)
    if new_status == "xong" and old["status"] != "xong" and not from_ui:
        raise TaskError(XONG_CHI_OWNER, 403)
    if new_status != old["status"]:
        notes.append((van("tasks_api.chuyen_trang_thai"), STATUS_LABEL[old["status"]] + " → " + STATUS_LABEL[new_status]))
        if new_status == "dang_lam":
            if not assignee:
                assignee = actor if actor != "Không rõ" else ""
            claimed_at = _stamp() if assignee else ""
        elif new_status in ("lam_do", "cho_lam"):
            if "assignee" not in data:
                if old["assignee"]:
                    notes.append((van("tasks_api.thoi_giu_viec"), old["assignee"]))
                assignee, claimed_at = "", ""
        fields["closed_at"] = _stamp() if new_status == "xong" else ""
        if new_status == "xong":
            try:
                con.execute(
                    "UPDATE agent_runs SET handled_at=? WHERE task_id=? AND applied=1 AND (handled_at='' OR handled_at IS NULL)",
                    (_stamp(), task_id)
                )
            except Exception:
                pass
    elif "assignee" in data and assignee != old["assignee"]:
        claimed_at = _stamp() if assignee else ""
        notes.append((van("tasks_api.doi_nguoi_giu_viec"), (old["assignee"] or van("tasks_api.chua_ai")) + " → " + (assignee or van("tasks_api.chua_ai"))))
    fields.update({"status": new_status, "assignee": assignee, "claimed_at": claimed_at})
    changed = {k: v for k, v in fields.items() if raw.get(k) != v}
    if not changed:
        return old
    if "title" in changed:
        notes.append((van("tasks_api.doi_tieu_de"), changed["title"]))
    changed["updated_at"] = _stamp()
    cols = ",".join(k + "=?" for k in changed)
    con.execute("UPDATE tasks SET " + cols + " WHERE id=?", list(changed.values()) + [task_id])
    for action, detail in notes:
        _event(con, now, task_id, actor, action, detail)
    if _doi_buoc_lech and old["assignee"] and old["status"] in ("dang_lam", "lam_do") and old["steps_done"] >= 1 and actor != old["assignee"]:
        _event(con, now, task_id, actor, van("tasks_api.doi_buoc_luc_dang_lam"), _doi_buoc_mo_ta)   # AI đang làm sẽ được nhắc một lần ở lần gọi kế tiếp
    if not notes:
        _event(con, now, task_id, actor, van("tasks_api.sua_thong_tin"), ", ".join(k for k in changed if k != "updated_at"))
    res = _row(_get(con, task_id))
    if is_team_assignee(res["assignee"]) and from_ui:
        if "assignee" in data or any(k in changed for k in ("title", "goal", "steps_json")):
            mb = tinh_ma_bam_the(res)
            _event(con, now, task_id, "Chủ sở hữu", "Chủ sở hữu giao cho Đội AI", "hash:" + mb)
    _attach_ownership(con, [res])
    return res


def claim(con, now, task_id, data):
    actor = _actor(data)
    if is_team_assignee(actor):
        raise TaskError(cau("tasks_api.doi_ai_khong_tu_nhan_viec_qua"), 403)
    old = _row(_get(con, task_id))
    if actor == "Không rõ":
        raise TaskError(cau("tasks_api.can_noi_ro_actor_ten_ai_hoac"))
    if old["archived"]:
        raise TaskError(cau("tasks_api.viec_nay_da_luu_tru_bo_luu"), 409)
    if old["status"] == "dang_lam" and old["assignee"] and old["assignee"] != actor and not data.get("force"):
        raise TaskError(doan("tasks_api.viec_nay_dang_do") + old["assignee"] + doan("tasks_api.giu_tu") + old["claimed_at"] +
                        doan("tasks_api.neu_chac_nguoi_do_da_dung_goi"), 409)
    new_step_txt = _text(data.get("new_step") or data.get("step") or data.get("reason"), 300)
    steps = list(old["steps"])
    step_added = False
    if new_step_txt and len(steps) < MAX_STEPS and not any(s.get("t") == new_step_txt and not s.get("done") for s in steps):
        steps.append({"t": new_step_txt, "done": False})
        step_added = True
    if old["status"] == "dang_lam" and old["assignee"] == actor and not step_added:
        return old  # đã giữ rồi và không thêm bước mới, không ghi thêm dòng nhật ký
    stamp = _stamp()
    # nhận việc nguyên tử. Điều kiện nằm ngay trong câu UPDATE nên hai AI nhận cùng lúc chỉ một người thắng.
    cond, extra = "", []
    if not data.get("force"):
        cond = " AND NOT (status='dang_lam' AND assignee<>'' AND assignee<>?)"
        extra = [actor]
    cur = con.execute("UPDATE tasks SET status='dang_lam', assignee=?, claimed_at=?, closed_at='', question='', system_notice='', pending_sua_them='', steps_json=?, updated_at=? WHERE id=?" + cond,
                      [actor, stamp, json.dumps(steps, ensure_ascii=False), stamp, task_id] + extra)
    if cur.rowcount == 0:
        now_row = _row(_get(con, task_id))
        raise TaskError(doan("tasks_api.viec_nay_dang_do") + (now_row["assignee"] or doan("tasks_api.ai_khac")) + doan("tasks_api.giu_tu") + now_row["claimed_at"] +
                        doan("tasks_api.neu_chac_nguoi_do_da_dung_goi"), 409)
    con.execute("DELETE FROM task_events WHERE task_id=? AND action='Chờ lượt'", (task_id,))
    was_done_or_review = old["status"] in ("xong", "cho_duyet")
    act_label = van("tasks_api.mo_lai_sua_tiep") if was_done_or_review else van("tasks_api.nhan_viec")
    detail = van("tasks_api.tu") + STATUS_LABEL[old["status"]] + (van("tasks_api.gianh_tu") + old["assignee"] + ")" if old["assignee"] and old["assignee"] != actor and old["status"] == "dang_lam" else "")
    if step_added:
        detail += van("tasks_api.them_buoc") + new_step_txt
    _event(con, now, task_id, actor, act_label, detail)
    res_t = _row(_get(con, task_id))
    _attach_ownership(con, [res_t])
    return res_t


def _nhac_the_cho_ban_giao(con, actor, current_task_id):
    """nhắc ngắn khi AI nhận việc mới nhưng còn thẻ khác đã xong hết bước ở Đang làm mà chưa bàn giao."""
    if not actor or actor in ("Chủ sở hữu", "Không rõ"):
        return ""
    rows = con.execute(
        "SELECT id, steps_json FROM tasks WHERE lite_sample=0 AND deleted_at='' AND archived=0 AND status='dang_lam' AND assignee=? AND id<>? ORDER BY updated_at DESC",
        (actor, current_task_id),
    ).fetchall()
    cho = []
    for r in rows:
        try:
            steps = json.loads(r["steps_json"] or "[]")
        except (TypeError, ValueError):
            steps = []
        if isinstance(steps, list) and steps and all(isinstance(s, dict) and s.get("done") for s in steps):
            cho.append("CV-" + str(r["id"]))
    if not cho:
        return ""
    ds = ", ".join(cho[:5]) + (" ..." if len(cho) > 5 else "")
    return van("tasks_api.nhac_cho_ban_giao_khi_claim") % ds


def sua_them(con, now, task_id, yeu_cau, from_ui=True, actor="Chủ sở hữu"):
    """Yêu cầu sửa thêm cho thẻ.
 Chỉ nhận từ giao diện (Origin).
 Gộp thành 1 hành vi: nếu thẻ thuộc Đội AI hoặc có bản làm việc riêng,
 đưa yêu cầu vào pending_sua_them, tính vào vòng sửa (tối đa 3).
 Công tắc đội BẬT: bộ điều phối tự chạy ở nhịp kế;
 Công tắc đội TẮT: báo ngắn 'Bật Đội AI hoặc bấm ▶ Chạy để AI làm lại' và giữ yêu cầu.
 Thẻ thường: giữ như cũ."""
    if not from_ui:
        raise TaskError(cau("chung.chi_gui_yeu_cau_sua_them_tu"), 403)
    yeu_cau = _text(yeu_cau, 400, van("tasks_api.yeu_cau_sua_them"), required=True)
    old = _row(_get(con, task_id))
    if old["archived"]:
        raise TaskError(cau("tasks_api.viec_nay_da_luu_tru_bo_luu_2"), 409)

    code = old["code"]
    has_wt = co_ban_lam_viec(con, task_id, code)
    is_team = the_thuoc_doi_ai(con, task_id)

    if not (is_team or has_wt):
        # Thẻ thường (không thuộc Đội AI và không có bản làm việc riêng): giữ như cũ
        cur_steps = list(old["steps"])
        if len(cur_steps) < MAX_STEPS and not any(s.get("t") == yeu_cau and not s.get("done") for s in cur_steps):
            cur_steps.append({"t": yeu_cau, "done": False})
        base_note = old["handoff"]
        new_handoff = (base_note.rstrip() + "\n\n" if base_note.strip() else "") + van("tasks_api.yeu_cau_sua_them_3") + _format_local_time(_stamp()) + "): " + yeu_cau
        stamp = _stamp()
        con.execute("UPDATE tasks SET status='lam_do', steps_json=?, handoff=?, updated_at=? WHERE id=?",
                    (json.dumps(cur_steps, ensure_ascii=False), new_handoff, stamp, task_id))
        _event(con, now, task_id, actor, van("tasks_api.mo_lai_can_sua_them"), _one_line(yeu_cau, 200))
        res_t = _row(_get(con, task_id))
        _attach_ownership(con, [res_t])
        return 200, {"ok": True, "message": van("tasks_api.da_mo_lai_cong_viec_sang"), "task": res_t}

    # Thẻ có bản làm việc riêng hoặc thuộc Đội AI:
    # Đếm số vòng sửa đã chạy (không tính lần chạy bị Dừng hoặc lỗi)
    vong_da_chay = dem_vong_sua(con, task_id)

    _max_vong = 3
    if vong_da_chay >= _max_vong:
        raise TaskError(cau("tasks_api.da_dat_gioi_han_toi_da_vong") % _max_vong, 409)

    # Thêm bước vào steps nếu chưa có
    cur_steps = list(old["steps"])
    if len(cur_steps) < MAX_STEPS and not any(s.get("t") == yeu_cau and not s.get("done") for s in cur_steps):
        cur_steps.append({"t": yeu_cau, "done": False})

    # Ghi mốc (commit) trên nhánh bản làm việc trước vòng sửa mới (Event 3 (3))
    try:
        import projects_registry
        proj = projects_registry.get_project_for_task(old)
        proj_id = proj.get("id") if proj else None
        repo_path = proj.get("duong_dan") if proj else None
        worktree_manager.ghi_moc_vong_sua(code, vong_sua=vong_da_chay + 1, repo_path=repo_path, project_id=proj_id)
    except Exception:
        pass

    # Ghi sự kiện và nhật ký
    _event(con, now, task_id, actor, van("tasks_api.yeu_cau_sua_them_vong") % (vong_da_chay + 1), yeu_cau[:400])
    note(con, now, task_id, {"actor": actor, "detail": van("tasks_api.yeu_cau_sua_them_2") + yeu_cau})

    stamp = _stamp()
    con.execute("UPDATE tasks SET status='dang_lam', pending_sua_them=?, question='', system_notice='', steps_json=?, updated_at=? WHERE id=?",
                (yeu_cau, json.dumps(cur_steps, ensure_ascii=False), stamp, task_id))

    team_enabled = False

    if team_enabled and is_team:
        msg = van("tasks_api.da_gui_yeu_cau_sua_them") % (vong_da_chay + 1)
    else:
        msg = van("tasks_api.bat_doi_ai_hoac_bam_chay")

    res_t = _row(_get(con, task_id))
    _attach_ownership(con, [res_t])
    return 200, {"ok": True, "message": msg, "team_enabled": team_enabled, "task": res_t}


FIELD_LABELS = (("done", van("tasks_api.da_lam")), ("stopped_at", van("tasks_api.dung_o_2")), ("next_step", van("tasks_api.buoc_ke_tiep_2")),
                ("files_changed", van("tasks_api.file_da_sua_2")), ("backup", van("tasks_api.ban_sao_luu")))
NEED_FIELDS = {"lam_do": ("stopped_at", "next_step"), "xong": ("done",), "cho_duyet": ()}
FIELD_HINT = {"done": van("tasks_api.da_lam_gi"), "stopped_at": van("tasks_api.dang_dung_o_dau"), "next_step": van("tasks_api.buoc_ke_tiep"),
              "files_changed": van("tasks_api.file_da_sua"), "backup": van("tasks_api.thu_muc_sao_luu")}


def _field(value):
    if isinstance(value, (list, tuple)):
        return ", ".join(_text(x, 300) for x in value if x)[:2000]
    return _text(value, 2000)


def _ghi_kiem_tra_ban_giao(con, now, task_id, old, data, stamp):
    """thẻ sửa S Core bàn giao sang Chờ Chủ sở hữu duyệt thì hệ thống tự ghi kết quả Kiểm tra nhanh và đo giao diện gần nhất vào nhật ký thẻ.
 Chưa đạt thì đặt thêm Lưu ý trên thẻ. Chỉ nhắc, không chặn, lỗi ở đây không làm hỏng bàn giao."""
    try:
        import kiem_tra_gan_nhat as kt
        raw = data.get("files_changed")
        files = list(raw) if isinstance(raw, (list, tuple)) else [x.strip() for x in str(raw or "").replace("\n", ",").split(",") if x.strip()]
        r = kt.danh_gia(old.get("title"), files)
        if not r["ap_dung"]:
            return
        _event(con, now, task_id, "Hệ thống", van("kiem_tra_gan_nhat.nhan_nhat_ky"), r["dong"])
        cu = (old.get("system_notice") or "").strip()
        if not r["dat"] and (not cu or cu.startswith(kt.NOTICE_TIEN_TO)):
            con.execute("UPDATE tasks SET system_notice=?, updated_at=? WHERE id=?", (r["canh_bao"], stamp, task_id))
        elif r["dat"] and cu.startswith(kt.NOTICE_TIEN_TO):
            con.execute("UPDATE tasks SET system_notice='', updated_at=? WHERE id=?", (stamp, task_id))
    except Exception:
        pass


def handoff(con, now, task_id, data):
    actor = _actor(data)
    old = _row(_get(con, task_id))
    _guard_holder(old, actor, data)
    status = _enum(data.get("status"), ("lam_do", "cho_duyet", "xong"), "lam_do", "status")
    question = _text(data.get("question"), 1500)
    fields = {k: _field(data.get(k)) for k, _ in FIELD_LABELS}
    free = _text(data.get("handoff"), 8000)
    help_text = (van("tasks_api.gui_du_cac_o_done_stopped"))
    if question and status != "cho_duyet":
        raise TaskError(doan("tasks_api.co_cau_hoi_cho_owner_thi_dat") + help_text)
    if any(fields.values()):
        missing = ["'%s' (%s)" % (k, FIELD_HINT[k]) for k in NEED_FIELDS[status] if not _meaningful(fields[k])]
        if status == "cho_duyet" and not _meaningful(question, 5) and not _meaningful(fields["done"]):
            missing = [van("tasks_api.question_cau_hoi_cho_owner_hoac")]
        if missing:
            raise TaskError(doan("tasks_api.ban_giao_chua_du_thieu") + ", ".join(missing) + ". " + help_text)
        note = "\n".join(label + ": " + (fields[k] if _meaningful(fields[k]) else van("tasks_api.chua_ghi")) for k, label in FIELD_LABELS)
    elif free:
        if _handoff_is_blank(free):
            raise TaskError(doan("tasks_api.ghi_chu_ban_giao_chi_la_khung") + help_text)
        note = free
    elif status == "cho_duyet" and _meaningful(question, 5):
        note = old["handoff"]
    else:
        raise TaskError(doan("tasks_api.thieu_noi_dung_ban_giao") + help_text)
    if status == "cho_duyet" and not _meaningful(question, 5) and not (free and not _handoff_is_blank(free)) and not any(fields.values()):
        raise TaskError(cau("tasks_api.viec_chuyen_sang_cho_owner_duyet_can"))
    prev = (old.get("handoff") or "").strip()
    if prev and not _handoff_is_blank(prev) and prev != note.strip():
        _event(con, now, task_id, actor, OLD_HANDOFF, prev, limit=8000)
    stamp = _stamp()
    con.execute("UPDATE tasks SET handoff=?, question=?, status=?, assignee=?, claimed_at='', closed_at=?, updated_at=? WHERE id=?",
                (note, question if status == "cho_duyet" else "", status, old["assignee"] if status != "lam_do" else "",
                 stamp if status == "xong" else "", stamp, task_id))
    detail = STATUS_LABEL[status] + ": " + _one_line(note, 200) + ((van("tasks_api.cau_hoi_2") + _one_line(question, 150)) if question else "")
    _event(con, now, task_id, actor, HANDOFF_EVENT, detail)
    if status == "cho_duyet":
        _ghi_kiem_tra_ban_giao(con, now, task_id, old, data, stamp)
    try:
        con.execute(
            "UPDATE agent_runs SET handled_at=? WHERE task_id=? AND applied=1 AND (handled_at='' OR handled_at IS NULL)",
            (stamp, task_id)
        )
    except Exception:
        pass
    return _row(_get(con, task_id))

def set_step(con, now, task_id, data):
    actor = _actor(data)
    old = _row(_get(con, task_id))
    _guard_holder(old, actor, data)
    add_txt = _text(data.get("add") or data.get("new_step"), 300)
    if add_txt:
        steps = list(old["steps"])
        if len(steps) >= MAX_STEPS:
            raise TaskError(cau("tasks_api.da_dat_toi_da_buoc") % MAX_STEPS, 400)
        done_flag = bool(data.get("done", False))
        steps.append({"t": add_txt, "done": done_flag})
        stamp = _stamp()
        con.execute("UPDATE tasks SET steps_json=?, updated_at=? WHERE id=?", (json.dumps(steps, ensure_ascii=False), stamp, task_id))
        _event(con, now, task_id, actor, van("tasks_api.them_buoc_2") + str(len(steps) - 1), add_txt)
        return _row(_get(con, task_id))
    try:
        index = int(data.get("index"))
    except (TypeError, ValueError):
        raise TaskError(cau("tasks_api.thieu_so_thu_tu_buoc_index_bat"))
    if index < 0 or index >= len(old["steps"]):
        raise TaskError(doan("tasks_api.khong_co_buoc_so") + str(index), 404)
    steps = old["steps"]
    steps[index]["done"] = bool(data.get("done", True))
    stamp = _stamp()
    con.execute("UPDATE tasks SET steps_json=?, updated_at=? WHERE id=?", (json.dumps(steps, ensure_ascii=False), stamp, task_id))
    _event(con, now, task_id, actor, van("tasks_api.buoc") + str(index) + (van("tasks_api.da_xong") if steps[index]["done"] else van("tasks_api.bo_tick")), steps[index]["t"])
    return _row(_get(con, task_id))


def _canh_bao_tick_lech(con, now, task_id, result, data):
    """nhắc (không chặn) khi tick một bước mà bước đứng trước còn trống. Trả chữ cảnh báo, rỗng nếu không lệch."""
    if data.get("add") or data.get("new_step") or not data.get("done", True):
        return ""
    try:
        index = int(data.get("index"))
    except (TypeError, ValueError):
        return ""
    steps = result.get("steps") or []
    chua = [i for i in range(min(index, len(steps))) if not steps[i].get("done")]
    if not chua:
        return ""
    chu = van("tasks_api.tick_lech_thu_tu_nhac").format(buoc=index + 1, chua=", ".join(str(i + 1) for i in chua), idx=", ".join(str(i) for i in chua))
    _event(con, now, task_id, _actor(data), van("tasks_api.tick_lech_thu_tu_nhat_ky"), chu)
    return chu


def answered(con, now, task_id, data):
    """Chủ sở hữu trả lời câu hỏi của AI ở ngoài thẻ (trong chat): câu hỏi thành dòng Nhật ký (người ghi là Chủ sở hữu), ô câu hỏi trống, thẻ vẫn ở Chờ Chủ sở hữu duyệt."""
    row = _row(_get(con, task_id))
    q = " ".join(str(row.get("question") or "").split())
    if not q:
        raise TaskError(cau("tasks_api.viec_nay_khong_co_cau_hoi"), 409)
    con.execute("UPDATE tasks SET question='', updated_at=? WHERE id=?", (_stamp(), task_id))
    _event(con, now, task_id, "Chủ sở hữu", van("tasks_api.da_tra_loi_cau_hoi"), q)
    return _row(_get(con, task_id))


def note(con, now, task_id, data):
    actor = _actor(data)
    _get(con, task_id)
    detail = _text(data.get("detail"), 600, van("tasks_api.noi_dung_ghi_chu"), required=True)
    stamp = _stamp()
    con.execute("UPDATE tasks SET updated_at=? WHERE id=?", (stamp, task_id))
    _event(con, now, task_id, actor, "Ghi chú", detail)
    return _row(_get(con, task_id))


# ---------------------------------------------------------------- xóa / thùng rác (chỉ qua giao diện)
def _guard_holder(old, actor, data):
    """Việc đang do một AI giữ thì AI khác không bàn giao hay tick bước thay (trừ Chủ sở hữu, hoặc nhận việc bằng force trước)."""
    if old["status"] == "dang_lam" and old["assignee"] and old["assignee"] != actor and actor != "Chủ sở hữu" and not data.get("force"):
        raise TaskError(doan("tasks_api.viec_nay_dang_do") + old["assignee"] + doan("tasks_api.giu_nen_chi") + old["assignee"] +
                        doan("tasks_api.duoc_ban_giao_hoac_tick_buoc_neu"), 409)


def _guard_live(row):
    if row["deleted_at"]:
        raise TaskError(cau("tasks_api.viec_nay_dang_nam_trong_thung_rac"), 409)


def trash(con, now, task_id, data):
    actor = _actor(data)
    row = _get(con, task_id)
    if row["deleted_at"]:
        raise TaskError(cau("tasks_api.viec_nay_da_o_trong_thung_rac"), 409)
    stamp = _stamp()
    con.execute("UPDATE tasks SET deleted_at=?, updated_at=? WHERE id=?", (stamp, stamp, task_id))
    _event(con, now, task_id, actor, van("tasks_api.cho_vao_thung_rac"), "")
    return _row(_get(con, task_id))


def restore(con, now, task_id, data):
    actor = _actor(data)
    row = _get(con, task_id)
    if not row["deleted_at"]:
        raise TaskError(cau("tasks_api.viec_nay_khong_nam_trong_thung_rac"), 409)
    stamp = _stamp()
    con.execute("UPDATE tasks SET deleted_at='', updated_at=? WHERE id=?", (stamp, task_id))
    _event(con, now, task_id, actor, van("tasks_api.khoi_phuc_tu_thung_rac"), "")
    return _row(_get(con, task_id))


def purge(con, now, task_id, data):
    row = _get(con, task_id)
    if not row["deleted_at"]:
        raise TaskError(cau("tasks_api.chi_xoa_vinh_vien_duoc_viec_da"), 409)
    if data.get("confirm") is not True:
        raise TaskError(cau("tasks_api.xoa_vinh_vien_can_xac_nhan_confirm"), 400)
    con.execute("DELETE FROM task_events WHERE task_id=?", (task_id,))
    con.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    return {"purged": True, "code": "CV-" + str(task_id), "title": row["title"]}


# ---------------------------------------------------------------- nhật ký chung khi sửa việc
_TRACKED = (("title", "tiêu đề"), ("priority", van("tasks_api.uu_tien")), ("category", van("tasks_api.du_an")), ("description", van("tasks_api.mo_ta")), ("goal", "mục tiêu"),
            ("handoff", van("tasks_api.ghi_chu_ban_giao")), ("steps", van("tasks_api.cac_buoc")), ("links", van("tasks_api.lien_ket")), ("archived", van("tasks_api.luu_tru")),
            ("assignee", van("tasks_api.nguoi_giu")), ("ai_do", van("tasks_api.ai_lam")), ("ai_review", van("tasks_api.ai_ra_soat")), ("question", van("tasks_api.cau_hoi")))


def _log_update(activity, con, before, after, data):
    """Ghi vào Nhật ký hoạt động chung mọi thay đổi qua PUT (kéo thả đổi cột, trả lời, mở lại, sửa trong hộp thoại).
    Không có thay đổi thật thì không ghi. Không ghi nội dung câu trả lời của Chủ sở hữu."""
    if not activity:
        return
    changed = [label for key, label in _TRACKED if before.get(key) != after.get(key)]
    moved = before["status"] != after["status"]
    if not changed and not moved:
        return
    new_step = _text(data.get("new_step") or data.get("reopen_reason"), 300)
    if _text(data.get("answer"), 2000):
        action, detail = "task_answered", van("tasks_api.owner_tra_loi_cau_hoi_viec") + STATUS_LABEL.get(after["status"], after["status"])
    elif new_step:
        action, detail = "task_reopened", van("tasks_api.mo_lai_them_buoc") + _one_line(new_step, 120)
    elif moved:
        action = "task_moved"
        detail = STATUS_LABEL.get(before["status"], before["status"]) + " → " + STATUS_LABEL.get(after["status"], after["status"])
    else:
        action, detail = "task_updated", van("tasks_api.da_sua") + ", ".join(changed)
    _alog(activity, con, action, after, data, detail)


# ---------------------------------------------------------------- entry point
_FIELD_VI = {"title": "tiêu đề", "description": van("tasks_api.mo_ta"), "goal": "mục tiêu", "handoff": van("tasks_api.ghi_chu_ban_giao"), "done": van("tasks_api.ket_qua_da_lam"), "stopped_at": van("tasks_api.dung_o"),
             "next_step": van("tasks_api.buoc_ke_tiep"), "question": van("tasks_api.cau_hoi"), "answer": van("tasks_api.cau_tra_loi"), "files_changed": van("tasks_api.tep_da_doi"), "backup": van("tasks_api.sao_luu"), "new_step": van("tasks_api.buoc_moi"),
             "detail": van("tasks_api.ghi_chu"), "steps": van("tasks_api.cac_buoc"), "links": van("tasks_api.lien_ket"), "category": van("tasks_api.du_an"), "text": van("tasks_api.noi_dung_2"), "t": van("tasks_api.noi_dung_buoc")}


def _secret_block(data):
    """nội dung sắp ghi có chuỗi giống khóa hoặc mật khẩu thì từ chối, KHÔNG lưu gì, KHÔNG nêu nội dung."""
    if _ai_members is None:
        return None
    try:
        hits = _ai_members.guard_hits(data)
    except Exception:
        return None
    if not hits:
        return None
    parts, fields = [], []
    for path, line, kind in hits:
        top = re.split(r"[.\[]", path, 1)[0]
        parts.append(van("tasks_api.truong_dong_giong") % (_FIELD_VI.get(top, top), path, line, kind))
        fields.append({"field": path, "line": line, "kind": kind})
    return {"error": doan("tasks_api.chua_luu_gi_vi_noi_dung_co") + "; ".join(parts[:5]) +
                     doan("tasks_api.hay_xoa_chuoi_do_hoac_thay_bang"), "secret_guard": fields}


def _git_routes(method, sub, query):
    """GET /api/tasks/git/{info,repos,log,pending,commit/<mã>,diff/<mã>?path=}: chỉ đọc lịch sử git."""
    if _git_view is None:
        raise TaskError(cau("tasks_api.xem_lich_su_chua_san_sang"), 503)
    if method != "GET":
        raise TaskError(cau("tasks_api.lich_su_git_chi_de_xem_khong"), 405)
    def q(k):
        return (query.get(k, [""])[0] or "").strip()
    repo = q("repo")
    rkw = {"repo": repo} if repo else {}
    try:
        if sub == ["repos"]:
            return 200, {"repos": _git_view.repos()}, "json"
        if sub == ["info"]:
            return 200, _git_view.info(**rkw), "json"
        if sub == ["log"]:
            offset = 0
            if q("offset"):
                try: offset = max(0, int(q("offset")))
                except (TypeError, ValueError): offset = 0
            elif q("skip"):
                try: offset = max(0, int(q("skip")))
                except (TypeError, ValueError): offset = 0
            limit = 50
            if q("limit"):
                try: limit = max(1, min(int(q("limit")), 100))
                except (TypeError, ValueError): limit = 50
            res = _git_view.log(q("cv"), q("author"), q("q"), limit=limit, skip=offset, **rkw)
            total = getattr(res, "total", len(res))
            return 200, {"commits": res, "total": total, "offset": offset, "limit": limit, "repo": repo or getattr(_git_view, "DEFAULT_REPO", "S Core")}, "json"
        if sub == ["pending"]:
            return 200, {"files": _git_view.pending(**rkw), "repo": repo or getattr(_git_view, "DEFAULT_REPO", "S Core")}, "json"
        if len(sub) == 2 and sub[0] == "commit":
            return 200, _git_view.commit(sub[1], **rkw), "json"
        if len(sub) == 2 and sub[0] == "diff":
            return 200, _git_view.diff(sub[1], q("path"), **rkw), "json"
    except _git_view.GitViewError as exc:
        raise TaskError(str(exc), exc.status)
    raise TaskError("Not found", 404)


def _grade_entry(con, member_id, now):
    """chấm bài kiểm tra nhập đội của một AI thêm mới từ thẻ kiểm tra của họ (nhật ký thẻ, bàn giao, lần ghi git)."""
    ms = _ai_members.custom_members(con)
    m = next((x for x in ms if x["id"] == member_id), None)
    if m is None:
        raise _ai_members.MemberError(cau("chung.ai_nay_khong_co_trong_doi"), 404)
    card = int((m.get("entry") or {}).get("card") or 0)
    row = con.execute("SELECT * FROM tasks WHERE id=?", (card,)).fetchone() if card else None
    if row is None:
        return m
    task = _row(row)
    events = _events(con, card, limit=300)
    try:
        commits = list(_git_view.log(cv=task["code"], limit=20)) if _git_view is not None else []
        if _git_view is not None and hasattr(_git_view, "repos"):
            for r in _git_view.repos():
                if r != getattr(_git_view, "DEFAULT_REPO", "S Core"):
                    try:
                        commits.extend(_git_view.log(cv=task["code"], limit=20, repo=r))
                    except Exception:
                        pass
    except Exception:
        commits = []
    return _ai_members.apply_grade(con, member_id, task, events, commits)


def _now_dt(now):
    """chuẩn hóa now (hàm, chuỗi ISO hoặc datetime) về datetime có múi giờ."""
    from datetime import datetime as _dt, timezone as _tz
    if callable(now):
        now = now()
    if isinstance(now, str):
        try:
            now = _dt.fromisoformat(now.replace("Z", "+00:00"))
        except Exception:
            now = None
    if not isinstance(now, _dt):
        return _dt.now(_tz.utc)
    return now if now.tzinfo is not None else now.replace(tzinfo=_tz.utc)


def _ai_members_routes(con, method, sub, data=None, from_ui=False, query=None, now=None, base=""):
    """GET /api/tasks/ai-members (trạng thái thật của từng AI) và /api/tasks/ai-members/scan (quét bí mật, chỉ vị trí): chỉ đọc."""
    if _ai_members is None:
        raise TaskError(cau("tasks_api.doi_ai_chua_san_sang"), 503)
    if method == "POST" and sub == ["open-keychain"]:      # mở Keychain Access để Chủ sở hữu tự nhập khóa
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_mo_duoc_bang_giao_dien"), 403)
        return 200, {"ok": _ai_members.open_keychain()}, "json"
    if method == "POST" and len(sub) == 2 and sub[1] == "key":      # lưu hoặc xóa khóa API vào Keychain qua stdin
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_luu_duoc_khoa_api_bang"), 403)
        body = data if isinstance(data, dict) else {}
        try:
            res = _ai_members.save_api_key(sub[0], body.get("key"))
            return 200, res, "json"
        except _ai_members.MemberError as exc:
            con.rollback()
            raise TaskError(str(exc), exc.status)
    if method == "POST" and len(sub) == 2 and sub[1] == "account":      # nhập tay email tài khoản khi không dò được (chỉ từ giao diện)
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_nhap_duoc_bang_giao_dien"), 403)
        try:
            e = _ai_members.save_manual_email(con, sub[0], (data or {}).get("email") if isinstance(data, dict) else "")
            return 200, {"ok": True, "email": e}, "json"
        except _ai_members.MemberError as exc:
            con.rollback()
            raise TaskError(str(exc), exc.status)
    if method == "POST" and len(sub) == 2 and sub[1] == "try-call" and _ai_members.registry_member(sub[0]):      # thử gọi CLI của AI có khai báo try_call
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_thu_goi_duoc_bang_giao"), 403)
        ok_call, msg = _ai_members.try_call(sub[0])
        return 200, {"ok": ok_call, "message": msg}, "json"
    if method == "POST" and (sub in (["add"], ["unhide"], ["suggest-hide"], ["suggest-unhide"]) or (len(sub) == 2 and sub[1] in ("entry-test", "grade", "leave", "hide", "unhide"))):      # thêm AI, kiểm tra nhập đội, rời đội, ẩn gợi ý (chỉ từ giao diện)
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_lam_duoc_bang_giao_dien"), 403)
        body = data if isinstance(data, dict) else {}
        try:
            if sub == ["add"]:
                m = _ai_members.add_member(con, body.get("name"), body.get("kinds"))
                return 201, {"member": {"id": m["id"], "name": m["name"], "kinds": m["kinds"], "entry": _ai_members.public_entry(m, base)}}, "json"
            if sub == ["suggest-hide"]:
                _ai_members.hide_suggestion(con, body.get("name"), now=now)
                return 200, {"ok": True}, "json"
            if sub == ["suggest-unhide"]:
                _ai_members.unhide_suggestion(con, body.get("name"))
                return 200, {"ok": True}, "json"
            if sub == ["unhide"]:
                _ai_members.unhide_member(con, body.get("id"))
                return 200, {"ok": True, "hidden": _ai_members.hidden_map(con)}, "json"
            mid = sub[0]
            if sub[1] == "hide":
                at = _ai_members.hide_member(con, mid, now=now)
                return 200, {"ok": True, "id": mid, "hidden_at": at}, "json"
            if sub[1] == "unhide":
                _ai_members.unhide_member(con, mid)
                return 200, {"ok": True, "id": mid}, "json"
            if sub[1] == "leave":
                _ai_members.leave_member(con, mid)
                return 200, {"ok": True}, "json"
            if sub[1] == "entry-test":
                m, task = _ai_members.start_entry_test(con, mid, lambda d: create(con, now, d), base)
                con.commit()
                return 200, {"entry": _ai_members.public_entry(m, base), "card": task["code"]}, "json"
            m = _grade_entry(con, mid, now)
            return 200, {"entry": _ai_members.public_entry(m, base)}, "json"
        except _ai_members.MemberError as exc:
            con.rollback()
            raise TaskError(str(exc), exc.status)
    if method == "POST" and len(sub) == 2 and sub[1] in ("reset-quota", "dat-lai-luot"):  # đặt lại bộ đếm lượt khi đổi tài khoản
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_dat_lai_luot_duoc_bang"), 403)
        try:
            now_dt = _now_dt(now)   # ở máy chủ thật now là hàm hoặc chuỗi, hàm lưu cần datetime
            stamp = _ai_members.save_quota_reset(con, sub[0], now=now_dt)
            lim = _ai_members.ai_limits(sub[0], con=con, now=now_dt)
            return 200, {"id": sub[0], "reset_at": stamp, "limits": lim}, "json"
        except _ai_members.MemberError as exc:
            con.rollback()
            raise TaskError(str(exc), exc.status)
    if method == "POST" and len(sub) == 2 and sub[1] in ("safety-write-test", "kiem-tra-an-toan-ghi", "safety-review-test", "kiem-tra-an-toan-ra-soat"):
        raise TaskError("Chức năng này không có trong S Core Lite.", 404)
    if method == "POST" and len(sub) == 2 and sub[1] == "limits":  # chỉnh trần lượt từng AI
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_sua_duoc_bang_giao_dien"), 403)
        body = data if isinstance(data, dict) else {}
        try:
            _ai_members.save_limits_override(con, sub[0], body.get("max_per_window"), body.get("window_hours"), body.get("timeout_min"))
        except _ai_members.MemberError as exc:
            con.rollback()
            raise TaskError(str(exc), exc.status)
        return 200, {"id": sub[0], "limits": _ai_members.ai_limits(sub[0], con=con)}, "json"
    if method == "POST" and len(sub) == 1 and sub[0] not in ("scan", "connect-check"):      # sửa cách kết nối hoặc trần lượt
        if not from_ui:
            raise TaskError(cau("tasks_api.chi_owner_sua_duoc_bang_giao_dien_2"), 403)
        body = data if isinstance(data, dict) else {}
        resp = {"id": sub[0]}
        if "max_per_window" in body or "window_hours" in body or "timeout_min" in body:
            try:
                val = _ai_members.save_limits_override(con, sub[0], body.get("max_per_window"), body.get("window_hours"), body.get("timeout_min"))
                resp["max_per_window"] = val
                resp["limits"] = _ai_members.ai_limits(sub[0], con=con)
            except _ai_members.MemberError as exc:
                con.rollback()
                raise TaskError(str(exc), exc.status)
        if "kinds" in body:
            try:
                kinds = _ai_members.save_kinds(con, sub[0], body.get("kinds"), check_supported=bool(body.get("check_supported")))
                resp["kinds"] = kinds
            except _ai_members.MemberError as exc:
                con.rollback()
                raise TaskError(str(exc), exc.status)
        if "max_per_window" not in body and "kinds" not in body:
            raise TaskError(cau("tasks_api.can_cung_cap_kinds_hoac_max_per"), 400)
        return 200, resp, "json"
    if method != "GET":
        raise TaskError(cau("tasks_api.chi_xem_hoac_doi_cach_ket_noi"), 405)
    if sub == ["connect-check"]:
        force = bool(query and query.get("refresh", [""])[0] in ("1", "true"))
        mid = (query.get("id", [""])[0] if query else "").strip()
        try:
            return 200, _ai_members.connect_check(mid or None, force=force, con=con), "json"
        except _ai_members.MemberError as exc:
            raise TaskError(str(exc), exc.status)
    if sub == []:
        ev = [(r[0], r[1], r[2]) for r in con.execute("SELECT actor, COUNT(*), MAX(at) FROM task_events GROUP BY actor").fetchall()]
        hold = [(r[0], r[1]) for r in con.execute("SELECT assignee, COUNT(*) FROM tasks WHERE lite_sample=0 AND status IN ('dang_lam', 'lam_do') AND ifnull(archived, 0) = 0 AND ifnull(deleted_at, '') = '' AND assignee <> '' GROUP BY assignee").fetchall()]
        force = bool(query and query.get("refresh", [""])[0] in ("1", "true"))
        try:
            stats = (_git_view.author_stats(force=True) if force else _git_view.author_stats()) if _git_view is not None else {}
        except Exception:
            stats = {}
        try:
            ov = _ai_members.load_overrides(con)
        except Exception:
            ov = {}
        try:
            hd = _ai_members.hidden_map(con)
        except Exception:
            hd = {}
        try:
            ld = _ai_members.left_map(con)
        except Exception:
            ld = {}
        try:
            sg = _ai_members.suggest_hidden_map(con)
        except Exception:
            sg = {}
        try:
            lg = _ai_members.login_states(force=force)
        except Exception:
            lg = {}
        try:
            ks = _ai_members.keys_state(ov, force=force)
        except Exception:
            ks = {}
        try:
            for cm in _ai_members.custom_members(con):
                if (cm.get("entry") or {}).get("state") == "dang" and (cm["entry"].get("card")):
                    _grade_entry(con, cm["id"], now)          # tự chấm khi thẻ kiểm tra có thay đổi
            cus = _ai_members.members_for_build(con, base)
        except Exception:
            cus = []
        cn = {}
        if bool(query and query.get("connect", [""])[0] in ("1", "true")):
            try:
                cn = (_ai_members.connect_check(force=force, con=con) or {}).get("members") or {}
            except Exception:
                cn = {}
        manual_working = {
            r[0]
            for r in con.execute(
                "SELECT DISTINCT assignee FROM tasks WHERE lite_sample=0 AND status = 'dang_lam' AND ifnull(archived, 0) = 0 AND ifnull(deleted_at, '') = '' AND assignee <> ''"
            ).fetchall()
        }
        res = _ai_members.build(
            ev, hold, stats, overrides=ov, login=lg, keys=ks, custom=cus, hidden=hd,
            connect=cn, con=con, left=ld, suggest_hidden=sg,
            working_agents=manual_working,
        )
        try:
            res["left"] = _ai_members.left_list(con)           # danh sách AI đã rời (giữ tên, để đối chiếu)
        except Exception:
            res["left"] = []
        still_hidden = {h["id"] for h in res.get("hidden") or []}
        for hid in list(hd):
            if hid not in still_hidden:
                try:
                    _ai_members.unhide_member(con, hid)
                except Exception:
                    pass
        try:
            res["watch"] = _ai_members.watch_info(con)
        except Exception:
            res["watch"] = None
        return 200, res, "json"
    if sub == ["scan"]:
        try:
            return 200, _ai_members.scan(con=con), "json"
        except Exception:
            raise TaskError(cau("tasks_api.khong_quet_duoc_thu_lai_sau"), 500)
    raise TaskError("Not found", 404)


def handle(method, path, query_string, data, connect, now, from_ui=False, base="http://127.0.0.1:18777", activity=None, client=None, language="vi"):
    """Trả (mã HTTP, nội dung, content-type). nội dung là dict (JSON) hoặc chuỗi (văn bản)."""
    query = parse_qs(query_string or "")
    parts = [p for p in path.split("/") if p]
    if parts[:2] != ["api", "tasks"]:
        return 404, {"error": "Not found"}, "json"
    rest = parts[2:]
    want_text = (query.get("format", [""])[0] or "").lower() == "text"
    if method in ("POST", "PUT", "PATCH") and data:
        block = _secret_block(data)
        if block:
            return 400, block, "json"
    if rest and rest[0] == "ai-logs":
        ws_root = Path(__file__).resolve().parent.parent
        tasks_dir = ws_root / "tasks"
        color_map = {
            "antigravity": "#9b59b6",
            "claude": "#e67e22",
            "chatgpt": "#27ae60",
            "codex": "#2980b9",
            "gemini": "#4aa8f0",
            "deepseek": "#1e88e5",
            "cursor": "#00acc1",
            "copilot": "#178600",
            "grok": "#ef4444",
            "qwen": "#6366f1",
            "llama": "#f59e0b",
        }
        known_ais = {
            "antigravity": "Antigravity",
            "claude": "Claude",
            "chatgpt": "ChatGPT",
            "codex": "Codex",
            "gemini": "Gemini",
            "deepseek": "DeepSeek",
            "cursor": "Cursor",
            "copilot": "Copilot",
            "grok": "Grok Build",
            "qwen": "Qwen",
            "llama": "Llama",
        }
        try:                       # AI khai báo trong ai_registry.json tự có tên và màu ở đây
            for _m in _ai_members.registry_members():
                color_map.setdefault(_m["id"], _m.get("color") or "#6b7280")
                known_ais.setdefault(_m["id"], _m["name"])
        except Exception:
            pass
        logs = []
        target_ai = (query.get("ai", [""])[0] or "").lower()
        if tasks_dir.exists():
            for fpath in sorted(tasks_dir.glob("*.md")):
                if fpath.name.startswith("."):
                    continue
                fn_lower = fpath.stem.lower()

                # Bỏ qua các file thẻ công việc Kanban (CV-...) hoặc tài liệu README
                if fn_lower.startswith("cv-") or fn_lower.startswith("cong-viec-cv") or fn_lower.startswith("readme"):
                    continue

                ai_id = None
                ai_name = None
                for k, v in known_ais.items():
                    if k in fn_lower:
                        ai_id, ai_name = k, v
                        break
                if not ai_id:
                    m = re.search(r"(?:chu[-_]so[-_]huu[-_]voi|voi|ai)[-_]([a-zA-Z0-9]+)", fn_lower)
                    if m:
                        ai_id = m.group(1).lower()
                        ai_name = m.group(1).capitalize()
                    elif fn_lower.startswith("cap-nhat-") or fn_lower.startswith("nhat-ky-"):
                        ai_id = "general"
                        ai_name = van("tasks_api.nhat_ky")
                    else:
                        continue

                if target_ai and target_ai != ai_id:
                    continue

                size = fpath.stat().st_size
                mtime = datetime.fromtimestamp(fpath.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
                try:
                    content = fpath.read_text("utf-8", errors="replace")
                except Exception:
                    content = van("tasks_api.khong_the_doc_tep")

                # Nhận diện số tập đa dạng: Cap-nhat-2-..., ..._tap2, ..._part2, ..._r2, ..._v2, ...-2
                part_match = re.search(r"(?:tap|part|r|cap[-_]nhat[-_]|v)[-_]?(\d+)", fn_lower)
                if not part_match:
                    part_match = re.search(r"[-_](\d+)(?:[-_.]|$)", fn_lower)
                part_num = int(part_match.group(1)) if part_match else 1

                title = van("tasks_api.cap_nhat_cong_viec", ai_name=ai_name)
                if part_num > 1:
                    title += van("tasks_api.tap", part_num=part_num)

                if ai_id not in color_map:
                    palette = ["#9b59b6", "#e67e22", "#27ae60", "#2980b9", "#4aa8f0", "#1e88e5", "#00acc1", "#10a37f", "#8b5cf6", "#ec4899", "#f59e0b"]
                    h = sum(ord(c) for c in ai_id) % len(palette)
                    color_map[ai_id] = palette[h]
                color = color_map.get(ai_id, "#64748b")
                logs.append({
                    "id": ai_id,
                    "name": ai_name,
                    "title": title,
                    "part": part_num,
                    "file": fpath.name,
                    "color": color,
                    "size": size,
                    "updated_at": mtime,
                    "content": content,
                })
        return 200, {"logs": logs}, "json"

    con = connect()
    try:
        ensure(con)
        if rest and rest[0] == "git":
            return _git_routes(method, rest[1:], query)
        if rest and rest[0] == "ai-members" and method == "GET":
            return _ai_members_routes(con, method, rest[1:], query=query, now=now, base=base)
        if method != "GET":
            con.execute("BEGIN IMMEDIATE")  # ghi lần lượt, tránh hai AI cùng nhận một việc
        if rest and rest[0] == "ai-members":
            return _ai_members_routes(con, method, rest[1:], data, from_ui, now=now, base=base)
        if rest == ["access"] and method == "POST" and client:
            import lite_task_access
            def log_access(tid, action, label):
                _event(con, now, tid, "Chủ sở hữu", action, label)
                con.commit()
            result = lite_task_access.manage(client, data if isinstance(data, dict) else {},
                lambda tid: _get(con, tid), log_access, TaskError)
            return 200, result, "json"
        task_id = None
        if rest:
            if not rest[0].isdigit():
                raise TaskError(cau("tasks_api.ma_cong_viec_phai_la_so_vi"), 404)
            task_id = int(rest[0])
        action = rest[1] if len(rest) > 1 else ""
        if len(rest) > 2:
            raise TaskError("Not found", 404)
        data = data if isinstance(data, dict) else {}
        if method == "GET":
            if task_id is None:
                recent_n = (query.get("recent", [""])[0] or "").strip()
                if want_text and recent_n.isdigit():
                    q2 = dict(query)
                    q2["archived"] = ["all"]
                    tasks, counts, categories, trash_count = list_tasks(con, q2)
                    _attach_closed_by(con, tasks)
                    _attach_ownership(con, tasks)
                    return 200, text_recent(tasks, int(recent_n), base, language=language), "text"
                tasks, counts, categories, trash_count = list_tasks(con, query)
                _attach_closed_by(con, tasks)
                _attach_ownership(con, tasks)
                if want_text:
                    want_brief = (query.get("brief", [""])[0] or "").strip().lower() in ("1", "true", "yes")
                    return 200, text_list(tasks, now, base, full=bool(query.get("status", [""])[0]), brief=want_brief, language=language), "text"
                archived_count = con.execute("SELECT COUNT(*) FROM tasks WHERE lite_sample=0 AND archived=1 AND deleted_at=''").fetchone()[0]
                return 200, {"tasks": tasks, "counts": counts, "categories": categories, "trash_count": trash_count, "archived_count": archived_count}, "json"
            if action:
                raise TaskError("Not found", 404)
            task = _row(_get(con, task_id))
            _attach_closed_by(con, [task])
            _attach_ownership(con, [task])
            lev = con.execute("SELECT action, detail FROM task_events WHERE task_id=? ORDER BY id DESC LIMIT 1", (task_id,)).fetchone()
            if lev and lev[0] == "Chờ lượt" and task.get("status") in ("cho_lam", "dang_lam"):
                task["waiting_turn"] = True
                task["waiting_reason"] = lev[1]
            events = _events(con, task_id)
            old_hand = _old_handoffs(con, task_id)
            if want_text:
                want_full = (query.get("full", [""])[0] or "").strip().lower() in ("1", "true", "yes")
                return 200, text_detail(task, events, old_hand, extra=_agent_extra(con, task["id"]), full=want_full, language=language), "text"
            task["events"] = events
            task["old_handoffs"] = old_hand
            return 200, {"task": task}, "json"
        if client is None:
            raise TaskError("Cần xác thực.",401)
        current = _get(con, task_id) if task_id is not None else None
        replay = client.authorize(con, method, current, action, data, TaskError,
            lambda: _event(con, now, task_id, "Chủ sở hữu", "Chủ sở hữu tiếp quản"))
        if replay:
            return 200, replay, "json"
        if method == "POST":
            if task_id is None:
                result = create(con, now, data, from_ui=from_ui)
                _alog(activity, con, "task_created", result, data, van("tasks_api.cot") + str(result.get("status_label") or result.get("status", "")))
                if client.creation:
                    con.execute("INSERT INTO task_receipts(task_id,holder,request,fingerprint) VALUES(?,?,?,?)",
                                (result["id"], *client.creation))
                con.commit()
                if (data or {}).get("gon") and not from_ui:
                    gon = {"ok": True, "id": result.get("id"), "ma": result.get("code"), "trang_thai": result.get("status"), "buoc": "%s/%s" % (result.get("steps_done"), result.get("steps_total"))}
                    if result.get("system_notice"):
                        gon["luu_y"] = result["system_notice"]
                    return 201, gon, "json"
                return 201, {"task": result}, "json"
            if action in ("trash", "restore", "purge"):
                if not from_ui:
                    raise TaskError(cau("tasks_api.chi_owner_xoa_hoac_khoi_phuc_duoc"), 403)
                result = {"trash": trash, "restore": restore, "purge": purge}[action](con, now, task_id, data)
                _alog(activity, con, {"trash": "task_trashed", "restore": "task_restored", "purge": "task_purged"}[action], result, data)
                con.commit()
                return 200, ({"ok": True, **result} if action == "purge" else {"task": result}), "json"
            if action == "answered":      # -
                if not from_ui:
                    raise TaskError(cau("tasks_api.chi_owner_bam_duoc_bang_nut_da"), 403)
                result = answered(con, now, task_id, data)
                _alog(activity, con, "task_answered", result, {"actor": "Chủ sở hữu"}, van("tasks_api.owner_da_tra_loi_cau_hoi"))
                con.commit()
                return 200, {"task": result}, "json"
            if action == "confirm":
                if not from_ui:
                    raise TaskError(cau("tasks_api.chi_owner_chot_xong_duoc_bang_nut"), 403)
                if _row(_get(con, task_id))["status"] != "xong":
                    raise TaskError(cau("tasks_api.viec_nay_chua_o_cot_xong"), 409)
                _event(con, now, task_id, "Chủ sở hữu", van("tasks_api.xac_nhan_chot"), van("tasks_api.owner_chot_xong"))
                try:
                    con.execute(
                        "UPDATE agent_runs SET handled_at=? WHERE task_id=? AND applied=1 AND (handled_at='' OR handled_at IS NULL)",
                        (_stamp(), task_id)
                    )
                except Exception:
                    pass
                con.commit()
                task = _row(_get(con, task_id))
                _attach_closed_by(con, [task])
                _attach_ownership(con, [task])
                return 200, {"task": task}, "json"
            if action == "sua_them":
                yeu_cau = data.get("yeu_cau") or data.get("new_step") or data.get("note") or ""
                st_code, res = sua_them(con, now, task_id, yeu_cau, from_ui=from_ui, actor=_actor(data))
                con.commit()
                return st_code, res, "json"
            if action == "skip_notice":
                if not from_ui:
                    raise TaskError(cau("tasks_api.chi_thao_tac_tu_giao_dien"), 403)
                stamp = _stamp()
                con.execute("UPDATE tasks SET system_notice='', updated_at=? WHERE id=?", (stamp, task_id))
                _event(con, now, task_id, "Chủ sở hữu", van("tasks_api.bo_qua_ra_soat"), van("tasks_api.owner_da_bo_qua_luu_y"))
                con.commit()
                task = _row(_get(con, task_id))
                _attach_closed_by(con, [task])
                _attach_ownership(con, [task])
                return 200, {"task": task}, "json"
            if action == "retry_review":
                if not from_ui:
                    raise TaskError(cau("tasks_api.chi_thao_tac_tu_giao_dien"), 403)
                stamp = _stamp()
                con.execute("UPDATE tasks SET status='dang_lam', system_notice='', question='', updated_at=? WHERE id=?", (stamp, task_id))
                last_run_id = 0
                try:
                    has_runs = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='agent_runs'").fetchone()
                    if has_runs:
                        last_run = con.execute("SELECT MAX(id) FROM agent_runs WHERE task_id=?", (task_id,)).fetchone()
                        last_run_id = last_run[0] if (last_run and last_run[0] is not None) else 0
                except Exception:
                    last_run_id = 0
                detail_msg = (van("tasks_api.yeu_cau_thu_lai_ra_soat_2") % last_run_id) if last_run_id else van("tasks_api.yeu_cau_thu_lai_ra_soat")
                _event(con, now, task_id, "Chủ sở hữu", van("tasks_api.thu_lai_ra_soat"), detail_msg)
                con.commit()
                task = _row(_get(con, task_id))
                _attach_closed_by(con, [task])
                _attach_ownership(con, [task])
                return 200, {"task": task}, "json"
            if action in ("claim", "handoff", "step", "note"):
                _guard_live(_get(con, task_id))
            if action == "claim" and _ai_members is not None:          # AI thêm mới phải qua bài kiểm tra nhập đội mới nhận việc thật
                try:
                    _ai_members.entry_gate(con, (data or {}).get("actor"), task_id)
                except _ai_members.MemberError as exc:
                    raise TaskError(str(exc), exc.status)
            if action == "handoff" and not from_ui and str((data or {}).get("status") or "").strip() == "xong":
                raise TaskError(XONG_CHI_OWNER, 403)
            _nhac_doi_buoc = _canh_bao_doi_buoc(con, task_id, _actor(data)) if action in ("step", "note", "handoff") else ""
            handlers = {"claim": claim, "handoff": handoff, "step": set_step, "note": note}
            if action not in handlers:
                raise TaskError("Not found", 404)
            old_status = _row(_get(con, task_id))["status"] if action in ("claim", "handoff") else None
            result = handlers[action](con, now, task_id, data)
            client.record(con, action)
            _tick_lech_thu_tu = _canh_bao_tick_lech(con, now, task_id, result, data) if action == "step" else ""
            if action in ("claim", "handoff"):
                _alog(activity, con, "task_claimed" if action == "claim" else "task_handoff", result, data, van("tasks_api.cot") + str(result.get("status_label") or result.get("status", "")))
            con.commit()
            if client.grant and action == "handoff":
                client.grant["state"] = "finished"
            payload = {"task": result}
            if action == "claim" and not from_ui:
                _nhac_bg = _nhac_the_cho_ban_giao(con, _actor(data), task_id)
                if _nhac_bg:
                    payload["reminder"] = _nhac_bg
            if action == "handoff" and result["status"] == "cho_duyet" and not from_ui:
                cb = _git_handoff_warning(con, now, task_id, (data or {}).get("files_changed"))
                if cb:
                    payload["canh_bao"] = cb
            if action == "step" and result["steps_all_done"] and result["status"] != "xong":
                payload["reminder"] = (van("tasks_api.da_tick_het_cac_buoc_neu"))
            if action == "step" and _tick_lech_thu_tu:
                payload["canh_bao"] = _tick_lech_thu_tu
            if _nhac_doi_buoc:
                payload["canh_bao"] = (payload["canh_bao"] + "\n" if payload.get("canh_bao") else "") + _nhac_doi_buoc
            if (data or {}).get("gon") and not from_ui and action in ("claim", "step", "handoff", "note"):     # AI xin bản ngắn, đỡ tốn ngữ cảnh; lỗi vẫn trả đủ
                gon = {"ok": True, "revision": result["revision"], "ma": result.get("code"), "trang_thai": result.get("status"), "buoc": "%s/%s" % (result.get("steps_done"), result.get("steps_total"))}
                for k in ("canh_bao", "reminder"):
                    if payload.get(k):
                        gon[k] = payload[k]
                if result.get("system_notice"):
                    gon["luu_y"] = result["system_notice"]
                return 200, gon, "json"
            return 200, payload, "json"
        if method == "PUT":
            if task_id is None or action:
                raise TaskError("Not found", 404)
            _guard_live(_get(con, task_id))
            before = _row(_get(con, task_id))
            result = update(con, now, task_id, data, from_ui=from_ui)
            _attach_ownership(con, [result])
            _log_update(activity, con, before, result, data)
            con.commit()
            return 200, {"task": result}, "json"
        return 405, {"error": "Method not allowed"}, "json"
    except TaskError as exc:
        con.rollback()
        return exc.status, {"error": exc.message}, "json"
    except ValueError as exc:
        con.rollback()
        return 400, {"error": str(exc)}, "json"
    finally:
        con.close()
