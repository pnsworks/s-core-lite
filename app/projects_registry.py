#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""projects_registry.py — Sổ đăng ký dự án cho Đội AI ( Bước H).

Quản lý danh sách dự án (kho git riêng):
- S Core là BỘ ĐIỀU PHỐI; Đội AI làm việc trên DỰ ÁN KHÁC (kho git riêng).
- Khai báo dự án trong projects_registry.json.
- Tự động phát hiện các thư mục con trong projects/ có .git (mặc định co_tu_lam: False).
- Cho phép bật/tắt 'co_tu_lam' (Cho Đội AI làm) theo từng dự án.
- Dự án s-core: co_tu_lam MẶC ĐỊNH TẮT và đội không tự sửa tệp lõi.
- Đảm bảo tương thích cả python3 và /usr/bin/python3 (Python 3.9.6+).
"""

import json
import os
import re
import sys
import shutil
import pathlib
import subprocess
from typing import Optional, List, Dict, Any
from brand_config import DB_FILENAME
from thong_bao import cau, van

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_REGISTRY_FILE = HERE / "projects_registry.json"


def workspace_root() -> pathlib.Path:
    env_root = os.environ.get("S_CORE_LITE_WORKSPACE_ROOT")
    if env_root:
        return pathlib.Path(env_root).resolve()
    return HERE.parent


def projects_dir() -> pathlib.Path:
    env_proj = os.environ.get("S_CORE_LITE_PROJECTS_DIR")
    if env_proj:
        return pathlib.Path(env_proj).resolve()
    return workspace_root() / "projects"

DEFAULT_VUNG_CAM = [
    ".git",
    ".env",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "keychain.json",
    "token.json",
    "node_modules",
    "build",
    "dist",
    "__pycache__",
    "*.pyc",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
]


_VIET_TAT_HOA = {
    "ai", "tv", "api", "ui", "ux", "ha", "vn", "pns", "fb", "ios", "nas",
    "ssh", "mcp", "sql", "db", "md", "css", "html", "js", "ts", "cli", "sdk",
    "url", "seo", "crm", "erp", "mvp", "ve", "lg", "wd", "nct",
}


def _ten_hien_thi_tu_thu_muc(folder_name: str) -> str:
    """Chuyển tên thư mục (vd: growth-hub) thành tên hiển thị dễ đọc (Growth Hub)."""
    raw = str(folder_name or "").strip()
    if not raw:
        return ""
    if "-" not in raw and "_" not in raw and " " not in raw:
        if any(c.isupper() for c in raw):
            return raw
        low = raw.lower()
        return low.upper() if low in _VIET_TAT_HOA else (raw[:1].upper() + raw[1:])
    parts = [p for p in re.split(r"[-_\s]+", raw) if p]
    out = []
    for w in parts:
        low = w.lower()
        if low in _VIET_TAT_HOA:
            out.append(low.upper())
        elif any(c.isupper() for c in w[1:]):
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out) or raw


def _path_key(p) -> str:
    """Chuẩn hóa khóa đường dẫn (không phân biệt hoa/thường trên macOS) để tránh đẻ trùng -2, -3."""
    s = str(pathlib.Path(p).resolve())
    return s.lower() if sys.platform == "darwin" else os.path.normcase(s)


def _slugify(text: str) -> str:
    """Tạo id ngắn gọn, an toàn từ tên hoặc đường dẫn."""
    s = text.strip().lower()
    s = re.sub(r"[^\w\-_]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "du-an"


def _tim_nhanh_chinh(repo_path: pathlib.Path) -> str:
    """Xác định nhánh chính của kho git (main hoặc master)."""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo_path), "symbolic-ref", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    for cand in ("main", "master"):
        p = repo_path / ".git" / "refs" / "heads" / cand
        if p.exists():
            return cand
    return "main"


def _goc_commit(repo_path) -> str:
    """Commit gốc của kho git (dấu vân tay để nhận ra thư mục đổi tên). Rỗng nếu không lấy được."""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo_path), "rev-list", "--max-parents=0", "HEAD"],
            capture_output=True, text=True, timeout=5
        )
        if r.returncode == 0:
            dong = sorted(x.strip() for x in r.stdout.splitlines() if x.strip())
            return dong[0] if dong else ""
    except Exception:
        pass
    return ""


def _doan_lenh_kiem_tra(repo_path: pathlib.Path) -> List[str]:
    """Tự động đoán lệnh kiểm tra phù hợp cho dự án."""
    if (repo_path / "package.json").exists():
        return ["npm test"]
    if (repo_path / "tests").is_dir() or (repo_path / "test").is_dir():
        return ["python3 -m unittest"]
    if (repo_path / "pytest.ini").exists() or (repo_path / "pyproject.toml").exists():
        return ["pytest"]
    if (repo_path / "Makefile").exists():
        return ["make test"]
    return []


def _du_an_s_core() -> Dict[str, Any]:
    """Cấu hình an toàn chuẩn cho chính S Core (luôn co_tu_lam: False)."""
    return {
        "id": "s-core",
        "ten": "S Core Lite",
        "duong_dan": str(workspace_root()),
        "nhanh_chinh": "main",
        "lenh_kiem_tra": ["python3 -B tests/smoke.py"],
        "vung_cho_phep": [
            "rules/",
            "skills/",
            "guides/",
            "knowledge/",
            "tasks/",
            "projects/md/",
            f"{HERE.name}/",
        ],
        "vung_cam": [
            "data/",
            "backups/",
            ".git",
            ".env",
            "keychain.json",
            "token.json",
            DB_FILENAME,
            "ai-runs/",
        ],
        "co_tu_lam": False,
        "is_system": True,
    }


def registry_path(custom_path: Optional[str] = None) -> pathlib.Path:
    """Trả về đường dẫn tệp sổ đăng ký dự án."""
    if custom_path:
        return pathlib.Path(custom_path)
    env_p = os.environ.get("S_CORE_LITE_PROJECTS_REGISTRY")
    if env_p:
        return pathlib.Path(env_p)
    return DEFAULT_REGISTRY_FILE


def load_registry(custom_path: Optional[str] = None, auto_discover: bool = True) -> Dict[str, Any]:
    """Đọc sổ đăng ký dự án; tự động phát hiện kho con trong projects/."""
    p = registry_path(custom_path)
    data: Dict[str, Any] = {"version": 1, "projects": []}

    if p.is_file():
        try:
            with open(p, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict) and isinstance(loaded.get("projects"), list):
                    data = loaded
        except Exception:
            data = {"version": 1, "projects": []}

    projects: List[Dict[str, Any]] = data.get("projects", [])
    ws_r = workspace_root().resolve()
    deduped: List[Dict[str, Any]] = []
    seen_path_keys = set()
    modified = False
    for pr in projects:
        if not isinstance(pr, dict):
            continue
        if pr.get("id") == "s-core":
            pr["duong_dan"] = str(ws_r)
        elif pr.get("duong_dan") and not pathlib.Path(pr["duong_dan"]).is_absolute():
            pr["duong_dan"] = str((ws_r / pr["duong_dan"]).resolve())
        dp = pr.get("duong_dan")
        if dp:
            pk = _path_key(dp)
            if pk in seen_path_keys:
                modified = True
                continue
            seen_path_keys.add(pk)
        deduped.append(pr)
    projects = deduped
    data["projects"] = projects

    known_ids = {pr.get("id") for pr in projects if isinstance(pr, dict)}
    known_paths = set(seen_path_keys)

    # 1. Đảm bảo s-core luôn có mặt (và co_tu_lam luôn False theo mặc định)
    if "s-core" not in known_ids and _path_key(ws_r) not in known_paths:
        projects.insert(0, _du_an_s_core())
        known_ids.add("s-core")
        known_paths.add(_path_key(ws_r))

    # 2. Tự phát hiện kho git trong projects/
    if auto_discover:
        scan_dir = projects_dir()

        if scan_dir.is_dir():
            for sub in sorted(scan_dir.iterdir()):
                if sub.name.lower() == 'md' and str(ws_r) == os.environ.get('S_CORE_LITE_DATA'):
                    continue
                if not sub.is_dir():
                    continue
                resolved_key = _path_key(sub)
                if resolved_key in known_paths:
                    continue
                # Kiểm tra xem có phải kho git không
                if not (sub / ".git").exists():
                    continue

                sub_id = _slugify(sub.name)
                # Đảm bảo id duy nhất
                base_id = sub_id
                cnt = 1
                while sub_id in known_ids:
                    cnt += 1
                    sub_id = f"{base_id}-{cnt}"

                nhanh = _tim_nhanh_chinh(sub)
                lenh_kt = _doan_lenh_kiem_tra(sub)
                is_test_proj = sub.name.lower() in ("thu-nghiem-doi-ai", "thunghiemdoiai")

                new_proj = {
                    "id": sub_id,
                    "ten": _ten_hien_thi_tu_thu_muc(sub.name),
                    "duong_dan": str(sub),
                    "nhanh_chinh": nhanh,
                    "lenh_kiem_tra": lenh_kt,
                    "vung_cho_phep": [""],
                    "vung_cam": list(DEFAULT_VUNG_CAM),
                    "co_tu_lam": True if is_test_proj else False,
                    "is_system": False,
                }
                gc = _goc_commit(sub)
                if gc:
                    new_proj["goc_commit"] = gc
                projects.append(new_proj)
                known_ids.add(sub_id)
                known_paths.add(resolved_key)
                modified = True

        # Ghi nhớ commit gốc cho mục đã biết (chỉ khi thư mục còn), để sau này nhận ra đổi tên
        for pr in projects:
            if not isinstance(pr, dict) or pr.get("goc_commit") or not pr.get("duong_dan"):
                continue
            dp = pathlib.Path(pr["duong_dan"])
            if (dp / ".git").exists():
                gc = _goc_commit(dp)
                if gc:
                    pr["goc_commit"] = gc
                    modified = True

    data["projects"] = projects
    if modified or not p.exists():
        save_registry(data, custom_path)

    return data


def _thu_muc_con(pr: Dict[str, Any]) -> bool:
    dd = pr.get("duong_dan") or ""
    return bool(dd) and pathlib.Path(dd).is_dir()


def liet_ke(custom_path: Optional[str] = None) -> Dict[str, Any]:
    """Danh sách dự án cho giao diện: thêm mat_thu_muc cho mục mất thư mục
    và doi_ten (gợi ý thư mục đã đổi tên). Không ghi, không xóa gì."""
    reg = load_registry(custom_path)
    ds = [dict(pr) for pr in reg.get("projects", []) if isinstance(pr, dict)]
    for pr in ds:
        pr["mat_thu_muc"] = not _thu_muc_con(pr)
    doi_ten: List[Dict[str, Any]] = []
    for cu in ds:
        gc = cu.get("goc_commit")
        if not cu["mat_thu_muc"] or not gc:
            continue
        bo_qua = set(cu.get("bo_qua_doi_ten") or [])
        moi = [m for m in ds if m is not cu and not m["mat_thu_muc"] and m.get("goc_commit") == gc
               and m.get("id") not in bo_qua]
        if len(moi) != 1:   # không có hoặc nhiều ứng viên: không đoán
            continue
        m = moi[0]
        doi_ten.append({"id_cu": cu.get("id"), "ten_cu": cu.get("ten"),
                        "id_moi": m.get("id"), "ten_moi": m.get("ten"),
                        "duong_dan_moi": m.get("duong_dan")})
    return {"version": reg.get("version", 1), "projects": ds, "doi_ten": doi_ten}


def cap_nhat_doi_ten(id_cu: str, id_moi: str, custom_path: Optional[str] = None) -> Dict[str, Any]:
    """Chủ sở hữu bấm 'Cập nhật': mục cũ giữ id, nhận đường dẫn và tên mới; mục mới trùng bị gỡ khỏi sổ.
    Không đụng thư mục trên đĩa."""
    gop = next((d for d in liet_ke(custom_path)["doi_ten"] if d["id_cu"] == id_cu and d["id_moi"] == id_moi), None)
    if not gop:
        raise ValueError(cau("projects_registry.khong_con_goi_y_doi_ten_nay"))
    reg = load_registry(custom_path)
    ds = reg["projects"]
    cu = next(pr for pr in ds if pr.get("id") == id_cu)
    moi = next(pr for pr in ds if pr.get("id") == id_moi)
    cu["duong_dan"] = moi["duong_dan"]
    cu["ten"] = moi.get("ten") or cu.get("ten")
    cu["nhanh_chinh"] = moi.get("nhanh_chinh") or cu.get("nhanh_chinh")
    cu["goc_commit"] = moi.get("goc_commit") or cu.get("goc_commit")
    cu.pop("bo_qua_doi_ten", None)
    reg["projects"] = [pr for pr in ds if pr is not moi]
    save_registry(reg, custom_path)
    return cu


def bo_qua_doi_ten(id_cu: str, id_moi: str, custom_path: Optional[str] = None) -> Dict[str, Any]:
    """Chủ sở hữu bấm 'Bỏ qua': nhớ để không gợi ý lại cặp này."""
    reg = load_registry(custom_path)
    cu = next((pr for pr in reg["projects"] if pr.get("id") == id_cu), None)
    if not cu:
        raise ValueError(cau("projects_registry.khong_tim_thay_du_an"))
    ds = list(cu.get("bo_qua_doi_ten") or [])
    if id_moi not in ds:
        ds.append(id_moi)
    cu["bo_qua_doi_ten"] = ds
    save_registry(reg, custom_path)
    return cu


def save_registry(data: Dict[str, Any], custom_path: Optional[str] = None) -> None:
    """Lưu sổ đăng ký dự án an toàn bằng file tạm rồi ghi đè."""
    p = registry_path(custom_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    out_data = data
    if custom_path is None and not os.environ.get("S_CORE_LITE_PROJECTS_REGISTRY") and isinstance(data, dict):
        ws_r = workspace_root().resolve()
        out_projs = []
        for pr in data.get("projects", []):
            if not isinstance(pr, dict):
                continue
            c = dict(pr)
            dd = c.get("duong_dan", "")
            if c.get("id") == "s-core" or dd == str(ws_r):
                c["duong_dan"] = "."
            elif dd.startswith(str(ws_r) + "/"):
                c["duong_dan"] = dd[len(str(ws_r)) + 1:]
            out_projs.append(c)
        out_data = dict(data, projects=out_projs)
    tmp = p.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out_data, f, ensure_ascii=False, indent=2)
    tmp.replace(p)


def get_project(project_id: str, custom_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Tìm dự án theo id, tên hoặc đường dẫn."""
    if not project_id:
        return None
    reg = load_registry(custom_path, auto_discover=True)
    norm = project_id.strip().lower()
    for pr in reg.get("projects", []):
        if not isinstance(pr, dict):
            continue
        pid = (pr.get("id") or "").lower()
        pten = (pr.get("ten") or "").lower()
        ppath = (pr.get("duong_dan") or "").lower()
        if norm in (pid, pten, ppath):
            return pr
        # Đối sánh slug
        if _slugify(norm) == _slugify(pid) or _slugify(norm) == _slugify(pten):
            return pr
    return None


def get_project_by_category(category: Optional[str], custom_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Ánh xạ ô Phân loại / Dự án của thẻ tới một dự án cụ thể."""
    cat = (category or "").strip()
    if not cat:
        # Thẻ không ghi phân loại: mặc định là s-core
        return get_project("s-core", custom_path)

    # Thử tìm trực tiếp theo id / tên / đường dẫn / slug
    p = get_project(cat, custom_path)
    if p:
        return p

    # Đối sánh các mẫu phổ biến (không đoán 'giao diện' thành s-core vì 'Giao diện' là nhãn tự do)
    norm = cat.lower()
    if any(k in norm for k in ("s-core", van("projects_registry.bo_dieu_phoi"), van("projects_registry.he_thong"), van("projects_registry.kien_truc"))):
        return get_project("s-core", custom_path)
    if "cleanyourtv" in norm or "moor2" in norm or "clean your tv" in norm:
        return get_project("cleanyourtv", custom_path)
    if "thu-nghiem" in norm or "thử nghiệm" in norm or "thu nghiem" in norm:
        return get_project("thu-nghiem-doi-ai", custom_path)
    if "facebook" in norm or "fb" in norm:
        return get_project("facebook-reject", custom_path)
    if "xcode" in norm or "swift" in norm:
        return get_project("xcode", custom_path)

    return None


def get_project_for_task(task: Optional[Dict[str, Any]], custom_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """ (S2): Tìm dự án cho thẻ công việc.
 Ưu tiên trường 'project' (id trong sổ dự án).
 Nếu rỗng thì dùng get_project_by_category theo trường 'category' (tương thích thẻ cũ).
 """
    if not task or not isinstance(task, dict):
        return None
    if task.get("_project") and isinstance(task["_project"], dict):
        return task["_project"]
    p_id = (task.get("project") or "").strip()
    if p_id:
        p = get_project(p_id, custom_path)
        if p:
            return p
    return get_project_by_category(task.get("category"), custom_path)


def toggle_co_tu_lam(project_id: str, enabled: bool, custom_path: Optional[str] = None) -> Dict[str, Any]:
    """Bật hoặc tắt cờ co_tu_lam cho một dự án; tự động lưu."""
    reg = load_registry(custom_path, auto_discover=True)
    norm = project_id.strip().lower()
    if norm == "s-core" and enabled:
        raise ValueError(cau("projects_registry.s_core_dang_khoa_doi_khong_tu"))
    found = None
    for pr in reg.get("projects", []):
        if isinstance(pr, dict):
            if (pr.get("id") or "").lower() == norm or _slugify(pr.get("ten", "")).lower() == norm:
                pr["co_tu_lam"] = bool(enabled)
                found = pr
                break

    if not found:
        raise ValueError(cau("projects_registry.khong_tim_thay_du_an_voi_id", project_id=project_id))

    save_registry(reg, custom_path)
    return found


def doi_ten_hien_thi(project_id: str, ten_moi: str, custom_path: Optional[str] = None) -> Dict[str, Any]:
    """Đổi tên hiển thị trên UI của một dự án; giữ nguyên id và thư mục gốc."""
    ten_sach = re.sub(r"\s+", " ", str(ten_moi or "").strip())
    if not ten_sach:
        raise ValueError(cau("projects_registry.ten_hien_thi_khong_duoc_trong"))
    if len(ten_sach) > 80:
        raise ValueError(cau("projects_registry.ten_hien_thi_qua_dai"))

    reg = load_registry(custom_path, auto_discover=False)
    norm = str(project_id or "").strip().lower()
    found = None
    for pr in reg.get("projects", []):
        if isinstance(pr, dict) and (pr.get("id") or "").strip().lower() == norm:
            pr["ten"] = ten_sach
            found = pr
            break
    if not found:
        raise ValueError(cau("projects_registry.khong_tim_thay_du_an_voi_id", project_id=project_id))

    save_registry(reg, custom_path)
    return found


def them_du_an(
    duong_dan: str,
    id: Optional[str] = None,
    ten: Optional[str] = None,
    lenh_kiem_tra: Optional[List[str]] = None,
    co_tu_lam: bool = False,
    custom_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Đăng ký thêm một dự án ngoài tùy ý."""
    p_path = pathlib.Path(duong_dan).expanduser().resolve()
    if not p_path.is_dir():
        raise ValueError(cau("projects_registry.duong_dan_khong_ton_tai_hoac_khong", duong_dan=duong_dan))

    proj_id = _slugify(id or ten or p_path.name)
    proj_name = (ten or "").strip() or _ten_hien_thi_tu_thu_muc(p_path.name)

    reg = load_registry(custom_path, auto_discover=True)
    projects = reg.get("projects", [])

    # Kiểm tra xem đã có chưa
    for pr in projects:
        if isinstance(pr, dict) and pr.get("id") == proj_id:
            # Cập nhật thông tin
            pr["duong_dan"] = str(p_path)
            pr["ten"] = proj_name
            if lenh_kiem_tra is not None:
                pr["lenh_kiem_tra"] = lenh_kiem_tra
            pr["co_tu_lam"] = bool(co_tu_lam)
            save_registry(reg, custom_path)
            return pr

    nhanh = _tim_nhanh_chinh(p_path) if (p_path / ".git").exists() else "main"
    lkt = lenh_kiem_tra if lenh_kiem_tra is not None else _doan_lenh_kiem_tra(p_path)

    new_pr = {
        "id": proj_id,
        "ten": proj_name,
        "duong_dan": str(p_path),
        "nhanh_chinh": nhanh,
        "lenh_kiem_tra": lkt,
        "vung_cho_phep": [""],
        "vung_cam": list(DEFAULT_VUNG_CAM),
        "co_tu_lam": bool(co_tu_lam),
        "is_system": False,
    }
    projects.append(new_pr)
    save_registry(reg, custom_path)
    return new_pr


if __name__ == "__main__":
    reg = load_registry()
    print(van("projects_registry.da_nap_du_an", p1=len(reg.get('projects', []))))
    for p in reg.get("projects", []):
        print(f" - [{p.get('id')}] {p.get('ten')} (co_tu_lam={p.get('co_tu_lam')}): {p.get('duong_dan')}")
