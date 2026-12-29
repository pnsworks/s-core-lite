"""Nhập Markdown hàng loạt: so trùng tên, nội dung, nguồn (tách từ server.py)."""
from pathlib import Path
import zipfile, io as _io, difflib as _difflib
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
from thong_bao import cau, van

S = None   # module server, gắn bằng bind() để đọc đường dẫn và hàm dùng chung đúng lúc chạy (kể cả khi bài thử ghi đè)


def bind(server_module):
    global S
    S = server_module


IMP_MAX_ENTRIES = 300


IMP_MAX_ENTRY_BYTES = 2_000_000


IMP_MAX_TOTAL_BYTES = 40_000_000


IMP_SECTIONS = ("knowledge", "guides", "rules", "skills")
IMP_ALLOWED_IMPORT_SECTIONS = ("knowledge", "guides", "skills")


def imp_norm(text):
    return "\n".join(l.rstrip() for l in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip()


def imp_name_key(name):
    return re.sub(r"\s+", " ", str(name or "")).strip().casefold()


def imp_parse(filename, text):
    """Trả về (title, description) từ front-matter / H1 / tên file."""
    stem = re.sub(r"\.(md|markdown)$", "", Path(filename).name, flags=re.I)
    title = desc = ""
    fm = re.match(r"^---\n([\s\S]*?)\n---[ \t]*(?:\n|$)", text)
    if fm:
        rows = {m.group(1): m.group(2).strip().strip('"\'') for m in (re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", l) for l in fm.group(1).split("\n")) if m}
        title = rows.get("title") or rows.get("name") or ""
        desc = rows.get("description") or ""
    if not title:
        h = re.search(r"^#\s+(.+?)\s*$", text, re.M)
        title = h.group(1).strip() if h else stem
    title = re.sub(r"\s+", " ", re.sub(r"[  ]+", " ", title)).strip()[:120] or stem[:120] or van("import_md.muc_moi")
    if not desc: desc = "Nhập Markdown từ " + Path(filename).name
    return title, desc[:4000]


def imp_collect(files):
    """files: [{name, content} | {name, zip_base64}] -> list[{filename, path, text}]"""
    out, total = [], 0
    for f in files if isinstance(files, list) else []:
        name = str(f.get("name", "")).strip() or "tep.md"
        if f.get("zip_base64") is not None or name.lower().endswith(".zip"):
            try: raw = base64.b64decode(str(f.get("zip_base64", "")), validate=True)
            except Exception: raise ValueError(cau("import_md.zip_khong_doc_duoc") % name)
            try: zf = zipfile.ZipFile(_io.BytesIO(raw))
            except zipfile.BadZipFile: raise ValueError(cau("import_md.khong_phai_tep_zip_hop_le") % name)
            for info in zf.infolist():
                base = Path(info.filename).name
                if info.is_dir() or info.filename.startswith("__MACOSX") or base.startswith(".") or not re.search(r"\.(md|markdown)$", base, re.I): continue
                if info.file_size > IMP_MAX_ENTRY_BYTES: raise ValueError(cau("import_md.lon_hon_2_mb") % info.filename)
                total += info.file_size
                if total > IMP_MAX_TOTAL_BYTES: raise ValueError(cau("import_md.tong_noi_dung_vuot_40_mb"))
                out.append({"filename": base, "path": info.filename, "text": zf.read(info).decode("utf-8", "replace")})
        else:
            text = str(f.get("content", ""))
            if len(text.encode("utf-8")) > IMP_MAX_ENTRY_BYTES: raise ValueError(cau("import_md.lon_hon_2_mb") % name)
            total += len(text)
            out.append({"filename": Path(name).name, "path": name, "text": text})
        if len(out) > IMP_MAX_ENTRIES: raise ValueError(cau("import_md.toi_da_tep_moi_lan_nhap") % IMP_MAX_ENTRIES)
    if not out: raise ValueError(cau("import_md.khong_co_tep_markdown_nao_de_nhap"))
    return out


def imp_sample_diff(old, new, limit=10):
    a, b = old.split("\n"), new.split("\n")
    if len(a) + len(b) > 6000: return [], 0, 0
    added = removed = 0; sample = []
    for l in _difflib.unified_diff(a, b, lineterm="", n=0):
        if l.startswith(("+++", "---", "@@")): continue
        if l[0] == "+": added += 1
        elif l[0] == "-": removed += 1
        else: continue
        if len(sample) < limit and l[1:].strip(): sample.append(l[0] + " " + l[1:].strip()[:140])
    return sample, added, removed


def imp_section_of(config_json):
    try: s = (json.loads(config_json or "{}") or {}).get("workspace_section")
    except ValueError: s = None
    return s if s in IMP_SECTIONS else ""


def imp_body_hash(text):
    """SHA-256 của nội dung đã chuẩn hóa, bỏ khối front-matter và dòng tiêu đề '# ...' đầu tiên
    để đổi tên đơn thuần không làm đổi mã băm."""
    t = imp_norm(text)
    t = re.sub(r"^---\n[\s\S]*?\n---[ \t]*(?:\n|$)", "", t, count=1).lstrip("\n")
    t = re.sub(r"^#\s+.*(?:\n|$)", "", t, count=1).strip()
    if len(t) < 40: return ""
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def imp_scan(con, entries):
    rows = con.execute("SELECT * FROM items WHERE type='Skill'").fetchall()
    rank = {"active": 0, "archived": 1, "trashed": 2}
    corpus = []
    for r in rows:
        try: p = S.safe_content_path(r["content_file"]); body = p.read_text(encoding="utf-8") if p.is_file() else ""
        except (ValueError, OSError): body = ""
        try: cfg = json.loads(r["config_json"] or "{}") or {}
        except ValueError: cfg = {}
        corpus.append({"row": r, "norm": imp_norm(body), "hash": imp_body_hash(body), "key": imp_name_key(r["name"]),
                       "src": str(cfg.get("source_file") or "").casefold()})
    corpus.sort(key=lambda c: str(c["row"]["updated_at"] or ""), reverse=True)
    corpus.sort(key=lambda c: rank.get(c["row"]["status"], 3))
    by_name, by_src, by_hash = {}, {}, {}
    for c in corpus:
        by_name.setdefault(c["key"], []).append(c)
        if c["src"]: by_src.setdefault(c["src"], []).append(c)
        if c["hash"]: by_hash.setdefault(c["hash"], []).append(c)
    import skill_guard
    seen, result = set(), []
    for i, e in enumerate(entries):
        title, desc = imp_parse(e["filename"], e["text"])
        norm = imp_norm(e["text"]); key = imp_name_key(title)
        scan = skill_guard.scan_text(e["filename"], e["text"])
        claims_rules = skill_guard.frontmatter_claims_rules(e["text"])
        res = {"i": i, "filename": e["filename"], "path": e["path"], "title": title, "description": desc, "content": e["text"],
               "status": "new", "default": "create", "target": None, "via": "", "added": 0, "removed": 0, "sample": [],
               "security": scan, "blocked": False, "blocked_reason": ""}
        def tgt(c): r = c["row"]; return {"id": r["id"], "name": r["name"], "status": r["status"], "section": imp_section_of(r["config_json"])}
        if key in seen:
            res.update(status="dup_in_batch", default="skip")
        else:
            seen.add(key)
            stem = imp_name_key(re.sub(r"\.(md|markdown)$", "", e["filename"], flags=re.I))
            found, via = None, ""
            for lst, how in ((by_name.get(key), "name"), (by_src.get(e["filename"].casefold()), "file"), (by_name.get(stem), "name")):
                if lst: found, via = lst[0], how; break
            if found is not None:
                res["target"] = tgt(found); res["via"] = via
                if found["norm"] == norm:
                    res.update(status="same", default="skip")
                else:
                    sample, ad, rm = imp_sample_diff(found["norm"], norm)
                    res.update(status="update", default="update", added=ad, removed=rm, sample=sample)
            else:
                h = imp_body_hash(e["text"]); same = by_hash.get(h) if h else None
        # Chặn nhập/ghi đè mục thuộc rules và gắn cảnh báo quét tĩnh ngay ở bước previewtgt(same[0]), via="content")
        # Chặn nhập/ghi đè mục thuộc rules và gắn cảnh báo quét tĩnh ngay ở bước preview
        tgt_sec = (res.get("target") or {}).get("section") or ""
        if claims_rules or tgt_sec == "rules":
            res.update(status="blocked_rules", default="skip", blocked=True,
                       blocked_reason=cau("routes_import.khong_cho_nhap_vao_rules"))
        elif scan.get("verdict") == "block":
            res.update(default="skip", blocked=True,
                       blocked_reason=cau("routes_import.noi_dung_nhap_bi_chan_an_toan") % (
                           ", ".join(sorted({f["pattern_id"] for f in scan.get("findings", []) if f.get("severity") == "critical"})) or "nghiêm trọng"
                       ))
        result.append(res)
    return result


EXPORTS = {n: globals()[n] for n in (
    'IMP_ALLOWED_IMPORT_SECTIONS',
    'IMP_MAX_ENTRIES',
    'IMP_MAX_ENTRY_BYTES',
    'IMP_MAX_TOTAL_BYTES',
    'IMP_SECTIONS',
    'imp_body_hash',
    'imp_collect',
    'imp_name_key',
    'imp_norm',
    'imp_parse',
    'imp_sample_diff',
    'imp_scan',
    'imp_section_of',
)}
