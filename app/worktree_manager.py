#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quản lý bản làm việc riêng (git worktree) cho AI chạy tự động (Bước D - ).

- Mỗi thẻ chạy trong bản làm việc riêng: /example/s-core-lite/ai-runs/<id dự án>/<mã thẻ>
 (hoặc /example/s-core-lite/ai-runs/<mã thẻ> cho S Core).
- Nhánh git tương ứng: ai/<mã thẻ>
- An toàn nghiêm ngặt ( rà soát):
 + Mã thẻ kiểm tra chặt chẽ (^CV-[0-9]+$), không cho path traversal.
 + Chặn hoàn toàn tệp liên kết mềm (symlink, mode 120000) và submodule (mode 160000).
 + Quét bí mật fail-close (lỗi công cụ quét thì từ chối gộp ngay).
 + Quét bí mật trên TOÀN BỘ lịch sử commit của nhánh (git log -p HEAD..branch).
 + Gộp bằng git merge --squash để chỉ 1 commit duy nhất lọt vào lịch sử bản chính.
 + Nhận diện tệp lõi an toàn để cảnh báo đỏ và yêu cầu xác nhận lần hai.
 + Chặn tệp > 5 MB, chặn đường dẫn cấm (data/, Backups, .git, .env, khóa, plist).
 + Chỉ cho phép sửa trong: Rules, Skills, Guides, Knowledge, Tasks, projects/md, app.
 + Kiểm tra bản chính sạch (không có thay đổi dở của các tệp sắp gộp).
 + Sao lưu các tệp bản chính sắp đổi vào backup-before-editing/<tên việc>-<ngày giờ>/.
 + Báo xung đột rõ ràng, tự abort merge, không tự ý giải quyết.
"""

import os
import re
import sys
import shutil
import pathlib
import datetime
import subprocess
import tempfile
import lite_file_lock as fcntl
from thong_bao import cau, van

S_CORE_LITE_DIR = pathlib.Path(__file__).resolve().parent


def repo_goc(repo_path=None):
    return pathlib.Path(repo_path or os.environ.get("S_CORE_LITE_WORKSPACE_ROOT") or S_CORE_LITE_DIR.parent)


def thu_muc_chay_goc(chay_dir=None):
    return pathlib.Path(chay_dir or os.environ.get("S_CORE_LITE_WORKTREE_DIR") or (S_CORE_LITE_DIR.parent / "ai-runs"))


ALLOWED_PREFIXES = (
    "rules/",
    "skills/",
    "guides/",
    "knowledge/",
    "tasks/",
    "projects/md/",
    f"{S_CORE_LITE_DIR.name}/",
)

FORBIDDEN_PATTERNS = (
    "data/",
    "backups/",
    ".git",
    ".env",
    "keychain.json",
)

CORE_SAFETY_FILES = (
    "worktree_manager.py",
    "agent_runner.py",
    "ai_members.py",
    "ai_registry.json",
    "tasks_api.py",
    "thong_bao.py",   # câu chữ của thông báo an toàn nằm ở đây, Đội AI không tự sửa
    "AGENTS.md",
)

CORE_SAFETY_PREFIXES = (
    "rules/",
)

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
CV_PATTERN = re.compile(r"^CV-[0-9]+$")


class WorktreeError(Exception):
    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.details = details or {}

    def to_dict(self):
        return {"error": self.message, "status": self.status, "details": self.details}


def _chay_git(args, cwd, timeout=30, env=None):
    """Chạy lệnh git an toàn, trả về subprocess.CompletedProcess."""
    try:
        return subprocess.run(
            ["git", "-c", "core.quotepath=false"] + list(args),
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=env
        )
    except Exception as e:
        raise WorktreeError(cau("worktree_manager.loi_thuc_thi_lenh_git") % str(e), 500)


def ma_the_chuan(task_code):
    """Chuẩn hóa và kiểm tra mã thẻ: chỉ nhận CV-<số> hoặc số nguyên dương (Điểm 4)."""
    s = str(task_code or "").strip()
    if s.isdigit():
        return "CV-%s" % s
    s_upper = s.upper()
    if CV_PATTERN.match(s_upper):
        return s_upper
    raise WorktreeError(cau("worktree_manager.ma_the_khong_hop_le_phai_co") % task_code, 400)


def ten_nhanh(task_code):
    """Tên nhánh worktree: 'ai/'."""
    return "ai/%s" % ma_the_chuan(task_code)


def thu_muc_worktree(task_code, chay_dir=None, project_id=None):
    """Đường dẫn thư mục worktree cho thẻ, bảo đảm không path traversal ra ngoài (Điểm 4)."""
    code = ma_the_chuan(task_code)
    root = thu_muc_chay_goc(chay_dir).resolve()
    if project_id and str(project_id).strip().lower() not in ("s-core", "none", ""):
        pid = re.sub(r"[^\w\-_]+", "-", str(project_id).strip().lower()).strip("-")
        target = (root / pid / code).resolve()
    else:
        target = (root / code).resolve()
        # Nếu thư mục root/code chưa có, tìm xem có ở root/*/code không
        if not target.exists() and root.exists():
            for sub in root.glob("*/" + code):
                if sub.is_dir() and (sub / ".git").exists():
                    target = sub.resolve()
                    break
    try:
        rel = target.relative_to(root)
        if str(rel) in ("", "."):
            raise ValueError()
    except (ValueError, Exception):
        raise WorktreeError(cau("worktree_manager.duong_dan_ban_lam_viec_nam_ngoai") % target, 400)
    return target


def _touches_core_safety(path_str):
    """Kiểm tra tệp có thuộc nhóm tệp lõi an toàn không (Điểm 6)."""
    p = path_str.replace("\\", "/").lstrip("/")
    for cf in CORE_SAFETY_FILES:
        if p == cf or p.endswith("/" + cf):
            return True
    for cp in CORE_SAFETY_PREFIXES:
        if p.startswith(cp):
            return True
    return False


def trang_thai_ban_lam_viec(task_code, repo_path=None, chay_dir=None, project_id=None):
    """Kiểm tra trạng thái bản làm việc của thẻ."""
    repo = repo_goc(repo_path)
    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    branch = ten_nhanh(code)

    exists_dir = wt_dir.exists() and (wt_dir / ".git").exists()

    # Kiểm tra nhánh có trong repo không
    r_br = _chay_git(["branch", "--list", branch], cwd=repo)
    branch_exists = bool(r_br.stdout.strip())

    commits_ahead = 0
    if branch_exists:
        r_rev = _chay_git(["rev-list", "--count", "HEAD..%s" % branch], cwd=repo)
        if r_rev.returncode == 0 and r_rev.stdout.strip().isdigit():
            commits_ahead = int(r_rev.stdout.strip())

    return {
        "task_code": code,
        "branch": branch,
        "worktree_path": str(wt_dir),
        "exists": exists_dir,
        "branch_exists": branch_exists,
        "commits_ahead": commits_ahead
    }


def don_ban_lam_viec(task_code, repo_path=None, chay_dir=None, xoa_nhanh=True, project_id=None):
    """Dọn dẹp bản làm việc: xóa worktree và xóa nhánh git nếu yêu cầu."""
    repo = repo_goc(repo_path)
    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    branch = ten_nhanh(code)

    # 1. Tháo worktree bằng git
    if wt_dir.exists():
        _chay_git(["worktree", "remove", "--force", str(wt_dir)], cwd=repo)
        if wt_dir.exists():
            shutil.rmtree(str(wt_dir), ignore_errors=True)

    _chay_git(["worktree", "prune"], cwd=repo)

    # 2. Xóa nhánh git nếu yêu cầu
    if xoa_nhanh:
        _chay_git(["branch", "-D", branch], cwd=repo)

    return {"ok": True, "task_code": code}


def tao_ban_lam_viec(task_code, repo_path=None, chay_dir=None, force=False, project_id=None):
    """Tạo bản làm việc riêng cho thẻ bằng git worktree add."""
    if not repo_path and project_id:
        try:
            import projects_registry
            pr = projects_registry.get_project(project_id)
            if pr and pr.get("duong_dan"):
                repo_path = pr.get("duong_dan")
        except Exception:
            pass

    repo = repo_goc(repo_path)
    if not (repo / ".git").exists():
        raise WorktreeError(cau("worktree_manager.thu_muc_goc_khong_phai_la_kho") % repo, 500)

    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    branch = ten_nhanh(code)

    st = trang_thai_ban_lam_viec(code, repo_path=repo, chay_dir=chay_dir, project_id=project_id)
    if st["exists"] and not force:
        return {
            "ok": True,
            "created": False,
            "worktree_path": str(wt_dir),
            "branch": branch,
            "message": van("worktree_manager.ban_lam_viec_da_ton_tai")
        }

    # Nếu thư mục hoặc nhánh cũ còn sót lại mà force=True, dọn trước
    if st["exists"] or st["branch_exists"] or wt_dir.exists():
        don_ban_lam_viec(code, repo_path=repo, chay_dir=chay_dir, xoa_nhanh=True, project_id=project_id)

    # Đảm bảo thư mục cha tồn tại
    wt_dir.parent.mkdir(parents=True, exist_ok=True)

    # Tạo worktree mới từ HEAD
    cmd = ["worktree", "add", "-b", branch, str(wt_dir), "HEAD"]
    r = _chay_git(cmd, cwd=repo)
    if r.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_tao_ban_lam_viec_git") % r.stderr.strip(), 500)

    return {
        "ok": True,
        "created": True,
        "worktree_path": str(wt_dir),
        "branch": branch,
        "message": van("worktree_manager.da_tao_ban_lam_viec_rieng")
    }


def lay_thay_doi(task_code, repo_path=None, chay_dir=None, project_id=None):
    """Lấy danh sách các tệp thay đổi và nội dung diff giữa HEAD bản chính và bản làm việc.
    Fail-close: nếu lệnh git diff thất bại thì ném lỗi (Điểm 3b). Nhận diện tệp lõi an toàn (Điểm 6)."""
    if not repo_path and project_id:
        try:
            import projects_registry
            pr = projects_registry.get_project(project_id)
            if pr and pr.get("duong_dan"):
                repo_path = pr.get("duong_dan")
        except Exception:
            pass

    repo = repo_goc(repo_path)
    code = ma_the_chuan(task_code)
    branch = ten_nhanh(code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)

    # Lấy diff giữa merge-base của HEAD và nhánh worktree (3 chấm: HEAD...branch)
    r_files = _chay_git(["diff", "--name-status", "--no-renames", "-z", "HEAD...%s" % branch], cwd=repo)
    if r_files.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_lay_danh_sach_thay_doi") % r_files.stderr.strip(), 500)
    parts = r_files.stdout.rstrip("\0").split("\0") if r_files.stdout else []
    files = [{"status": parts[i], "path": parts[i + 1]} for i in range(0, len(parts), 2)]
    core_safety = [f["path"] for f in files if _touches_core_safety(f["path"])]

    r_diff = _chay_git(["diff", "HEAD...%s" % branch], cwd=repo)
    if r_diff.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_lay_diff_chi_tiet_tu") % r_diff.stderr.strip(), 500)
    diff_text = r_diff.stdout

    r_stat = _chay_git(["diff", "--shortstat", "HEAD...%s" % branch], cwd=repo)
    stat_line = r_stat.stdout.strip() if r_stat.returncode == 0 else ""

    return {
        "task_code": code,
        "branch": branch,
        "files": files,
        "diff_text": diff_text,
        "stat_line": stat_line,
        "total_files": len(files),
        "touches_core_safety": bool(core_safety),
        "core_safety_files": core_safety
    }


def _kiem_tra_duong_dan_hop_le(rel_path, allowed_prefixes=None, forbidden_patterns=None):
    """Kiểm tra một tệp có nằm trong vùng cho phép sửa và không dính vùng cấm."""
    p_norm = rel_path.replace("\\", "/")
    fb_list = forbidden_patterns if forbidden_patterns is not None else FORBIDDEN_PATTERNS
    al_list = allowed_prefixes if allowed_prefixes is not None else ALLOWED_PREFIXES

    # Chặn đường dẫn cấm
    for fb in fb_list:
        if p_norm == fb or p_norm.startswith(fb) or ("/" + fb) in p_norm:
            return False, van("worktree_manager.nam_trong_duong_dan_cam_hoac") % fb

    # Nếu al_list có "" hoặc rỗng, mặc định cho phép mọi tệp không dính vùng cấm
    if not al_list or "" in al_list:
        return True, van("worktree_manager.hop_le")

    # Cho phép nếu nằm trong vùng được phép
    for al in al_list:
        if p_norm.startswith(al):
            return True, van("worktree_manager.hop_le")

    return False, van("worktree_manager.khong_nam_trong_cac_thu_muc") % ", ".join(al_list)


def kiem_tra_an_toan_gop(task_code, repo_path=None, chay_dir=None, project_id=None, allowed_prefixes=None, forbidden_patterns=None):
    """Kiểm tra an toàn toàn diện trước khi gộp bản làm việc vào bản chính:
    1. Chặn symlink (chế độ 120000, os.path.islink) và submodule (chế độ 160000) (Điểm 1).
    2. Chặn đường dẫn cấm, tệp > 5 MB.
    3. Quét bí mật fail-close (Điểm 3a).
    4. Quét bí mật trên TOÀN BỘ lịch sử commit của nhánh (Điểm 2b).
    5. Kiểm tra bản chính sạch.
    6. Nhận diện tệp lõi an toàn (Điểm 6)."""
    if project_id and (allowed_prefixes is None or not repo_path):
        try:
            import projects_registry
            pr = projects_registry.get_project(project_id)
            if pr:
                if not repo_path and pr.get("duong_dan"):
                    repo_path = pr.get("duong_dan")
                if allowed_prefixes is None:
                    allowed_prefixes = pr.get("vung_cho_phep")
                if forbidden_patterns is None:
                    forbidden_patterns = pr.get("vung_cam")
        except Exception:
            pass

    repo = repo_goc(repo_path)
    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    branch = ten_nhanh(code)

    if not wt_dir.exists():
        raise WorktreeError(cau("worktree_manager.ban_lam_viec_khong_ton_tai") % wt_dir, 404)

    changes = lay_thay_doi(code, repo_path=repo, chay_dir=chay_dir, project_id=project_id)
    files = changes["files"]
    if not files:
        return {
            "ok": True,
            "files": [],
            "total_files": 0,
            "message": van("worktree_manager.khong_co_thay_doi_nao_de"),
            "touches_core_safety": False,
            "core_safety_files": []
        }

    # 1. Kiểm tra từng tệp bằng git diff --raw HEAD...branch (chặn symlink 120000, submodule 160000)
    r_raw = _chay_git(["diff", "--raw", "HEAD...%s" % branch], cwd=repo)
    if r_raw.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_kieu_tep_git") % r_raw.stderr.strip(), 500)

    for line in r_raw.stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith(":"):
            continue
        # Format: :old_mode new_mode old_sha new_sha status\tpath (hoặc status path)
        parts = line.split(maxsplit=4)
        if len(parts) >= 5:
            new_mode = parts[1]
            status_path = parts[4].split("\t", 1)
            raw_path = status_path[-1] if len(status_path) > 1 else status_path[0]
            # 120000 = symlink
            if new_mode == "120000":
                raise WorktreeError(cau("worktree_manager.phat_hien_tep_lien_ket_mem_symlink_2") % raw_path, 400, {"file": raw_path, "mode": new_mode})
            # 160000 = submodule
            if new_mode == "160000":
                raise WorktreeError(cau("worktree_manager.phat_hien_submodule_gitlink_khong_duoc_phep") % raw_path, 400, {"file": raw_path, "mode": new_mode})
            # Chế độ hợp lệ trong git: 100644, 100755, hoặc 000000 (xóa tệp)
            if not new_mode.startswith("100") and new_mode != "000000":
                raise WorktreeError(cau("worktree_manager.phat_hien_tep_co_kieu_dac_biet") % (raw_path, new_mode), 400, {"file": raw_path, "mode": new_mode})

    # 2. Kiểm tra trên đĩa trong worktree: symlink, đường dẫn hợp lệ, dung lượng <= 5MB
    for f_info in files:
        rel = f_info["path"]
        hop_le, reason = _kiem_tra_duong_dan_hop_le(rel, allowed_prefixes=allowed_prefixes, forbidden_patterns=forbidden_patterns)
        if not hop_le:
            raise WorktreeError(cau("worktree_manager.tep_khong_duoc_phep_gop") % (rel, reason), 400, {"file": rel})

        full_wt_file = wt_dir / rel
        # Kiểm tra symlink trên đĩa
        if os.path.islink(str(full_wt_file)) or full_wt_file.is_symlink():
            raise WorktreeError(cau("worktree_manager.phat_hien_tep_lien_ket_mem_symlink") % rel, 400, {"file": rel})

        if full_wt_file.exists() and full_wt_file.is_file():
            size = full_wt_file.stat().st_size
            if size > MAX_FILE_BYTES:
                raise WorktreeError(cau("worktree_manager.tep_qua_lon_bytes_5_mb_khong") % (rel, size), 400, {"file": rel, "size": size})

    # 3. Quét bí mật fail-close: không bật tự động gộp trong S Core Lite
    raise WorktreeError(cau("worktree_manager.khong_the_nap_cong_cu_quet_bi"), 500)

    # 3a. Quét bí mật các tệp hiện tại trong worktree
    for f_info in files:
        rel = f_info["path"]
        full_wt_file = wt_dir / rel
        if full_wt_file.exists() and full_wt_file.is_file():
            try:
                hits = quet_func([full_wt_file], base=wt_dir)
                if hits:
                    raise WorktreeError(cau("worktree_manager.phat_hien_chuoi_giong_bi_mat_trong_2") % rel, 400, {"file": rel, "hits": hits})
            except WorktreeError:
                raise
            except Exception as e:
                raise WorktreeError(cau("worktree_manager.loi_trong_qua_trinh_quet_bi_mat") % (rel, str(e)), 500)

    # 3b. Quét bí mật trên TOÀN BỘ lịch sử commit của nhánh (Điểm 2b): git log -p HEAD..branch
    r_hist = _chay_git(["log", "-p", "HEAD..%s" % branch], cwd=repo)
    if r_hist.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_lich_su_commit") % (branch, r_hist.stderr.strip()), 500)

    if r_hist.stdout:
        # Quét từng dòng thêm mới trong diff của mọi commit trong nhánh
        for line in r_hist.stdout.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                raw_added = line[1:]
                hit_names = quet_dong_func(raw_added) if quet_dong_func else []
                if hit_names:
                    raise WorktreeError(cau("worktree_manager.phat_hien_chuoi_giong_bi_mat_trong_3") % (branch, ", ".join(hit_names)), 400, {"branch": branch, "hits": hit_names})

        # Quét bổ sung bằng guard_hits từ ai_members nếu có
        try:
            import ai_members
            extra_hits = ai_members.guard_hits(r_hist.stdout, limit=3)
            if extra_hits:
                raise WorktreeError(cau("worktree_manager.phat_hien_chuoi_giong_bi_mat_trong") % branch, 400, {"branch": branch, "hits": extra_hits})
        except WorktreeError:
            raise
        except Exception:
            pass

    # 4. Kiểm tra bản chính SẠCH (những tệp cần đổi không được có thay đổi dở trong bản chính)
    r_status = _chay_git(["status", "--porcelain"], cwd=repo)
    if r_status.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_trang_thai_git") % r_status.stderr.strip(), 500)

    dirty = _chay_git(["status", "--porcelain", "-z", "--untracked-files=all"], cwd=repo)
    if dirty.returncode:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_trang_thai_git") % dirty.stderr.strip(), 500)
    entries = iter(dirty.stdout.split("\0"))
    uncommitted = set()
    for entry in entries:
        if not entry:
            continue
        uncommitted.add(entry[3:])
        if "R" in entry[:2] or "C" in entry[:2]:
            uncommitted.add(next(entries, ""))
    touch_dirty = [f["path"] for f in files if any(
        f["path"] == p or f["path"].startswith(p + "/") or p.startswith(f["path"] + "/")
        for p in uncommitted)]
    if touch_dirty:
        raise WorktreeError(cau("worktree_manager.ban_chinh_dang_co_thay_doi_do") % ", ".join(touch_dirty), 409, {"dirty_files": touch_dirty})

    return {
        "ok": True,
        "files": files,
        "total_files": len(files),
        "touches_core_safety": changes.get("touches_core_safety", False),
        "core_safety_files": changes.get("core_safety_files", []),
        "message": van("worktree_manager.toan_bo_kiem_tra_an_toan")
    }


def sao_luu_truoc_khi_gop(files_to_touch, repo_path=None, task_code="", prefix="ap-dung", project_id=None):
    """Sao lưu các tệp bản chính sắp bị ghi đè vào backup-before-editing (theo dự án)."""
    repo = repo_goc(repo_path)
    code = ma_the_chuan(task_code)
    time_str = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_name = "%s-%s-%s" % (prefix, code.lower(), time_str)
    if project_id and str(project_id).strip().lower() not in ("s-core", "none", ""):
        pid = re.sub(r"[^\w\-_]+", "-", str(project_id).strip().lower()).strip("-")
        backup_dir = S_CORE_LITE_DIR / "backup-before-editing" / pid / backup_name
    else:
        backup_dir = repo / "backup-before-editing" / backup_name

    backup_dir.mkdir(parents=True, exist_ok=True)
    backed_up = []
    for rel in files_to_touch:
        src = repo / rel
        if src.exists() and src.is_file():
            dst = backup_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            backed_up.append(rel)

    return {"backup_dir": str(backup_dir), "backed_up_count": len(backed_up)}


def gop_ban_lam_viec(task_code, actor="AI", repo_path=None, chay_dir=None, commit_msg="", xac_nhan_tep_an_toan=False, project_id=None):
    """Khóa theo kho và dùng chỉ mục riêng để bảo toàn staged ngoài bản nháp."""
    if not repo_path and project_id:
        import projects_registry
        project = projects_registry.get_project(project_id)
        if project:
            repo_path = project.get("duong_dan")
    repo = repo_goc(repo_path).resolve()
    common = _chay_git(["rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=repo)
    if common.returncode:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_trang_thai_git") % common.stderr.strip(), 500)
    with open(pathlib.Path(common.stdout.strip()) / "scm-apply.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(prefix="scm-apply-index-") as temporary:
            env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(temporary) / "index"))
            result = _chay_git(["read-tree", "HEAD"], cwd=repo, env=env)
            if result.returncode:
                raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_trang_thai_git") % result.stderr.strip(), 500)
            squash_path = _chay_git(["rev-parse", "--git-path", "SQUASH_MSG"], cwd=repo)
            if squash_path.returncode:
                raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_trang_thai_git") % squash_path.stderr.strip(), 500)
            squash_file = repo / squash_path.stdout.strip()
            previous_squash = squash_file.read_bytes() if squash_file.exists() else None
            try:
                return _gop_ban_lam_viec(task_code, actor, repo, chay_dir, commit_msg, xac_nhan_tep_an_toan, project_id, env)
            finally:
                if previous_squash is None:
                    squash_file.unlink(missing_ok=True)
                elif not squash_file.exists() or squash_file.read_bytes() != previous_squash:
                    with tempfile.NamedTemporaryFile(dir=squash_file.parent, delete=False) as saved:
                        saved.write(previous_squash)
                        saved.flush()
                        os.fsync(saved.fileno())
                        saved_path = pathlib.Path(saved.name)
                    try:
                        os.replace(saved_path, squash_file)
                    finally:
                        saved_path.unlink(missing_ok=True)


def _gop_ban_lam_viec(task_code, actor="AI", repo_path=None, chay_dir=None, commit_msg="", xac_nhan_tep_an_toan=False, project_id=None, git_env=None):
    """Gộp các thay đổi từ bản làm việc vào bản chính an toàn bằng merge --squash (Điểm 2a):
    Chỉ đúng 1 commit duy nhất của AI được đưa vào bản chính, các commit trung gian không lọt vào log."""
    if not repo_path and project_id:
        try:
            import projects_registry
            pr = projects_registry.get_project(project_id)
            if pr and pr.get("duong_dan"):
                repo_path = pr.get("duong_dan")
        except Exception:
            pass

    repo = repo_goc(repo_path)
    code = ma_the_chuan(task_code)
    branch = ten_nhanh(code)

    # 1. Kiểm tra an toàn trước
    kt = kiem_tra_an_toan_gop(code, repo_path=repo, chay_dir=chay_dir, project_id=project_id)
    files = kt["files"]
    if not files:
        return {"ok": True, "merged": False, "message": van("worktree_manager.khong_co_tep_nao_de_gop")}

    # Nếu có tệp lõi an toàn mà chưa xác nhận -> từ chối (Điểm 6)
    if kt.get("touches_core_safety") and not xac_nhan_tep_an_toan:
        core_list = ", ".join(kt.get("core_safety_files", []))
        raise WorktreeError(cau("worktree_manager.ban_lam_viec_co_sua_doi_tep") % core_list, 400, {"touches_core_safety": True, "core_safety_files": kt.get("core_safety_files", [])})

    file_paths = [f["path"] for f in files]

    # Tính cả tên đích do bản chính đổi tên, trước khi sửa bất kỳ tệp nào.
    preview = _chay_git(["merge-tree", "--write-tree", "HEAD", branch], cwd=repo)
    if preview.returncode:
        raise WorktreeError(cau("worktree_manager.xung_dot_khi_gop_nhanh_vao_ban") % (branch, preview.stdout + preview.stderr), 409)
    merged_tree = preview.stdout.splitlines()[0]
    actual = _chay_git(["diff", "--name-only", "--no-renames", "-z", "HEAD", merged_tree], cwd=repo)
    if actual.returncode:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_trang_thai_git") % actual.stderr, 500)
    file_paths = [path for path in actual.stdout.split("\0") if path]
    if not file_paths:
        return {"ok": True, "merged": False, "message": van("worktree_manager.khong_co_tep_nao_de_gop")}
    allowed, forbidden = None, None
    if project_id:
        import projects_registry
        project = projects_registry.get_project(project_id)
        if project:
            allowed, forbidden = project.get("vung_cho_phep"), project.get("vung_cam")
    for path in file_paths:
        valid, reason = _kiem_tra_duong_dan_hop_le(path, allowed, forbidden)
        if not valid:
            raise WorktreeError(cau("worktree_manager.tep_khong_duoc_phep_gop") % (path, reason), 400)
    tree_entries = _chay_git(["ls-tree", "-r", "-l", "-z", merged_tree, "--"] + file_paths, cwd=repo)
    if tree_entries.returncode:
        raise WorktreeError(cau("worktree_manager.khong_the_kiem_tra_kieu_tep_git") % tree_entries.stderr.strip(), 500)
    for entry in tree_entries.stdout.split("\0"):
        if not entry:
            continue
        metadata, path = entry.split("\t", 1)
        mode, kind, oid, size = metadata.split()
        if mode not in ("100644", "100755"):
            raise WorktreeError(cau("worktree_manager.phat_hien_tep_co_kieu_dac_biet") % (path, mode), 400)
        if int(size) > MAX_FILE_BYTES:
            raise WorktreeError(cau("worktree_manager.tep_qua_lon_bytes_5_mb_khong") % (path, int(size)), 400)
    actual_core = [path for path in file_paths if _touches_core_safety(path)]
    if actual_core and not xac_nhan_tep_an_toan:
        raise WorktreeError(cau("worktree_manager.ban_lam_viec_co_sua_doi_tep") % ", ".join(actual_core), 400)
    kt["core_safety_files"] = sorted(set(kt.get("core_safety_files", [])) | set(actual_core))
    kt["touches_core_safety"] = bool(kt["core_safety_files"])
    staged = _chay_git(["diff", "--cached", "--quiet", "HEAD", "--"] + file_paths, cwd=repo)
    dirty = _chay_git(["diff", "--quiet", "HEAD", "--"] + file_paths, cwd=repo)
    untracked = _chay_git(["ls-files", "--others", "-z", "--"] + file_paths, cwd=repo)
    if staged.returncode or dirty.returncode or untracked.returncode or untracked.stdout:
        raise WorktreeError(cau("worktree_manager.ban_chinh_dang_co_thay_doi_do") % ", ".join(file_paths), 409)

    for path in file_paths:
        parent = (repo / path).parent
        while parent != repo:
            if os.path.lexists(parent) and (not parent.is_dir() or parent.is_symlink()):
                raise WorktreeError(cau("worktree_manager.ban_chinh_dang_co_thay_doi_do") % path, 409)
            parent = parent.parent

    # 2. Sao lưu các tệp bản chính sắp đổi
    bk = sao_luu_truoc_khi_gop(file_paths, repo_path=repo, task_code=code, project_id=project_id)

    original_head = _chay_git(["rev-parse", "HEAD"], cwd=repo).stdout.strip()
    # Chỉ mục riêng chứa HEAD và bản nháp, staged của người dùng ở chỉ mục thật.
    try:
        r_merge = _chay_git(["merge", "--squash", branch], cwd=repo, env=git_env)
        if r_merge.returncode != 0:
            raise WorktreeError(cau("worktree_manager.xung_dot_khi_gop_nhanh_vao_ban") % (branch, r_merge.stderr.strip()), 409, {"conflict": r_merge.stderr.strip()})
        msg = commit_msg or (van("worktree_manager.ap_dung_thay_doi_tu_tu") % (code, actor))
        author_flag = "%s <%s@s-core.local>" % (actor, actor.lower())
        r_commit = _chay_git(["commit", "--author", author_flag, "-m", msg], cwd=repo, env=git_env)
        if r_commit.returncode != 0:
            raise WorktreeError(cau("worktree_manager.khong_the_commit_thay_doi_sau_khi") % r_commit.stderr.strip(), 500)
    except Exception as exc:
        current_head = _chay_git(["rev-parse", "HEAD"], cwd=repo).stdout.strip()
        if current_head != original_head:
            committed_tree = _chay_git(["rev-parse", "HEAD^{tree}"], cwd=repo)
            parent = _chay_git(["rev-parse", "HEAD^"], cwd=repo)
            if (committed_tree.returncode or parent.returncode
                    or committed_tree.stdout.strip() != merged_tree
                    or parent.stdout.strip() != original_head):
                raise WorktreeError(cau("worktree_manager.khong_the_commit_thay_doi_sau_khi") % str(exc), 500,
                                    {"commit_hash": current_head, "backup_dir": bk["backup_dir"], "needs_verification": True})
            # Commit đã hoàn tất trước lỗi chờ, tiếp tục đồng bộ chỉ mục thật bên dưới.
        else:
            changed = _chay_git(["diff", "--cached", "--name-status", "--no-renames", "-z", "HEAD", "--"] + file_paths, cwd=repo, env=git_env)
            if changed.returncode:
                raise WorktreeError(cau("worktree_manager.khong_the_commit_thay_doi_sau_khi") % changed.stderr.strip(), 500,
                                    {"backup_dir": bk["backup_dir"], "rollback_failed": True})
            entries = changed.stdout.rstrip("\0").split("\0") if changed.stdout else []
            restore_paths, preserved_paths = [], []
            for status, path in zip(entries[::2], entries[1::2]):
                difference = _chay_git(["diff", "--quiet", "--", path], cwd=repo, env=git_env)
                removed_recreated = status == "D" and os.path.lexists(repo / path)
                if difference.returncode or status == "U" or removed_recreated:
                    preserved_paths.append(path)
                else:
                    restore_paths.append(path)
            if restore_paths:
                restored = _chay_git(["restore", "--source=HEAD", "--staged", "--worktree", "--"] + restore_paths, cwd=repo, env=git_env)
                if restored.returncode:
                    raise WorktreeError(cau("worktree_manager.khong_the_commit_thay_doi_sau_khi") % restored.stderr.strip(), 500,
                                        {"backup_dir": bk["backup_dir"], "rollback_failed": True})
            if preserved_paths:
                raise WorktreeError(cau("worktree_manager.khong_the_commit_thay_doi_sau_khi") % str(exc), 500,
                                    {"backup_dir": bk["backup_dir"], "needs_verification": True, "preserved_paths": preserved_paths})
            raise
    staged_now = _chay_git(["diff", "--cached", "--quiet", original_head, "--"] + file_paths, cwd=repo)
    if staged_now.returncode:
        raise WorktreeError(cau("worktree_manager.ban_chinh_dang_co_thay_doi_do") % ", ".join(file_paths), 409,
                            {"commit_hash": _chay_git(["rev-parse", "HEAD"], cwd=repo).stdout.strip(),
                             "backup_dir": bk["backup_dir"], "merged": True, "needs_verification": True})
    updated = _chay_git(["reset", "HEAD", "--"] + file_paths, cwd=repo)
    commit_hash = _chay_git(["rev-parse", "HEAD"], cwd=repo).stdout.strip()
    if updated.returncode:
        raise WorktreeError(cau("worktree_manager.khong_the_commit_thay_doi_sau_khi") % updated.stderr.strip(), 500, {"commit_hash": commit_hash, "backup_dir": bk["backup_dir"], "merged": True})

    # 4. Kiểm tra xem có tệp ứng dụng (.py, .js, .html, .css) bị sửa không (để gợi ý khởi động lại)
    # Với dự án ngoài (không phải s-core), KHÔNG cần khởi động lại S Core Lite
    is_outside_proj = bool(project_id and str(project_id).strip().lower() not in ("s-core", "none", ""))
    can_restart = False if is_outside_proj else any(p.endswith((".py", ".js", ".html", ".css")) for p in file_paths)

    return {
        "ok": True,
        "merged": True,
        "task_code": code,
        "commit_hash": commit_hash,
        "files_merged": file_paths,
        "backup_dir": bk["backup_dir"],
        "need_restart": can_restart,
        "touches_core_safety": kt.get("touches_core_safety", False),
        "core_safety_files": kt.get("core_safety_files", []),
        "message": van("worktree_manager.da_gop_thanh_cong_vao_ban")
    }


def ghi_moc_vong_sua(task_code, vong_sua=1, repo_path=None, chay_dir=None, project_id=None):
    """Ghi mốc commit trên nhánh bản làm việc trước mỗi vòng sửa ( E3).
 Không đụng bản chính."""
    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    if not wt_dir.exists():
        return {"ok": False, "message": van("worktree_manager.ban_lam_viec_khong_ton_tai_2")}
    _chay_git(["add", "-A"], cwd=wt_dir)
    r = _chay_git(["commit", "--allow-empty", "-m", van("worktree_manager.moc_truoc_vong_sua") % (code, vong_sua),
                   "-c", "user.name=AI", "-c", "user.email=ai@s-core.local"], cwd=wt_dir)
    return {"ok": True, "task_code": code, "committed": r.returncode == 0}


def quay_lai_ban_truoc(task_code, repo_path=None, chay_dir=None, project_id=None):
    """Đưa bản làm việc về mốc commit trước đó (HEAD~1) trên nhánh riêng ( E3).
 Không đụng bản chính."""
    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    if not wt_dir.exists():
        raise WorktreeError(cau("worktree_manager.khong_tim_thay_ban_lam_viec_cho") % code, 404)
    r_check = _chay_git(["rev-parse", "--verify", "HEAD~1"], cwd=wt_dir)
    if r_check.returncode != 0:
        raise WorktreeError(cau("worktree_manager.chua_co_moc_commit_truoc_do_de"), 400)
    r_reset = _chay_git(["reset", "--hard", "HEAD~1"], cwd=wt_dir)
    if r_reset.returncode != 0:
        raise WorktreeError(cau("worktree_manager.khong_the_quay_lai_moc_truoc") % r_reset.stderr.strip(), 500)
    _chay_git(["clean", "-fd"], cwd=wt_dir)
    return {"ok": True, "task_code": code, "message": van("worktree_manager.da_quay_lai_ban_truoc_tren")}


def tao_ho_so_hop_cat(temp_dir):
    """Tạo hồ sơ SBPL cho sandbox-exec trên macOS ( Bước F).
 - Cấm mạng: cấm ra ngoài, cho phép loopback nội bộ 127.0.0.1/localhost để máy chủ kiểm thử chạy được.
 - Cấm ghi mọi nơi trừ thư mục tạm.
 - Chỉ đọc bản làm việc và tệp hệ thống.
 """
    return f"""(version 1)
(deny default)
(allow process-exec*)
(allow process-fork)
(allow sysctl-read)
(allow file-read*)
(deny network*)
(allow network-inbound (local ip "localhost:*"))
(allow network-bind (local ip "localhost:*"))
(allow network-outbound (to ip "localhost:*"))
(allow file-write*
    (subpath "/private/tmp")
    (subpath "/tmp")
    (subpath "{temp_dir}")
    (subpath "/private/var/folders")
    (subpath "/var/folders")
    (subpath "/dev")
)
"""


def kiem_tra_hop_cat(task_code, repo_path=None, chay_dir=None, timeout_sec=300, project_id=None, lenh_kiem_tra=None):
    """Cổng kiểm tra khách quan trong hộp cát sandbox-exec ( Bước F Bước H).
 Chạy trước khi rà soát chéo trên bản làm việc riêng.
 - Cấm mạng, cấm ghi ngoài thư mục tạm, hạn thời gian timeout_sec (mặc định 300s).
 - Nếu có lenh_kiem_tra (hoặc từ Sổ đăng ký dự án): chạy đúng lệnh kiểm tra của dự án.
 - Nếu không có lenh_kiem_tra: chạy tests/smoke.py (với mã nguồn) hoặc kiểm tra tài liệu.
 """
    if not repo_path and project_id:
        try:
            import projects_registry
            pr = projects_registry.get_project(project_id)
            if pr and pr.get("duong_dan"):
                repo_path = pr.get("duong_dan")
                if lenh_kiem_tra is None:
                    lenh_kiem_tra = pr.get("lenh_kiem_tra")
        except Exception:
            pass

    code = ma_the_chuan(task_code)
    wt_dir = thu_muc_worktree(code, chay_dir, project_id=project_id)
    if not wt_dir.exists():
        return {
            "ok": False,
            "sandbox_available": False,
            "passed": 0,
            "failed": 1,
            "summary": van("worktree_manager.khong_tim_thay_ban_lam_viec") % code,
            "last_lines": [van("worktree_manager.ban_lam_viec_khong_ton_tai_2")],
            "full_output": ""
        }

    # 1. Kiểm tra sandbox-exec
    sb_bin = shutil.which("sandbox-exec")
    if not sb_bin or not os.path.isfile(sb_bin) or not os.access(sb_bin, os.X_OK):
        return {
            "ok": False,
            "sandbox_available": False,
            "passed": 0,
            "failed": 1,
            "summary": van("worktree_manager.chua_kiem_tra_khach_quan_khong"),
            "last_lines": [van("worktree_manager.khong_co_sandbox_exec_tren_he")],
            "full_output": ""
        }

    # 2. Kiểm tra danh sách tệp thay đổi
    changes = lay_thay_doi(code, repo_path=repo_path, chay_dir=chay_dir, project_id=project_id)
    file_objs = changes.get("files", [])
    file_paths = [f["path"] for f in file_objs]

    # Kiểm tra nếu chỉ đổi tài liệu (hoặc không đổi tệp mã nào)
    only_docs = not any(
        p.endswith((".py", ".js", ".html", ".css", ".sh")) or p.startswith(f"{S_CORE_LITE_DIR.name}/")
        for p in file_paths
    )

    import tempfile
    temp_run_dir = tempfile.mkdtemp(prefix="awm-sb-run-")
    profile = tao_ho_so_hop_cat(temp_run_dir)

    # Thư mục mã nguồn bên trong worktree (hoặc chính wt_dir nếu flat)
    wt_proj_dir = wt_dir / S_CORE_LITE_DIR.name if (wt_dir / S_CORE_LITE_DIR.name).is_dir() else wt_dir

    try:
        py_bin = sys.executable or "/usr/bin/python3"
        # 2a. Nếu dự án có lenh_kiem_tra riêng
        if lenh_kiem_tra and isinstance(lenh_kiem_tra, list) and len(lenh_kiem_tra) > 0 and not only_docs:
            all_passed = 0
            all_failed = 0
            all_lines = []
            is_all_ok = True
            for cmd_item in lenh_kiem_tra:
                cmd_args = cmd_item.split() if isinstance(cmd_item, str) else list(cmd_item)
                if not cmd_args:
                    continue
                # Thay thế python3 bằng py_bin chuẩn
                if cmd_args[0] in ("python", "python3"):
                    cmd_args[0] = py_bin
                cmd = [sb_bin, "-p", profile] + cmd_args
                r = subprocess.run(cmd, cwd=str(wt_dir), capture_output=True, text=True, timeout=timeout_sec)
                output = r.stdout + ("\n" + r.stderr if r.stderr else "")
                lines = [l for l in output.splitlines() if l.strip()]
                all_lines.extend(lines)
                if r.returncode == 0:
                    all_passed += 1
                else:
                    is_all_ok = False
                    all_failed += 1

            summary = (van("worktree_manager.dat_lenh_kiem_tra_dat") % all_passed) if is_all_ok else (van("worktree_manager.chua_dat_dat_loi") % (all_passed, all_failed))
            return {
                "ok": is_all_ok,
                "sandbox_available": True,
                "passed": all_passed,
                "failed": all_failed,
                "summary": summary,
                "last_lines": all_lines[-20:] if len(all_lines) > 20 else all_lines,
                "full_output": "\n".join(all_lines),
                "only_docs": False
            }

        # 2b. Nếu chỉ đổi tài liệu
        if only_docs:
            check_script = van("worktree_manager.import_sys_os_pathlib_errs_ok", p1=str(wt_dir), file_paths=file_paths)
            cmd = [sb_bin, "-p", profile, py_bin, "-c", check_script]
            r = subprocess.run(cmd, cwd=str(wt_dir), capture_output=True, text=True, timeout=timeout_sec)
        else:
            ktn_script = wt_dir / "tests" / "smoke.py"

            if not ktn_script.exists():
                return {
                    "ok": False,
                    "sandbox_available": True,
                    "passed": 0,
                    "failed": 1,
                    "summary": van("worktree_manager.khong_tim_thay_tools_kiem_tra"),
                    "last_lines": [van("worktree_manager.khong_thay_tep_kiem_tra")],
                    "full_output": ""
                }

            cmd = [sb_bin, "-p", profile, py_bin, "-B", str(ktn_script)]
            r = subprocess.run(cmd, cwd=str(wt_dir), capture_output=True, text=True, timeout=timeout_sec)

        output = r.stdout + ("\n" + r.stderr if r.stderr else "")
        lines = [l for l in output.splitlines() if l.strip()]
        last_20 = lines[-20:] if len(lines) > 20 else lines

        passed_count = sum(1 for l in lines if l.startswith("ĐẠT") or "ĐẠT" in l)
        failed_count = sum(1 for l in lines if l.startswith("LỖI") or "LỖI" in l)

        is_ok = (r.returncode == 0 and failed_count == 0)
        summary = van("worktree_manager.dat_muc_dat_0_loi") % passed_count if is_ok else van("worktree_manager.chua_dat_muc_dat_loi") % (passed_count, max(1, failed_count))

        return {
            "ok": is_ok,
            "sandbox_available": True,
            "passed": passed_count,
            "failed": failed_count,
            "summary": summary,
            "last_lines": last_20,
            "full_output": output,
            "only_docs": only_docs
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "sandbox_available": True,
            "timeout": True,
            "passed": 0,
            "failed": 1,
            "summary": van("worktree_manager.hop_cat_qua_han_thoi_gian") % timeout_sec,
            "last_lines": [van("worktree_manager.qua_han_thoi_gian_giay_trong") % timeout_sec],
            "full_output": ""
        }
    except Exception as exc:
        return {
            "ok": False,
            "sandbox_available": True,
            "passed": 0,
            "failed": 1,
            "summary": van("worktree_manager.loi_khi_chay_trong_hop_cat") % str(exc),
            "last_lines": [str(exc)],
            "full_output": str(exc)
        }
    finally:
        shutil.rmtree(temp_run_dir, ignore_errors=True)


def hoan_tac_sau_ap_dung(task_code, commit_hash=None, repo_path=None, actor="Chủ sở hữu", project_id=None):
    """Hoàn tác thay đổi sau khi Áp dụng bằng git revert ( Bước F Bước H).
 - Kiểm tra commit_hash gộp của thẻ.
 - Kiểm tra tệp bản chính đang sạch (không có thay đổi chưa ghi); nếu bẩn -> từ chối, nêu rõ tệp.
 - Sao lưu trước khi hoàn tác vào backup-before-editing.
 - Thực hiện git revert đúng commit đó.
 - Kiểm tra nếu có tệp mã ứng dụng (.py, .js, .html, .css) bị hoàn tác -> gợi ý nhắc khởi động lại.
 """
    if not repo_path and project_id:
        try:
            import projects_registry
            pr = projects_registry.get_project(project_id)
            if pr and pr.get("duong_dan"):
                repo_path = pr.get("duong_dan")
        except Exception:
            pass

    code = ma_the_chuan(task_code)
    repo = repo_goc(repo_path)

    # 1. Tìm commit_hash nếu chưa có
    if not commit_hash:
        r_log = _chay_git(["log", "-n", "30", "--format=%H %s"], cwd=repo)
        for line in r_log.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(" ", 1)
            h = parts[0]
            subj = parts[1] if len(parts) > 1 else ""
            if subj.startswith(code + ":") or subj.startswith(code + " ") or (" " + code + ":") in subj:
                commit_hash = h
                break

    if not commit_hash:
        raise WorktreeError(cau("worktree_manager.khong_tim_thay_commit_gop_cua_the") % code, 404)

    # 2. Kiểm tra bản chính có sạch không (bỏ qua thư mục sao lưu backup-before-editing)
    r_st = _chay_git(["status", "--porcelain"], cwd=repo)
    dirty = [l for l in r_st.stdout.splitlines() if l.strip() and not l[3:].strip().startswith("backup-before-editing")]
    if dirty:
        dirty_files = [l[3:].strip() for l in dirty]
        raise WorktreeError(cau("worktree_manager.khong_the_hoan_tac_vi_ban_chinh") % ", ".join(dirty_files[:5]), 409, {"dirty_files": dirty_files})

    # 3. Lấy danh sách tệp bị revert và sao lưu trước
    r_show = _chay_git(["show", "--name-only", "--format=", commit_hash], cwd=repo)
    files_to_revert = [l.strip() for l in r_show.stdout.splitlines() if l.strip()]
    bk = sao_luu_truoc_khi_gop(files_to_revert, repo_path=repo, task_code=code, prefix="hoan-tac")

    # 4. Git revert commit
    author_flag = "%s <%s@s-core.local>" % (actor, actor.lower())
    r_rev = _chay_git(["revert", "--no-edit", commit_hash], cwd=repo)
    if r_rev.returncode != 0:
        _chay_git(["revert", "--abort"], cwd=repo)
        raise WorktreeError(cau("worktree_manager.xung_dot_khi_hoan_tac_commit") % (commit_hash[:8], r_rev.stderr.strip()), 409, {"conflict": r_rev.stderr.strip()})

    can_restart = any(f.endswith((".py", ".js", ".html", ".css")) for f in files_to_revert)

    return {
        "ok": True,
        "reverted": True,
        "task_code": code,
        "commit_hash": commit_hash,
        "backup_dir": bk["backup_dir"],
        "files_reverted": files_to_revert,
        "need_restart": can_restart,
        "message": van("worktree_manager.da_hoan_tac_thanh_cong_commit") % commit_hash[:8]
    }


def kiem_tra_suc_khoe_sau_ap_dung(repo_path=None):
    """Kiểm tra sức khỏe sau khi áp dụng (chạy tests/smoke.py nếu có)."""
    repo = repo_goc(repo_path)
    proj_dir = repo / S_CORE_LITE_DIR.name if (repo / S_CORE_LITE_DIR.name).is_dir() else repo
    ktn_script = repo / "tests" / "smoke.py"
    if not ktn_script.exists():
        return {"ok": True, "failed": 0, "passed": 0, "warning": "", "summary": van("worktree_manager.khong_tim_thay_tep_kiem_tra")}

    try:
        py_bin = sys.executable or "/usr/bin/python3"
        r = subprocess.run([py_bin, "-B", str(ktn_script)],
                           cwd=str(repo), capture_output=True, text=True, timeout=180)
        output = r.stdout + ("\n" + r.stderr if r.stderr else "")
        lines = [l for l in output.splitlines() if l.strip()]
        last_line = lines[-1] if lines else ""
        failed = sum(1 for l in lines if l.startswith("LỖI") or "LỖI" in l)
        passed = sum(1 for l in lines if l.startswith("ĐẠT") or "ĐẠT" in l)

        is_ok = (r.returncode == 0 and failed == 0)
        warning = (van("worktree_manager.kiem_tra_sau_gop_co_loi") % failed) if not is_ok else ""
        summary = van("worktree_manager.dat_muc_dat") % passed if is_ok else van("worktree_manager.loi_muc_loi") % failed

        return {
            "ok": is_ok,
            "failed": failed,
            "passed": passed,
            "warning": warning,
            "summary": summary,
            "last_line": last_line
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "failed": 1,
            "passed": 0,
            "warning": van("worktree_manager.kiem_tra_sau_gop_qua_thoi"),
            "summary": van("worktree_manager.qua_thoi_gian_180s"),
            "last_line": van("worktree_manager.het_gio_kiem_tra_sau_gop")
        }
    except Exception as exc:
        msg = str(exc)
        if "timed out" in msg.lower():
            warn_msg = van("worktree_manager.kiem_tra_sau_gop_qua_thoi_2")
        else:
            warn_msg = van("worktree_manager.loi_khi_kiem_tra_sau_gop") % (msg[:120] if len(msg) > 120 else msg)
        return {
            "ok": False,
            "failed": 1,
            "passed": 0,
            "warning": warn_msg,
            "summary": warn_msg,
            "last_line": warn_msg
        }
