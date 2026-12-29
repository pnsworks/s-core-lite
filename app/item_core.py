"""Bài viết và kỹ năng: tên chuẩn và token tác giả AI, lịch sử git, liên kết hai chiều, phiên bản kỹ năng (tách từ server.py)."""
from contextlib import contextmanager
from pathlib import Path
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
from datetime import datetime, timedelta, timezone
import file_workspace_engine as fwe

S = None   # module server, gắn bằng bind() để đọc đường dẫn và hàm dùng chung đúng lúc chạy (kể cả khi bài thử ghi đè)


def bind(server_module):
    global S
    S = server_module


AI_CANONICAL_NAMES = {
    "antigravity": "Antigravity",
    "claude": "Claude",
    "codex": "Codex",
    "chatgpt": "ChatGPT",
    "gemini": "Gemini",
    "grok": "Grok Build",
    "cursor": "Cursor",
}


def get_ai_author_tokens():
    """Định danh/token riêng cấp sẵn bởi server cho từng AI (không tin chuỗi author client tự khai)."""
    import secrets
    tok_file = S.DATA / "ai_author_tokens.json"
    tokens = {}
    if tok_file.exists():
        try:
            raw = json.loads(tok_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                tokens = {str(k).lower(): str(v) for k, v in raw.items() if v}
        except Exception:
            tokens = {}
    changed = False
    for ai_key in AI_CANONICAL_NAMES:
        if not tokens.get(ai_key):
            tokens[ai_key] = f"scm-ai-{ai_key}-{secrets.token_hex(16)}"
            changed = True
    if changed:
        try:
            tok_file.parent.mkdir(parents=True, exist_ok=True)
            tok_file.write_text(json.dumps(tokens, indent=2, ensure_ascii=False), encoding="utf-8")
            os.chmod(tok_file, 0o600)
        except Exception:
            pass
    return tokens


def get_ai_author_token(ai_id):
    """Lấy token định danh riêng đã cấp cho một AI theo mã (vd: 'claude', 'antigravity')."""
    return get_ai_author_tokens().get(str(ai_id or "").strip().lower(), "")


def resolve_author_from_request(headers, data=None):
    """Xác định tác giả ở phía server từ tín hiệu đáng tin:
 1. Nếu có X-SCM-AI-Token (hoặc Authorization Bearer / ai_token) khớp định danh riêng server cấp cho từng AI -> Tên chuẩn của AI đó.
 2. Nếu có Origin header hợp lệ từ chính Web UI cục bộ -> 'Chủ sở hữu'.
 3. Mọi trường hợp khác (curl/script quên truyền hoặc tự khai author tùy ý) -> 'Không xác định'.
 """
    hdrs = headers or {}
    def _h(name):
        if hasattr(hdrs, "get"):
            return hdrs.get(name) or hdrs.get(name.lower()) or ""
        return ""
    cand_token = (_h("X-SCM-AI-Token") or _h("X-AI-Token") or "").strip()
    if not cand_token:
        auth_h = (_h("Authorization") or "").strip()
        if auth_h.lower().startswith("bearer "):
            cand_token = auth_h[7:].strip()
    if not cand_token and isinstance(data, dict) and data.get("ai_token"):
        cand_token = str(data.get("ai_token") or "").strip()
    if cand_token:
        import secrets
        tokens = get_ai_author_tokens()
        for ai_key, tok_val in tokens.items():
            if tok_val and secrets.compare_digest(str(cand_token), str(tok_val)):
                return AI_CANONICAL_NAMES.get(ai_key, ai_key.capitalize())
        return "Không xác định"

    origin = (_h("Origin") or "").strip()
    allowed = set()
    try:
        _p = int(os.environ.get("S_CORE_PORT", "18777"))
        allowed |= {"http://127.0.0.1:%d" % _p, "http://localhost:%d" % _p}
    except ValueError:
        pass
    host = (_h("Host") or "").strip()
    if host.startswith("127.0.0.1:") or host.startswith("localhost:"):
        allowed.add("http://" + host)
    if origin and origin in allowed:
        import lite_setup
        root=os.environ.get("S_CORE_LITE_DATA")
        return (lite_setup.settings(root).get("owner") or "Chủ sở hữu") if root else "Chủ sở hữu"
    return "Không xác định"


def get_file_git_history(rel_or_abs_path, limit=30):
    """Lấy lịch sử thực tế từ Git cho tệp."""
    if not rel_or_abs_path: return []
    p = Path(rel_or_abs_path)
    try:
        rel_p = str(p.relative_to(S.WORKSPACE_ROOT)) if p.is_absolute() and str(p).startswith(str(S.WORKSPACE_ROOT)) else str(p)
    except Exception:
        rel_p = str(p)
    cmd = [
        "git", "log", "--follow",
        "--format=%H|%ad|%an|%s",
        "--date=format:%H:%M · %d/%m/%Y",
    ]
    if limit:
        cmd.extend(["-n", str(limit)])
    cmd.extend(["--", rel_p])
    try:
        res = subprocess.run(cmd, cwd=str(S.WORKSPACE_ROOT), capture_output=True, text=True, timeout=2.0)
        if res.returncode != 0 or not res.stdout.strip(): return []
        items = []
        for line in res.stdout.strip().split("\n"):
            if not line.strip(): continue
            parts = line.split("|", 3)
            if len(parts) == 4:
                h, at, by, subject = parts
                bl = by.lower()
                if bl in ("staff",): by_clean = "Chủ sở hữu"
                elif bl == "antigravity": by_clean = "Antigravity"
                elif bl == "claude": by_clean = "Claude"
                elif bl == "chatgpt": by_clean = "ChatGPT"
                elif bl == "codex": by_clean = "Codex"
                elif bl == "gemini": by_clean = "Gemini"
                elif bl in ("grok", "grok build", "grok-build", "grok_build", "grokbuild"): by_clean = "Grok Build"
                elif bl == "cursor": by_clean = "Cursor"
                else: by_clean = by
                items.append({"hash": h, "at": at, "by": by_clean, "action": subject})
        return items
    except Exception:
        return []


def item_dict(row, include_content=False, full_history=False):
    d = dict(row)
    p = S.safe_content_path(d.pop("content_file"))
    d["has_file"] = p.exists()
    if include_content:
        d["content"] = p.read_text(encoding="utf-8") if p.exists() else ""
    try:
        cfg = json.loads(d.get("config_json") or "{}")
        if d.get("type") == "Tool" and isinstance(cfg, dict):
            cfg = S.sanitize_mcp_config_for_api(cfg)
            d["config_json"] = json.dumps(cfg, ensure_ascii=False)
        d["source_file"] = cfg.get("source_file", "")
        d["source_rel"] = cfg.get("source_rel", "")
        d["workspace_section"] = cfg.get("workspace_section", "")
        if "ingested_at" in cfg:
            d["ingested_at"] = cfg.get("ingested_at") or ""
        if "edited_after_ingest" in cfg:
            d["edited_after_ingest"] = bool(cfg.get("edited_after_ingest"))
    except Exception:
        pass
    stored_hist = []
    if "history_json" in d and d.get("history_json"):
        try:
            ph = json.loads(d.get("history_json") or "[]")
            if isinstance(ph, list):
                stored_hist = ph
        except Exception:
            stored_hist = []
    if include_content:
        src = d.get("source_file") or d.get("source_rel")
        if src:
            sp = Path(src) if Path(src).is_absolute() else (S.WORKSPACE_ROOT / src)
            if sp.is_file():
                try:
                    fm_meta, _ = fwe.parse_frontmatter(sp.read_text(encoding="utf-8", errors="replace"))
                    fm_hist = fm_meta.get("history") if isinstance(fm_meta, dict) else None
                    if isinstance(fm_hist, list) and len(fm_hist) > len(stored_hist):
                        stored_hist = fm_hist
                except Exception:
                    pass
            if not stored_hist:
                gh = get_file_git_history(src, limit=None if full_history else 30)
                if gh:
                    stored_hist = list(reversed(gh))
    d["history_total"] = len(stored_hist)
    if not full_history and len(stored_hist) > 30:
        d["history"] = stored_hist[-30:]
    else:
        d["history"] = stored_hist
    return d


def get_item_links_two_way(con, item_id):
    """Lấy danh sách liên kết hai chiều cho một mục."""
    out_rows = con.execute("""
        SELECT l.source_id, l.target_id, l.relation, l.created_at,
               t.name, t.type, t.description, t.config_json
        FROM item_links l
        JOIN items t ON t.id = l.target_id
        WHERE l.source_id = ? AND t.status != 'trashed' AND t.deleted_at IS NULL
        ORDER BY l.created_at DESC
    """, (item_id,)).fetchall()
    in_rows = con.execute("""
        SELECT l.source_id, l.target_id, l.relation, l.created_at,
               s.name, s.type, s.description, s.config_json
        FROM item_links l
        JOIN items s ON s.id = l.source_id
        WHERE l.target_id = ? AND s.status != 'trashed' AND s.deleted_at IS NULL
        ORDER BY l.created_at DESC
    """, (item_id,)).fetchall()
    def fmt(r, other_key):
        cfg = json.loads(r["config_json"] or "{}")
        return {
            "id": r[other_key],
            "name": r["name"],
            "type": r["type"],
            "section": cfg.get("workspace_section", r["type"]),
            "description": r["description"] or "",
            "relation": r["relation"],
            "created_at": r["created_at"]
        }
    def dedupe(rows, other_key):
        seen = set()
        items = []
        for r in rows:
            oid = r[other_key]
            if oid in seen:
                continue
            seen.add(oid)
            items.append(fmt(r, other_key))
        return items
    return {
        "outgoing": dedupe(out_rows, "target_id"),
        "incoming": dedupe(in_rows, "source_id")
    }


def skill_manifest(row):
    """Hash every managed Skill resource; refuse incomplete or symlinked trees."""
    result = []
    managed_dir = str(row["managed_dir"] or "")
    if not managed_dir: return result
    if managed_dir in (".", "..") or "/" in managed_dir or "\\" in managed_dir:
        raise ValueError("Invalid managed Skill directory name")
    raw_root = S.SKILL_DIRS / managed_dir
    if raw_root.is_symlink():
        raise ValueError("Managed Skill directory is a symlink; versioning is blocked for safety")
    root = raw_root.resolve()
    if root.parent != S.SKILL_DIRS.resolve() or not root.is_dir(): return result
    total = 0
    for f in sorted(root.rglob("*")):
        if f.is_symlink():
            raise ValueError("Managed Skill contains a symlink; versioning is blocked for safety")
        if not f.is_file(): continue
        resolved = f.resolve()
        if root not in resolved.parents:
            raise ValueError("Managed Skill resource escapes its root")
        size = f.stat().st_size
        if len(result) >= 300:
            raise ValueError("Skill has more than 300 managed files; refusing an incomplete version snapshot")
        if total + size > 12_000_000:
            raise ValueError("Skill managed resources exceed 12 MB; refusing an incomplete version snapshot")
        total += size
        digest = hashlib.sha256()
        with f.open("rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""): digest.update(chunk)
        result.append({"path":f.relative_to(root).as_posix(),"size":size,"sha256":digest.hexdigest()})
    return result


def merge_version_activity(con, item_id=None):
    """Fold each "version saved (reason=updated)" row into the "updated" row written just before it (same item, within
    10 seconds). The version row stays in SQLite but is hidden like other technical history. Safe to repeat."""
    sql = "SELECT id,item_id,detail,created_at FROM activity WHERE action='skill_version_created' AND compact_hidden=0 AND detail LIKE '%reason=updated;%'"
    args = []
    if item_id: sql += " AND item_id=?"; args.append(item_id)
    merged = 0
    for v in con.execute(sql + " ORDER BY id", args).fetchall():
        m = re.match(r"v(\d+);", v["detail"] or "")
        if not m: continue
        prev = con.execute("SELECT id,detail,created_at FROM activity WHERE id<? AND item_id=? AND action='updated' ORDER BY id DESC LIMIT 1", (v["id"], v["item_id"])).fetchone()
        if not prev or not str(prev["detail"]).startswith("Metadata and managed content saved") or "; version v" in str(prev["detail"]): continue
        try:
            gap = abs((datetime.fromisoformat(str(v["created_at"]).replace("Z", "+00:00")) - datetime.fromisoformat(str(prev["created_at"]).replace("Z", "+00:00"))).total_seconds())
        except ValueError: continue
        if gap > 10: continue
        stamp = S.activity_now()
        con.execute("UPDATE activity SET detail=?, updated_at=? WHERE id=?", (str(prev["detail"]) + "; version v" + m.group(1), stamp, prev["id"]))
        con.execute("UPDATE activity SET compact_hidden=1, updated_at=? WHERE id=?", (stamp, v["id"]))
        merged += 1
    return merged


def record_skill_version(con, row, reason="updated", force=False):
    if row["type"] != "Skill": return None
    content_path = S.safe_content_path(row["content_file"])
    body = content_path.read_text(encoding="utf-8") if content_path.exists() else ""
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    manifest = skill_manifest(row)
    previous = con.execute("SELECT * FROM skill_versions WHERE skill_id=? ORDER BY version_no DESC LIMIT 1",(row["id"],)).fetchone()
    manifest_json = json.dumps(manifest,ensure_ascii=False,sort_keys=True)
    # bản lưu ghi cả tiêu đề và mô tả; đổi nội dung, tệp đính kèm, tiêu đề hoặc mô tả đều tạo bản mới. Tab, nhãn, liên kết không tính.
    meta_json = json.dumps({"name": row["name"], "description": row["description"] or ""},ensure_ascii=False,sort_keys=True)
    if previous and not force and previous["content_sha256"] == digest and previous["manifest_json"] == manifest_json:
        prev_meta = previous["meta_json"] or ""
        if prev_meta == meta_json:
            return dict(previous)
        if prev_meta == "":
            # Bản cũ chưa ghi tiêu đề, mô tả: nếu nội dung vẫn y nguyên thì bù từ trạng thái trước khi sửa, không tạo thêm bản thừa.
            if reason == "before_update":
                con.execute("UPDATE skill_versions SET meta_json=? WHERE id=?",(meta_json,previous["id"]))
            return dict(con.execute("SELECT * FROM skill_versions WHERE id=?",(previous["id"],)).fetchone())
    version_no = (previous["version_no"] if previous else 0) + 1
    version_id = str(uuid.uuid4())
    con.execute("INSERT INTO skill_versions(id,skill_id,version_no,created_at,reason,content_sha256,content_snapshot,manifest_json,meta_json) VALUES(?,?,?,?,?,?,?,?,?)",
        (version_id,row["id"],version_no,S.now(),reason,digest,body,manifest_json,meta_json))
    managed_dir = str(row["managed_dir"] or "")
    if managed_dir:
        root = (S.SKILL_DIRS / managed_dir).resolve()
        if root.parent == S.SKILL_DIRS.resolve() and root.is_dir():
            total_bytes = 0
            for entry in manifest:
                rel = entry["path"]
                target = (root / rel).resolve()
                if root not in target.parents or target.is_symlink() or not target.is_file():
                    continue
                blob = target.read_bytes()
                total_bytes += len(blob)
                if total_bytes > 12_000_000:
                    raise ValueError("Skill resource snapshot exceeds 12 MB")
                con.execute("INSERT INTO skill_version_files(version_id,path,size,sha256,payload) VALUES(?,?,?,?,?)",
                    (version_id,rel,len(blob),hashlib.sha256(blob).hexdigest(),base64.b64encode(blob).decode("ascii")))
    S.log(con,"skill_version_created",row["id"],row["name"],f"v{version_no}; reason={reason}; files={len(manifest)}; sha256={digest[:12]}")
    if reason == "updated":
        # One saved edit = one line in the log: the "updated" line gets the version number, the version line is hidden.
        merge_version_activity(con, row["id"])
    return dict(con.execute("SELECT * FROM skill_versions WHERE id=?",(version_id,)).fetchone())


RULE0_CANONICAL_REL = "rules/quy-tac-0-doc-truoc-va-chi-doc.md"
UI_SESSION_COOKIE = "s_core_ui_sid"
_UI_SESSION_SECRET = os.urandom(32)
_RULE0_CHALLENGES = {}
_RULE0_CHALLENGE_LOCK = threading.Lock()


def is_canonical_rule0_config(cfg):
    """Nhận diện mục đại diện cho nguồn Quy tắc 0 gốc (rules/quy-tac-0-doc-truoc-va-chi-doc.md)."""
    if isinstance(cfg, str):
        try:
            cfg = json.loads(cfg or "{}") or {}
        except ValueError:
            return False
    if not isinstance(cfg, dict):
        return False
    s_rel = str(cfg.get("source_rel") or "").replace("\\", "/").lstrip("/").strip().lower()
    if s_rel == RULE0_CANONICAL_REL:
        return True
    s_file = str(cfg.get("source_file") or "").replace("\\", "/").strip().lower()
    return s_file == RULE0_CANONICAL_REL or s_file.endswith("/" + RULE0_CANONICAL_REL)


def has_ai_auth_signal(headers, data=None):
    """Nhận biết yêu cầu có mang token nhận diện AI hay không (AI không được phép tự xin phiếu duyệt giao diện)."""
    hdrs = headers or {}
    def _h(name):
        if hasattr(hdrs, "get"):
            return str(hdrs.get(name) or hdrs.get(name.lower()) or "").strip()
        return ""
    if _h("X-SCM-AI-Token") or _h("X-AI-Token"):
        return True
    if _h("Authorization").lower().startswith("bearer "):
        return True
    if isinstance(data, dict) and str(data.get("ai_token") or "").strip():
        return True
    return False


_LOCAL_OWNER_VERIFICATION_LOCK = threading.Lock()


def verify_local_owner(reason):
    """Xác thực tài khoản macOS đang chạy S Core qua hộp thoại của hệ điều hành."""
    if not _LOCAL_OWNER_VERIFICATION_LOCK.acquire(blocking=False):
        return False
    try:
        if sys.platform == 'win32':
            import lite_owner
            return lite_owner.verify(reason)
        if sys.platform != 'darwin':
            return False
        uid = os.getuid()
        if uid == 0 or os.stat("/dev/console").st_uid != uid:
            return False
        helper_root = Path(__file__).resolve().parent / "tools"
        command = ([str(helper_root / 'verify-owner'), reason] if getattr(sys,'frozen',False)
                   else ["/usr/bin/swift", str(helper_root / "verify_owner.swift"), reason])
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=90, check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False
    finally:
        _LOCAL_OWNER_VERIFICATION_LOCK.release()


def issue_ui_session_cookie():
    """Tạo giá trị cookie phiên giao diện ký HMAC bằng khóa chỉ sống trong RAM của tiến trình máy chủ."""
    import hmac, secrets
    sid = secrets.token_urlsafe(18)
    sig = hmac.new(_UI_SESSION_SECRET, sid.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    return f"{sid}.{sig}"


def verify_ui_session_cookie(cookie_hdr):
    """Xác minh cookie phiên giao diện HttpOnly; trả sid hợp lệ hoặc '' nếu thiếu/sai."""
    import hmac
    raw = str(cookie_hdr or "")
    if not raw:
        return ""
    for part in raw.split(";"):
        part = part.strip()
        if not part.startswith(UI_SESSION_COOKIE + "="):
            continue
        val = part[len(UI_SESSION_COOKIE) + 1:].strip()
        if "." not in val:
            continue
        sid, sig = val.rsplit(".", 1)
        if not sid or len(sig) != 32:
            continue
        expected = hmac.new(_UI_SESSION_SECRET, sid.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
        if hmac.compare_digest(sig, expected):
            return sid
    return ""


def rule0_action_digest(action, name="", description="", content="", version_id=""):
    """Tính mã băm SHA-256 gắn chặt với đúng nội dung sửa (edit) hoặc đúng phiên bản khôi phục (restore)."""
    act = str(action or "").strip().lower()
    if act == "edit":
        canonical = json.dumps(
            {
                "action": "edit",
                "name": str(name or "").strip(),
                "description": str(description or "").strip(),
                "content": str(content or ""),
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if act == "restore":
        vid = str(version_id or "").strip()
        if not vid:
            return ""
        canonical = json.dumps({"action": "restore", "version_id": vid}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return ""


def create_rule0_ui_challenge(ui_sid, item_id, action, target_digest, ttl_sec=180):
    """Tạo thử thách xác nhận một lần trong RAM cho đúng phiên giao diện, đúng mục và đúng nội dung/phiên bản."""
    import secrets
    sid = str(ui_sid or "").strip()
    iid = str(item_id or "").strip()
    act = str(action or "").strip().lower()
    dig = str(target_digest or "").strip().lower()
    if not sid or not iid or act not in ("edit", "restore") or len(dig) != 64:
        raise ValueError("Tham số thử thách duyệt Quy tắc 0 không hợp lệ")
    cid = "r0c-" + secrets.token_urlsafe(16)
    now_ts = time.time()
    ttl = max(30, min(int(ttl_sec or 180), 600))
    with _RULE0_CHALLENGE_LOCK:
        for k, v in list(_RULE0_CHALLENGES.items()):
            if v["exp"] <= now_ts:
                _RULE0_CHALLENGES.pop(k, None)
        while len(_RULE0_CHALLENGES) >= 100:
            oldest = min(_RULE0_CHALLENGES.items(), key=lambda kv: kv[1]["exp"])[0]
            _RULE0_CHALLENGES.pop(oldest, None)
        _RULE0_CHALLENGES[cid] = {
            "ui_sid": sid,
            "item_id": iid,
            "action": act,
            "target_digest": dig,
            "exp": now_ts + ttl,
        }
    return {"challenge_id": cid, "expires_in_sec": ttl}


def consume_rule0_ui_challenge(ui_sid, challenge_id, item_id, action, target_digest):
    """Tiêu thụ thử thách một lần cho phiên, nội dung và thao tác đã yêu cầu."""
    import hmac
    cid = str(challenge_id or "").strip()
    if not cid:
        return False
    with _RULE0_CHALLENGE_LOCK:
        entry = _RULE0_CHALLENGES.pop(cid, None)
    if not entry:
        return False
    if time.time() > entry["exp"]:
        return False
    if (
        not hmac.compare_digest(entry["ui_sid"], str(ui_sid or "").strip())
        or entry["item_id"] != str(item_id or "").strip()
        or entry["action"] != str(action or "").strip().lower()
        or not hmac.compare_digest(entry["target_digest"], str(target_digest or "").strip().lower())
    ):
        return False
    return True


@contextmanager
def rule0_write_transaction(con, *managed_paths):
    """Giữ bản trước khi sửa trên cùng ổ đĩa để có thể hoàn tác bằng đổi tên."""
    canonical = Path(S.WORKSPACE_ROOT).resolve() / RULE0_CANONICAL_REL
    previous = []
    snapshot_dirs = []
    can_restore = False
    keep_snapshots = False
    try:
        if canonical.parent.is_symlink() or canonical.is_symlink() or not canonical.is_file():
            raise OSError("Không tìm thấy tệp Quy tắc 0 gốc hợp lệ")
        paths = dict.fromkeys([canonical, *(p for p in managed_paths if p is not None)])
        for path in paths:
            if path.is_symlink():
                raise OSError(f"Không thể sao lưu liên kết tượng trưng: {path.name}")
            if not path.exists():
                previous.append((path, None))
                continue
            directory = Path(tempfile.mkdtemp(prefix=".scm-rule0-", dir=path.parent))
            snapshot_dirs.append(directory)
            snapshot = directory / "before"
            if path.is_dir():
                shutil.copytree(path, snapshot, symlinks=True)
            else:
                shutil.copy2(path, snapshot)
            previous.append((path, snapshot))
        can_restore = True
        yield canonical
        con.commit()
    except Exception as exc:
        restore_errors = []
        try:
            con.rollback()
        except sqlite3.Error:
            restore_errors.append("SQLite")
        if can_restore:
            for path, snapshot in reversed(previous):
                try:
                    if snapshot is None:
                        path.unlink(missing_ok=True)
                    else:
                        if snapshot.is_dir() and path.exists():
                            os.replace(path, snapshot.parent / "failed")
                        os.replace(snapshot, path)
                except OSError:
                    restore_errors.append(path.name)
        if restore_errors:
            keep_snapshots = True
            raise OSError("Cần kiểm tra hoàn tác: " + ", ".join(restore_errors)) from exc
        raise
    finally:
        if not keep_snapshots:
            for directory in snapshot_dirs:
                shutil.rmtree(directory, ignore_errors=True)


def backup_rule0_before_edit(workspace_root):
    """Tự sao lưu tệp Quy tắc 0 gốc vào backup-before-editing/ trước khi cấp phiếu duyệt giao diện."""
    ws = Path(workspace_root).resolve()
    canon = ws / "rules" / "quy-tac-0-doc-truoc-va-chi-doc.md"
    if canon.is_symlink() or not canon.is_file():
        return ""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = ws / "backup-before-editing" / f"sua-quy-tac-0-giao-dien-{stamp}-{uuid.uuid4().hex[:4]}"
    bdir.mkdir(parents=True, exist_ok=True)
    dest = bdir / canon.name
    shutil.copy2(canon, dest)
    return str(dest)


def _ensure_rule0_grants_table(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS rule0_edit_grants (
            token_sha256 TEXT PRIMARY KEY,
            item_id TEXT NOT NULL,
            action TEXT NOT NULL,
            target_digest TEXT NOT NULL DEFAULT '',
            backup_path TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            approved_by TEXT NOT NULL DEFAULT 'Chủ sở hữu',
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used_at TEXT NOT NULL DEFAULT ''
        )
    """)
    cols = {r[1] for r in con.execute("PRAGMA table_info(rule0_edit_grants)").fetchall()}
    if "target_digest" not in cols:
        con.execute("ALTER TABLE rule0_edit_grants ADD COLUMN target_digest TEXT NOT NULL DEFAULT ''")


def issue_rule0_grant(con, item_id, action, backup_path, target_digest, reason="", ttl_sec=300, approved_by="Chủ sở hữu"):
    """Cấp phiếu duyệt MỘT LẦN gắn chặt với đúng item_id, action, target_digest (nội dung/phiên bản) và bản sao lưu tồn tại trên đĩa."""
    import secrets
    act = str(action or "").strip().lower()
    if act not in ("edit", "restore"):
        raise ValueError("Hành động duyệt Quy tắc 0 không hợp lệ")
    iid = str(item_id or "").strip()
    bp = str(backup_path or "").strip()
    dig = str(target_digest or "").strip().lower()
    if not iid or not bp or not Path(bp).exists() or len(dig) != 64:
        raise ValueError("Cần mã mục hợp lệ, bản sao lưu tồn tại trên đĩa và mã băm nội dung/phiên bản đã duyệt")
    _ensure_rule0_grants_table(con)
    token = "r0g-" + secrets.token_urlsafe(24)
    tok_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now_dt = datetime.now(timezone.utc)
    exp_dt = now_dt + timedelta(seconds=max(10, min(int(ttl_sec or 300), 1800)))
    con.execute(
        "INSERT INTO rule0_edit_grants(token_sha256,item_id,action,target_digest,backup_path,reason,approved_by,created_at,expires_at,used_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,'')",
        (tok_hash, iid, act, dig, bp, str(reason or "")[:300], str(approved_by or "Chủ sở hữu")[:40],
         now_dt.isoformat(timespec="seconds"), exp_dt.isoformat(timespec="seconds")),
    )
    con.commit()
    return token


def consume_rule0_grant(con, token, item_id, action, target_digest):
    """Xác minh và tiêu thụ nguyên tử phiếu duyệt một lần cho đúng item_id, action và đúng target_digest đã duyệt.
    Trả dict thông tin phiếu nếu hợp lệ; None nếu sai, lệch nội dung/phiên bản, hết hạn, đã dùng hoặc thiếu bản sao lưu."""
    import hmac
    tok = str(token or "").strip()
    iid = str(item_id or "").strip()
    act = str(action or "").strip().lower()
    dig = str(target_digest or "").strip().lower()
    if not tok or not iid or act not in ("edit", "restore") or len(dig) != 64:
        return None
    _ensure_rule0_grants_table(con)
    tok_hash = hashlib.sha256(tok.encode("utf-8")).hexdigest()
    row = con.execute(
        "SELECT token_sha256, item_id, action, target_digest, backup_path, reason, approved_by, created_at, expires_at, used_at "
        "FROM rule0_edit_grants WHERE token_sha256=?",
        (tok_hash,),
    ).fetchone()
    if not row:
        return None
    if row["used_at"] or row["item_id"] != iid or row["action"] != act:
        return None
    if not row["target_digest"] or not hmac.compare_digest(str(row["target_digest"]).lower(), dig):
        return None
    if not row["backup_path"] or not Path(row["backup_path"]).exists():
        return None
    now_dt = datetime.now(timezone.utc)
    try:
        exp_dt = datetime.fromisoformat(str(row["expires_at"]))
        if exp_dt.tzinfo is None:
            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    if now_dt > exp_dt:
        return None
    cur = con.execute(
        "UPDATE rule0_edit_grants SET used_at=? WHERE token_sha256=? AND used_at=''",
        (now_dt.isoformat(timespec="seconds"), tok_hash),
    )
    if cur.rowcount != 1:
        return None
    return dict(row)


EXPORTS = {n: globals()[n] for n in (
    'AI_CANONICAL_NAMES',
    'UI_SESSION_COOKIE',
    'backup_rule0_before_edit',
    'consume_rule0_grant',
    'consume_rule0_ui_challenge',
    'create_rule0_ui_challenge',
    'get_ai_author_token',
    'get_ai_author_tokens',
    'get_file_git_history',
    'get_item_links_two_way',
    'has_ai_auth_signal',
    'is_canonical_rule0_config',
    'issue_rule0_grant',
    'issue_ui_session_cookie',
    'item_dict',
    'merge_version_activity',
    'record_skill_version',
    'resolve_author_from_request',
    'rule0_action_digest',
    'rule0_write_transaction',
    'skill_manifest',
    'verify_local_owner',
    'verify_ui_session_cookie',
)}
