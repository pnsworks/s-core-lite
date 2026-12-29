"""Đường dẫn nhập của Handler: nhập ZIP kỹ năng, nhập Markdown, nhập dữ liệu, xuất (tách từ server.py)."""
from urllib.parse import urlparse, parse_qs, unquote
from pathlib import Path
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
import zipfile, io as _io, difflib as _difflib
from thong_bao import cau, van
import skill_guard

S = None   # module server, gắn bằng bind
NOT_HANDLED = object()   # hàm nhóm trả giá trị này khi không có đường dẫn nào khớp

_SPOOFABLE_CFG_KEYS = frozenset({
    "origin", "trust_level", "import_source", "imported_at",
    "security_scan", "package_sha256", "archive_sha256", "content_sha256",
    "source_file", "source_rel", "extra_rule",
})


def _cfg_targets_rules(cfg, text=""):
    """Kiểm tra phía máy chủ: gói nhập có nhắm vào nhóm rules hay không (không tin client)."""
    if isinstance(cfg, dict):
        sec = str(cfg.get("workspace_section") or cfg.get("section") or "").strip().lower()
        if sec == "rules":
            return True
        for k in ("source_rel", "source_file"):
            v = str(cfg.get(k) or "").replace("\\", "/").strip().lower()
            if v.startswith("rules/") or "/rules/" in v:
                return True
    if text and skill_guard.frontmatter_claims_rules(text):
        return True
    return False


def _sanitize_import_cfg(cfg):
    """Loại bỏ các trường nguồn gốc/độ tin cậy do gói nhập tự khai."""
    if not isinstance(cfg, dict):
        return {}
    return {k: v for k, v in cfg.items() if k not in _SPOOFABLE_CFG_KEYS}


def _check_risk_override(handler, data):
    """Chỉ Chủ sở hữu thao tác qua giao diện mới được xác nhận bỏ qua cảnh báo mức nghiêm trọng.
    Trả (allowed: bool, err_status: int, err_msg: str)."""
    if not data.get("confirm_risk"):
        return False, 400, ""
    author = handler.resolve_request_author(data) if hasattr(handler, "resolve_request_author") else "Không xác định"
    if author != "Chủ sở hữu":
        return False, 403, cau("routes_import.chi_owner_duoc_duyet_ngoai_le_nhap")
    return True, 200, ""


def _critical_summary(scan_res):
    ids = sorted({f["pattern_id"] for f in (scan_res.get("findings") or []) if f.get("severity") == "critical"})
    return ", ".join(ids[:4]) if ids else "nghiêm trọng"


def bind(server_module):
    global S
    S = server_module


def get_1(self):
    parsed = urlparse(self.path)
    if parsed.path == "/api/export":
        qs = parse_qs(parsed.query); typ = qs.get("type", [""])[0]
        with S.connect() as con:
            rows = con.execute("SELECT * FROM items WHERE status != 'trashed' AND (? = '' OR type = ?) ORDER BY created_at",(typ,typ)).fetchall()
            items = [S.item_dict(r,True) for r in rows]
            links = [dict(r) for r in con.execute("SELECT l.* FROM item_links l JOIN items s ON s.id=l.source_id JOIN items t ON t.id=l.target_id WHERE s.status != 'trashed' AND t.status != 'trashed'").fetchall()]
            return self.send_json({"format":"s-core-export-v1","exported_at":S.now(),"items":items,"links":links})
    if parsed.path == "/api/skills/import-info":
        return self.send_json({"ok":True,"max_upload_bytes":12_000_000,"storage":str(S.SKILL_DIRS),"policy":"copy-only; source archive is not modified"})
    return NOT_HANDLED


def post_2(self, data):
    parsed = urlparse(self.path)
    if parsed.path == "/api/skills/import-zip":
        encoded = data.get("zip_base64", "")
        if not isinstance(encoded, str) or not encoded:
            return self.send_json({"error":cau("routes_import.chon_file_zip_skill_de_nhap")},400)
        if len(encoded) > 12_000_000 * 4 // 3 + 8:
            return self.send_json({"error":cau("routes_import.zip_vuot_gioi_han_12_mb")},413)
        try:
            archive_bytes = base64.b64decode(encoded, validate=True)
            zf = zipfile.ZipFile(io.BytesIO(archive_bytes))
        except Exception:
            return self.send_json({"error":cau("routes_import.file_zip_khong_hop_le")},400)
        files = {}
        total_size = 0
        skill_md = None
        for info in zf.infolist():
            if info.is_dir(): continue
            name = info.filename.replace("\\", "/")
            parts = [p for p in name.split("/") if p not in ("", ".")]
            if not parts or any(p == ".." for p in parts) or name.startswith("/") or "\\x00" in name:
                return self.send_json({"error":cau("routes_import.zip_chua_duong_dan_khong_an_toan")},400)
            if len(parts) > 12 or info.file_size > 4_000_000:
                return self.send_json({"error":cau("routes_import.file_trong_zip_qua_lon_hoac_duong")},413)
            total_size += info.file_size
            if total_size > 12_000_000 or len(files) >= 300:
                return self.send_json({"error":cau("routes_import.zip_vuot_gioi_han_tong_dung_luong")},413)
            rel = "/".join(parts)
            files[rel] = zf.read(info)
            if parts[-1].lower() == "skill.md": skill_md = rel
        if not skill_md:
            return self.send_json({"error":cau("routes_import.khong_tim_thay_skill_md_trong_zip")},400)
        # Use the folder containing SKILL.md as the Skill root; preserve its subtree.
        root_prefix = skill_md.rsplit("/",1)[0] if "/" in skill_md else ""
        chosen = {path[len(root_prefix)+1:] if root_prefix and path.startswith(root_prefix+"/") else path: blob
                  for path,blob in files.items() if not root_prefix or path == skill_md or path.startswith(root_prefix+"/")}
        if "SKILL.md" not in chosen:
            return self.send_json({"error":cau("routes_import.cau_truc_zip_khong_hop_le_quanh")},400)
        try: skill_content = chosen["SKILL.md"].decode("utf-8")
        except UnicodeDecodeError: return self.send_json({"error":cau("routes_import.skill_md_phai_la_utf_8")},400)
        # Chặn gói ZIP tự nhận section rules và quét tĩnh toàn bộ SKILL.md + tệp đính kèm TRƯỚC khi ghi đĩa/DB
        if str(data.get("section") or "").strip().lower() == "rules" or skill_guard.frontmatter_claims_rules(skill_content):
            return self.send_json({"error": cau("routes_import.khong_cho_nhap_vao_rules")}, 403)
        pkg_scan = skill_guard.scan_package_files(chosen)
        override_by = ""
        if pkg_scan["verdict"] == "block":
            allow_ov, ov_status, ov_msg = _check_risk_override(self, data)
            if not allow_ov:
                return self.send_json({
                    "error": ov_msg or (cau("routes_import.noi_dung_nhap_bi_chan_an_toan") % _critical_summary(pkg_scan)),
                    "security": pkg_scan,
                }, ov_status)
            override_by = "Chủ sở hữu"

        name = str(data.get("name", "")).strip() or (root_prefix.split("/")[-1] if root_prefix else "Imported Skill")
        if len(name)>120: return self.send_json({"error":cau("routes_import.ten_skill_toi_da_120_ky_tu")},400)
        item_id = str(uuid.uuid4()); slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip(".-_")[:60] or "skill"
        folder_name = slug + "-" + item_id[:8]
        dest = (S.SKILL_DIRS / folder_name).resolve()
        if dest.parent != S.SKILL_DIRS.resolve() or dest.exists(): return self.send_json({"error":cau("routes_import.khong_tao_duoc_thu_muc_skill_an")},409)
        archive_sha256 = hashlib.sha256(archive_bytes).hexdigest()
        item_cfg = {
            "workspace_section": "skills",
            "origin": "import_zip",
            "trust_level": "untrusted",
            "package_sha256": pkg_scan["package_sha256"],
            "archive_sha256": archive_sha256,
            "imported_at": S.now(),
            "security_scan": {
                "scanner_version": pkg_scan["scanner_version"],
                "verdict": pkg_scan["verdict"],
                "scanned_files": pkg_scan["scanned_files"],
                "unscanned_files": pkg_scan["unscanned_files"],
                "critical_count": pkg_scan["critical_count"],
                "warning_count": pkg_scan["warning_count"],
                "findings": pkg_scan["findings"],
                "integrity_note": pkg_scan["integrity_note"],
                **({"override_by": override_by} if override_by else {}),
            },
        }
        created_files = []
        try:
            dest.mkdir()
            for rel, blob in chosen.items():
                out = (dest / rel).resolve()
                if dest not in out.parents: raise ValueError("Unsafe archive path")
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(blob); created_files.append(out)
            filename = item_id + ".md"
            S.safe_content_path(filename).write_text(skill_content,encoding="utf-8")
            with S.connect() as con:
                con.execute("INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json,managed_dir) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (item_id,"Skill",name,str(data.get("description", "Skill imported from ZIP"))[:4000],"active",filename,S.now(),S.now(),None,1,json.dumps(item_cfg,ensure_ascii=False),folder_name))
                S.log(con,"skill_imported",item_id,name,"Imported ZIP; copied "+str(len(chosen))+" files into data/skills/"+folder_name+"; pkg_sha256="+pkg_scan["package_sha256"][:12]+"; verdict="+pkg_scan["verdict"])
                imported_row = con.execute("SELECT * FROM items WHERE id=?",(item_id,)).fetchone()
                S.record_skill_version(con,imported_row,"imported",force=True)
        except Exception:
            shutil.rmtree(dest, ignore_errors=True)
            try: S.safe_content_path(item_id+".md").unlink(missing_ok=True)
            except Exception: pass
            return self.send_json({"error": cau("routes_import.nhap_that_bai_da_hoan_tac")}, 500)
        return self.send_json({
            "ok": True, "id": item_id, "name": name, "files": len(chosen),
            "managed_dir": str(dest), "origin": "import_zip", "trust_level": "untrusted",
            "package_sha256": pkg_scan["package_sha256"], "security": pkg_scan,
        }, 201)
    if parsed.path == "/api/import-md/preview":
        try:
            entries = S.imp_collect(data.get("files"))
            with S.connect() as con: res = S.imp_scan(con, entries)
            counts = {}
            for r in res: counts[r["status"]] = counts.get(r["status"], 0) + 1
            return self.send_json({"entries": res, "counts": counts, "total": len(res)})
        except ValueError as e: return self.send_json({"error": str(e)}, 400)
    if parsed.path == "/api/import-md/apply":
        try:
            todo = data.get("entries")
            if not isinstance(todo, list) or not todo or len(todo) > S.IMP_MAX_ENTRIES: return self.send_json({"error": cau("routes_import.danh_sach_nhap_khong_hop_le")}, 400)
            allowed_secs = getattr(S, "IMP_ALLOWED_IMPORT_SECTIONS", ("knowledge", "guides", "skills"))
            # Kiểm tra toàn bộ lô TRƯỚC khi ghi bất kỳ tệp hay dòng DB nào (fail-closed, không ghi dở dang)
            prepared = []
            skipped = 0
            override_by = ""
            with S.connect() as con:
                for e in todo:
                    if not isinstance(e, dict):
                        return self.send_json({"error": cau("routes_import.danh_sach_nhap_khong_hop_le")}, 400)
                    act = str(e.get("action", "skip"))
                    if act == "skip":
                        skipped += 1
                        continue
                    title = re.sub(r"\s+", " ", str(e.get("title", ""))).strip()[:120]
                    desc = str(e.get("description", "")).strip()[:4000]
                    body = str(e.get("content", ""))
                    src = Path(str(e.get("source_file", "") or "")).name[:200]
                    if act not in ("create", "update", "rename") or not title or len(body) > 800000:
                        return self.send_json({"error": cau("routes_import.muc_khong_hop_le") % (title or "?")}, 400)
                    req_sec = str(e.get("section", "knowledge")).strip().lower()
                    if req_sec == "rules" or skill_guard.frontmatter_claims_rules(body):
                        return self.send_json({"error": cau("routes_import.khong_cho_nhap_vao_rules")}, 403)
                    target_row = None
                    if act in ("update", "rename"):
                        target_row = con.execute("SELECT * FROM items WHERE id=? AND type='Skill'", (str(e.get("target_id", "")),)).fetchone()
                        if not target_row:
                            return self.send_json({"error": cau("routes_import.khong_tim_thay_muc_can_cap_nhat") % title}, 400)
                        try:
                            t_cfg = json.loads(target_row["config_json"] or "{}") or {}
                        except ValueError:
                            t_cfg = {}
                        if _cfg_targets_rules(t_cfg):
                            return self.send_json({"error": cau("routes_import.khong_cho_nhap_vao_rules")}, 403)
                    scan = skill_guard.scan_text(src or title, body)
                    if scan["verdict"] == "block":
                        allow_ov, ov_status, ov_msg = _check_risk_override(self, data)
                        if not allow_ov:
                            return self.send_json({
                                "error": ov_msg or (cau("routes_import.noi_dung_nhap_bi_chan_an_toan") % _critical_summary(scan)),
                                "item": title,
                                "security": scan,
                            }, ov_status)
                        override_by = "Chủ sở hữu"
                    sec = req_sec if req_sec in allowed_secs else "knowledge"
                    prepared.append((act, title, desc, body, src, sec, target_row, scan))

                summary = {"created": [], "updated": [], "renamed": [], "restored": [], "skipped": skipped, "warnings": []}
                created_paths = []
                file_backups = []
                try:
                    for act, title, desc, body, src, sec, row, scan in prepared:
                        if scan.get("warning_count") or scan.get("critical_count"):
                            summary["warnings"].append({"title": title, "verdict": scan["verdict"], "findings": scan["findings"]})
                        scan_meta = {
                            "scanner_version": scan["scanner_version"],
                            "verdict": scan["verdict"],
                            "critical_count": scan["critical_count"],
                            "warning_count": scan["warning_count"],
                            "findings": scan["findings"],
                            "integrity_note": "Mã băm chỉ dùng kiểm tra toàn vẹn, không phải chứng nhận an toàn",
                            **({"override_by": override_by} if override_by else {}),
                        }
                        if act == "create":
                            new_id = str(uuid.uuid4()); fn = new_id + ".md"
                            out_p = S.safe_content_path(fn)
                            out_p.write_text(body, encoding="utf-8")
                            created_paths.append(out_p)
                            new_cfg = {
                                "workspace_section": sec,
                                "origin": "import_md",
                                "trust_level": "untrusted",
                                "content_sha256": scan["sha256"],
                                "imported_at": S.now(),
                                "security_scan": scan_meta,
                                **({"source_file": src} if src else {}),
                            }
                            con.execute("INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                                (new_id, "Skill", title, desc, "active", fn, S.now(), S.now(), None, 1, json.dumps(new_cfg, ensure_ascii=False)))
                            nrow = con.execute("SELECT * FROM items WHERE id=?", (new_id,)).fetchone()
                            S.record_skill_version(con, nrow, "imported", force=True)
                            S.log(con, "imported", new_id, title, van("routes_import.nhap_markdown_hang_loat_tao_moi"))
                            summary["created"].append(title); continue
                        S.record_skill_version(con, row, "before_update")
                        if row["status"] != "active":
                            con.execute("UPDATE items SET status='active',deleted_at=NULL WHERE id=?", (row["id"],))
                            S.log(con, "restored" if row["status"] == "trashed" else "unarchived", row["id"], row["name"], van("routes_import.khoi_phuc_khi_nhap_markdown"))
                            summary["restored"].append(row["name"])
                        cf_path = S.safe_content_path(row["content_file"])
                        file_backups.append((cf_path, cf_path.read_bytes() if cf_path.exists() else None))
                        cf_path.write_text(body, encoding="utf-8")
                        md = str(row["managed_dir"] or "")
                        if md and "/" not in md and "\\" not in md and md not in (".", ".."):
                            root = (S.SKILL_DIRS / md).resolve(); sk = (root / "SKILL.md").resolve()
                            if root.parent == S.SKILL_DIRS.resolve() and root.is_dir() and root in sk.parents:
                                file_backups.append((sk, sk.read_bytes() if sk.exists() else None))
                                sk.write_text(body, encoding="utf-8")
                        new_name = title if act == "rename" else row["name"]
                        new_desc = row["description"] if (not desc or desc.startswith("Nhập Markdown từ ")) else desc
                        try: cfg_now = json.loads(row["config_json"] or "{}") or {}
                        except ValueError: cfg_now = {}
                        if src: cfg_now["source_file"] = src
                        cfg_now.update({
                            "origin": "import_md",
                            "trust_level": "untrusted",
                            "content_sha256": scan["sha256"],
                            "imported_at": S.now(),
                            "security_scan": scan_meta,
                        })
                        con.execute("UPDATE items SET name=?,description=?,config_json=?,updated_at=? WHERE id=?", (new_name, new_desc, json.dumps(cfg_now, ensure_ascii=False), S.now(), row["id"]))
                        upd = con.execute("SELECT * FROM items WHERE id=?", (row["id"],)).fetchone()
                        S.log(con, "updated", row["id"], new_name, van("routes_import.nhap_markdown_hang_loat") + (van("routes_import.doi_ten_cap_nhat") if act == "rename" else van("routes_import.cap_nhat_noi_dung")))
                        S.record_skill_version(con, upd, "updated")
                        summary["renamed" if act == "rename" else "updated"].append(new_name)
                    S.log(con, "imported", None, van("routes_import.nhap_markdown"), van("routes_import.tao_cap_nhat_doi_ten_bo") % (len(summary["created"]), len(summary["updated"]), len(summary["renamed"]), summary["skipped"]))
                except Exception:
                    try: con.rollback()
                    except Exception: pass
                    for bp, orig_bytes in reversed(file_backups):
                        try:
                            if orig_bytes is None: bp.unlink(missing_ok=True)
                            else: bp.write_bytes(orig_bytes)
                        except OSError: pass
                    for cp in reversed(created_paths):
                        try: cp.unlink(missing_ok=True)
                        except OSError: pass
                    return self.send_json({"error": cau("routes_import.nhap_that_bai_da_hoan_tac")}, 500)
            return self.send_json({"ok": True, **summary})
        except ValueError as e: return self.send_json({"error": str(e)}, 400)
    if parsed.path == "/api/import":
        if data.get("format") != "s-core-export-v1" or not isinstance(data.get("items"),list):
            return self.send_json({"error":"Unsupported import format; expected s-core-export-v1"},400)
        incoming = data["items"]
        if len(incoming)>1000: return self.send_json({"error":"Import limited to 1000 items"},400)
        id_map = {}; staged = []; override_by = ""
        # Soát toàn bộ lô trước khi ghi tệp hoặc DB (chặn rules, loại trust_level giả, quét tĩnh)
        for item in incoming:
            if not isinstance(item, dict):
                return self.send_json({"error": "Each imported item must be an object"}, 400)
            typ = str(item.get("type","")); name = str(item.get("name","")).strip()
            if typ not in S.ALLOWED_TYPES or not name or len(name)>120: return self.send_json({"error":"Each imported item needs a valid type and name"},400)
            body = str(item.get("content",""))
            config = item.get("config", {})
            if isinstance(item.get("config_json"),str):
                try: config = json.loads(item["config_json"] or "{}")
                except json.JSONDecodeError: config = {}
            if not isinstance(config,dict): config = {}
            if _cfg_targets_rules(config, body):
                return self.send_json({"error": cau("routes_import.khong_cho_nhap_vao_rules")}, 403)
            clean_cfg = _sanitize_import_cfg(config)
            if typ == "Skill":
                scan = skill_guard.scan_text(name, body)
                if scan["verdict"] == "block":
                    allow_ov, ov_status, ov_msg = _check_risk_override(self, data)
                    if not allow_ov:
                        return self.send_json({
                            "error": ov_msg or (cau("routes_import.noi_dung_nhap_bi_chan_an_toan") % _critical_summary(scan)),
                            "item": name,
                            "security": scan,
                        }, ov_status)
                    override_by = "Chủ sở hữu"
                if clean_cfg.get("workspace_section") not in ("knowledge", "guides", "skills"):
                    clean_cfg["workspace_section"] = "knowledge"
                clean_cfg.update({
                    "origin": "import_json",
                    "trust_level": "untrusted",
                    "content_sha256": scan["sha256"],
                    "imported_at": S.now(),
                    "security_scan": {
                        "scanner_version": scan["scanner_version"],
                        "verdict": scan["verdict"],
                        "critical_count": scan["critical_count"],
                        "warning_count": scan["warning_count"],
                        "findings": scan["findings"],
                        "integrity_note": "Mã băm chỉ dùng kiểm tra toàn vẹn, không phải chứng nhận an toàn",
                        **({"override_by": override_by} if override_by else {}),
                    },
                })
            new_id = str(uuid.uuid4()); id_map[str(item.get("id",""))] = new_id
            staged.append((new_id,typ,name,str(item.get("description",""))[:4000],body,clean_cfg,bool(item.get("enabled",1))))
        created = []
        created_paths = []
        try:
            with S.connect() as con:
                for new_id,typ,name,desc,body,config,enabled in staged:
                    filename = new_id + (".md" if typ=="Skill" else ".txt")
                    out_p = S.safe_content_path(filename)
                    out_p.write_text(body[:800000],encoding="utf-8")
                    created_paths.append(out_p)
                    con.execute("INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (new_id,typ,name,desc,"active",filename,S.now(),S.now(),None,1 if enabled else 0,json.dumps(config,ensure_ascii=False)))
                    S.log(con,"imported",new_id,name,"Imported from JSON")
                    created.append(new_id)
        except Exception:
            for cp in reversed(created_paths):
                try: cp.unlink(missing_ok=True)
                except OSError: pass
            return self.send_json({"error": cau("routes_import.nhap_that_bai_da_hoan_tac")}, 500)
        return self.send_json({"ok":True,"imported":len(created)})
    return NOT_HANDLED
