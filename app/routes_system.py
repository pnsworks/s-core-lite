"""Đường dẫn hệ thống của Handler: dung lượng, sao lưu, cài đặt thư mục, thống kê, mở thư mục (tách từ server.py)."""
from pathlib import Path
from datetime import datetime, timedelta, timezone
import file_workspace_engine as fwe
from urllib.parse import urlparse, parse_qs, unquote
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
import zipfile, io as _io, difflib as _difflib
from thong_bao import cau, doan, van

S = None   # module server, gắn bằng bind
NOT_HANDLED = object()   # hàm nhóm trả giá trị này khi không có đường dẫn nào khớp


def bind(server_module):
    global S
    S = server_module


def get_1(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/storage/usage":
        try:
            return self.send_json(S.storage_usage_snapshot())
        except Exception as exc:
            return self.send_json({"error":doan("routes_system.khong_the_doc_thong_ke_dung_luong")+str(exc)[:200]},500)
    if parsed.path == "/api/activity-settings":
        try: return self.send_json(S.activity_status())
        except Exception as exc: return self.send_json({"error":doan("routes_system.khong_doc_duoc_cai_dat_don_nhat")+type(exc).__name__},500)
    if parsed.path == "/api/backup-settings":
        try: return self.send_json(S.backup_status())
        except Exception as exc: return self.send_json({"error":doan("routes_system.khong_doc_duoc_cai_dat_sao_luu")+type(exc).__name__},500)
    if parsed.path == "/api/backups":
        output=[]; names=S.backup_entries()
        for path in sorted(S.backup_zip_paths(),key=lambda p:p.stat().st_mtime,reverse=True):
            if path.is_symlink() or not path.is_file(): continue
            meta = S.backup_manifest_summary(path)
            output.append({"filename":path.name,"dir":str(path.parent),"size":path.stat().st_size,"modified_at":datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec="seconds"),"sha256":S.file_sha256(path),
                           "kind":"auto" if "-auto-" in path.name else (meta.get("reason") or "manual"),"records":meta.get("records"),"tasks":meta.get("tasks"),"file_count":meta.get("file_count"),
                           "name":(names.get(path.name) or {}).get("name") or None,"adopted":bool((names.get(path.name) or {}).get("keep"))})
        return self.send_json({"backups":output,"count":len(output),"dir":str(S.BACKUPS.resolve())})
    if parsed.path in ("/api/backups/verify","/api/backups/download"):
        qs=parse_qs(parsed.query); name=qs.get("name",[""])[0]
        if not name or Path(name).name!=name or not S.BACKUP_NAME_RE.fullmatch(name):
            return self.send_json({"error":cau("chung.ten_ban_sao_luu_khong_hop_le")},400)
        candidate=(S.backup_dir_for(name) / name)
        if candidate.is_symlink() or not candidate.is_file() or candidate.resolve().parent!=S.backup_dir_for(name).resolve():
            return self.send_json({"error":cau("routes_system.khong_tim_thay_ban_sao_luu_duoc")},404)
        if parsed.path.endswith("/verify"):
            try:
                result=S.inspect_full_backup(candidate)
                result.pop("manifest",None)
                result["filename"]=name
                result["sha256"]=S.file_sha256(candidate)
                return self.send_json(result)
            except (ValueError,zipfile.BadZipFile,OSError) as exc:
                return self.send_json({"ok":False,"filename":name,"error":str(exc)},409)
        raw=candidate.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type","application/zip")
        self.send_header("Content-Disposition",'attachment; filename="'+name+'"')
        self.send_header("Content-Length",str(len(raw)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(raw)
        return
    if parsed.path == "/api/stats":
        with S.connect() as con:
            rows = con.execute("SELECT type,status,COUNT(*) n FROM items WHERE substr(id,1,13)!='lite_demo_v1_' GROUP BY type,status").fetchall()
            return self.send_json({"counts":[dict(r) for r in rows],
                "events":con.execute("SELECT COUNT(*) FROM activity").fetchone()[0],
                "database":str(S.DB)})
    if parsed.path == "/api/settings/folders":
        with S.connect() as con:
            return self.send_json(fwe.get_folder_settings(con))
    return NOT_HANDLED


def post_2(self, data):
    parsed = urlparse(self.path)
    if parsed.path == "/api/backup-settings":
        try: S.save_backup_settings(data)
        except ValueError as exc: return self.send_json({"error":str(exc)},400)
        return self.send_json(S.backup_status())
    if parsed.path == "/api/activity-settings":
        try: return self.send_json(S.save_activity_settings(data))
        except ValueError as exc: return self.send_json({"error":str(exc)},400)
    if parsed.path == "/api/auto-backup/check":
        backup_result = S.auto_backup_check("page")
        if backup_result.get("result") not in ("busy", "error"):
            S.activity_maintenance()      # after the backup, so the log is cleaned only once the data is safe
        return self.send_json(backup_result)
    if parsed.path == "/api/open-folder":
        try:
            target = str(data.get("path", "")).strip()
            if not target:
                target = str(S.WORKSPACE_ROOT / "backups")
            p = Path(target).expanduser().resolve()
            if not p.is_dir():
                p.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(p))
            elif sys.platform == "darwin":
                subprocess.run(["/usr/bin/open", str(p)], check=False)
            return self.send_json({"ok": True, "path": str(p)})
        except Exception as exc:
            return self.send_json({"error": doan("routes_system.khong_mo_duoc_thu_muc") + str(exc)[:200]}, 400)
    if parsed.path == "/api/choose-folder":
        try:
            cur = str(data.get("current", "")).strip()
            if not cur:
                cur = str(S.WORKSPACE_ROOT / "backups")
            cur_p = Path(cur).expanduser().resolve()
            prompt = van("routes_system.chon_thu_muc_luu_ban_sao")
            req_prompt = str(data.get("prompt", "")).replace('"', "").replace("\\", "").strip()[:120]
            if req_prompt: prompt = req_prompt
            if cur_p.is_dir():
                script = (
                    'try\n'
                    'set defLoc to (POSIX file "%s")\n'
                    'set f to choose folder with prompt "%s" default location defLoc\n'
                    'POSIX path of f\n'
                    'on error number -128\n'
                    '""\n'
                    'end try'
                ) % (str(cur_p), prompt)
            else:
                script = (
                    'try\n'
                    'set f to choose folder with prompt "%s"\n'
                    'POSIX path of f\n'
                    'on error number -128\n'
                    '""\n'
                    'end try'
                ) % prompt
            if os.name == "nt":
                import tkinter as tk
                from tkinter import filedialog
                dialog = tk.Tk(); dialog.withdraw(); dialog.attributes("-topmost", True)
                try:
                    chosen = filedialog.askdirectory(parent=dialog, title=prompt, initialdir=str(cur_p) if cur_p.is_dir() else None)
                finally:
                    dialog.destroy()
                return self.send_json({"ok":bool(chosen), "chosen":chosen, "cancelled":not bool(chosen)})
            r = subprocess.run(["/usr/bin/osascript", "-e", script], capture_output=True, text=True, timeout=120)
            chosen = (r.stdout or "").strip()
            if chosen.endswith("/"): chosen = chosen[:-1]
            if chosen:
                return self.send_json({"ok": True, "chosen": chosen})
            else:
                return self.send_json({"ok": False, "cancelled": True})
        except Exception as exc:
            return self.send_json({"error": doan("routes_system.khong_mo_duoc_hop_thoai_chon_thu") + str(exc)[:200]}, 400)
    if parsed.path == "/api/backup/full":
        result = S.build_full_backup(reason="manual", name=data.get("name"))
        result.pop("manifest",None)
        return self.send_json(result,201)
    if parsed.path == "/api/backup/restore":
        if data.get("confirm") is not True:
            return self.send_json({"error":cau("routes_system.khoi_phuc_toan_workspace_can_confirm_true")},400)
        name=str(data.get("filename",""))
        if not name or Path(name).name!=name or not S.BACKUP_NAME_RE.fullmatch(name):
            return self.send_json({"error":cau("chung.ten_ban_sao_luu_khong_hop_le")},400)
        candidate=S.backup_dir_for(name) / name
        if candidate.is_symlink() or not candidate.is_file() or candidate.resolve().parent!=S.backup_dir_for(name).resolve():
            return self.send_json({"error":cau("routes_system.khong_tim_thay_ban_sao_luu_duoc")},404)
        result=S.restore_full_backup(candidate)
        S.MCP_SESSIONS.clear()
        return self.send_json(result)
    return NOT_HANDLED


def post_3(self, data):
    parsed = urlparse(self.path)
    if parsed.path == "/api/settings/folders/open":
        with S.connect() as con:
            try:
                opened = fwe.open_in_finder(
                    con,
                    path=data.get("path"),
                    section=data.get("section"),
                    reveal=bool(data.get("reveal", False))
                )
                return self.send_json({"ok": True, "opened": opened})
            except Exception as _open_err:
                return self.send_json({"error": str(_open_err)}, 400)
    if parsed.path == "/api/settings/folders/preview":
        with S.connect() as con:
            try:
                return self.send_json(fwe.preview_folder_change(con, data))
            except Exception as _pv_err:
                return self.send_json({"error": str(_pv_err)[:200]}, 400)
    if parsed.path == "/api/settings/folders/sync":
        with S.connect() as con:
            sync_stats = fwe.scan_and_index_files(con, files_dir=S.FILES, force=True, now_fn=S.now)
            return self.send_json({"ok": True, "stats": sync_stats})
    return NOT_HANDLED


def post_4(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/backup":
        dest = S.BACKUPS / ("workspace-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db")
        with S.connect() as con:
            backup_con = sqlite3.connect(dest)
            try: con.backup(backup_con)
            finally: backup_con.close()
            S.log(con,"backup",None,"Workspace","Database backup created: "+dest.name)
        return self.send_json({"ok":True,"backup":str(dest)})
    return NOT_HANDLED


def put_5(self):
    if urlparse(self.path).path == "/api/settings/folders":
        try:
            data = self.read_json()
            with S.connect() as con:
                res = fwe.save_folder_settings(con, data, now_fn=S.now)
                stats = fwe.scan_and_index_files(con, files_dir=S.FILES, force=True, now_fn=S.now)
                return self.send_json({"ok": True, "settings": res, "stats": stats})
        except Exception as exc:
            return self.send_json({"error": doan("routes_system.khong_the_luu_cau_hinh_thu_muc") + str(exc)[:200]}, 400)
    return NOT_HANDLED


def put_6(self):
    parsed = urlparse(self.path)
    if parsed.path.startswith("/api/backups/"):
        fname = unquote(parsed.path[len("/api/backups/"):])
        try:
            data = self.read_json()
            if not fname or Path(fname).name != fname or not S.BACKUP_NAME_RE.fullmatch(fname):
                return self.send_json({"error":cau("chung.ten_ban_sao_luu_khong_hop_le")},400)
            target = S.backup_dir_for(fname) / fname
            if target.is_symlink() or not target.is_file() or target.resolve().parent != S.backup_dir_for(fname).resolve():
                return self.send_json({"error":cau("routes_system.khong_tim_thay_ban_sao_luu_duoc")},404)
            # a renamed automatic backup becomes the user's own: it is never pruned again
            clean = S.set_backup_entry(fname, name=data.get("name", ""), keep=True if "-auto-" in fname else None)
            with S.connect() as con: S.log(con, "backup_renamed", None, "Workspace", fname + " → " + (clean or van("routes_system.ten_mac_dinh")))
            return self.send_json({"ok":True,"name":clean or None})
        except (ValueError, json.JSONDecodeError) as e: return self.send_json({"error":str(e)},400)
    return NOT_HANDLED


def delete_7(self):
    parsed = urlparse(self.path)
    if parsed.path.startswith("/api/backups/"):
        name = unquote(parsed.path[len("/api/backups/"):])
        try:
            data = self.read_json()
            if data.get("confirm") is not True:
                return self.send_json({"error":cau("routes_system.xoa_ban_sao_luu_can_confirm_true")},400)
            if not name or Path(name).name != name or not S.BACKUP_NAME_RE.fullmatch(name):
                return self.send_json({"error":cau("chung.ten_ban_sao_luu_khong_hop_le")},400)
            candidate = S.backup_dir_for(name) / name
            if candidate.is_symlink() or not candidate.is_file() or candidate.resolve().parent != S.backup_dir_for(name).resolve():
                return self.send_json({"error":cau("routes_system.khong_tim_thay_ban_sao_luu_duoc")},404)
            others = [q for q in S.backup_zip_paths() if q.is_file() and not q.is_symlink() and q.name != name]
            if not others:
                return self.send_json({"error":cau("chung.day_la_ban_sao_luu_duy_nhat")},409)
            ok, detail = S.move_file_to_macos_trash(candidate)
            if not ok:
                return self.send_json({"error": doan("backup_system.khong_chuyen_duoc_ban_sao_luu_vao_thung_rac") + str(detail)}, 500)
            S.set_backup_entry(name, drop=True)
            with S.connect() as con: S.log(con, "backup_deleted", None, "Workspace", name)
            return self.send_json({"ok":True,"deleted":name,"trashed_to":detail})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error":str(e)},400)
    return NOT_HANDLED
