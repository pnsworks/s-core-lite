"""Sao lưu S Core: bản CSDL tự động và thủ công, bản toàn hệ thống, khôi phục (tách từ server.py)."""
from pathlib import Path
from datetime import datetime, timedelta, timezone
import file_workspace_engine as fwe
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
import zipfile, io as _io, difflib as _difflib
from thong_bao import cau, doan, van
from brand_config import DB_FILENAME

S = None   # module server, gắn bằng bind() để đọc đường dẫn và hàm dùng chung đúng lúc chạy (kể cả khi bài thử ghi đè)

def _live_db_name():
    return S.DB.name if S and getattr(S, "DB", None) else DB_FILENAME

def _accepted_backup_db_names():
    return { _live_db_name(), DB_FILENAME, "workspace.db" }


def bind(server_module):
    global S
    S = server_module


def backup_dir_for(name):
    """bản có '-auto-' trong tên nằm ở tu-dong, còn lại ở thu-cong."""
    return S.BACKUP_AUTO_DIR if "-auto-" in name else S.BACKUP_MANUAL_DIR


BACKUP_PREFIX = "s-core-db-"
BACKUP_PREFIXES = ("s-core-db-", "workspace-full-")


def backup_zip_paths(pattern=None):
    out = []
    pats = (pattern,) if pattern else tuple(p + "*.zip" for p in BACKUP_PREFIXES)
    for d in (S.BACKUP_AUTO_DIR, S.BACKUP_MANUAL_DIR):
        for pat in pats:
            try: out.extend(d.glob(pat))
            except OSError: pass
    return out


def migrate_backup_dirs():
    """chuyển (không xóa) các zip còn nằm thẳng trong data/backups vào đúng thư mục con."""
    moved = 0
    for pat in tuple(p + "*.zip" for p in BACKUP_PREFIXES):
        for p in list(S.BACKUPS.glob(pat)):
            if p.is_symlink() or not p.is_file(): continue
            dest = backup_dir_for(p.name) / p.name
            if dest.exists(): continue
            try: os.replace(p, dest); moved += 1
            except OSError: pass
    return moved


def dir_available(d):
    """thư mục có tồn tại và ghi được (SSD ngoài đang cắm)?"""
    try: return Path(d).is_dir() and os.access(str(d), os.R_OK | os.X_OK)
    except OSError: return False


_ZIP_COUNT_CACHE = {}


def zip_entry_count(p):
    try: st = p.stat()
    except OSError: return None
    key = (str(p), st.st_mtime_ns, st.st_size)
    if key in _ZIP_COUNT_CACHE: return _ZIP_COUNT_CACHE[key]
    try:
        with zipfile.ZipFile(p, "r") as zf: n = len(zf.namelist())
    except (OSError, zipfile.BadZipFile): n = None
    _ZIP_COUNT_CACHE[key] = n
    return n


MAX_BACKUP_UPLOAD = 200_000_000


MAX_BACKUP_UNPACKED = 500_000_000


MAX_BACKUP_FILES = 10_000


BACKUP_FORMAT = "s-core-full-backup-v1"


def directory_size_bytes(path):
    """Best-effort size of regular files in a managed directory; never follows symlinks."""
    total = 0
    path = Path(path)
    if not path.exists() or path.is_symlink():
        return 0
    for base, dirs, files in os.walk(path, followlinks=False):
        dirs[:] = [name for name in dirs if not (Path(base) / name).is_symlink()]
        for name in files:
            candidate = Path(base) / name
            try:
                if not candidate.is_symlink() and candidate.is_file():
                    total += candidate.stat().st_size
            except OSError:
                continue
    return total


def storage_usage_snapshot():
    """Return physical disk and Workspace-managed storage without mutating data."""
    disk = shutil.disk_usage(S.DATA.parent)
    folders = {
        "files": (S.FILES, van("backup_system.noi_dung_va_tai_lieu")),
        "skills": (S.SKILL_DIRS, van("backup_system.tai_nguyen_skill")),
        "trash": (S.TRASH, van("backup_system.thung_rac")),
        "backups": (S.BACKUPS, van("backup_system.ban_sao_luu")),
        "logs": (S.DATA / "logs", van("backup_system.tep_nhat_ky_phu")),
    }
    # cơ sở dữ liệu tính cả tệp tạm -wal/-shm; phần còn lại của thư mục data (cấu hình, lượt chạy AI…) gom vào "Khác" để tổng các phần khớp tổng dữ liệu
    db_bytes = sum(Path(str(S.DB) + suf).stat().st_size for suf in ("", "-wal", "-shm") if Path(str(S.DB) + suf).is_file())
    parts = [{"key":"database","label":"SQLite database","path":str(S.DB),"bytes":db_bytes}]
    for key, (path, label) in folders.items():
        parts.append({"key":key,"label":label,"path":str(path),"bytes":directory_size_bytes(path)})
    data_total = directory_size_bytes(S.DATA) + next(x["bytes"] for x in parts if x["key"]=="backups")
    parts.append({"key":"other","label":van("backup_system.khac"),"path":str(S.DATA),"bytes":max(0, data_total - sum(x["bytes"] for x in parts))})
    with S.connect() as con:
        counts = {str(row[0]): int(row[1]) for row in con.execute("SELECT type, COUNT(*) FROM items WHERE status != 'trashed' GROUP BY type")}
        all_counts = {str(row[0]): int(row[1]) for row in con.execute("SELECT type, COUNT(*) FROM items GROUP BY type")}
        trash_count = int(con.execute("SELECT COUNT(*) FROM items WHERE status = 'trashed'").fetchone()[0])
        # These are logical payload estimates inside SQLite, not additional disk usage.
        skill_payload = int(con.execute("""SELECT
            COALESCE((SELECT SUM(length(content_snapshot) + length(manifest_json)) FROM skill_versions),0) +
            COALESCE((SELECT SUM(length(payload) + length(path) + length(sha256)) FROM skill_version_files),0)""").fetchone()[0])
        trash_payload = int(con.execute("""SELECT
            COALESCE((SELECT SUM(length(COALESCE(i.name,'')) + length(COALESCE(i.description,'')) + length(COALESCE(i.config_json,'')) + length(COALESCE(i.content_file,'')) + length(COALESCE(i.managed_dir,''))) FROM items i WHERE i.status='trashed'),0) +
            COALESCE((SELECT SUM(length(COALESCE(sv.content_snapshot,'')) + length(COALESCE(sv.manifest_json,''))) FROM skill_versions sv JOIN items i ON i.id=sv.skill_id WHERE i.status='trashed'),0) +
            COALESCE((SELECT SUM(length(COALESCE(svf.payload,'')) + length(COALESCE(svf.path,'')) + length(COALESCE(svf.sha256,''))) FROM skill_version_files svf JOIN skill_versions sv ON sv.id=svf.version_id JOIN items i ON i.id=sv.skill_id WHERE i.status='trashed'),0)""").fetchone()[0])
        activity_count = int(con.execute("SELECT COUNT(*) FROM activity").fetchone()[0])
        activity_bytes = int(con.execute("SELECT COALESCE(SUM(length(COALESCE(detail,'')) + length(COALESCE(metadata_json,'')) + length(COALESCE(item_name,''))),0) FROM activity").fetchone()[0])
        oldest_activity = con.execute("SELECT MIN(created_at) FROM activity").fetchone()[0]
        newest_activity = con.execute("SELECT MAX(created_at) FROM activity").fetchone()[0]
        skill_versions = int(con.execute("SELECT COUNT(*) FROM skill_versions").fetchone()[0])
        trash_by_type = {str(row[0]): int(row[1]) for row in con.execute("SELECT type, COUNT(*) FROM items WHERE status='trashed' GROUP BY type")}
    mount_path = str(S.DATA.parent)
    return {"root":mount_path,"data_path":str(S.DATA),"database_path":str(S.DB),"disk":{"total_bytes":disk.total,"used_bytes":disk.used,"free_bytes":disk.free,"percent_used":round((disk.used/disk.total)*100,1) if disk.total else 0,"checked_path":mount_path},"data_total_bytes":data_total,"parts":parts,"items_by_type":counts,"all_items_by_type":all_counts,"skill_version_count":skill_versions,"logical_storage":{"skills":{"item_count":all_counts.get("Skill",0),"version_count":skill_versions,"sqlite_payload_bytes":skill_payload,"files_bytes":directory_size_bytes(S.SKILL_DIRS)},"trash":{"item_count":trash_count,"items_by_type":trash_by_type,"sqlite_payload_bytes":trash_payload,"files_bytes":directory_size_bytes(S.TRASH)},"note":van("backup_system.dung_luong_sqlite_theo_nhom_la")},"activity":{"count":activity_count,"estimated_payload_bytes":activity_bytes,"oldest_created_at":oldest_activity,"newest_created_at":newest_activity,"retention_days":30},"calculation_note":van("backup_system.dung_luong_theo_tep_tren_o")}


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


EXTRA_BACKUP_DATA = ("flow-layout.json", "flow-layout.default.json", "projects.json", "activity-settings.json", "backup-settings.json", "system-auto-backup.json", "author_sign.key", "owner.json")


class BackupRace(Exception):
    """A file changed while the backup was being written; the whole backup is retried."""


def ids_with_source_file(db_path):
    """ID các mục có file .md gốc trên MacBook (nội dung nạp lại được từ file, không cần lưu bản sao)."""
    out = set()
    con = sqlite3.connect(str(db_path), timeout=5)
    try:
        for item_id, cfg in con.execute("SELECT id, config_json FROM items"):
            try:
                if json.loads(cfg or "{}").get("source_file"):
                    out.add(item_id)
            except (TypeError, ValueError):
                pass
    finally:
        con.close()
    return out


WORKSPACE_SECTIONS = ("projects", "rules", "knowledge", "guides", "skills", "tasks", "memory", "project-data")

def workspace_directories():
    paths = []
    for section in WORKSPACE_SECTIONS:
        root = S.WORKSPACE_ROOT / section
        if root.exists():
            paths.append(section)
            paths.extend(p.relative_to(S.WORKSPACE_ROOT).as_posix() for p in root.rglob("*") if p.is_dir() and not p.is_symlink())
    if len(paths) > 10000: raise ValueError("Too many workspace directories for snapshot")
    return sorted(set(paths))


def stage_workspace_directories(manifest, stage):
    from pathlib import PurePosixPath
    directories = manifest.get("workspace_dirs", [])
    if not isinstance(directories, list) or len(directories) > 10000:
        raise ValueError("Invalid workspace directory manifest")
    for raw in directories:
        if not isinstance(raw, str): raise ValueError("Invalid workspace directory")
        parts = PurePosixPath(raw).parts
        if not parts or parts[0] not in WORKSPACE_SECTIONS or any(p in (".", "..") or ":" in p or "\\" in p for p in parts):
            raise ValueError("Unsafe workspace directory")
        target = stage / "extra" / "workspace"
        target = target.joinpath(*parts)
        if (stage / "extra" / "workspace").resolve() not in target.resolve().parents:
            raise ValueError("Workspace directory escapes stage")
        target.mkdir(parents=True, exist_ok=True)


def extra_backup_map():
    """arc path -> live path for the small config files and the custom System Flow icons."""
    out = {}
    for n in EXTRA_BACKUP_DATA:
        p = S.DATA / n
        if p.is_file() and not p.is_symlink():
            out["extra/data/" + n] = p
    if S.FLOW_ICON_DIR.is_dir() and not S.FLOW_ICON_DIR.is_symlink():
        for p in sorted(S.FLOW_ICON_DIR.glob("*.png")):
            if p.is_file() and not p.is_symlink():
                out["extra/icons/" + p.name] = p
    # Lite snapshots include the file-first workspace, not just its SQLite index.
    for section in ("projects", "rules", "knowledge", "guides", "skills", "tasks", "memory", "project-data"):
        for item in collect_app_files(S.WORKSPACE_ROOT / section, "extra/workspace/" + section):
            if section != "projects" and item["source"].name.endswith(".lock"):
                continue
            out[item["path"]] = item["source"]
    for name in ("projects_registry.json",):
        p = S.WORKSPACE_ROOT / name
        if p.is_file() and not p.is_symlink(): out["extra/workspace/"+name]=p
    return out


def extra_restore_target(arc):
    """Whitelist: where an extra/... archive path may be restored. None means refuse."""
    rel = arc[len("extra/"):] if arc.startswith("extra/") else ""
    if rel.startswith("workspace/"):
        from pathlib import PurePosixPath
        raw = rel[len("workspace/"):]
        parts = PurePosixPath(raw).parts
        allowed = {"projects", "rules", "knowledge", "guides", "skills", "tasks", "memory", "project-data", "projects_registry.json"}
        if not parts or parts[0] not in allowed or any(x in (".", "..") or ":" in x or "\\" in x for x in parts):
            return None
        target = S.WORKSPACE_ROOT.joinpath(*parts).resolve()
        if S.WORKSPACE_ROOT.resolve() not in target.parents: return None
        return target
    if rel.startswith("data/") and rel[5:] in EXTRA_BACKUP_DATA:
        return S.DATA / rel[5:]
    if rel.startswith("icons/") and re.fullmatch(r"[A-Za-z0-9_]{1,40}\.png", rel[6:]):
        return S.FLOW_ICON_DIR / rel[6:]
    return None


def collect_app_files(root, prefix):
    root = Path(root)
    if root.is_symlink():
        raise ValueError("Backup refused: managed root is a symlink: " + str(root))
    if not root.exists():
        return []
    if not root.is_dir():
        raise ValueError("Backup refused: managed root is not a directory: " + str(root))
    found = []
    total = 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Backup refused: symlink found under " + str(root))
        if not path.is_file():
            continue
        resolved = path.resolve()
        if root.resolve() not in resolved.parents:
            raise ValueError("Backup refused: path escapes managed root")
        rel = path.relative_to(root).as_posix()
        arc = prefix + "/" + rel if prefix else rel
        size = path.stat().st_size
        total += size
        found.append({"path": arc, "source": path, "size": size})
        if len(found) > MAX_BACKUP_FILES or total > MAX_BACKUP_UNPACKED:
            raise ValueError("Workspace exceeds the full-backup size or file-count limit")
    return found


def validate_workspace_database(db_path, archive_paths=None, optional_ids=None):
    optional_ids = set(optional_ids or ())
    db_path = Path(db_path)
    try:
        con = sqlite3.connect(str(db_path), timeout=5)
        con.row_factory = sqlite3.Row
        result = con.execute("PRAGMA quick_check").fetchone()[0]
        if result != "ok":
            raise ValueError("SQLite quick_check failed")
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"items", "item_links", "activity", "skill_versions", "skill_version_files"}
        if not required.issubset(tables):
            raise ValueError("Backup database is missing required Workspace tables")
        foreign_errors = con.execute("PRAGMA foreign_key_check").fetchall()
        if foreign_errors:
            raise ValueError("Backup database contains broken foreign-key references")
        records = con.execute("SELECT id,type,status,content_file,managed_dir FROM items").fetchall()
        if len(records) > 5000:
            raise ValueError("Backup database has an excessive number of records")
        allowed_types = {"Agent", "Skill", "Project", "Tool"}
        allowed_status = {"active", "archived", "trashed"}
        for record in records:
            name = str(record["content_file"] or "")
            if (record["type"] not in allowed_types or record["status"] not in allowed_status or
                not name or Path(name).name != name or "/" in name or "\\" in name or name in (".", "..")):
                raise ValueError("Backup database contains an unsafe item path or invalid record")
            managed_dir = str(record["managed_dir"] or "")
            if managed_dir and (Path(managed_dir).name != managed_dir or "/" in managed_dir or "\\" in managed_dir or managed_dir in (".", "..")):
                raise ValueError("Backup database contains an unsafe managed Skill directory")
            if archive_paths is not None:
                if record["id"] in optional_ids:
                    continue   # bản sao lưu nhẹ: nội dung nằm ở file .md gốc trên MacBook
                if "files/" + name not in archive_paths:
                    raise ValueError("Backup is missing the content file referenced by record " + str(record["id"]))
                if managed_dir and record["type"] == "Skill" and "skills/" + managed_dir + "/SKILL.md" not in archive_paths:
                    raise ValueError("Backup is missing SKILL.md for Skill " + str(record["id"]))
        try: task_n = con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        except sqlite3.Error: task_n = None   # bản sao lưu cũ chưa có bảng công việc
        return {"records":len(records),"links":con.execute("SELECT COUNT(*) FROM item_links").fetchone()[0],
                "versions":con.execute("SELECT COUNT(*) FROM skill_versions").fetchone()[0], "tasks":task_n}
    finally:
        try: con.close()
        except Exception: pass


def build_full_backup(reason="manual", name=None, fingerprint=None):
    """Create a verified ZIP snapshot; retry if a file changes while it is being written."""
    last = None
    for _attempt in range(3):
        try:
            return _build_full_backup_once(reason, name, fingerprint)
        except BackupRace as exc:
            last = exc
            time.sleep(0.5)
    raise ValueError(doan("backup_system.khong_tao_duoc_ban_sao_luu_nhat") + str(last))


def _build_full_backup_once(reason="manual", name=None, fingerprint=None):
    """Create a portable ZIP snapshot of SQLite plus all app-managed content."""
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%d-%H%M%S")
    token = uuid.uuid4().hex[:8]
    tmp_db = S.BACKUPS / (".snapshot-db-" + token + ".sqlite")
    tmp_zip = S.BACKUPS / (".snapshot-zip-" + token + ".tmp")
    filename = BACKUP_PREFIX + stamp + ("-auto" if reason == "auto" else "") + "-" + token + ".zip"
    dest = backup_dir_for(filename) / filename
    try:
        fp = fingerprint or content_fingerprint()
        source = S.connect()
        target = sqlite3.connect(str(tmp_db))
        try:
            source.backup(target)
            target.commit()
        finally:
            target.close()
            source.close()
        files = [{"path":_live_db_name(),"source":tmp_db,"size":tmp_db.stat().st_size}]
        slim = True   # mọi bản sao lưu trong app đều nhẹ: nội dung .md lấy lại từ file gốc
        skipped = ids_with_source_file(tmp_db) if slim else set()
        if slim:
            con_k = sqlite3.connect(str(tmp_db), timeout=5)
            try:
                skipped_names = {r[0] for r in con_k.execute("SELECT content_file FROM items WHERE id IN (%s)" % ",".join("?" * len(skipped)), tuple(skipped))} if skipped else set()
            finally:
                con_k.close()
            files.extend(x for x in collect_app_files(S.FILES, "files") if x["path"][len("files/"):] not in skipped_names)
        else:
            files.extend(collect_app_files(S.FILES, "files"))
        files.extend(collect_app_files(S.SKILL_DIRS, "skills"))
        files.extend(collect_app_files(S.TRASH, "trash"))
        for arc, src in extra_backup_map().items():
            files.append({"path":arc,"source":src,"size":src.stat().st_size})
        if len(files) > MAX_BACKUP_FILES:
            raise ValueError("Workspace exceeds the full-backup file-count limit")
        if sum(entry["size"] for entry in files) > MAX_BACKUP_UNPACKED:
            raise ValueError("Workspace exceeds the 500 MB full-backup limit")
        archive_paths = {entry["path"] for entry in files}
        db_stats = validate_workspace_database(tmp_db, archive_paths, skipped)
        total = 0
        with zipfile.ZipFile(tmp_zip,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zf:
            for entry in files:
                # Read each file ONCE: size and sha256 come from the very bytes written to the zip,
                # so a file edited while the backup runs can no longer break the manifest.
                try:
                    data = Path(entry["source"]).read_bytes()
                except OSError as exc:
                    raise BackupRace(doan("backup_system.khong_doc_duoc") + entry["path"] + ": " + str(exc))
                entry["size"] = len(data)
                entry["sha256"] = hashlib.sha256(data).hexdigest()
                total += len(data)
                zf.writestr(entry["path"], data)
            if total > MAX_BACKUP_UNPACKED:
                raise ValueError("Workspace exceeds the 500 MB full-backup limit")
            manifest = {"format":BACKUP_FORMAT,"created_at":S.now(),"reason":reason,"content_fingerprint":fp,
                        "file_count":len(files),"uncompressed_bytes":total,"database":db_stats,
                        "files":[{"path":x["path"],"size":x["size"],"sha256":x["sha256"]} for x in files], "workspace_dirs": workspace_directories()}
            manifest["lite_layout"] = "flat" if S.WORKSPACE_ROOT == S.DATA.parent else "workspace"
            if slim:
                manifest["slim"] = True
                manifest["slim_skipped_ids"] = sorted(skipped)
            zf.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
        try:
            inspect_full_backup(tmp_zip)   # self-check: never publish a zip that cannot be restored
        except Exception as exc:
            raise BackupRace(doan("backup_system.ban_vua_tao_khong_qua_kiem_tra") + str(exc))
        if tmp_zip.stat().st_size > MAX_BACKUP_UPLOAD:
            raise ValueError("Compressed full backup exceeds 200 MB")
        os.replace(tmp_zip,dest)
        if name and reason != "auto": set_backup_entry(filename, name=name)
        try:
            with S.connect() as con:
                S.log(con,"full_backup",None,"Workspace",f"{filename}; files={len(files)}; bytes={total}")
        except Exception:
            pass
        return {"ok":True,"filename":filename,"path":str(dest),"size":dest.stat().st_size,
                "sha256":file_sha256(dest),"download":"/api/backups/download?name="+filename,
                "manifest":manifest}
    finally:
        for suffix in ("", "-wal", "-shm"):   # SQLite chế độ WAL để lại -wal/-shm cạnh tệp tạm; trước đây chỉ xóa tệp chính
            Path(str(tmp_db) + suffix).unlink(missing_ok=True)
        tmp_zip.unlink(missing_ok=True)


_BACKUP_META_CACHE = {}


def backup_manifest_summary(path):
    """Cheap summary (reason, record count, file count) read from manifest.json inside a backup ZIP."""
    try:
        st = path.stat(); key = (path.name, st.st_mtime_ns, st.st_size)
        if key in _BACKUP_META_CACHE: return _BACKUP_META_CACHE[key]
        with zipfile.ZipFile(path, "r") as zf:
            info = zf.getinfo("manifest.json")
            if info.file_size > 2_000_000: raise ValueError("manifest too large")
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        out = {"reason": str(manifest.get("reason") or ""), "file_count": manifest.get("file_count"),
               "records": (manifest.get("database") or {}).get("records"),
               "tasks": (manifest.get("database") or {}).get("tasks"),
               "fingerprint": manifest.get("content_fingerprint")}
    except Exception:
        out = {}
    if len(_BACKUP_META_CACHE) > 200: _BACKUP_META_CACHE.clear()
    try: _BACKUP_META_CACHE[key] = out
    except NameError: pass
    return out


def inspect_full_backup(zip_path, validation_dir=None):
    """Validate archive paths, manifest hashes and SQLite integrity before restore."""
    zip_path = Path(zip_path)
    if zip_path.stat().st_size > MAX_BACKUP_UPLOAD:
        raise ValueError("Backup ZIP exceeds 200 MB")
    owned_temp = validation_dir is None
    temp = Path(validation_dir) if validation_dir else Path(__import__("tempfile").mkdtemp(prefix=".backup-validate-",dir=S.DATA))
    temp.mkdir(parents=True,exist_ok=True)
    live_db_name = _live_db_name()
    accepted_dbs = _accepted_backup_db_names()
    db_temp = temp / live_db_name
    try:
        with zipfile.ZipFile(zip_path,"r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_BACKUP_FILES + 1:
                raise ValueError("Backup contains too many archive entries")
            names = set()
            total = 0
            for info in infos:
                name = info.filename
                parts = name.split("/")
                mode = (info.external_attr >> 16) & 0xFFFF
                if (not name or name.startswith("/") or "\\" in name or
                    any(p in ("",".","..") for p in parts) or info.is_dir() or
                    __import__("stat").S_ISLNK(mode) or name in names):
                    raise ValueError("Backup contains an unsafe, duplicate or unsupported ZIP path")
                if name != "manifest.json" and not (name in accepted_dbs or name.startswith(("files/","skills/","trash/","extra/"))):
                    raise ValueError("Backup contains a path outside managed Workspace data")
                if name.startswith("extra/") and extra_restore_target(name) is None:
                    raise ValueError("Backup contains an unsupported extra file: " + name)
                names.add(name)
                total += info.file_size
                if info.file_size > MAX_BACKUP_UNPACKED or total > MAX_BACKUP_UNPACKED:
                    raise ValueError("Backup unpacked data exceeds 500 MB")
            found_dbs = sorted(names & accepted_dbs)
            if "manifest.json" not in names or len(found_dbs) != 1:
                raise ValueError(f"Backup is missing manifest.json or {live_db_name}")
            archive_db_name = found_dbs[0]
            try:
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            except Exception:
                raise ValueError("Backup manifest is invalid JSON or UTF-8")
            if manifest.get("format") != BACKUP_FORMAT or not isinstance(manifest.get("files"),list):
                raise ValueError("Unsupported full Workspace backup format")
            expected = {}
            for entry in manifest["files"]:
                if not isinstance(entry,dict) or not isinstance(entry.get("path"),str):
                    raise ValueError("Backup manifest contains an invalid file entry")
                path = entry["path"]
                if path in expected or path == "manifest.json":
                    raise ValueError("Backup manifest contains duplicate or reserved paths")
                if (path.startswith("/") or "\\" in path or any(p in ("",".","..") for p in path.split("/"))):
                    raise ValueError("Backup manifest contains an unsafe path")
                expected[path] = entry
            if set(expected) != names - {"manifest.json"}:
                raise ValueError("Archive entries do not match the manifest")
            for path, entry in expected.items():
                info = zf.getinfo(path)
                if not isinstance(entry.get("size"),int) or entry["size"] != info.file_size:
                    raise ValueError("Backup file size does not match manifest: " + path)
                if not isinstance(entry.get("sha256"),str):
                    raise ValueError("Backup file hash is missing: " + path)
                digest = hashlib.sha256()
                with zf.open(info,"r") as src:
                    while True:
                        chunk = src.read(1024 * 1024)
                        if not chunk: break
                        digest.update(chunk)
                if digest.hexdigest() != entry["sha256"]:
                    raise ValueError("Backup SHA-256 mismatch: " + path)
            with zf.open(archive_db_name,"r") as src, db_temp.open("wb") as out:
                shutil.copyfileobj(src,out,1024 * 1024)
        db_paths=set(expected)
        optional_ids=set(manifest.get("slim_skipped_ids") or []) if manifest.get("slim") is True else set()
        db_stats=validate_workspace_database(db_temp,db_paths,optional_ids)
        return {"ok":True,"format":BACKUP_FORMAT,"created_at":manifest.get("created_at"),
                "reason":manifest.get("reason",""),"file_count":len(expected),
                "uncompressed_bytes":total,"database":db_stats,"manifest":manifest,
                "db_filename":archive_db_name}
    finally:
        if owned_temp:
            shutil.rmtree(temp,ignore_errors=True)


def _restore_replace(src, dest):
    """Wait briefly for Windows to release a recently closed file."""
    for delay in (0.05, 0.1, 0.2, 0.4, 0.8, None):
        try:
            return os.replace(src, dest)
        except OSError as exc:
            if delay is None or getattr(exc, "winerror", None) not in (5, 32, 33):
                raise
            time.sleep(delay)


def restore_full_backup(candidate_path):
    """Restore only a verified app-generated backup, retaining originals until validation."""
    candidate_path = Path(candidate_path)
    if candidate_path.is_symlink() or candidate_path.resolve().parent not in (S.BACKUP_AUTO_DIR.resolve(), S.BACKUP_MANUAL_DIR.resolve()):
        raise ValueError(cau("backup_system.ban_sao_luu_phai_nam_trong_data"))
    inspected = inspect_full_backup(candidate_path)
    expected = "flat" if S.WORKSPACE_ROOT == S.DATA.parent else "workspace"
    if inspected["manifest"].get("lite_layout","workspace") != expected:
        raise ValueError("Bản sao thuộc cấu trúc thư mục khác. Mở kho gốc để khôi phục, sau đó chuyển lại bằng Quản lý nguồn.")
    token = uuid.uuid4().hex
    stage = S.DATA / (".restore-stage-" + token)
    rollback = S.DATA / (".restore-rollback-" + token)
    stage.mkdir()
    rollback.mkdir()
    moved = []
    installed = []
    incomplete = False
    try:
        for name in ("files", "skills", "trash"):
            (stage / name).mkdir()
        stage_workspace_directories(inspected["manifest"], stage)
        live_db_name = _live_db_name()
        archive_db_name = inspected.get("db_filename") or live_db_name
        with zipfile.ZipFile(candidate_path, "r") as zf:
            for entry in inspected["manifest"]["files"]:
                arc = entry["path"]
                if arc == archive_db_name:
                    out = stage / live_db_name
                elif arc.startswith("extra/"):
                    if extra_restore_target(arc) is None:
                        raise ValueError(cau("backup_system.backup_chua_tep_phu_khong_duoc_ho"))
                    out = stage / arc
                else:
                    prefix, rel = arc.split("/", 1)
                    if prefix not in ("files", "skills", "trash"):
                        raise ValueError(cau("backup_system.backup_chua_duong_dan_khong_duoc_ho"))
                    out = stage / prefix / rel
                    base = (stage / prefix).resolve()
                    if base not in out.resolve().parents:
                        raise ValueError(cau("backup_system.duong_dan_trong_ban_sao_luu_thoat"))
                out.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(arc, "r") as src, out.open("wb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
        backup_paths = {x["path"] for x in inspected["manifest"]["files"]}
        slim = inspected["manifest"].get("slim") is True
        optional_ids = set(inspected["manifest"].get("slim_skipped_ids") or []) if slim else set()
        staged_stats = validate_workspace_database(stage / live_db_name, backup_paths, optional_ids)

        import gc
        from contextlib import closing
        gc.collect()
        db_con = S.connect()
        try:
            result = db_con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if result and result[0] != 0:
                raise ValueError(cau("backup_system.sqlite_dang_ban_hay_dong_cac_tab"))
        finally:
            db_con.close()

        for name, live in (("files", S.FILES), ("skills", S.SKILL_DIRS), ("trash", S.TRASH)):
            if live.is_symlink():
                raise ValueError(cau("backup_system.thu_muc_du_lieu_hien_tai_la"))
            if slim and name == "files":
                # bản nhẹ: KHÔNG thay cả thư mục files; chỉ chép đè các file có trong bản sao lưu
                live.mkdir(parents=True, exist_ok=True)
                for src_f in sorted((stage / "files").rglob("*")):
                    if not src_f.is_file():
                        continue
                    rel = src_f.relative_to(stage / "files")
                    dest = live / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if dest.exists():
                        old_f = rollback / "files-merge" / rel
                        old_f.parent.mkdir(parents=True, exist_ok=True)
                        _restore_replace(dest, old_f)
                        moved.append((dest, old_f))
                    _restore_replace(src_f, dest)
                    installed.append(dest)
                continue
            old = rollback / name
            if live.exists():
                _restore_replace(live, old)
                moved.append((live, old))
            _restore_replace(stage / name, live)
            installed.append(live)

        gc.collect()  # release expired sqlite handles before renaming on Windows
        for suffix in ("", "-wal", "-shm"):
            live_db = Path(str(S.DB) + suffix)
            if live_db.exists():
                old_db = rollback / (live_db_name + suffix)
                _restore_replace(live_db, old_db)
                moved.append((live_db, old_db))
        _restore_replace(stage / live_db_name, S.DB)
        installed.append(S.DB)
        # Restore the complete Lite file-first sections, including empty ones.
        # This also removes documents created after the snapshot; rollback retains them on failure.
        for section in ("projects", "rules", "knowledge", "guides", "skills", "tasks", "memory", "project-data"):
            live = S.WORKSPACE_ROOT / section
            staged = stage / "extra" / "workspace" / section
            staged.mkdir(parents=True, exist_ok=True)
            if live.is_symlink(): raise ValueError("Workspace section must not be a symlink")
            if live.exists():
                old = rollback / ("workspace-" + section)
                _restore_replace(live, old); moved.append((live, old))
            _restore_replace(staged, live); installed.append(live)
        for entry in inspected["manifest"]["files"]:
            arc = entry["path"]
            if arc.startswith("extra/workspace/") and arc.split("/")[2] in ("projects", "rules", "knowledge", "guides", "skills", "tasks", "memory", "project-data"):
                continue
            if not arc.startswith("extra/"):
                continue
            live = extra_restore_target(arc)
            live.parent.mkdir(parents=True, exist_ok=True)
            if live.is_symlink():
                raise ValueError(cau("backup_system.tep_cau_hinh_hien_tai_la_symlink"))
            if live.exists():
                old = rollback / ("extra-" + arc.replace("/", "_"))
                _restore_replace(live, old)
                moved.append((live, old))
            _restore_replace(stage / arc, live)
            installed.append(live)
        validate_workspace_database(S.DB, backup_paths, optional_ids)
        S.init_db()   # older backups may lack columns added later (e.g. activity.metadata_json): migrate before using the database
        with closing(S.connect()) as con, con:
            if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError(cau("backup_system.sqlite_sau_khoi_phuc_khong_vuot_qua"))
            S.log(con, "workspace_restored", None, "Workspace",
                "Restored verified full backup: " + candidate_path.name)
        shutil.rmtree(rollback, ignore_errors=True)
        return {"ok": True, "records": staged_stats["records"], "links": staged_stats["links"],
                "versions": staged_stats["versions"], "tasks": staged_stats.get("tasks"), "files": inspected["file_count"]}
    except Exception as exc:
        # A failed migration can leave handles and sidecars for the new database.
        gc.collect()
        if S.DB in installed:
            for suffix in ("-wal", "-shm", "-journal"):
                sidecar = Path(str(S.DB) + suffix)
                if sidecar.exists():
                    installed.append(sidecar)
        for live in reversed(installed):
            try:
                if live.exists() or live.is_symlink():
                    _restore_replace(live, stage / ("rejected-" + uuid.uuid4().hex))
            except OSError:
                incomplete = True
        for live, old in reversed(moved):
            try:
                if live.exists() or live.is_symlink():
                    incomplete = True
                    continue
                _restore_replace(old, live)
            except OSError:
                incomplete = True
        if incomplete:
            raise ValueError("Chưa trả lại đủ dữ liệu cũ. Ngừng sử dụng kho, giữ nguyên thư mục data/" + rollback.name + " và liên hệ hỗ trợ.") from exc
        shutil.rmtree(rollback, ignore_errors=True)
        if isinstance(exc, PermissionError) or getattr(exc, "winerror", None) in (32, 33):
            raise ValueError("Không thể thay tệp. Đóng tài liệu đang mở trong kho và các phiên Lite khác, kiểm tra quyền ghi rồi thử lại.") from exc
        if isinstance(exc, sqlite3.OperationalError) and getattr(exc, "sqlite_errorcode", 0) & 255 in (5, 6):
            raise ValueError("Dữ liệu đang bận. Đợi thao tác khác hoàn tất rồi thử lại.") from exc
        raise
    finally:
        if not incomplete:
            shutil.rmtree(stage, ignore_errors=True)


BACKUP_NAME_RE = re.compile(r"(?:s-core-db|workspace-full)-[A-Za-z0-9T-]+-[a-f0-9]{8}\.zip", re.IGNORECASE)


AUTO_BACKUP_DEFAULT_KEEP = 30


AUTO_BACKUP_MAX_KEEP = 10000


_BACKUP_LOCK = threading.Lock()


_LAST_AUTO_CHECK = {"t": 0.0, "result": None}


def _write_json_atomic(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp"); tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8"); os.replace(tmp, path)


def backup_settings():
    """Read the settings. The first read stores count_from=now, so backups that already exist are never pruned."""
    try: data = json.loads(S.BACKUP_SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError): data = {}
    if not isinstance(data, dict): data = {}
    enabled = data.get("auto_enabled"); enabled = enabled if isinstance(enabled, bool) else True
    keep = data.get("keep"); keep = keep if (isinstance(keep, int) and not isinstance(keep, bool) and 1 <= keep <= AUTO_BACKUP_MAX_KEEP) else AUTO_BACKUP_DEFAULT_KEEP
    count_from = data.get("count_from"); fresh = not (isinstance(count_from, str) and count_from)
    if fresh: count_from = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = {"auto_enabled": enabled, "keep": keep, "count_from": count_from}
    if fresh or data.get("auto_enabled") != enabled or data.get("keep") != keep:
        try: _write_json_atomic(S.BACKUP_SETTINGS, out)
        except OSError: pass
    return out


def save_backup_settings(data):
    cur = backup_settings(); enabled = data.get("auto_enabled", cur["auto_enabled"])
    if not isinstance(enabled, bool): raise ValueError(cau("backup_system.cong_tac_tu_dong_sao_luu_phai"))
    raw = data.get("keep", cur["keep"])
    try: keep = int(raw)
    except (TypeError, ValueError): raise ValueError(cau("backup_system.so_ban_giu_lai_phai_la_so") % AUTO_BACKUP_MAX_KEEP)
    if isinstance(raw, bool) or str(raw).strip() != str(keep) or not 1 <= keep <= AUTO_BACKUP_MAX_KEEP:
        raise ValueError(cau("backup_system.so_ban_giu_lai_phai_la_so") % AUTO_BACKUP_MAX_KEEP)
    # lowering the number never deletes anything: counting simply starts again from now
    count_from = datetime.now(timezone.utc).isoformat(timespec="seconds") if keep < cur["keep"] else cur["count_from"]
    _write_json_atomic(S.BACKUP_SETTINGS, {"auto_enabled": enabled, "keep": keep, "count_from": count_from})
    with S.connect() as con: S.log(con, "backup_settings", None, "Workspace", (van("backup_system.tu_dong_sao_luu") + (van("backup_system.bat") if enabled else van("backup_system.tat"))) + van("backup_system.giu") + str(keep) + van("backup_system.ban_tu_dong"))
    return backup_settings()


def clean_backup_name(value):
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(value if value is not None else ""))
    return re.sub(r"\s+", " ", text).strip()[:80]


def backup_entries():
    try: data = json.loads(S.BACKUP_NAMES.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, dict)} if isinstance(data, dict) else {}


def set_backup_entry(filename, name=None, keep=None, drop=False):
    """Custom name / 'keep forever' flag of one backup. Returns the cleaned name."""
    entries = backup_entries(); clean = ""
    if drop: entries.pop(filename, None)
    else:
        entry = dict(entries.get(filename) or {})
        if name is not None: clean = clean_backup_name(name); entry["name"] = clean
        if keep is not None: entry["keep"] = bool(keep)
        if not entry.get("name") and not entry.get("keep"): entries.pop(filename, None)
        else: entries[filename] = entry
    live = {q.name for q in backup_zip_paths()}
    _write_json_atomic(S.BACKUP_NAMES, {k: v for k, v in entries.items() if k in live or k == filename and not drop})
    return clean


def backup_order(path):
    """Sort key: creation time from the file name (seconds), then the file's mtime for backups made in the same second."""
    try: return (backup_created_at(path), path.stat().st_mtime_ns)
    except OSError: return (backup_created_at(path), 0)


def backup_created_at(path):
    m = re.match(r"(?:s-core-db|workspace-full)-(\d{8}T\d{6})Z", path.name, re.IGNORECASE)
    if m:
        try: return datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
        except ValueError: pass
    m_vn = re.match(r"(?:s-core-db|workspace-full)-(\d{8}-\d{6})(?:-|$)", path.name, re.IGNORECASE)
    if m_vn:
        try: return datetime.strptime(m_vn.group(1), "%Y%m%d-%H%M%S").replace(tzinfo=timezone(timedelta(hours=7))).astimezone(timezone.utc)
        except ValueError: pass
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)


def content_fingerprint():
    """SHA-256 of what a backup protects. The activity log and the timestamps touched on every start are left out."""
    h = hashlib.sha256()
    with S.connect() as con:
        def feed(label, sql):
            h.update(("\n#" + label + "\n").encode())
            for row in con.execute(sql): h.update(repr(tuple(row)).encode("utf-8")); h.update(b"\n")
        feed("items", "SELECT id,type,name,description,status,content_file,created_at,deleted_at,enabled,config_json,managed_dir FROM items ORDER BY id")
        feed("tags", "SELECT id,name,color FROM tags ORDER BY id")
        feed("item_tags", "SELECT item_id,tag_id FROM item_tags ORDER BY item_id,tag_id")
        feed("item_links", "SELECT source_id,target_id,relation FROM item_links ORDER BY source_id,target_id,relation")
        feed("skill_versions", "SELECT id,skill_id,version_no,reason,content_sha256 FROM skill_versions ORDER BY id")
        feed("skill_version_files", "SELECT version_id,path,size,sha256 FROM skill_version_files ORDER BY version_id,path")
    for label, root in (("files", S.FILES), ("skills", S.SKILL_DIRS), ("trash", S.TRASH)):
        h.update(("\n#" + label + "\n").encode())
        if root.is_symlink() or not root.exists(): continue
        for path in sorted(root.rglob("*")):
            if path.is_symlink() or not path.is_file(): continue
            h.update(path.relative_to(root).as_posix().encode()); h.update(b":"); h.update(file_sha256(path).encode()); h.update(b"\n")
    return h.hexdigest()


def newest_backup_info():
    best = None
    for q in backup_zip_paths():
        if not q.is_file() or q.is_symlink(): continue
        key = backup_order(q)
        if best is None or key > best[0]: best = (key, q)
    if best is None: return None
    return {"path": best[1], "created_at": best[0][0], "fingerprint": backup_manifest_summary(best[1]).get("fingerprint")}


def prune_auto_backups(settings=None):
    """Delete automatic backups beyond the newest `keep`. Older ones, renamed ones and manual ones are never touched."""
    cfg = settings or backup_settings(); entries = backup_entries()
    try: since = datetime.fromisoformat(cfg["count_from"])
    except ValueError: return 0
    if since.tzinfo is None: since = since.replace(tzinfo=timezone.utc)
    counted = []
    for pat in tuple(p + "*-auto-*.zip" for p in BACKUP_PREFIXES):
        for q in S.BACKUP_AUTO_DIR.glob(pat):
            if not q.is_file() or q.is_symlink() or (entries.get(q.name) or {}).get("keep"): continue
            if backup_created_at(q) >= since: counted.append((backup_order(q), q))
    counted.sort(key=lambda x: x[0], reverse=True)
    removed = 0
    for _, q in counted[cfg["keep"]:]:
        try: q.unlink(); set_backup_entry(q.name, drop=True); removed += 1
        except OSError: pass
    return removed


def auto_backup_check(trigger="page"):
    """Make one automatic backup if the content differs from the newest backup of any kind."""
    cfg = backup_settings()
    if not cfg["auto_enabled"]: return {"result": "off"}
    if not _BACKUP_LOCK.acquire(blocking=False): return {"result": "busy"}
    try:
        if time.time() - _LAST_AUTO_CHECK["t"] < 8 and _LAST_AUTO_CHECK["result"] is not None: return {"result": "recent"}
        fp = content_fingerprint(); newest = newest_backup_info()
        if newest is not None and newest["fingerprint"] == fp: res = {"result": "unchanged"}
        else:
            made = build_full_backup(reason="auto", fingerprint=fp)
            removed = prune_auto_backups(cfg)
            res = {"result": "created", "filename": made["filename"], "pruned": removed}
        _LAST_AUTO_CHECK["t"] = time.time(); _LAST_AUTO_CHECK["result"] = res
        return res
    except Exception as exc:
        return {"result": "error", "error": type(exc).__name__}
    finally:
        _BACKUP_LOCK.release()


def backup_status():
    cfg = backup_settings(); entries = backup_entries()
    try: since = datetime.fromisoformat(cfg["count_from"])
    except ValueError: since = datetime.now(timezone.utc)
    if since.tzinfo is None: since = since.replace(tzinfo=timezone.utc)
    counted = legacy = 0
    for pat in tuple(p + "*-auto-*.zip" for p in BACKUP_PREFIXES):
        for q in S.BACKUP_AUTO_DIR.glob(pat):
            if not q.is_file() or q.is_symlink() or (entries.get(q.name) or {}).get("keep"): continue
            if backup_created_at(q) >= since: counted += 1
            else: legacy += 1
    newest = newest_backup_info()
    return dict(cfg, auto_count=counted, legacy_auto=legacy, dirty=(newest is None or newest["fingerprint"] != content_fingerprint()),
                last_backup_at=newest["created_at"].isoformat(timespec="seconds") if newest else None)


EXPORTS = {n: globals()[n] for n in (
    'AUTO_BACKUP_DEFAULT_KEEP',
    'AUTO_BACKUP_MAX_KEEP',
    'BACKUP_FORMAT',
    'BACKUP_NAME_RE',
    'BACKUP_PREFIX',
    'BACKUP_PREFIXES',
    'BackupRace',
    'EXTRA_BACKUP_DATA',
    'MAX_BACKUP_FILES',
    'MAX_BACKUP_UNPACKED',
    'MAX_BACKUP_UPLOAD',
    '_BACKUP_LOCK',
    '_BACKUP_META_CACHE',
    '_LAST_AUTO_CHECK',
    '_ZIP_COUNT_CACHE',
    '_build_full_backup_once',
    '_write_json_atomic',
    'auto_backup_check',
    'backup_created_at',
    'backup_dir_for',
    'backup_entries',
    'backup_manifest_summary',
    'backup_order',
    'backup_settings',
    'backup_status',
    'backup_zip_paths',
    'build_full_backup',
    'clean_backup_name',
    'collect_app_files',
    'content_fingerprint',
    'dir_available',
    'directory_size_bytes',
    'extra_backup_map',
    'extra_restore_target',
    'file_sha256',
    'ids_with_source_file',
    'inspect_full_backup',
    'migrate_backup_dirs',
    'newest_backup_info',
    'prune_auto_backups',
    'restore_full_backup',
    'save_backup_settings',
    'set_backup_entry',
    'storage_usage_snapshot',
    'validate_workspace_database',
    'zip_entry_count',
)}
