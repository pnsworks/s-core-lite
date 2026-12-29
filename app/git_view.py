"""Xem lịch sử git CHỈ ĐỌC cho S Core Lite.

Chỉ chạy các lệnh git đọc (log, show, rev-list, rev-parse, status --porcelain) với đối số cố định, không qua shell.
Đầu vào được kiểm tra chặt; dung lượng và thời gian có giới hạn. Không có thao tác nào làm đổi kho.
Kho: S Core Lite (thư mục cha của app); đổi bằng biến môi trường S_CORE_LITE_GIT_REPO khi thử.
"""
import os
import re
import subprocess
from pathlib import Path
from time import monotonic as _mono
from thong_bao import cau

import shutil
GIT = shutil.which("git") or ""
REPO = Path(os.environ.get("S_CORE_LITE_GIT_REPO") or Path(__file__).resolve().parent.parent).resolve()
DEFAULT_REPO = "S Core"
SKIP_PROJECTS = {"md", "backup-before-editing"}
CACHE_TTL = 30.0
MAX_LOG = 100
MAX_FILES = 400
MAX_DIFF = 120000          # byte một tệp diff
_HASH = re.compile(r"^[0-9a-f]{7,40}$")
_CV = re.compile(r"^CV-\d{1,6}$")
_NGUOI = re.compile(r"^[\w .\-]{1,30}$")
_STATUS = re.compile(r"^[ACDMRTUXB]\d*$")
_REPO_NAME = re.compile(r"^[A-Za-z0-9._\- ]{1,100}$")
_KNOWN_AIS = {"claude", "antigravity", "codex", "chatgpt", "gemini", "deepseek", "cursor", "copilot", "grok", "qwen", "llama"}
_REPOS_CACHE = {"repo": None, "t": -1000.0, "v": []}
_STATS_CACHE = {"repo": None, "t": -1000.0, "v": {}}


class GitViewError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def clear_cache():
    _REPOS_CACHE["t"] = -1000.0
    _STATS_CACHE["t"] = -1000.0


def _resolve_repo(repo=None):
    ws = Path(REPO).resolve()
    r = str(repo or "").strip()
    if not r or r == DEFAULT_REPO:
        return DEFAULT_REPO, ws
    if r.startswith("projects/"):
        r = r[len("projects/"):].strip("/")
    if not r or r in SKIP_PROJECTS or r.startswith((".", "-")) or "/" in r or "\\" in r or ".." in r or "\x00" in r or not _REPO_NAME.match(r):
        raise GitViewError(cau("git_view.ten_kho_khong_hop_le"), 400)
    proj_root = (ws / "projects").resolve()
    if (ws / "projects").is_symlink() or (proj_root / r).is_symlink():
        raise GitViewError(cau("git_view.ten_kho_khong_hop_le"), 400)
    p = (proj_root / r).resolve()
    if p.parent != proj_root or p.is_symlink():
        raise GitViewError(cau("git_view.ten_kho_khong_hop_le"), 400)
    if not (p / ".git").is_dir() or (p / ".git").is_symlink():
        raise GitViewError(cau("git_view.du_an_chua_co_kho_git"), 404)
    return r, p


def repos(force=False):
    """danh sách kho = kho chính (S Core) + mỗi projects/<dự án> có .git; chỉ đọc; nhớ kết quả 30 giây."""
    ws = Path(REPO).resolve()
    t = _mono()
    if not force and _REPOS_CACHE["repo"] == str(ws) and (t - _REPOS_CACHE["t"]) <= CACHE_TTL:
        return list(_REPOS_CACHE["v"])
    out = []
    if (ws / ".git").exists():
        out.append(DEFAULT_REPO)
    proj_dir = ws / "projects"
    if proj_dir.is_dir() and not proj_dir.is_symlink():
        try:
            for d in sorted(proj_dir.iterdir(), key=lambda x: x.name.casefold()):
                if d.name.startswith(".") or d.name in SKIP_PROJECTS or d.is_symlink():
                    continue
                if d.is_dir() and _REPO_NAME.fullmatch(d.name) and not d.name.startswith("-") and ".." not in d.name and (d / ".git").is_dir() and not (d / ".git").is_symlink():
                    out.append(d.name)
        except OSError:
            pass
    _REPOS_CACHE["repo"] = str(ws)
    _REPOS_CACHE["t"] = t
    _REPOS_CACHE["v"] = out
    return list(out)


list_repos = repos


def available(repo=None):
    try:
        _, p = _resolve_repo(repo)
    except GitViewError:
        return False
    return (p / ".git").exists() and os.path.exists(GIT)


def _run(args, timeout=10, cap=3000000, cwd=None):
    target = Path(cwd or REPO).resolve()
    cmd = [GIT, "-C", str(target), "-c", "core.quotepath=false", "-c", "i18n.logOutputEncoding=UTF-8"] + list(args)
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise GitViewError(cau("git_view.doc_lich_su_qua_lau_thu_lai"), 504)
    raw = r.stdout
    return r.returncode, raw[:cap].decode("utf-8", "replace"), len(raw) > cap


def _hash(h):
    h = str(h or "").strip().lower()
    if not _HASH.match(h):
        raise GitViewError(cau("git_view.ma_lan_ghi_khong_hop_le"), 400)
    return h


def _path(p):
    p = str(p or "")
    parts = p.replace("\\", "/").split("/")
    if not p or len(p) > 300 or "\x00" in p or p.startswith(("/", "-")) or ".." in parts:
        raise GitViewError(cau("git_view.duong_dan_tep_khong_hop_le"), 400)
    return p


def _clean(text, limit):
    t = "".join(" " if (c < " " or c == "\x7f") else c for c in str(text or ""))
    return " ".join(t.split())[:limit]


def _parse_status(lines):
    files = []
    for l in lines:
        bits = l.split("\t")
        if len(bits) >= 2 and _STATUS.match(bits[0]):
            files.append({"status": bits[0][0], "path": bits[-1]})
    return files


def _later_iso(a, b):
    if not a:
        return b or ""
    if not b:
        return a
    return a if str(a) >= str(b) else b


def author_stats(force=False):
    """{tên người ghi: (số lần ghi, lần ghi cuối)} cộng từ mọi kho, nhớ 30 giây."""
    ws = Path(REPO).resolve()
    t = _mono()
    if not force and _STATS_CACHE["repo"] == str(ws) and (t - _STATS_CACHE["t"]) <= CACHE_TTL:
        return dict(_STATS_CACHE["v"])
    if not os.path.exists(GIT):
        return {}
    stats = {}
    all_repos = repos(force=force)
    for rname in all_repos:
        try:
            _, p = _resolve_repo(rname)
        except GitViewError:
            continue
        if not (p / ".git").is_dir() or (p / ".git").is_symlink():
            continue
        if rname == DEFAULT_REPO:
            rc, out, _ = _run(["log", "--format=%an%x1f%aI"], cap=2000000, cwd=p)
            if rc != 0:
                continue
            for l in out.splitlines():
                n, _, d = l.partition("\x1f")
                if n:
                    c, last = stats.get(n, (0, ""))
                    stats[n] = (c + 1, _later_iso(last, d))
        else:
            rc, out, _ = _run(["log", "--format=%an%x1f%aI%x1f%ae%x1f%(trailers:key=AI,valueonly=true,separator=|)"], cap=2000000, cwd=p)
            if rc != 0:
                continue
            for l in out.splitlines():
                parts = l.split("\x1f")
                if len(parts) < 2:
                    continue
                an = parts[0].strip()
                d = parts[1].strip()
                ae = (parts[2] if len(parts) > 2 else "").strip().lower()
                tr = (parts[3] if len(parts) > 3 else "").split("|")[0].strip()
                who = tr if tr else (an if (ae.endswith("@s-core.local") or an.casefold() in _KNOWN_AIS) else "")
                if who:
                    c, last = stats.get(who, (0, ""))
                    stats[who] = (c + 1, _later_iso(last, d))
    _STATS_CACHE["repo"] = str(ws)
    _STATS_CACHE["t"] = t
    _STATS_CACHE["v"] = stats
    return dict(stats)


def info(repo=None):
    name, p = _resolve_repo(repo)
    if not ((p / ".git").exists() and os.path.exists(GIT)):
        return {"available": False}
    rc, out, _ = _run(["rev-list", "--count", "HEAD"], cwd=p)
    total = int(out.strip() or 0) if rc == 0 and out.strip().isdigit() else 0
    rc, head, _ = _run(["rev-parse", "--short", "HEAD"], cwd=p)
    rc2, st, _ = _run(["status", "--porcelain", "--untracked-files=all"], cwd=p)
    pending = len([x for x in st.splitlines() if x.strip()]) if rc2 == 0 else 0
    return {"available": True, "repo": name, "repos": repos(), "total": total, "head": head.strip() if rc == 0 else "", "pending": pending}


def pending(repo=None):
    """Tệp đang có thay đổi CHƯA GHI (AI nào đó có thể đang sửa dở)."""
    _, p = _resolve_repo(repo)
    if not ((p / ".git").exists() and os.path.exists(GIT)):
        raise GitViewError(cau("git_view.chua_co_kho_git"), 404)
    rc, st, _ = _run(["status", "--porcelain", "--untracked-files=all"], cwd=p)
    if rc != 0:
        raise GitViewError(cau("git_view.khong_doc_duoc_trang_thai_kho"), 500)
    out = []
    for l in st.splitlines():
        if len(l) > 3:
            code, path = l[:2].strip() or "?", l[3:].strip().strip('"')
            if " -> " in path:
                path = path.split(" -> ")[-1]
            out.append({"status": code[0] if code != "??" else "?", "path": path})
    return out[:MAX_FILES]


class CommitList(list):
    """Danh sách commit kế thừa list để tương thích ngược, kèm metadata phân trang."""
    total = 0
    limit = 50
    offset = 0

    def __init__(self, items=(), total=0, limit=50, offset=0):
        super().__init__(items)
        self.total = int(total)
        self.limit = int(limit)
        self.offset = int(offset)


def log(cv="", author="", q="", limit=40, skip=0, offset=None, repo=None):
    _, p_repo = _resolve_repo(repo)
    if not ((p_repo / ".git").exists() and os.path.exists(GIT)):
        raise GitViewError(cau("git_view.chua_co_kho_git"), 404)
    if offset is not None:
        skip = offset
    try:
        limit = max(1, min(int(limit or 40), MAX_LOG))
    except (TypeError, ValueError):
        raise GitViewError(cau("git_view.gioi_han_khong_hop_le"), 400)
    try:
        skip = max(0, int(skip or 0))
    except (TypeError, ValueError):
        raise GitViewError(cau("git_view.so_bo_qua_khong_hop_le"), 400)
    cv, author, q = str(cv or "").strip().upper(), str(author or "").strip(), _clean(q, 60)
    if cv and not _CV.match(cv):
        raise GitViewError(cau("git_view.ma_cv_khong_hop_le_vi_du"), 400)
    if author and not _NGUOI.match(author):
        raise GitViewError(cau("git_view.ten_ai_khong_hop_le"), 400)

    # 1. Khi KHÔNG CÓ q: dùng rev-list --count để đếm tức thì, log --skip để lấy đúng trang
    if not q:
        args_c = ["rev-list", "--count"]
        if cv:
            args_c += ["-E", "--grep=(^|[^0-9])" + cv + "([^0-9]|$)"]
        if author:
            args_c += ["-i", "--author=" + re.escape(author)]
        args_c.append("HEAD")
        rc_c, out_c, _ = _run(args_c, cwd=p_repo)
        total = int(out_c.strip()) if rc_c == 0 and out_c.strip().isdigit() else 0

        if skip >= total:
            return CommitList([], total=total, limit=limit, offset=skip)

        args = ["log", "-n", str(limit), "--skip=" + str(skip), "--no-color", "--name-status", "--format=%x1e%H%x1f%h%x1f%an%x1f%aI%x1f%s"]
        if cv:
            args += ["-E", "--grep=(^|[^0-9])" + cv + "([^0-9]|$)"]
        if author:
            args += ["-i", "--author=" + re.escape(author)]
        rc, out, _ = _run(args, cwd=p_repo)
        if rc != 0:
            raise GitViewError(cau("git_view.khong_doc_duoc_lich_su"), 500)
        items = []
        for rec in out.split("\x1e"):
            if not rec.strip():
                continue
            head, _, rest = rec.strip("\n").partition("\n")
            p = head.split("\x1f")
            if len(p) < 5:
                continue
            files = _parse_status(rest.splitlines())
            m = re.search(r"CV-\d+", p[4])
            it = {"hash": p[0], "short": p[1], "author": p[2], "at": p[3], "subject": p[4], "cv": m.group(0) if m else "",
                  "file_count": len(files), "files": files[:8]}
            items.append(it)
        return CommitList(items[:limit], total=total, limit=limit, offset=skip)

    # 2. Khi CÓ q: q có thể khớp cả tiêu đề lẫn tên tệp thay đổi; lấy và lọc toàn bộ để đếm chuẩn
    args = ["log", "--no-color", "--name-status", "--format=%x1e%H%x1f%h%x1f%an%x1f%aI%x1f%s"]
    if cv:
        args += ["-E", "--grep=(^|[^0-9])" + cv + "([^0-9]|$)"]
    if author:
        args += ["-i", "--author=" + re.escape(author)]
    rc, out, _ = _run(args, cwd=p_repo)
    if rc != 0:
        raise GitViewError(cau("git_view.khong_doc_duoc_lich_su"), 500)
    all_matched = []
    for rec in out.split("\x1e"):
        if not rec.strip():
            continue
        head, _, rest = rec.strip("\n").partition("\n")
        p = head.split("\x1f")
        if len(p) < 5:
            continue
        files = _parse_status(rest.splitlines())
        m = re.search(r"CV-\d+", p[4])
        it = {"hash": p[0], "short": p[1], "author": p[2], "at": p[3], "subject": p[4], "cv": m.group(0) if m else "",
              "file_count": len(files), "files": files[:8]}
        if q.lower() not in (p[4] + " " + " ".join(f["path"] for f in files)).lower():
            continue
        all_matched.append(it)
    total = len(all_matched)
    paged = all_matched[skip:skip + limit]
    return CommitList(paged, total=total, limit=limit, offset=skip)


def commit(h, repo=None):
    _, p_repo = _resolve_repo(repo)
    if not ((p_repo / ".git").exists() and os.path.exists(GIT)):
        raise GitViewError(cau("git_view.chua_co_kho_git"), 404)
    h = _hash(h)
    rc, out, _ = _run(["show", "--no-color", "--name-status", "--format=%H%x1f%h%x1f%an%x1f%aI%x1f%s%x1f%b%x1e", h], cwd=p_repo)
    if rc != 0:
        raise GitViewError(cau("git_view.khong_thay_lan_ghi_nay"), 404)
    head, _, rest = out.partition("\x1e")
    p = head.split("\x1f")
    if len(p) < 6:
        raise GitViewError(cau("git_view.khong_doc_duoc_lan_ghi_nay"), 500)
    files = _parse_status(rest.splitlines())
    rc2, num, _ = _run(["show", "--no-color", "--numstat", "--format=", h], cwd=p_repo)
    stats = {}
    if rc2 == 0:
        for l in num.splitlines():
            b = l.split("\t", 2)
            if len(b) == 3:
                stats[b[2]] = (b[0], b[1])
    for f in files:
        a, d = stats.get(f["path"], ("0", "0"))
        f["binary"] = a == "-"
        f["add"] = int(a) if a.isdigit() else 0
        f["del"] = int(d) if d.isdigit() else 0
    return {"hash": p[0], "short": p[1], "author": p[2], "at": p[3], "subject": p[4], "body": p[5].strip()[:2000],
            "files": files[:MAX_FILES], "file_count": len(files), "add": sum(f["add"] for f in files), "del": sum(f["del"] for f in files)}


def diff(h, path, repo=None):
    _, p_repo = _resolve_repo(repo)
    if not ((p_repo / ".git").exists() and os.path.exists(GIT)):
        raise GitViewError(cau("git_view.chua_co_kho_git"), 404)
    h, path = _hash(h), _path(path)
    rc, names, _ = _run(["show", "--no-color", "--name-only", "--format=", h], cwd=p_repo)
    if rc != 0:
        raise GitViewError(cau("git_view.khong_thay_lan_ghi_nay"), 404)
    if path not in names.splitlines():
        raise GitViewError(cau("git_view.tep_nay_khong_thuoc_lan_ghi"), 404)
    rc, out, cut = _run(["show", "--no-color", "--format=", "-U3", "--find-renames", h, "--", path], cap=MAX_DIFF * 2, cwd=p_repo)
    if rc != 0:
        raise GitViewError(cau("git_view.khong_doc_duoc_thay_doi_cua_tep"), 500)
    binary = "Binary files" in out[:600] or "GIT binary patch" in out
    i = out.find("\n@@")
    body = "" if binary else (out[i + 1:] if i >= 0 else out)
    truncated = cut or len(body.encode("utf-8")) > MAX_DIFF
    if truncated:
        body = body.encode("utf-8")[:MAX_DIFF].decode("utf-8", "ignore")
    return {"path": path, "diff": body, "binary": binary, "truncated": truncated}
