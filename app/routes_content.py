"""Đường dẫn nội dung của Handler: dự án, nhãn, liên kết, thư viện, bài viết, phiên bản, tìm kiếm (tách từ server.py)."""
from contextlib import nullcontext
from urllib.parse import urlparse, parse_qs, unquote
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
import file_workspace_engine as fwe
import item_suggestions
import mau_nhan
from urllib.request import Request, urlopen
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from thong_bao import cau, van
import ctypes, time as _time


# CPU và RAM của riêng dịch vụ này, đo ngay trong tiến trình (không chạy lệnh ngoài, không luồng nền)
_TAI_NGUYEN = {"t": 0.0, "cpu": 0.0, "pct": None}


def _ram_mb():
    """Bộ nhớ thật đang dùng của dịch vụ (MB), đọc bằng proc_pidinfo của macOS; dự phòng là đỉnh bộ nhớ."""
    try:
        if os.name == "nt":
            from lite_resources import memory_mb
            return memory_mb()[0]
        lib = ctypes.CDLL("/usr/lib/libproc.dylib")
        lib.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
        buf = (ctypes.c_uint64 * 12)()
        if lib.proc_pidinfo(os.getpid(), 4, 0, buf, ctypes.sizeof(buf)) >= 16:
            return buf[1] / 1048576.0
    except Exception:
        pass
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576.0


def _ram_tong_mb():
    """Tổng RAM của máy (MB); không đọc được thì trả None để giao diện hiện MB."""
    try:
        if os.name == "nt":
            from lite_resources import memory_mb
            return memory_mb()[1]
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1048576)
    except (ValueError, OSError, AttributeError):
        return None


def tai_nguyen_dich_vu():
    """CPU tính theo một nhân (100 là dùng hết một nhân), trung bình từ lần đo trước; gọi dày thì giữ số cũ để khỏi nhiễu."""
    now = _time.monotonic()
    cpu = _time.process_time()
    st = _TAI_NGUYEN
    if not st["t"]:
        st["t"], st["cpu"] = now, cpu
    elif now - st["t"] >= 4:
        st["pct"] = max(0.0, (cpu - st["cpu"]) / (now - st["t"]) * 100)
        st["t"], st["cpu"] = now, cpu
    return {"cpu_percent": None if st["pct"] is None else round(st["pct"], 1), "cpu_cores": os.cpu_count() or 1, "rss_mb": round(_ram_mb(), 1), "ram_total_mb": _ram_tong_mb()}

S = None   # module server, gắn bằng bind
NOT_HANDLED = object()   # hàm nhóm trả giá trị này khi không có đường dẫn nào khớp


def bind(server_module):
    global S
    S = server_module


def get_1(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/search-history":
        qs = parse_qs(parsed.query)
        try: limit = int(qs.get("limit", ["100"])[0]); before_id = int(qs.get("before_id", ["0"])[0])
        except (TypeError, ValueError): limit, before_id = 100, 0
        with S.connect() as con:
            return self.send_json(S.sh_rows(con, limit, before_id))
    return NOT_HANDLED


def get_2(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/projects":
        p_file = S.DATA / "projects.json"
        if not p_file.exists():
            p_file.write_text("[]", "utf-8")
        try: projects = json.loads(p_file.read_text("utf-8"))
        except Exception: projects = []
        return self.send_json({"projects": projects, "total": len(projects)})
    if parsed.path == "/api/projects/readme":
        qs = parse_qs(parsed.query)
        rel = (qs.get("path", [""])[0] or "").strip()
        if not rel:
            return self.send_json({"error": "Missing path parameter"}, 400)
        target = (S.WORKSPACE_ROOT / rel).resolve()
        try:
            target.relative_to(S.WORKSPACE_ROOT)
        except ValueError:
            return self.send_json({"error": "Path outside workspace"}, 403)
        content = ""
        read_path = ""
        if target.is_dir():
            for candidate in ("README.md", "readme.md", "README.txt", "SKILL.md", "HUONG-DAN.md", "PROMPT.md"):
                cf = target / candidate
                if cf.is_file():
                    content = cf.read_text("utf-8", errors="replace")[:30000]
                    read_path = str(cf.relative_to(S.WORKSPACE_ROOT))
                    break
            if not content:
                for cf in sorted(target.glob("*.md")):
                    content = cf.read_text("utf-8", errors="replace")[:30000]
                    read_path = str(cf.relative_to(S.WORKSPACE_ROOT))
                    break
        elif target.is_file():
            content = target.read_text("utf-8", errors="replace")[:30000]
            read_path = str(target.relative_to(S.WORKSPACE_ROOT))
        return self.send_json({"content": content, "path": read_path, "target": str(rel)})
    if parsed.path == "/api/task-tags":
        with S.connect() as con:
            rows = con.execute("""
                    SELECT t.id, t.name, t.color, t.created_at, t.updated_at,
                           (SELECT COUNT(*) FROM tasks tk WHERE tk.category = t.name COLLATE NOCASE AND ifnull(tk.archived, 0) = 0 AND ifnull(tk.deleted_at, '') = '') AS task_count
                    FROM task_tags t
                    ORDER BY (SELECT COUNT(*) FROM tasks tk WHERE tk.category = t.name COLLATE NOCASE AND ifnull(tk.archived, 0) = 0 AND ifnull(tk.deleted_at, '') = '') DESC, t.name COLLATE NOCASE
                """).fetchall()
        return self.send_json({"tags": [dict(r) for r in rows]})
    if parsed.path == "/api/tags":
        with S.connect() as con:
            rows = con.execute("SELECT t.id,t.name,t.color,t.created_at,t.updated_at,COUNT(it.item_id) AS item_count FROM tags t LEFT JOIN item_tags it ON it.tag_id=t.id GROUP BY t.id ORDER BY t.name COLLATE NOCASE").fetchall()
        return self.send_json({"tags":[dict(r) for r in rows]})
    if parsed.path == "/api/item-tags":
        with S.connect() as con:
            rows = con.execute("SELECT item_id, tag_id FROM item_tags").fetchall()
        return self.send_json({"pairs":[{"item_id":r[0],"tag_id":r[1]} for r in rows]})
    if parsed.path == "/api/item-links":
        qs = parse_qs(parsed.query)
        item_id = (qs.get("item_id", [""])[0] or "").strip()
        with S.connect() as con:
            if item_id:
                row = con.execute("SELECT id, name, status FROM items WHERE id=?", (item_id,)).fetchone()
                if not row or row["status"] == "trashed":
                    return self.send_json({"error": "Item not found or trashed"}, 404)
                data = S.get_item_links_two_way(con, item_id)
                data["item_id"] = item_id
                return self.send_json(data)
            rows = con.execute("SELECT source_id, target_id, relation, created_at FROM item_links").fetchall()
            return self.send_json({"links": [dict(r) for r in rows]})
    if parsed.path == "/api/excerpts":
        with S.connect() as con:
            rows = con.execute("SELECT id, content_file FROM items WHERE status='active' AND type='Skill'").fetchall()
        out = {}
        for r in rows:
            try:
                fp = S.safe_content_path(str(r["content_file"] or ""))
                out[r["id"]] = fp.read_text(encoding="utf-8")[:4000] if fp.is_file() else ""
            except (OSError, ValueError, UnicodeDecodeError):
                out[r["id"]] = ""
        return self.send_json({"excerpts": out})
    if parsed.path == "/api/shared-data":
        qs = parse_qs(parsed.query); tag_id = qs.get("tag_id", [""])[0].strip(); search = qs.get("q", [""])[0].strip().casefold()
        with S.connect() as con:
            rows = con.execute("SELECT * FROM items WHERE status='active' ORDER BY type, name COLLATE NOCASE").fetchall()
            result=[]
            for row in rows:
                item=dict(row)
                # Shared-data view needs the actual managed source content, not demo/sample text.
                try:
                    source_path=S.safe_content_path(str(row["content_file"] or ""))
                    source_content=source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
                except (OSError,ValueError,UnicodeDecodeError):
                    source_content=""
                item["source_content"]=source_content
                tags=[dict(t) for t in con.execute("SELECT t.id,t.name,t.color FROM tags t JOIN item_tags it ON it.tag_id=t.id WHERE it.item_id=? ORDER BY t.name COLLATE NOCASE",(row["id"],)).fetchall()]
                item["tags"]=tags
                if tag_id and not any(t["id"]==tag_id for t in tags): continue
                if search and search not in (str(item.get("name", ""))+" "+str(item.get("description", ""))).casefold(): continue
                result.append(item)
        return self.send_json({"items":result,"count":len(result)})
    return NOT_HANDLED


def get_3(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/version":
        return get_version(self)
    if parsed.path == "/api/health":
        items_rev = ""; scan_error = ""; folder_settings = {}
        with S.connect() as con:
            try:
                fwe.scan_and_index_files(con, files_dir=S.FILES, force=False, now_fn=S.now)
            except Exception as _scan_err:
                scan_error = str(_scan_err)[:160] or van("routes_content.loi_khong_ro")
            row = con.execute("SELECT count(*), max(updated_at) FROM items WHERE status='active'").fetchone()
            if row:
                items_rev = f"{row[0]}_{row[1] or ''}"
            try:
                folder_settings = fwe.get_folder_settings(con)
            except Exception as _cfg_err:
                scan_error = scan_error or (van("routes_content.khong_doc_duoc_cau_hinh_thu") + str(_cfg_err)[:120])
        source_problems = S.source_health(folder_settings)
        if scan_error:
            source_problems.append({"name": van("routes_content.quet_tep_md"), "reason": scan_error})
        return self.send_json({"ok": True, "database_ok": True, "sources_ok": not source_problems, "source_problems": source_problems,
                               "storage": "local", "database": str(S.DB), "external_connections": bool(S.MCP_SESSIONS),
                               "mcp_tools_connected": bool(S.MCP_SESSIONS), "mcp_session_count": len(S.MCP_SESSIONS),
                               "full_backup_format": S.BACKUP_FORMAT,
                               "auto_backup": S.backup_settings(),
                               "items_rev": items_rev, "resource": tai_nguyen_dich_vu()})
    return NOT_HANDLED


def get_4(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/items":
        qs = parse_qs(parsed.query)
        status = qs.get("status", ["active"])[0]
        typ = qs.get("type", [""])[0]
        if status not in ("active","archived","trashed","all"):
            return self.send_json({"error":"Invalid status"},400)
        sql = "SELECT * FROM items"
        where, args = [], []
        if status != "all":
            where.append("status=?"); args.append(status)
        if typ:
            if typ not in S.ALLOWED_TYPES: return self.send_json({"error":"Invalid type"},400)
            where.append("type=?"); args.append(typ)
        if where: sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY updated_at DESC"
        with S.connect() as con:
            try:
                fwe.scan_and_index_files(con, files_dir=S.FILES, force=False, now_fn=S.now)
            except Exception as _scan_err:
                print("SCAN_FILES_ERR:", _scan_err)
            return self.send_json({"items":[S.item_dict(r) for r in con.execute(sql,args).fetchall()]})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/versions/integrity"):
        item_id = self.route_id(); qs = parse_qs(parsed.query); requested = qs.get("version_id", [""])[0]
        with S.connect() as con:
            row = con.execute("SELECT id,name FROM items WHERE id=? AND type='Skill'", (item_id,)).fetchone()
            if not row: return self.send_json({"error":"Skill not found"},404)
            if requested:
                versions = con.execute("SELECT * FROM skill_versions WHERE skill_id=? AND id=?", (item_id,requested)).fetchall()
            else:
                versions = con.execute("SELECT * FROM skill_versions WHERE skill_id=? ORDER BY version_no DESC", (item_id,)).fetchall()
            if requested and not versions: return self.send_json({"error":cau("routes_content.phien_ban_khong_hop_le")},404)
            reports = []
            for version in versions:
                problems = []
                try:
                    manifest = json.loads(version["manifest_json"] or "[]")
                    if not isinstance(manifest,list): raise ValueError(cau("routes_content.manifest_khong_phai_danh_sach"))
                except Exception:
                    manifest=[]; problems.append("manifest_json_invalid")
                actual_content_hash = hashlib.sha256(version["content_snapshot"].encode("utf-8")).hexdigest()
                if actual_content_hash != version["content_sha256"]: problems.append("content_sha256_mismatch")
                snapshots = con.execute("SELECT path,size,sha256,payload FROM skill_version_files WHERE version_id=? ORDER BY path", (version["id"],)).fetchall()
                manifest_by_path = {str(x.get("path","")):x for x in manifest if isinstance(x,dict)}
                snapshots_by_path = {str(x["path"]):x for x in snapshots}
                if len(manifest_by_path) != len(manifest): problems.append("manifest_entries_invalid_or_duplicate")
                if set(manifest_by_path) != set(snapshots_by_path): problems.append("resource_snapshot_set_mismatch")
                checked_files=0
                for path, snap in snapshots_by_path.items():
                    try:
                        blob=base64.b64decode(snap["payload"],validate=True)
                        digest=hashlib.sha256(blob).hexdigest()
                        if len(blob)!=snap["size"]: problems.append("resource_size_mismatch:"+path)
                        if digest!=snap["sha256"]: problems.append("resource_sha256_mismatch:"+path)
                        entry=manifest_by_path.get(path)
                        if entry is not None and (entry.get("size")!=len(blob) or entry.get("sha256")!=digest):
                            problems.append("manifest_snapshot_mismatch:"+path)
                        checked_files+=1
                    except Exception:
                        problems.append("resource_payload_invalid:"+path)
                reports.append({"version_id":version["id"],"version_no":version["version_no"],"ok":not problems,"checked_files":checked_files,"manifest_files":len(manifest),"snapshot_files":len(snapshots),"problems":problems})
            return self.send_json({"skill_id":item_id,"versions_checked":len(reports),"ok":all(x["ok"] for x in reports),"versions":reports})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/versions"):
        item_id = self.route_id()
        with S.connect() as con:
            row = con.execute("SELECT * FROM items WHERE id=? AND type='Skill'",(item_id,)).fetchone()
            if not row: return self.send_json({"error":"Skill not found"},404)
            versions = con.execute("SELECT id,skill_id,version_no,created_at,reason,content_sha256,manifest_json,meta_json FROM skill_versions WHERE skill_id=? ORDER BY version_no DESC",(item_id,)).fetchall()
            if not versions:
                return self.send_json({"skill_id": item_id, "versions": []})
            parsed_versions=[]
            for version in versions:
                manifest=json.loads(version["manifest_json"] or "[]")
                parsed_versions.append((version,manifest,{x["path"]:x for x in manifest}))
            output=[]
            for idx,(version,manifest,current) in enumerate(parsed_versions):
                older_manifest=parsed_versions[idx+1][2] if idx+1<len(parsed_versions) else {}
                changed=[]
                for path in sorted(set(current)|set(older_manifest)):
                    if path not in older_manifest: changed.append({"path":path,"change":"added"})
                    elif path not in current: changed.append({"path":path,"change":"removed"})
                    elif current[path].get("sha256") != older_manifest[path].get("sha256"): changed.append({"path":path,"change":"modified"})
                output.append({"id":version["id"],"version_no":version["version_no"],"created_at":version["created_at"],"reason":version["reason"],"content_sha256":version["content_sha256"],"files":len(manifest),"changed_files":changed,"changes":_doi_gi(version, versions[idx+1] if idx+1<len(versions) else None, bool(changed))})
            return self.send_json({"skill_id":item_id,"versions":output})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/versions/restore-preview"):
        item_id=self.route_id(); qs=parse_qs(parsed.query); version_id=qs.get("version_id",[""])[0]
        with S.connect() as con:
            row=con.execute("SELECT * FROM items WHERE id=? AND type='Skill'",(item_id,)).fetchone()
            version=con.execute("SELECT * FROM skill_versions WHERE id=? AND skill_id=?",(version_id,item_id)).fetchone()
            if not row or not version: return self.send_json({"error":cau("routes_content.skill_hoac_phien_ban_khong_hop_le")},404)
            target={x["path"]:x for x in json.loads(version["manifest_json"] or "[]")}
            current={x["path"]:x for x in S.skill_manifest(row)}
            changes=[]
            for rel in sorted(set(current)|set(target)):
                if rel not in current: kind="will_restore"
                elif rel not in target: kind="will_remove"
                elif current[rel].get("sha256")!=target[rel].get("sha256"): kind="will_replace"
                else: continue
                changes.append({"path":rel,"change":kind})
            content_path=S.safe_content_path(row["content_file"])
            current_body=content_path.read_text(encoding="utf-8") if content_path.exists() else ""
            import difflib
            diff=list(difflib.unified_diff(current_body.splitlines(),version["content_snapshot"].splitlines(),fromfile="current",tofile="v"+str(version["version_no"]),lineterm=""))
            return self.send_json({"skill_id":item_id,"version_id":version_id,"version_no":version["version_no"],"content_diff":diff,"file_changes":changes,"requires_confirmation":True})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/versions/compare"):
        item_id=self.route_id(); qs=parse_qs(parsed.query); a_id=qs.get("a",[""])[0]; b_id=qs.get("b",[""])[0]
        with S.connect() as con:
            versions=con.execute("SELECT * FROM skill_versions WHERE skill_id=? AND id IN (?,?)",(item_id,a_id,b_id)).fetchall()
            if len(versions)!=2: return self.send_json({"error":cau("routes_content.hai_phien_ban_khong_hop_le")},404)
            by_id={v["id"]:dict(v) for v in versions}; a=by_id[a_id]; b=by_id[b_id]
            import difflib
            diff=list(difflib.unified_diff(a["content_snapshot"].splitlines(),b["content_snapshot"].splitlines(),fromfile="v"+str(a["version_no"]),tofile="v"+str(b["version_no"]),lineterm=""))
            ma={x["path"]:x for x in json.loads(a["manifest_json"] or "[]")}; mb={x["path"]:x for x in json.loads(b["manifest_json"] or "[]")}
            changes=[]
            for path in sorted(set(ma)|set(mb)):
                if path not in ma: kind="added"
                elif path not in mb: kind="removed"
                elif ma[path].get("sha256")!=mb[path].get("sha256"): kind="modified"
                else: continue
                changes.append({"path":path,"change":kind})
            return self.send_json({"a":{"id":a_id,"version_no":a["version_no"]},"b":{"id":b_id,"version_no":b["version_no"]},"content_diff":diff,"file_changes":changes})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/files"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        with S.connect() as con:
            row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
            if not row: return self.send_json({"error":"Item not found"},404)
            if row["type"] != "Skill" or not row["managed_dir"]:
                return self.send_json({"error":cau("routes_content.skill_nay_chua_co_thu_muc_duoc")},409)
            root = (S.SKILL_DIRS / row["managed_dir"]).resolve()
            if root.parent != S.SKILL_DIRS.resolve() or not root.is_dir():
                return self.send_json({"error":cau("routes_content.thu_muc_skill_khong_hop_le_hoac")},409)
            qs = parse_qs(parsed.query)
            rel = qs.get("path", [""])[0]
            if rel:
                candidate = (root / rel).resolve()
                if root not in candidate.parents or not candidate.is_file() or candidate.is_symlink():
                    return self.send_json({"error":cau("routes_content.duong_dan_file_khong_hop_le")},400)
                if candidate.stat().st_size > 200_000:
                    return self.send_json({"error":cau("routes_content.chi_xem_file_van_ban_toi_da")},413)
                try:
                    content = candidate.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    return self.send_json({"error":cau("routes_content.file_khong_phai_van_ban_utf_8")},415)
                if len(content) > 200_000:
                    return self.send_json({"error":cau("routes_content.file_van_ban_vuot_gioi_han_xem")},413)
                return self.send_json({"path":rel,"content":content})
            entries = []
            for path in sorted(root.rglob("*")):
                if path.is_symlink() or not path.is_file(): continue
                resolved = path.resolve()
                if root not in resolved.parents: continue
                entries.append({"path":path.relative_to(root).as_posix(),"size":path.stat().st_size})
                if len(entries) >= 300: break
            return self.send_json({"files":entries,"root":"data/skills/"+row["managed_dir"]})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/links"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        with S.connect() as con:
            row = con.execute("SELECT id, name, status FROM items WHERE id=?", (item_id,)).fetchone()
            if not row or row["status"] == "trashed":
                return self.send_json({"error": "Item not found or trashed"}, 404)
            data = S.get_item_links_two_way(con, item_id)
            data["item_id"] = item_id
            return self.send_json(data)
    if parsed.path == "/api/items/unclassified":
        qs = parse_qs(parsed.query)
        kind = (qs.get("kind", ["all"])[0] or "all").strip()
        with S.connect() as con:
            data = item_suggestions.get_unclassified_summary_and_items(con, kind=kind)
            return self.send_json(data)
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/suggested-links"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        with S.connect() as con:
            row = con.execute("SELECT id, name, status FROM items WHERE id=?", (item_id,)).fetchone()
            if not row or row["status"] == "trashed":
                return self.send_json({"error": "Item not found or trashed"}, 404)
            suggestions = item_suggestions.get_suggested_links(con, item_id, limit=8)
            return self.send_json({"item_id": item_id, "suggestions": suggestions})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/suggested-tags"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        with S.connect() as con:
            row = con.execute("SELECT id, name, status FROM items WHERE id=?", (item_id,)).fetchone()
            if not row or row["status"] == "trashed":
                return self.send_json({"error": "Item not found or trashed"}, 404)
            suggested_tags = item_suggestions.get_suggested_tags(con, item_id, limit=3)
            return self.send_json({"item_id": item_id, "suggested_tags": suggested_tags})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/map-status"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        with S.connect() as con:
            return self.send_json(item_suggestions.get_map_outdated_info(con, item_id))
    if parsed.path.startswith("/api/items/"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error":"Missing item id"},404)
        S.quick_file_scan()   # -
        qs = parse_qs(parsed.query)
        full_hist = qs.get("full_history", ["0"])[0] == "1"
        with S.connect() as con:
            row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
            if not row: return self.send_json({"error":"Item not found"},404)
            d = S.item_dict(row, include_content=True, full_history=full_hist)
            d["links"] = S.get_item_links_two_way(con, item_id)
            d["map_outdated"] = item_suggestions.get_map_outdated_info(con, item_id)
            return self.send_json({"item":d})
    return NOT_HANDLED


def _meta_phien_ban(v):
    try: m = json.loads(v["meta_json"] or "{}")
    except (ValueError, TypeError): m = {}
    return m if isinstance(m, dict) else {}


def _doi_gi(version, older, files_changed):
    """phiên bản này khác bản ngay trước ở đâu: content (nội dung), files (tệp đính kèm), name (tiêu đề), description (mô tả).
 Bản cũ chưa ghi tiêu đề, mô tả thì chỉ so được nội dung và tệp."""
    if older is None: return []
    ch = []
    if version["content_sha256"] != older["content_sha256"]: ch.append("content")
    if files_changed: ch.append("files")
    m1, m0 = _meta_phien_ban(version), _meta_phien_ban(older)
    if m1 and m0:
        if m1.get("name") != m0.get("name"): ch.append("name")
        if m1.get("description") != m0.get("description"): ch.append("description")
    return ch


def post_5(self, data):
    parsed = urlparse(self.path)
    if parsed.path == "/api/projects":
        p_file = S.DATA / "projects.json"
        try: projects = json.loads(p_file.read_text("utf-8")) if p_file.exists() else []
        except Exception: projects = []
        pid = data.get("id") or ("proj-" + uuid.uuid4().hex[:8])
        data["id"] = pid
        existing_idx = next((i for i, p in enumerate(projects) if p.get("id") == pid), -1)
        if existing_idx >= 0: projects[existing_idx] = data
        else: projects.insert(0, data)
        p_file.write_text(json.dumps(projects, ensure_ascii=False, indent=2), "utf-8")
        return self.send_json({"project": data, "ok": True})
    if parsed.path == "/api/projects/delete":
        pid = data.get("id")
        p_file = S.DATA / "projects.json"
        try: projects = json.loads(p_file.read_text("utf-8")) if p_file.exists() else []
        except Exception: projects = []
        projects = [p for p in projects if p.get("id") != pid]
        p_file.write_text(json.dumps(projects, ensure_ascii=False, indent=2), "utf-8")
        return self.send_json({"ok": True})
    if parsed.path == "/api/search-history":
        if not self.headers.get("Origin"):
            return self.send_json({"error": cau("routes_content.chi_ghi_duoc_tu_giao_dien_ai")}, 403)
        with S.connect() as con:
            result = S.sh_apply(con, data if isinstance(data, dict) else {})
        return self.send_json(result)
    return NOT_HANDLED


def post_6(self, data):
    parsed = urlparse(self.path)
    if parsed.path == "/api/task-tags":
        name = str(data.get("name", "")).strip()
        color = str(data.get("color", "")).strip()
        if not color:
            with S.connect() as con: color = mau_nhan.chon_mau_it_dung(con, "task_tags")
        if not name or len(name) > 40: return self.send_json({"error": cau("routes_content.ten_nhan_bat_buoc_toi_da_40")}, 400)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): return self.send_json({"error": cau("routes_content.mau_nhan_phai_la_ma_hex_rrggbb")}, 400)
        tag_id = str(uuid.uuid4())
        stamp = S.now()
        try:
            with S.connect() as con: con.execute("INSERT INTO task_tags(id,name,color,created_at,updated_at) VALUES(?,?,?,?,?)", (tag_id, name, color, stamp, stamp))
        except sqlite3.IntegrityError: return self.send_json({"error": cau("routes_content.ten_nhan_da_ton_tai")}, 409)
        return self.send_json({"tag": {"id": tag_id, "name": name, "color": color, "task_count": 0}}, 201)
    if parsed.path == "/api/tags":
        name=str(data.get("name", "")).strip(); color=str(data.get("color", "")).strip()
        if not color:
            with S.connect() as con: color = mau_nhan.chon_mau_it_dung(con, "tags")
        if not name or len(name)>40: return self.send_json({"error":cau("routes_content.ten_the_bat_buoc_toi_da_40")},400)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): return self.send_json({"error":cau("routes_content.mau_the_phai_la_ma_hex_rrggbb")},400)
        tag_id=str(uuid.uuid4()); stamp=S.now()
        try:
            with S.connect() as con: con.execute("INSERT INTO tags(id,name,color,created_at,updated_at) VALUES(?,?,?,?,?)",(tag_id,name,color,stamp,stamp))
        except sqlite3.IntegrityError: return self.send_json({"error":cau("routes_content.ten_the_da_ton_tai")},409)
        return self.send_json({"tag":{"id":tag_id,"name":name,"color":color,"item_count":0}},201)
    if parsed.path == "/api/item-tags":
        item_id=str(data.get("item_id", "")); tag_id=str(data.get("tag_id", ""))
        with S.connect() as con:
            item=con.execute("SELECT id,status FROM items WHERE id=?",(item_id,)).fetchone()
            tag=con.execute("SELECT id FROM tags WHERE id=?",(tag_id,)).fetchone()
            if not item or item["status"]!="active": return self.send_json({"error":cau("routes_content.chi_gan_the_cho_muc_dang_hoat")},404)
            if not tag: return self.send_json({"error":cau("routes_content.khong_tim_thay_the")},404)
            con.execute("INSERT OR IGNORE INTO item_tags(item_id,tag_id,created_at) VALUES(?,?,?)",(item_id,tag_id,S.now()))
        return self.send_json({"ok":True})
    if parsed.path == "/api/item-links":
        source_id = str(data.get("source_id", "")).strip()
        target_id = str(data.get("target_id", "")).strip()
        relation = str(data.get("relation", "related")).strip() or "related"
        if not source_id or not target_id:
            return self.send_json({"error": cau("routes_content.thieu_source_id_hoac_target_id")}, 400)
        if source_id == target_id:
            return self.send_json({"error": cau("routes_content.khong_the_tu_lien_ket_bai_voi")}, 400)
        with S.connect() as con:
            s_item = con.execute("SELECT id, name, status FROM items WHERE id=?", (source_id,)).fetchone()
            t_item = con.execute("SELECT id, name, status FROM items WHERE id=?", (target_id,)).fetchone()
            if not s_item or s_item["status"] == "trashed":
                return self.send_json({"error": cau("routes_content.bai_nguon_khong_ton_tai_hoac_dang")}, 404)
            if not t_item or t_item["status"] == "trashed":
                return self.send_json({"error": cau("routes_content.bai_dich_khong_ton_tai_hoac_dang")}, 404)
            existing = con.execute("SELECT 1 FROM item_links WHERE source_id=? AND target_id=? AND relation=?",
                                   (source_id, target_id, relation)).fetchone()
            if existing:
                return self.send_json({"error": cau("routes_content.lien_ket_nay_da_ton_tai")}, 409)
            created_stamp = S.now()
            con.execute("INSERT INTO item_links (source_id, target_id, relation, created_at) VALUES (?, ?, ?, ?)",
                        (source_id, target_id, relation, created_stamp))
            S.log(con, "linked", source_id, s_item["name"], van("routes_content.noi_toi_bai") + t_item["name"])
            con.commit()
        return self.send_json({"ok": True, "link": {"source_id": source_id, "target_id": target_id, "relation": relation, "created_at": created_stamp}}, 201)
    if parsed.path in ("/api/item-links/remove", "/api/item-links/delete"):
        source_id = str(data.get("source_id", "")).strip()
        target_id = str(data.get("target_id", "")).strip()
        relation = str(data.get("relation", "")).strip()
        if not source_id or not target_id:
            return self.send_json({"error": cau("routes_content.thieu_source_id_hoac_target_id")}, 400)
        with S.connect() as con:
            s_row = con.execute("SELECT name FROM items WHERE id=?", (source_id,)).fetchone()
            t_row = con.execute("SELECT name FROM items WHERE id=?", (target_id,)).fetchone()
            if relation:
                cur = con.execute("DELETE FROM item_links WHERE source_id=? AND target_id=? AND relation=?", (source_id, target_id, relation))
            else:
                cur = con.execute("DELETE FROM item_links WHERE source_id=? AND target_id=?", (source_id, target_id))
            if cur.rowcount:
                s_name = s_row["name"] if s_row else source_id
                t_name = t_row["name"] if t_row else target_id
                S.log(con, "unlinked", source_id, s_name, van("routes_content.go_lien_ket_toi_bai") + t_name)
            con.commit()
        return self.send_json({"ok": True, "removed": bool(cur.rowcount)})
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/dismiss-suggestion"):
        item_id = self.route_id()
        if not item_id: return self.send_json({"error": "Missing item id"}, 404)
        dismissed_id = str(data.get("dismissed_id", "")).strip()
        if not dismissed_id:
            return self.send_json({"error": cau("routes_content.thieu_dismissed_id")}, 400)
        with S.connect() as con:
            item_suggestions.dismiss_suggestion(con, item_id, dismissed_id)
        return self.send_json({"ok": True, "item_id": item_id, "dismissed_id": dismissed_id})
    if parsed.path == "/api/batch-item-tags":
        pairs = data.get("pairs") if isinstance(data, dict) else data
        if not isinstance(pairs, list):
            return self.send_json({"error": cau("routes_content.du_lieu_phai_la_danh_sach_cap")}, 400)
        added_count = 0
        stamp = S.now()
        with S.connect() as con:
            for p in pairs:
                i_id = str(p.get("item_id", "")).strip()
                t_id = str(p.get("tag_id", "")).strip()
                if i_id and t_id:
                    con.execute("INSERT OR IGNORE INTO item_tags(item_id,tag_id,created_at) VALUES(?,?,?)", (i_id, t_id, stamp))
                    added_count += 1
            con.commit()
        return self.send_json({"ok": True, "added": added_count})
    return NOT_HANDLED


def post_7(self, data):
    parsed = urlparse(self.path)
    if parsed.path.startswith("/api/items/") and (
        parsed.path.endswith("/rule0-approval/challenge") or parsed.path.endswith("/rule0-approval/confirm")
    ):
        # Luồng cấp phiếu duyệt một lần qua giao diện, gắn chặt đúng nội dung/phiên bản đã duyệt
        if (
            not S.is_local(self)
            or not self.headers.get("Origin")
            or S.has_ai_auth_signal(self.headers, data)
        ):
            return self.send_json({"error": cau("routes_content.phieu_duyet_quy_tac_0_chi_giao_dien")}, 403)
        ui_sid = S.verify_ui_session_cookie(self.headers.get("Cookie", ""))
        if not ui_sid:
            return self.send_json({"error": cau("routes_content.phieu_duyet_quy_tac_0_chi_giao_dien")}, 403)
        item_id = self.route_id()
        if not item_id:
            return self.send_json({"error": "Missing item id"}, 404)
        action = str(data.get("action") or "").strip().lower()
        if action not in ("edit", "restore"):
            return self.send_json({"error": "Invalid rule0 approval action"}, 400)
        with S.connect() as con:
            row = con.execute("SELECT * FROM items WHERE id=? AND type='Skill'", (item_id,)).fetchone()
            if not row:
                return self.send_json({"error": "Item not found"}, 404)
            if not S.is_canonical_rule0_config(row["config_json"]):
                return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 400)
            if action == "edit":
                name = str(data.get("name", "")).strip()
                desc = str(data.get("description", "")).strip()
                body = str(data.get("content", ""))
                if not name or len(name) > 120 or len(desc) > 4000 or len(body) > 800000:
                    return self.send_json({"error": "Invalid rule0 content payload"}, 400)
                target_digest = S.rule0_action_digest("edit", name=name, description=desc, content=body)
            else:
                vid = str(data.get("version_id", "")).strip()
                vrow = con.execute("SELECT id, version_no FROM skill_versions WHERE id=? AND skill_id=?", (vid, item_id)).fetchone()
                if not vrow:
                    return self.send_json({"error": cau("routes_content.skill_hoac_phien_ban_khong_hop_le")}, 404)
                target_digest = S.rule0_action_digest("restore", version_id=vid)

            if parsed.path.endswith("/rule0-approval/challenge"):
                ch = S.create_rule0_ui_challenge(ui_sid, item_id, action, target_digest)
                return self.send_json({
                    "ok": True,
                    "action": action,
                    "target_digest": target_digest,
                    **ch,
                })

            # /rule0-approval/confirm
            cid = str(data.get("challenge_id") or "").strip()
            if not S.consume_rule0_ui_challenge(ui_sid, cid, item_id, action, target_digest):
                return self.send_json({"error": cau("routes_content.ma_xac_nhan_quy_tac_0_khong_hop_le")}, 403)
            reason = (
                van("routes_content.duyet_sua_quy_tac_0_macos") if action == "edit"
                else van("routes_content.duyet_khoi_phuc_quy_tac_0_macos") % vrow["version_no"]
            )
            if not S.verify_local_owner(reason):
                return self.send_json({"error": cau("routes_content.chua_xac_thuc_chu_may_quy_tac_0")}, 403)
            backup_path = S.backup_rule0_before_edit(S.WORKSPACE_ROOT)
            if not backup_path:
                return self.send_json({"error": cau("routes_content.khong_sao_luu_duoc_quy_tac_0")}, 409)
            grant = S.issue_rule0_grant(
                con, item_id, action, backup_path, target_digest,
                reason=str(data.get("reason") or ("Chủ sở hữu duyệt " + action + " Quy tắc 0 qua giao diện"))[:300],
                approved_by="Chủ sở hữu",
            )
            S.log(con, "rule0_grant_issued", item_id, row["name"], f"Cấp phiếu duyệt một lần ({action}); sao lưu: {backup_path}")
            return self.send_json({
                "ok": True,
                "action": action,
                "rule0_grant": grant,
                "backup_path": backup_path,
                "target_digest": target_digest,
                "expires_in_sec": 300,
            })
    if parsed.path.startswith("/api/items/") and parsed.path.endswith("/versions/restore"):
        item_id=self.route_id(); version_id=str(data.get("version_id",""))
        if data.get("confirm") is not True:
            return self.send_json({"error":cau("routes_content.can_xac_nhan_khoi_phuc_phien_ban")},400)
        with S.connect() as con:
            row=con.execute("SELECT * FROM items WHERE id=? AND type='Skill'",(item_id,)).fetchone()
            target=con.execute("SELECT * FROM skill_versions WHERE id=? AND skill_id=?",(version_id,item_id)).fetchone()
            if not row or not target: return self.send_json({"error":cau("routes_content.skill_hoac_phien_ban_khong_hop_le")},404)
            # Kiểm tra quyền khôi phục phiên bản cho Quy tắc 0 (gắn chặt với đúng version_id đã duyệt) và nhóm rules
            try:
                _row_cfg_vr = json.loads(row["config_json"] or "{}") or {}
            except ValueError:
                _row_cfg_vr = {}
            _is_r0_vr = S.is_canonical_rule0_config(_row_cfg_vr)
            _is_rule_vr = (
                _is_r0_vr
                or str(_row_cfg_vr.get("workspace_section") or "").strip().lower() == "rules"
                or str(_row_cfg_vr.get("source_rel") or "").replace("\\", "/").strip().lower().startswith("rules/")
            )
            if _is_r0_vr:
                _r0_grant = str(data.get("rule0_grant") or self.headers.get("X-SCM-Rule0-Grant") or "").strip()
                _vr_digest = S.rule0_action_digest("restore", version_id=version_id)
                if not S.consume_rule0_grant(con, _r0_grant, item_id, "restore", _vr_digest):
                    return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 403)
            elif _is_rule_vr:
                if self.resolve_request_author(data) == "Không xác định":
                    return self.send_json({"error": cau("routes_content.khong_co_quyen_sua_quy_tac")}, 403)
            files=con.execute("SELECT * FROM skill_version_files WHERE version_id=? ORDER BY path",(version_id,)).fetchall()
            try:
                manifest=json.loads(target["manifest_json"] or "[]")
            except (TypeError, json.JSONDecodeError):
                return self.send_json({"error":cau("routes_content.manifest_cua_phien_ban_bi_loi")},409)
            if not isinstance(manifest,list) or len(files)!=len(manifest) or len(files)>300:
                return self.send_json({"error":cau("routes_content.phien_ban_thieu_snapshot_tai_nguyen_day")},409)
            manifest_by_path={}
            for entry in manifest:
                if not isinstance(entry,dict):
                    return self.send_json({"error":cau("routes_content.manifest_co_muc_khong_hop_le")},409)
                rel=entry.get("path")
                if not isinstance(rel,str) or not rel or "\\\\" in rel or rel.startswith("/"):
                    return self.send_json({"error":cau("routes_content.duong_dan_manifest_khong_hop_le")},409)
                parts=rel.split("/")
                if len(parts)>12 or any(part in ("",".","..") for part in parts):
                    return self.send_json({"error":cau("routes_content.duong_dan_manifest_khong_hop_le")},409)
                if rel in manifest_by_path or not isinstance(entry.get("size"),int) or entry["size"]<0 or not isinstance(entry.get("sha256"),str):
                    return self.send_json({"error":cau("routes_content.manifest_trung_duong_dan_hoac_metadata_khong")},409)
                manifest_by_path[rel]=entry
            payloads={}
            total=0
            for entry in files:
                rel=str(entry["path"])
                if rel not in manifest_by_path or rel in payloads:
                    return self.send_json({"error":cau("routes_content.snapshot_va_manifest_khong_khop")},409)
                try:
                    blob=base64.b64decode(entry["payload"],validate=True)
                except Exception:
                    return self.send_json({"error":cau("routes_content.payload_snapshot_khong_phai_base64_hop_le")},409)
                digest=hashlib.sha256(blob).hexdigest()
                expected=manifest_by_path[rel]
                if len(blob)!=entry["size"] or digest!=entry["sha256"] or len(blob)!=expected["size"] or digest!=expected["sha256"]:
                    return self.send_json({"error":cau("routes_content.snapshot_bi_loi_kiem_tra_toan_ven")},409)
                total+=len(blob)
                if total>12_000_000: return self.send_json({"error":cau("routes_content.snapshot_vuot_gioi_han_12_mb")},413)
                payloads[rel]=blob
            if set(payloads)!=set(manifest_by_path):
                return self.send_json({"error":cau("routes_content.snapshot_khong_chua_du_cac_tai_nguyen")},409)
            snapshot_content=target["content_snapshot"]
            if hashlib.sha256(snapshot_content.encode("utf-8")).hexdigest()!=target["content_sha256"]:
                return self.send_json({"error":cau("routes_content.snapshot_noi_dung_skill_md_bi_loi")},409)
            if "SKILL.md" in payloads:
                try: payloads["SKILL.md"].decode("utf-8")
                except UnicodeDecodeError: return self.send_json({"error":cau("routes_content.skill_md_trong_snapshot_khong_phai_utf")},409)

            root=None
            raw_root=None
            existing_entries=[]
            if row["managed_dir"]:
                managed_dir=str(row["managed_dir"])
                if managed_dir in (".","..") or "/" in managed_dir or "\\\\" in managed_dir or S.SKILL_DIRS.is_symlink():
                    return self.send_json({"error":cau("routes_content.ten_thu_muc_skill_khong_an_toan")},409)
                raw_root=S.SKILL_DIRS / managed_dir
                if raw_root.is_symlink():
                    return self.send_json({"error":cau("routes_content.thu_muc_skill_la_symlink_khoi_phuc")},409)
                root=raw_root.resolve()
                if root.parent!=S.SKILL_DIRS.resolve() or not root.is_dir():
                    return self.send_json({"error":cau("routes_content.thu_muc_skill_khong_nam_trong_vung")},409)
                try:
                    existing_entries=list(root.rglob("*"))
                    if any(entry.is_symlink() for entry in existing_entries):
                        return self.send_json({"error":cau("routes_content.thu_muc_skill_chua_symlink_khoi_phuc")},409)
                    for existing in existing_entries:
                        resolved=existing.resolve()
                        if resolved!=root and root not in resolved.parents:
                            return self.send_json({"error":cau("routes_content.phat_hien_duong_dan_thoat_khoi_thu")},409)
                except OSError:
                    return self.send_json({"error":cau("routes_content.khong_the_kiem_tra_an_toan_toan")},409)
                for rel in payloads:
                    destination=(root / rel).resolve()
                    if root not in destination.parents:
                        return self.send_json({"error":cau("routes_content.duong_dan_dich_khong_hop_le")},409)
            elif payloads:
                return self.send_json({"error":cau("routes_content.skill_chua_co_thu_muc_quan_ly")},409)

            content_path=S.safe_content_path(row["content_file"])
            raw_content_path=S.FILES / str(row["content_file"])
            if raw_content_path.is_symlink():
                return self.send_json({"error":cau("routes_content.tep_noi_dung_skill_la_symlink_khoi")},409)
            transaction = (
                S.rule0_write_transaction(con, content_path, S.FILES / f"{item_id}.md", root)
                if _is_r0_vr else nullcontext()
            )
            try:
                with transaction as canon_r0:
                    token=uuid.uuid4().hex
                    stage_root=(S.SKILL_DIRS / (".restore-stage-"+token)) if root else None
                    backup_root=(S.SKILL_DIRS / (".restore-backup-"+token)) if root else None
                    stage_content=S.FILES / (".restore-content-"+token+".tmp")
                    backup_content=S.FILES / (".restore-content-backup-"+token+".tmp")
                    root_backed=False; content_backed=False; root_installed=False; content_installed=False
                    try:
                        if stage_root:
                            stage_root.mkdir()
                            for rel,blob in payloads.items():
                                out=stage_root.joinpath(*rel.split("/"))
                                out.parent.mkdir(parents=True,exist_ok=True)
                                out.write_bytes(blob)
                        stage_content.write_text(snapshot_content,encoding="utf-8")
                        S.record_skill_version(con,row,"before_restore",force=True)
                        try:
                            if root:
                                os.replace(root,backup_root); root_backed=True
                            if content_path.exists():
                                os.replace(content_path,backup_content); content_backed=True
                            if stage_root:
                                os.replace(stage_root,root); root_installed=True
                            os.replace(stage_content,content_path); content_installed=True
                        except Exception:
                            if content_installed and content_path.exists(): content_path.unlink()
                            elif content_backed and content_path.exists(): content_path.unlink()
                            if content_backed and backup_content.exists(): os.replace(backup_content,content_path)
                            if root_installed and root and root.exists(): shutil.rmtree(root)
                            if root_backed and backup_root and backup_root.exists(): os.replace(backup_root,root)
                            raise
                        if content_backed and backup_content.exists():
                            try: backup_content.unlink()
                            except OSError: pass
                        if root_backed and backup_root and backup_root.exists():
                            try: shutil.rmtree(backup_root)
                            except OSError: pass
                    finally:
                        if stage_root and stage_root.exists(): shutil.rmtree(stage_root,ignore_errors=True)
                        if stage_content.exists(): stage_content.unlink(missing_ok=True)
                    meta_back = _meta_phien_ban(target)   # bản mới có ghi tiêu đề, mô tả thì trả lại luôn; bản cũ chưa ghi thì chỉ trả nội dung
                    if meta_back.get("name"):
                        con.execute("UPDATE items SET name=?,description=?,updated_at=? WHERE id=?",(str(meta_back["name"])[:120],str(meta_back.get("description") or "")[:4000],S.now(),item_id))
                    else:
                        con.execute("UPDATE items SET updated_at=? WHERE id=?",(S.now(),item_id))
                    if _row_cfg_vr.get("source_file") or _is_r0_vr:
                        try:
                            _upd_vr = con.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
                            _sec_vr = _row_cfg_vr.get("workspace_section", "skills")
                            _tags_vr = [r[0] for r in con.execute("SELECT t.name FROM item_tags it JOIN tags t ON it.tag_id=t.id WHERE it.item_id=?", (item_id,)).fetchall()]
                            fwe.write_item_to_disk(
                                con, item_id, _upd_vr["name"], _upd_vr["description"] or "", snapshot_content, _sec_vr,
                                tags=_tags_vr, files_dir=S.FILES, now_fn=S.now, author="Chủ sở hữu",
                                action="Khôi phục phiên bản v" + str(target["version_no"]), rule0_path=canon_r0,
                            )
                            if canon_r0 is not None:
                                disk_body = S.ai_start_api._body(canon_r0.read_text(encoding="utf-8"))
                                if not disk_body or disk_body != S.ai_start_api._body(snapshot_content):
                                    raise OSError("Nội dung tệp Quy tắc 0 gốc không khớp sau khi khôi phục")
                        except Exception as _vr_werr:
                            if canon_r0 is not None:
                                raise
                            print("RESTORE_WRITE_DISK_ERR:", _vr_werr)
                    S.log(con,"skill_version_restored",item_id,row["name"],"Restored v"+str(target["version_no"]))
            except Exception as exc:
                if not _is_r0_vr:
                    raise
                return self.send_json({"error": cau("routes_content.khong_ghi_duoc_tep_quy_tac_0_goc") % str(exc)[:180]}, 500)
            return self.send_json({"ok":True,"skill_id":item_id,"version_no":target["version_no"],"files_restored":len(payloads),"meta_restored":bool(meta_back.get("name"))})
    return NOT_HANDLED


def post_8(self, data):
    parsed = urlparse(self.path)
    if parsed.path == "/api/items":
        typ = str(data.get("type","")).strip()
        name = str(data.get("name","")).strip()
        desc = str(data.get("description","")).strip()
        body = str(data.get("content",""))
        config = data.get("config", {})
        enabled = 1 if data.get("enabled", True) else 0
        if not isinstance(config, dict): return self.send_json({"error":"Config must be an object"},400)
        if typ not in S.ALLOWED_TYPES: return self.send_json({"error":"Unsupported item type"},400)
        if not name or len(name)>120: return self.send_json({"error":"Name is required (max 120 characters)"},400)
        if len(desc)>4000 or len(body)>800000: return self.send_json({"error":"Description or content is too long"},400)
        author = self.resolve_request_author(data)
        # Không cho phép tạo trùng Quy tắc 0 qua HTTP và kiểm tra quyền ghi nhóm Quy tắc (rules)
        req_sec_create = str(config.get("workspace_section") or config.get("section") or "").strip().lower()
        req_srel_create = str(config.get("source_rel") or "").replace("\\", "/").strip().lower()
        if S.is_canonical_rule0_config(config):
            return self.send_json({"error": cau("routes_import.khong_cho_nhap_vao_rules")}, 403)
        if req_sec_create == "rules" or req_srel_create.startswith("rules/"):
            if author == "Không xác định":
                return self.send_json({"error": cau("routes_content.khong_co_quyen_sua_quy_tac")}, 403)
        if typ == "Tool":
            tool_entry = dict(config)
            tool_entry["description"] = desc
            tool_entry["disabled"] = not bool(enabled)
            try:
                res = S.apply_mcp_json_config({"mcpServers": {name: tool_entry}}, author=author)
                created_item = res["items"][0]
                if body:
                    try:
                        S.safe_content_path(created_item["content_file"]).write_text(body, encoding="utf-8")
                    except Exception:
                        pass
                created_item["content"] = body
                return self.send_json({"item": created_item}, 201)
            except ValueError as exc:
                msg = str(exc)
                code = 409 if ("đã tồn tại" in msg.lower() or "bị trùng" in msg.lower()) else 400
                return self.send_json({"error": msg}, code)
            except Exception as exc:
                return self.send_json({"error": f"Không thể tạo MCP Server: {str(exc)[:200]}"}, 500)
        item_id = str(uuid.uuid4())
        ext = ".md" if typ == "Skill" else ".txt"
        filename = item_id + ext
        S.safe_content_path(filename).write_text(body,encoding="utf-8")
        action_note = str(data.get("action_note") or van("routes_content.tao_bai_viet")).strip()
        init_hist_list = [{"at": S.now()[:16].replace("T", " "), "by": author, "action": action_note}]
        initial_history = json.dumps(init_hist_list, ensure_ascii=False)
        with S.connect() as con:
            cols_items = {r[1] for r in con.execute("PRAGMA table_info(items)").fetchall()}
            if "created_by" in cols_items and "updated_by" in cols_items and "history_json" in cols_items:
                con.execute("INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json,created_by,updated_by,history_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (item_id,typ,name,desc,"active",filename,S.now(),S.now(),None,enabled,json.dumps(config,ensure_ascii=False),author,author,initial_history))
            else:
                con.execute("INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (item_id,typ,name,desc,"active",filename,S.now(),S.now(),None,enabled,json.dumps(config,ensure_ascii=False)))
            if typ == "Skill":
                try:
                    sec = config.get("workspace_section", "skills")
                    fwe.write_item_to_disk(con, item_id, name, desc, body, sec, tags=[], files_dir=S.FILES, now_fn=S.now, author=author, action=action_note, history=init_hist_list)
                except Exception as _w_err:
                    print("WRITE_DISK_ERR:", _w_err)
            S.log(con,"created",item_id,name,"Created locally")
            row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
        return self.send_json({"item":S.item_dict(row,True)},201)
    parts = [p for p in parsed.path.split("/") if p]
    if parsed.path == "/api/pins/order":
        ids = data.get("ids")
        if not isinstance(ids, list) or len(ids) > 1000 or any(not isinstance(item_id, str) or not item_id for item_id in ids):
            return self.send_json({"error":cau("routes_content.danh_sach_thu_tu_ghim_khong_hop")},400)
        if len(ids) != len(set(ids)):
            return self.send_json({"error":cau("routes_content.danh_sach_thu_tu_ghim_bi_trung")},400)
        with S.connect() as con:
            rows = con.execute("SELECT id,pin_locked,pin_order,pinned_at FROM items WHERE type='Skill' AND status='active' AND pinned=1 ORDER BY COALESCE(pin_order,2147483647),pinned_at DESC,id").fetchall()
            row_by_id = {row["id"]: row for row in rows}
            if any(item_id not in row_by_id for item_id in ids):
                return self.send_json({"error":cau("routes_content.co_tep_md_da_ghim_khong_con")},409)
            incoming_ids = set(ids)
            selected_positions = [index for index, row in enumerate(rows) if row["id"] in incoming_ids]
            if len(selected_positions) != len(ids):
                return self.send_json({"error":cau("routes_content.thu_tu_ghim_khong_khop_du_lieu")},409)
            sequence = [row["id"] for row in rows]
            # Manual sorting may move locked pins too; their lock still protects
            # their resulting position from later automatic pin operations.
            for index, item_id in zip(selected_positions, ids): sequence[index] = item_id
            con.executemany("UPDATE items SET pin_order=? WHERE id=?", ((index, item_id) for index, item_id in enumerate(sequence)))
            con.commit()
            result = [{"id": item_id, "pin_order": index} for index, item_id in enumerate(sequence)]
        return self.send_json({"ok":True,"items":result})
    if len(parts)==4 and parts[:2]==["api","items"]:
        item_id, action = parts[2], parts[3]
        with S.connect() as con:
            row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
            if not row: return self.send_json({"error":"Item not found"},404)
            name = row["name"]
            if action == "test":
                if row["type"] != "Tool": return self.send_json({"error":"Endpoint test is available for Tool records only"},400)
                cfg = json.loads(row["config_json"] or "{}")
                endpoint = str(cfg.get("endpoint", "")).strip()
                parts_url = urlsplit(endpoint)
                if parts_url.scheme not in ("http","https") or not parts_url.hostname:
                    return self.send_json({"error":cau("routes_content.cau_hinh_tool_can_truong_endpoint_la")},400)
                try:
                    req = Request(endpoint, method="GET", headers={"User-Agent":"s-core-local/1.0"})
                    with urlopen(req, timeout=3) as response:
                        result = {"ok": True, "status": response.status, "endpoint": endpoint, "message":"HTTP endpoint reachable"}
                except Exception as exc:
                    result = {"ok": False, "endpoint": endpoint, "message": str(exc)[:250]}
                S.log(con,"connection_test",item_id,name,json.dumps(result,ensure_ascii=False))
                return self.send_json(result,200)
            if action == "toggle":
                enabled = 0 if row["enabled"] else 1
                con.execute("UPDATE items SET enabled=?,updated_at=? WHERE id=?",(enabled,S.now(),item_id))
                if row["type"] == "Tool":
                    if not enabled:
                        S.close_mcp_session(item_id)
                        with S.MCP_MANUAL_SUPPRESS_LOCK:
                            S.MCP_MANUAL_SUPPRESS.add(item_id)
                    else:
                        with S.MCP_MANUAL_SUPPRESS_LOCK:
                            S.MCP_MANUAL_SUPPRESS.discard(item_id)
                        port = int(os.environ.get("S_CORE_PORT", "18777"))
                        threading.Thread(target=S._auto_connect_one_mcp, args=(item_id, port),
                                         daemon=True, name="mcp-manual-enable-" + item_id[:8]).start()
                S.log(con,"disabled" if not enabled else "enabled",item_id,name,"Enabled state changed; Tool suppression lasts until next backend startup")
            elif action in ("pin", "unpin"):
                if row["type"] != "Skill": return self.send_json({"error":cau("routes_content.chi_ghim_duoc_kien_thuc_quy_tac")},400)
                if row["status"] != "active": return self.send_json({"error":cau("routes_content.chi_ghim_duoc_muc_dang_hoat_dong")},409)
                on = 1 if action == "pin" else 0
                if bool(row["pinned"]) == bool(on): return self.send_json({"item":S.item_dict(row)})
                pins = con.execute("SELECT id,pin_locked FROM items WHERE type='Skill' AND status='active' AND pinned=1 ORDER BY COALESCE(pin_order,2147483647),pinned_at DESC,id").fetchall()
                sequence = [pin["id"] for pin in pins]
                if on:
                    locked_at = {index: pin["id"] for index, pin in enumerate(pins) if pin["pin_locked"]}
                    movable = [pin["id"] for pin in pins if not pin["pin_locked"]]
                    movable.insert(0, item_id)
                    con.execute("UPDATE items SET pinned=1,pinned_at=?,pin_locked=0 WHERE id=?",(S.activity_now(),item_id))
                    next_sequence = []
                    for index in range(len(pins) + 1):
                        next_sequence.append(locked_at[index] if index in locked_at else movable.pop(0))
                    sequence = next_sequence
                else:
                    sequence = [pin_id for pin_id in sequence if pin_id != item_id]
                    con.execute("UPDATE items SET pinned=0,pinned_at=NULL,pin_locked=0,pin_order=NULL WHERE id=?",(item_id,))
                con.executemany("UPDATE items SET pin_order=? WHERE id=?", ((index, pin_id) for index, pin_id in enumerate(sequence)))
                # Pin changes do not update updated_at.
                S.log(con,"pinned" if on else "unpinned",item_id,name,van("routes_content.ghim_len_dau_danh_sach") if on else van("routes_content.bo_ghim"))
                con.commit()   # lưu xong rồi mới trả lời, để tải lại ngay vẫn thấy đúng
            elif action in ("pin-lock", "pin-unlock"):
                if row["type"] != "Skill": return self.send_json({"error":cau("routes_content.chi_khoa_ghim_duoc_kien_thuc_quy")},400)
                if row["status"] != "active" or not row["pinned"]: return self.send_json({"error":cau("routes_content.chi_khoa_muc_dang_duoc_ghim")},409)
                locked = 1 if action == "pin-lock" else 0
                con.execute("UPDATE items SET pin_locked=? WHERE id=?",(locked,item_id))
                S.log(con,"pin_locked" if locked else "pin_unlocked",item_id,name,van("routes_content.khoa_vi_tri_ghim") if locked else van("routes_content.mo_khoa_vi_tri_ghim"))
                con.commit()
            elif action == "archive":
                if S.is_canonical_rule0_config(row["config_json"]):
                    return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 403)
                if row["status"]=="trashed": return self.send_json({"error":"Restore item before archiving"},409)
                con.execute("UPDATE items SET status='archived',updated_at=? WHERE id=?",(S.now(),item_id))
                S.close_mcp_session(item_id)
                S.log(con,"archived",item_id,name,"File preserved")
            elif action == "unarchive":
                if row["status"] != "archived": return self.send_json({"error":"Only archived items can be restored to Workspace"},409)
                con.execute("UPDATE items SET status='active',updated_at=? WHERE id=?",(S.now(),item_id))
                S.log(con,"unarchived",item_id,name,"Returned to active Workspace")
            elif action == "trash":
                if S.is_canonical_rule0_config(row["config_json"]):
                    return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 403)
                if row["status"]=="trashed": return self.send_json({"error":"Already in trash"},409)
                try:
                    _cfg_tr = json.loads(row["config_json"] or "{}")
                except Exception:
                    _cfg_tr = {}
                _sf_tr = _cfg_tr.get("source_file")
                _moved_tr = False
                if _sf_tr and not _cfg_tr.get("extra_rule"):
                    _moved_tr, _tname = S._move_source_to_app_trash(item_id, _sf_tr)
                    if _moved_tr and _tname:
                        _cfg_tr["trashed_source_file"] = _tname
                con.execute("UPDATE items SET status='trashed',status_before_trash=?,deleted_at=?,updated_at=?,config_json=? WHERE id=?",(row["status"],S.now(),S.now(),json.dumps(_cfg_tr,ensure_ascii=False),item_id))
                S.close_mcp_session(item_id)
                S.log(con,"trashed",item_id,name,"Source file moved to app trash for recovery" if _moved_tr else "Metadata and managed file preserved for recovery")
            elif action == "restore":
                if row["status"]!="trashed": return self.send_json({"error":"Only trashed items can be restored"},409)
                back = "archived" if (row["status_before_trash"] if "status_before_trash" in row.keys() else None) == "archived" else "active"
                try:
                    _cfg_rs = json.loads(row["config_json"] or "{}")
                except Exception:
                    _cfg_rs = {}
                _tname_rs = _cfg_rs.get("trashed_source_file")
                _renamed_rs = False
                if _tname_rs:
                    _ok_rs, _new_sf, _new_rel, _renamed_rs = S._restore_source_from_app_trash(_cfg_rs.get("source_file"), _tname_rs)
                    if _ok_rs:
                        _cfg_rs["source_file"] = _new_sf
                        _cfg_rs["source_rel"] = _new_rel
                        _cfg_rs.pop("trashed_source_file", None)
                con.execute("UPDATE items SET status=?,status_before_trash=NULL,deleted_at=NULL,updated_at=?,config_json=? WHERE id=?",(back,S.now(),json.dumps(_cfg_rs,ensure_ascii=False),item_id))
                _rs_detail = ("Restored to archive" if back == "archived" else "Restored to active workspace") + (" (renamed to avoid overwrite)" if _renamed_rs else "")
                S.log(con,"restored",item_id,name,_rs_detail)
            elif action == "duplicate":
                if S.is_canonical_rule0_config(row["config_json"]):
                    return self.send_json({"error": cau("routes_content.quy_tac_0_khoa_sua_http")}, 403)
                new_id = str(uuid.uuid4())
                old_path = S.safe_content_path(row["content_file"])
                new_filename = new_id + old_path.suffix
                S.safe_content_path(new_filename).write_text(old_path.read_text(encoding="utf-8") if old_path.exists() else "",encoding="utf-8")
                new_name = (name + " copy")[:120]
                con.execute("INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (new_id,row["type"],new_name,row["description"],"active",new_filename,S.now(),S.now(),None,row["enabled"],row["config_json"]))
                S.log(con,"duplicated",new_id,new_name,"Copied from "+item_id)
                new_row=con.execute("SELECT * FROM items WHERE id=?",(new_id,)).fetchone()
                return self.send_json({"item":S.item_dict(new_row,True)},201)
            elif action == "backup":
                dest = S.BACKUPS / ("workspace-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db")
                backup_con = sqlite3.connect(dest)
                try: con.backup(backup_con)
                finally: backup_con.close()
                S.log(con,"backup",item_id,name,"Database backup: "+dest.name)
                return self.send_json({"ok":True,"backup":str(dest)})
            else:
                return self.send_json({"error":"Unknown action"},404)
            updated = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
            response = {"item":S.item_dict(updated)}
            if action in ("pin", "unpin"):
                response["pins"] = [dict(pin) for pin in con.execute(
                    "SELECT id,pinned,pinned_at,pin_locked,pin_order FROM items WHERE type='Skill' AND status='active' AND pinned=1 ORDER BY COALESCE(pin_order,2147483647),pinned_at DESC,id"
                ).fetchall()]
            return self.send_json(response)
    return NOT_HANDLED


def put_10(self):
    parsed = urlparse(self.path)
    if parsed.path.startswith("/api/task-tags/"):
        tag_id=unquote(parsed.path[len("/api/task-tags/"):])
        try:
            data=self.read_json(); name=str(data.get("name", "")).strip(); color=str(data.get("color", "#8b5cf6")).strip()
            if not name or len(name)>40: return self.send_json({"error":cau("routes_content.ten_nhan_bat_buoc_toi_da_40")},400)
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): return self.send_json({"error":cau("routes_content.mau_nhan_phai_la_ma_hex_rrggbb")},400)
            with S.connect() as con:
                old_row=con.execute("SELECT name FROM task_tags WHERE id=?",(tag_id,)).fetchone()
                cur=con.execute("UPDATE task_tags SET name=?,color=?,updated_at=? WHERE id=?",(name,color,S.now(),tag_id))
                if not cur.rowcount: return self.send_json({"error":cau("routes_content.khong_tim_thay_nhan")},404)
                if old_row and old_row["name"] != name:
                    con.execute("UPDATE tasks SET category=? WHERE category=? COLLATE NOCASE", (name, old_row["name"]))
                row=con.execute("SELECT id,name,color,created_at,updated_at FROM task_tags WHERE id=?",(tag_id,)).fetchone()
            return self.send_json({"tag":dict(row)})
        except sqlite3.IntegrityError: return self.send_json({"error":cau("routes_content.ten_nhan_da_ton_tai")},409)
        except (ValueError,json.JSONDecodeError) as e: return self.send_json({"error":str(e)},400)
    if parsed.path.startswith("/api/tags/"):
        tag_id=unquote(parsed.path[len("/api/tags/"):])
        try:
            data=self.read_json(); name=str(data.get("name", "")).strip(); color=str(data.get("color", "#64748b")).strip()
            if not name or len(name)>40: return self.send_json({"error":cau("routes_content.ten_the_bat_buoc_toi_da_40")},400)
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): return self.send_json({"error":cau("routes_content.mau_the_phai_la_ma_hex_rrggbb")},400)
            with S.connect() as con:
                cur=con.execute("UPDATE tags SET name=?,color=?,updated_at=? WHERE id=?",(name,color,S.now(),tag_id))
                if not cur.rowcount: return self.send_json({"error":cau("routes_content.khong_tim_thay_the")},404)
                row=con.execute("SELECT id,name,color,created_at,updated_at FROM tags WHERE id=?",(tag_id,)).fetchone()
            return self.send_json({"tag":dict(row)})
        except sqlite3.IntegrityError: return self.send_json({"error":cau("routes_content.ten_the_da_ton_tai")},409)
        except (ValueError,json.JSONDecodeError) as e: return self.send_json({"error":str(e)},400)
    return NOT_HANDLED


def delete_11(self):
    parsed = urlparse(self.path)
    if parsed.path.startswith("/api/task-tags/"):
        tag_id=unquote(parsed.path[len("/api/task-tags/"):])
        with S.connect() as con:
            old_row=con.execute("SELECT name FROM task_tags WHERE id=?",(tag_id,)).fetchone()
            cur=con.execute("DELETE FROM task_tags WHERE id=?",(tag_id,))
            if not cur.rowcount: return self.send_json({"error":cau("routes_content.khong_tim_thay_nhan")},404)
            if old_row:
                con.execute("UPDATE tasks SET category='' WHERE category=? COLLATE NOCASE", (old_row["name"],))
        return self.send_json({"ok":True,"deleted":tag_id})
    if parsed.path.startswith("/api/tags/"):
        tag_id=unquote(parsed.path[len("/api/tags/"):])
        with S.connect() as con:
            cur=con.execute("DELETE FROM tags WHERE id=?",(tag_id,))
            if not cur.rowcount: return self.send_json({"error":cau("routes_content.khong_tim_thay_the")},404)
        return self.send_json({"ok":True,"deleted":tag_id})
    if parsed.path == "/api/item-tags":
        try:
            data=self.read_json(); item_id=str(data.get("item_id", "")); tag_id=str(data.get("tag_id", ""))
            with S.connect() as con: cur=con.execute("DELETE FROM item_tags WHERE item_id=? AND tag_id=?",(item_id,tag_id))
            return self.send_json({"ok":True,"removed":bool(cur.rowcount)})
        except (ValueError,json.JSONDecodeError) as e: return self.send_json({"error":str(e)},400)
    if parsed.path == "/api/item-links":
        try:
            data = self.read_json()
            source_id = str(data.get("source_id", "")).strip()
            target_id = str(data.get("target_id", "")).strip()
            relation = str(data.get("relation", "")).strip()
            if not source_id or not target_id:
                return self.send_json({"error": cau("routes_content.thieu_source_id_hoac_target_id")}, 400)
            with S.connect() as con:
                s_row = con.execute("SELECT name FROM items WHERE id=?", (source_id,)).fetchone()
                t_row = con.execute("SELECT name FROM items WHERE id=?", (target_id,)).fetchone()
                if relation:
                    cur = con.execute("DELETE FROM item_links WHERE source_id=? AND target_id=? AND relation=?", (source_id, target_id, relation))
                else:
                    cur = con.execute("DELETE FROM item_links WHERE source_id=? AND target_id=?", (source_id, target_id))
                if cur.rowcount:
                    s_name = s_row["name"] if s_row else source_id
                    t_name = t_row["name"] if t_row else target_id
                    S.log(con, "unlinked", source_id, s_name, van("routes_content.go_lien_ket_toi_bai") + t_name)
                con.commit()
                return self.send_json({"ok": True, "removed": bool(cur.rowcount)})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error": str(e)}, 400)
    return NOT_HANDLED


# mục mới nhất của sổ thay đổi, lấy tự động (không số phiên bản viết tay)
_VERSION_RE = re.compile(r"^###\s+(\d{2})/(\d{2})/(\d{4})\s+(\d{2}):(\d{2})\s*·\s*CV-(\d+)", re.M)


def latest_version(changelog_text):
    """Mục đầu tiên dạng '### dd/mm/yyyy HH:MM · CV-n · AI' (mới nhất nằm trên cùng). Trả None nếu không có."""
    m = _VERSION_RE.search(changelog_text or "")
    if not m:
        return None
    d, mo, y, hh, mi, cv = m.groups()
    return {"luc": "%s-%s-%sT%s:%s:00" % (y, mo, d, hh, mi), "cv": "CV-" + cv, "cv_so": int(cv)}


_GIO_GIT_NHO = {}


def gio_ghi_git_that(cv_so, ws):
    """giờ ghi git thật (giờ máy, dạng ISO không múi giờ) của lần ghi mới nhất mang mã CV-n; None nếu không tìm được."""
    khoa = (cv_so, str(ws))
    c = _GIO_GIT_NHO.get(khoa)
    if c and time.time() - c[1] < 60:      # nhớ 60 giây để không gọi git mỗi lần tải trang
        return c[0]
    kq = None
    try:
        r = subprocess.run(["git", "-C", str(ws), "log", "-1", "--format=%cI", "--grep=^CV-%d:" % cv_so], capture_output=True, text=True, timeout=10)
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out:
            kq = datetime.fromisoformat(out).astimezone().replace(tzinfo=None, second=0, microsecond=0)
    except Exception:
        kq = None
    if kq is not None:
        _GIO_GIT_NHO[khoa] = (kq, time.time())
    return kq


def latest_version_that(changelog_text, ws, now=None):
    """như latest_version nhưng giờ lấy theo lần ghi git thật của mã CV đó (không tin giờ AI tự gõ), và không muộn hơn giờ hiện tại."""
    v = latest_version(changelog_text)
    if not v:
        return None
    now = (now or datetime.now()).replace(second=0, microsecond=0)
    try:
        gio = gio_ghi_git_that(v["cv_so"], ws) or datetime.fromisoformat(v["luc"])
    except ValueError:
        gio = now
    v["luc"] = min(gio, now).strftime("%Y-%m-%dT%H:%M:00")
    return v


def get_version(self):
    parsed = urlparse(self.path)
    if parsed.path != "/api/version":
        return NOT_HANDLED
    info = {"luc": "", "cv": "", "tieu_de": "", "cho_khoi_dong_lai": False}
    try:
        text = (S.ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")
        mt = (S.ROOT / "docs" / "CHANGELOG.md").stat().st_mtime
        v = latest_version_that(text, S.WORKSPACE_ROOT)
        if v:
            info.update({"luc": v["luc"], "cv": v["cv"]})
            try:
                with S.connect() as con:
                    r = con.execute("SELECT title FROM tasks WHERE id=?", (v["cv_so"],)).fetchone()
                if r and r[0]:
                    info["tieu_de"] = re.sub(r"^\s*\[[^\]]*\]\s*", "", str(r[0])).strip()
            except Exception:
                pass
        started = getattr(S, "PROCESS_STARTED", 0)
        info["cho_khoi_dong_lai"] = bool(started and mt > started + 1)
    except Exception:
        pass
    return self.send_json(info)
