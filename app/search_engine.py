"""Bộ máy tìm kiếm tri thức dùng chung cho S Core (SQLite FTS5 + BM25 + tách đoạn + cập nhật gia tăng + dự phòng fuzzy).

Thiết kế (v2 — ):
- Dùng bảng chỉ mục riêng (search_docs_meta, search_docs_fts, search_chunks_fts) trong s_core.db; không chạm bảng items gốc.
- Hỗ trợ tiếng Việt có dấu / không dấu (fold_vi: bỏ dấu, đ->d, chữ thường).
- Kiến trúc FTS5 hai tầng (cấp tài liệu + cấp đoạn):
 1) `search_docs_fts` (1 dòng/bài): tìm ứng viên trên toàn bộ Tiêu đề + Nhãn + Mô tả + Nội dung, bảo đảm
 KHÔNG bỏ sót khi từ khóa nằm rải rác giữa tiêu đề và các đoạn dưới; lọc phạm vi (section/label) TRƯỚC khi LIMIT.
 2) `search_chunks_fts` (tách theo đầu mục Markdown `#..####` kèm `char_offset`): chọn đúng đoạn liên quan nhất
 của từng tài liệu ứng viên để trả trích đoạn ngắn + offset khớp `&offset=` của `/api/ai-read`.
- Cập nhật chỉ mục gia tăng phát hiện cả thay đổi nội dung tệp trực tiếp (qua `mtime_ns + size` nếu có `read_text.stat_file`,
 hoặc mã băm blake2b nội dung nếu không có `stat_file`).
- Dự phòng tìm gần đúng (fuzzy Damerau-Levenshtein trên tiêu đề, nhãn, mô tả và đầu mục) tự kích hoạt khi tầng khớp chuẩn
 (`fts_and`) không có hoặc quá ít kết quả (< 3 bài).
- An toàn khi CSDL chỉ đọc: tự chuyển sang chỉ mục FTS5 trong bộ nhớ tạm (không lỗi).
"""
import hashlib
import re
import sqlite3
import threading
import unicodedata

_INDEX_LOCK = threading.Lock()
_MEM_CACHE = {}   # fallback cho kết nối read-only

SCHEMA_VERSION = "v2"
MAX_CHUNK_CHARS = 1000
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$", re.M)
TOKEN_RE = re.compile(r"[a-z0-9]+")

# Trọng số BM25 cấp tài liệu (item_id, title_fold, labels_fold, desc_fold, body_fold)
DOC_BM25_WEIGHTS = (0.0, 12.0, 7.0, 5.0, 1.0)
# Trọng số BM25 cấp đoạn (item_id, chunk_idx, char_offset, heading, raw_chunk, heading_fold, body_fold)
CHUNK_BM25_WEIGHTS = (0.0, 0.0, 0.0, 0.0, 0.0, 4.0, 1.0)


def fold_vi(text):
    """Bỏ dấu tiếng Việt, chuyển đ/Đ -> d/D, hạ chữ thường."""
    s = unicodedata.normalize("NFD", str(text or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").casefold()


def tokenize(text):
    """Tách truy vấn hoặc văn bản đã bỏ dấu thành danh sách từ [a-z0-9]+."""
    return TOKEN_RE.findall(fold_vi(text))


def strip_frontmatter(text):
    """Bỏ phần đầu YAML frontmatter (giống _body trong ai_start_api.py)."""
    t = text or ""
    if t.startswith("---"):
        m = re.match(r"---\s*\n.*?\n---\s*\n", t, re.S)
        if m:
            t = t[m.end():]
    return t.strip()


def chunk_markdown(body, max_chars=MAX_CHUNK_CHARS):
    """Tách văn bản Markdown thành danh sách đoạn [(heading, char_offset, raw_chunk)].

    char_offset tính theo đúng chuỗi `body` (đã bỏ frontmatter) để khớp trực tiếp với
    tham số `&offset=` của `/api/ai-read?id=...`.
    """
    if not body:
        return [("", 0, "")]
    matches = list(HEADING_RE.finditer(body))
    sections = []
    if not matches:
        sections.append(("", 0, body))
    else:
        if matches[0].start() > 0:
            lead = body[:matches[0].start()].strip()
            if lead:
                sections.append(("", 0, lead))
        for idx, m in enumerate(matches):
            start = m.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
            heading = m.group(2).strip()
            seg = body[start:end].strip()
            if seg:
                sections.append((heading, start, seg))

    chunks = []
    for heading, sec_offset, seg in sections:
        if len(seg) <= max_chars:
            chunks.append((heading, sec_offset, seg))
            continue
        pos = 0
        seg_len = len(seg)
        while pos < seg_len:
            end = min(pos + max_chars, seg_len)
            if end < seg_len:
                cut = seg.rfind("\n\n", pos + int(max_chars * 0.4), end)
                if cut == -1:
                    cut = seg.rfind("\n", pos + int(max_chars * 0.5), end)
                if cut != -1:
                    end = cut
            piece = seg[pos:end].strip()
            if piece:
                rel = seg.find(piece, pos)
                chunks.append((heading, sec_offset + (rel if rel != -1 else pos), piece))
            pos = end
            while pos < seg_len and seg[pos] in "\r\n \t":
                pos += 1
    return chunks or [("", 0, body[:max_chars])]


def _ensure_tables(con):
    """Tạo các bảng chỉ mục riêng (v2) nếu chưa có; tự nâng cấp sạch nếu thấy v1 cũ."""
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS search_docs_meta (
                item_id TEXT PRIMARY KEY,
                fingerprint TEXT NOT NULL,
                schema_ver TEXT NOT NULL,
                section TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        # Nếu DB còn schema cũ (v1 chưa có search_docs_fts hoặc search_chunks_fts có cột cũ), làm mới sạch
        has_docs_fts = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='search_docs_fts'"
        ).fetchone()
        if not has_docs_fts:
            con.execute("DROP TABLE IF EXISTS search_chunks_fts")
            con.execute("DELETE FROM search_docs_meta")
        con.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS search_docs_fts USING fts5(
                item_id UNINDEXED,
                title_fold,
                labels_fold,
                desc_fold,
                body_fold,
                tokenize='unicode61 remove_diacritics 0'
            )
        """)
        con.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS search_chunks_fts USING fts5(
                item_id UNINDEXED,
                chunk_idx UNINDEXED,
                char_offset UNINDEXED,
                heading UNINDEXED,
                raw_chunk UNINDEXED,
                heading_fold,
                body_fold,
                tokenize='unicode61 remove_diacritics 0'
            )
        """)
        return True
    except sqlite3.Error:
        return False


def _content_sig(item, read_text):
    """Chữ ký nội dung tệp: dùng (mtime_ns, size) siêu nhanh nếu có stat_file, ngược lại băm nội dung."""
    fname = item.get("file") or ""
    stat_fn = getattr(read_text, "stat_file", None)
    if callable(stat_fn):
        try:
            st = stat_fn(fname)
            if st is not None:
                return "st:%s:%s" % (st[0], st[1]), None
        except Exception:
            pass
    raw = read_text(fname) or ""
    h = hashlib.blake2b(raw.encode("utf-8", errors="ignore"), digest_size=8).hexdigest()
    return "h:%s" % h, raw


def _fingerprint(item, content_sig):
    labels_str = ",".join(item.get("labels") or [])
    return "%s|%s|%s|%s|%s|%s|%s" % (
        SCHEMA_VERSION,
        item.get("updated") or "",
        item.get("section") or "",
        item.get("name") or "",
        item.get("desc") or "",
        labels_str,
        str(item.get("file") or "") + "|" + content_sig,
    )


def _index_one_item(con, item, read_text, preloaded_raw=None, fp=""):
    """Đánh chỉ mục 1 bài vào cả search_docs_fts (cấp tài liệu) và search_chunks_fts (cấp đoạn)."""
    iid = item["id"]
    con.execute("DELETE FROM search_docs_fts WHERE item_id=?", (iid,))
    con.execute("DELETE FROM search_chunks_fts WHERE item_id=?", (iid,))

    raw_text = preloaded_raw if preloaded_raw is not None else (read_text(item.get("file") or "") or "")
    title_f = fold_vi(item.get("name") or "")
    labels_f = fold_vi(" ".join(item.get("labels") or []))
    desc_f = fold_vi(item.get("desc") or "")
    body = strip_frontmatter(raw_text)
    body_f = fold_vi(body)

    con.execute(
        "INSERT INTO search_docs_fts (item_id, title_fold, labels_fold, desc_fold, body_fold) VALUES (?,?,?,?,?)",
        (iid, title_f, labels_f, desc_f, body_f),
    )

    chunks = chunk_markdown(body)
    rows = [
        (iid, idx, offset, heading, raw, fold_vi(heading), fold_vi(raw))
        for idx, (heading, offset, raw) in enumerate(chunks)
    ]
    con.executemany(
        "INSERT INTO search_chunks_fts (item_id, chunk_idx, char_offset, heading, raw_chunk, heading_fold, body_fold) "
        "VALUES (?,?,?,?,?,?,?)",
        rows,
    )
    con.execute(
        "INSERT OR REPLACE INTO search_docs_meta (item_id, fingerprint, schema_ver, section, updated_at) "
        "VALUES (?,?,?,?,?)",
        (iid, fp, SCHEMA_VERSION, item.get("section") or "knowledge", item.get("updated") or ""),
    )


def sync_index(con, items, read_text):
    """Cập nhật chỉ mục gia tăng: phát hiện thêm/sửa/xóa kể cả khi nội dung tệp Markdown đổi trực tiếp.

    Trả về dict thống kê: {"added": int, "updated": int, "deleted": int, "total": int, "writable": bool}.
    """
    with _INDEX_LOCK:
        if not _ensure_tables(con):
            return {"added": 0, "updated": 0, "deleted": 0, "total": len(items), "writable": False}
        try:
            existing = {
                r[0]: (r[1], r[2])
                for r in con.execute("SELECT item_id, fingerprint, schema_ver FROM search_docs_meta").fetchall()
            }
            current_ids = set()
            added = 0
            updated = 0
            for item in items:
                iid = item["id"]
                current_ids.add(iid)
                csig, preloaded = _content_sig(item, read_text)
                fp = _fingerprint(item, csig)
                prev = existing.get(iid)
                if prev is None:
                    _index_one_item(con, item, read_text, preloaded_raw=preloaded, fp=fp)
                    added += 1
                elif prev[0] != fp or prev[1] != SCHEMA_VERSION:
                    _index_one_item(con, item, read_text, preloaded_raw=preloaded, fp=fp)
                    updated += 1
            stale = [iid for iid in existing if iid not in current_ids]
            for iid in stale:
                con.execute("DELETE FROM search_docs_fts WHERE item_id=?", (iid,))
                con.execute("DELETE FROM search_chunks_fts WHERE item_id=?", (iid,))
                con.execute("DELETE FROM search_docs_meta WHERE item_id=?", (iid,))
            if added or updated or stale:
                con.commit()
            return {"added": added, "updated": updated, "deleted": len(stale), "total": len(items), "writable": True}
        except sqlite3.Error:
            try:
                con.rollback()
            except sqlite3.Error:
                pass
            return {"added": 0, "updated": 0, "deleted": 0, "total": len(items), "writable": False}


def _get_memory_index(items, read_text):
    """Fallback an toàn khi DB gốc mở ở chế độ read-only."""
    sigs = []
    preloaded_map = {}
    for item in items:
        csig, raw = _content_sig(item, read_text)
        fp = _fingerprint(item, csig)
        sigs.append((item["id"], fp))
        if raw is not None:
            preloaded_map[item["id"]] = (raw, fp)
        else:
            preloaded_map[item["id"]] = (None, fp)
    key = hash(tuple(sigs))
    mem = _MEM_CACHE.get(key)
    if mem is None:
        if len(_MEM_CACHE) > 4:
            for old in _MEM_CACHE.values():
                try:
                    old.close()
                except Exception:
                    pass
            _MEM_CACHE.clear()
        mem = sqlite3.connect(":memory:", check_same_thread=False)
        _ensure_tables(mem)
        for item in items:
            raw, fp = preloaded_map[item["id"]]
            _index_one_item(mem, item, read_text, preloaded_raw=raw, fp=fp)
        mem.commit()
        _MEM_CACHE[key] = mem
    return mem


def _fts_query_and(tokens):
    """Tạo chuỗi truy vấn FTS5 khớp đủ từ (từ cuối hỗ trợ tiền tố *)."""
    parts = []
    for idx, tok in enumerate(tokens):
        if idx == len(tokens) - 1 and len(tok) >= 2:
            parts.append('"%s"*' % tok)
        else:
            parts.append('"%s"' % tok)
    return " AND ".join(parts)


def _fts_query_or(tokens):
    """Tạo chuỗi truy vấn FTS5 nới lỏng (OR) cho truy vấn nhiều từ."""
    return " OR ".join('"%s"*' % tok if len(tok) >= 2 else '"%s"' % tok for tok in tokens)


def _clean_text(s):
    s = re.sub(r"[*`_#]+", " ", str(s or ""))
    return " ".join(s.split())


def extract_snippet(raw_chunk, tokens, limit=180):
    """Trích đoạn ngắn xoay quanh vị trí khớp từ khóa đầu tiên trong đoạn nội dung."""
    clean = _clean_text(raw_chunk)
    if not clean:
        return ""
    if len(clean) <= limit:
        return clean
    folded = fold_vi(clean)
    phrase = " ".join(tokens)
    pos = folded.find(phrase) if phrase else -1
    if pos == -1:
        for tok in tokens:
            pos = folded.find(tok)
            if pos != -1:
                break
    if pos == -1:
        return clean[:limit - 1].rstrip() + "…"
    ratio = pos / max(1, len(folded))
    approx = int(ratio * len(clean))
    start = max(0, approx - int(limit * 0.35))
    if start > 0:
        sp = clean.find(" ", start, min(len(clean), start + 24))
        if sp != -1:
            start = sp + 1
    end = min(len(clean), start + limit)
    if end < len(clean):
        sp = clean.rfind(" ", start + int(limit * 0.6), end)
        if sp != -1:
            end = sp
    out = clean[start:end].strip()
    if start > 0:
        out = "…" + out
    if end < len(clean):
        out = out + "…"
    return out


def _damerau_within(a, b, max_d):
    """Khoảng cách Damerau-Levenshtein <= max_d (chịu thiếu/thừa/sai/đảo 2 chữ liền kề)."""
    la, lb = len(a), len(b)
    if abs(la - lb) > max_d:
        return False
    p2 = None
    p1 = list(range(lb + 1))
    min_prev = 0
    for i in range(1, la + 1):
        c = [i] + [0] * lb
        row_min = i
        ai = a[i - 1]
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            v = min(p1[j] + 1, c[j - 1] + 1, p1[j - 1] + cost)
            if i > 1 and j > 1 and ai == b[j - 2] and a[i - 2] == b[j - 1]:
                if p2[j - 2] + 1 < v:
                    v = p2[j - 2] + 1
            c[j] = v
            if v < row_min:
                row_min = v
        if min(row_min, min_prev) > max_d:
            return False
        p2, p1, min_prev = p1, c, row_min
    return p1[lb] <= max_d


def _collect_headings(idx_con, pool_ids):
    """Lấy danh sách đầu mục (heading) theo từng item_id để fuzzy tìm được cả đầu mục."""
    headings_map = {}
    if not pool_ids:
        return headings_map
    try:
        for i in range(0, len(pool_ids), 800):
            batch = pool_ids[i:i + 800]
            ph = ",".join("?" for _ in batch)
            rows = idx_con.execute(
                "SELECT item_id, heading FROM search_chunks_fts WHERE item_id IN (%s) AND heading != ''" % ph,
                batch,
            ).fetchall()
            for iid, hd in rows:
                headings_map.setdefault(iid, []).append(hd)
    except sqlite3.Error:
        pass
    return headings_map


def _fuzzy_fallback(pool, tokens, limit, idx_con=None, exclude_ids=None):
    """Dự phòng tìm gần đúng (Damerau-Levenshtein) trên tiêu đề, mô tả, nhãn và đầu mục."""
    exclude_ids = exclude_ids or set()
    cand_pool = [it for it in pool if it["id"] not in exclude_ids]
    if not cand_pool:
        return []
    headings_map = _collect_headings(idx_con, [it["id"] for it in cand_pool]) if idx_con is not None else {}

    scored = []
    for item in cand_pool:
        meta_parts = [item.get("name") or "", item.get("desc") or ""] + (item.get("labels") or [])
        meta_words = list(dict.fromkeys(tokenize(" ".join(meta_parts))))
        head_words = list(dict.fromkeys(tokenize(" ".join(headings_map.get(item["id"], [])))))
        all_words = meta_words + [w for w in head_words if w not in meta_words]
        if not all_words:
            continue
        matched = 0
        in_meta_hits = 0
        for tok in tokens:
            d = 0 if len(tok) < 4 else (1 if len(tok) < 7 else 2)
            ok = False
            ok_meta = False
            for idx_w, w in enumerate(all_words):
                if tok in w:
                    ok = True
                    if idx_w < len(meta_words):
                        ok_meta = True
                    break
                if d and (w[0] == tok[0] or w[-1] == tok[-1]) and _damerau_within(w, tok, d):
                    ok = True
                    if idx_w < len(meta_words):
                        ok_meta = True
                    break
            if ok:
                matched += 1
                if ok_meta:
                    in_meta_hits += 1
        need = len(tokens) if len(tokens) <= 2 else max(2, len(tokens) - 1)
        if matched >= need:
            ratio = matched / max(1, len(tokens))
            # Điểm fuzzy giữ dưới mức điểm chuẩn FTS_AND nhưng ưu tiên khớp trên meta
            score = round(ratio * (0.85 if in_meta_hits >= need else 0.65), 3)
            scored.append((score, in_meta_hits < need, item))
    scored.sort(key=lambda x: (-x[0], fold_vi(x[2].get("name") or "")))
    out = []
    for score, by_content, item in scored[:limit]:
        out.append({
            "item": item,
            "score": score,
            "by_content": by_content,
            "match_tier": "fuzzy",
            "heading": "",
            "offset": 0,
            "snippet": "",
        })
    return out


def _best_chunks_for_items(idx_con, item_ids, tokens, phrase):
    """Với danh sách tài liệu đã khớp, chọn đúng 1 đoạn liên quan nhất cho mỗi tài liệu."""
    best = {}
    if not item_ids:
        return best
    fts_or = _fts_query_or(tokens)
    w_sql = ", ".join(str(w) for w in CHUNK_BM25_WEIGHTS)
    for i in range(0, len(item_ids), 400):
        batch = item_ids[i:i + 400]
        ph = ",".join("?" for _ in batch)
        sql = (
            "SELECT item_id, char_offset, heading, raw_chunk, heading_fold, body_fold, "
            "bm25(search_chunks_fts, %s) AS rank "
            "FROM search_chunks_fts "
            "WHERE search_chunks_fts MATCH ? AND item_id IN (%s) "
            "ORDER BY rank ASC"
        ) % (w_sql, ph)
        try:
            rows = idx_con.execute(sql, [fts_or] + batch).fetchall()
        except sqlite3.Error:
            continue
        for r in rows:
            iid, offset, heading, raw_chunk, head_f, body_f, bm25_val = (
                r[0], int(r[1] or 0), r[2] or "", r[3] or "", r[4] or "", r[5] or "", float(r[6] or 0.0)
            )
            combined = head_f + " " + body_f
            distinct_hits = sum(1 for t in tokens if t in combined)
            c_score = max(0.01, -bm25_val) + distinct_hits * 5.0
            if len(tokens) >= 2:
                if phrase in head_f:
                    c_score += 12.0
                elif phrase in body_f:
                    c_score += 6.0
            elif tokens[0] in head_f:
                c_score += 5.0
            prev = best.get(iid)
            if prev is None or c_score > prev[0]:
                best[iid] = (c_score, heading, offset, raw_chunk)
    return best


def search_items(con, items, read_text, q="", label="", section="", section_labels=None, limit=None):
    """Tìm kiếm tri thức dùng chung (v2): FTS5 2 tầng (tài liệu + đoạn) + BM25 + lọc phạm vi trước LIMIT + fuzzy.

    Trả về danh sách dict:
      {
        "item": dict,          # mục gốc từ _load(con)
        "score": float,        # điểm dương, càng cao càng liên quan
        "by_content": bool,    # True nếu chỉ khớp trong nội dung (không khớp đủ trên tiêu đề/nhãn/mô tả)
        "match_tier": str,     # "fts_and" | "fts_relaxed" | "fuzzy" | "filter"
        "heading": str,        # đầu mục Markdown khớp nhất (nếu có)
        "offset": int,         # vị trí ký tự trong nội dung bài (khớp &offset= của /api/ai-read)
        "snippet": str,        # đoạn trích ngắn chứa từ khóa khớp
      }
    """
    lf = fold_vi(label)
    valid_sections = set(section_labels.keys()) if section_labels else None
    pool = []
    for item in items:
        if section and (valid_sections is None or section in valid_sections) and item.get("section") != section:
            continue
        if lf and not any(fold_vi(lb) == lf for lb in (item.get("labels") or [])):
            continue
        pool.append(item)

    tokens = tokenize(q)
    if not tokens:
        pool.sort(key=lambda i: fold_vi(i.get("name") or ""))
        res = [
            {"item": i, "score": 0.0, "by_content": False, "match_tier": "filter", "heading": "", "offset": 0, "snippet": ""}
            for i in pool
        ]
        return res[:limit] if limit else res

    pool_map = {i["id"]: i for i in pool}
    if not pool_map:
        return []

    sync_info = sync_index(con, items, read_text)
    idx_con = con if sync_info["writable"] else _get_memory_index(items, read_text)

    phrase = " ".join(tokens)
    pool_ids = list(pool_map.keys())
    is_filtered = len(pool_ids) < len(items)
    doc_w_sql = ", ".join(str(w) for w in DOC_BM25_WEIGHTS)
    # Khi limit=None (lấy đủ để tính total/phân trang) thì không kẹp LIMIT cứng ở 200
    doc_limit = max(200, limit * 4) if limit else None

    def run_doc_fts(fts_expr, tier, min_tokens=None):
        rows = []
        limit_clause = " LIMIT ?" if doc_limit is not None else ""
        limit_args = [doc_limit] if doc_limit is not None else []
        if is_filtered:
            # Lọc đúng phạm vi item_id trong SQL TRƯỚC khi áp dụng LIMIT
            for i in range(0, len(pool_ids), 800):
                batch = pool_ids[i:i + 800]
                ph = ",".join("?" for _ in batch)
                sql = (
                    "SELECT item_id, title_fold, labels_fold, desc_fold, body_fold, "
                    "bm25(search_docs_fts, %s) AS rank "
                    "FROM search_docs_fts "
                    "WHERE search_docs_fts MATCH ? AND item_id IN (%s) "
                    "ORDER BY rank ASC%s"
                ) % (doc_w_sql, ph, limit_clause)
                try:
                    rows.extend(idx_con.execute(sql, [fts_expr] + batch + limit_args).fetchall())
                except sqlite3.Error:
                    continue
        else:
            sql = (
                "SELECT item_id, title_fold, labels_fold, desc_fold, body_fold, "
                "bm25(search_docs_fts, %s) AS rank "
                "FROM search_docs_fts "
                "WHERE search_docs_fts MATCH ? "
                "ORDER BY rank ASC%s"
            ) % (doc_w_sql, limit_clause)
            try:
                rows = idx_con.execute(sql, [fts_expr] + limit_args).fetchall()
            except sqlite3.Error:
                rows = []

        hits = {}
        for r in rows:
            iid = r[0]
            if iid not in pool_map:
                continue
            title_f, labels_f, desc_f, body_f = r[1] or "", r[2] or "", r[3] or "", r[4] or ""
            bm25_val = float(r[5] or 0.0)
            combined = " ".join((title_f, labels_f, desc_f, body_f))
            if min_tokens is not None:
                if sum(1 for t in tokens if t in combined) < min_tokens:
                    continue

            score = max(0.01, -bm25_val)
            if len(tokens) >= 2:
                if phrase in title_f:
                    score += 25.0
                elif phrase in labels_f or phrase in desc_f:
                    score += 12.0
                elif phrase in body_f:
                    score += 4.0
            else:
                if tokens[0] in title_f:
                    score += 10.0
                elif tokens[0] in labels_f:
                    score += 6.0

            meta_f = " ".join((title_f, labels_f, desc_f))
            in_meta = all(t in meta_f for t in tokens) if tier == "fts_and" else any(t in meta_f for t in tokens)
            if in_meta:
                score += 6.0

            hits[iid] = {
                "item": pool_map[iid],
                "score": round(score, 3),
                "by_content": not in_meta,
                "match_tier": tier,
                "heading": "",
                "offset": 0,
                "snippet": "",
            }
        return hits

    # Tầng 1: khớp đủ từ ở cấp toàn tài liệu (không bao giờ bỏ sót từ khóa rải rác giữa tiêu đề và đoạn dưới)
    hits_map = run_doc_fts(_fts_query_and(tokens), "fts_and")
    fts_and_count = len(hits_map)

    # Tầng 2: nếu truy vấn >= 3 từ mà tầng 1 có ít (< 3 bài), nới lỏng cho phép thiếu 1 từ
    if len(tokens) >= 3 and fts_and_count < 3:
        relaxed = run_doc_fts(_fts_query_or(tokens), "fts_relaxed", min_tokens=len(tokens) - 1)
        for iid, entry in relaxed.items():
            if iid not in hits_map:
                entry["score"] = round(entry["score"] * 0.5, 3)
                hits_map[iid] = entry

    # Tầng 2b: chọn đoạn liên quan nhất (heading + offset + snippet) cho các tài liệu ứng viên
    if hits_map:
        best_chunks = _best_chunks_for_items(idx_con, list(hits_map.keys()), tokens, phrase)
        for iid, entry in hits_map.items():
            ch = best_chunks.get(iid)
            if ch:
                _, heading, offset, raw_chunk = ch
                entry["heading"] = heading
                entry["offset"] = offset
                entry["snippet"] = extract_snippet(raw_chunk, tokens) if raw_chunk else ""

    # Tầng 3: kích hoạt fuzzy bổ sung khi tầng khớp chuẩn (fts_and) không có hoặc quá ít (< 3 kết quả)
    if fts_and_count < 3:
        fuzzy_hits = _fuzzy_fallback(pool, tokens, limit or 30, idx_con=idx_con, exclude_ids=set(hits_map.keys()))
        for fh in fuzzy_hits:
            hits_map[fh["item"]["id"]] = fh

    results = sorted(hits_map.values(), key=lambda x: (-x["score"], fold_vi(x["item"].get("name") or "")))
    return results[:limit] if limit else results
