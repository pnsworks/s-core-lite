#!/usr/bin/env python3
"""Module hỗ trợ gợi ý liên kết và nhãn cho tài liệu.
Standard library only, không dùng thư viện ngoài.
"""
import re
import pathlib
from datetime import datetime, timezone
from thong_bao import van

STOP_WORDS = {
    'va', van("item_suggestions.va"), 'cua', van("item_suggestions.cua"), 'cho', 'cac', van("item_suggestions.cac"), 'nhung', van("item_suggestions.nhung"), 'trong',
    'voi', van("item_suggestions.voi"), 'la', van("item_suggestions.la"), 'de', van("item_suggestions.de"), 'o', 'ở', 'khi', 'thi', van("item_suggestions.thi"),
    'ma', van("item_suggestions.ma"), 'co', van("item_suggestions.co"), 'nay', van("item_suggestions.nay"), 'do', van("item_suggestions.do"), 'duoc', van("item_suggestions.duoc"),
    'mot', van("item_suggestions.mot"), 'nhieu', van("item_suggestions.nhieu"), 'tat', van("item_suggestions.tat"), 'ca', van("item_suggestions.ca"), 'theo', 'nhu', van("item_suggestions.nhu"),
    'bai', van("item_suggestions.bai"), 'tap', van("item_suggestions.tap"), 've', van("item_suggestions.ve"), 'cach', van("item_suggestions.cach"), 'dung', van("item_suggestions.dung"),
    # Bổ sung từ nối / từ phổ thông tiếng Việt có dấu
    'không', 'riêng', 'trước', 'chỉ', 'báo', 'việc',
    'từ', 'đến', 'tới', 'sau', 'trên', 'dưới', 'nên', 'phải', 'cần', 'làm',
    'khiến', 'giúp', 'bị', 'bởi', 'tại', 'vào', 'ra', 'lên', 'xuống', 'lại',
    'cũng', 'đã', 'đang', 'sẽ', 'vẫn', 'chưa', 'mới', 'rất', 'quá', 'hơn',
    'nhất', 'nếu', 'vì', 'tuy', 'nhưng', 'hoặc', 'hay', 'mỗi', 'mọi', 'bất',
    'kỳ', 'nào', 'đây', 'kia', 'ấy', 'nọ', 'ai', 'gì', 'sao', 'thế', 'vậy',
    'nhé', 'nha', 'chứ', 'thôi', 'luôn', 'ngay', 'xong', 'hết', 'đủ', 'thêm',
    'bớt', 'khác', 'giống', 'cùng', 'chung', 'chính', 'phụ', 'đầu', 'cuối',
    'giữa', 'bên', 'ngoài', 'qua', 'dựa', 'gồm', 'bao', 'bằng', 'nhằm',
    'tránh', 'khỏi', 'đối', 'tạo', 'sửa', 'xóa', 'đọc', 'ghi', 'xem', 'mở',
    'đóng', 'chạy', 'gọi', 'lấy', 'đưa', 'chuyển', 'đổi', 'tìm', 'kiểm',
    'tra', 'mục', 'phần', 'dòng', 'tệp', 'thẻ', 'đừng', 'hãy', 'bạn', 'mình',
    'tôi', 'ta', 'họ', 'nó', 'chúng', 'còn', 'nữa', 'vừa', 'mà', 'thì',
    'the', 'a', 'an', 'in', 'on', 'at', 'for', 'with', 'and', 'or', 'to', 'of',
    'by', 'from', 'is', 'are', 'was', 'were', 'it', 'its', 'be', 'as'
}

MIN_SUGGESTION_SCORE = 2

DATA_FILES_DIR = pathlib.Path(__file__).resolve().parent / "data" / "files"


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def extract_keywords(text):
    """Trích xuất từ khóa có nghĩa từ chuỗi văn bản."""
    if not text:
        return set()
    words = re.findall(r'[\w\-]+', str(text).lower())
    kws = set()
    for w in words:
        w_clean = w.strip('-_')
        if len(w_clean) >= 2 and w_clean not in STOP_WORDS and not w_clean.isdigit():
            kws.add(w_clean)
    return kws


def ensure_dismissed_table(con):
    """Tạo bảng item_dismissed_suggestions nếu chưa tồn tại."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS item_dismissed_suggestions (
            item_id TEXT NOT NULL,
            dismissed_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY(item_id, dismissed_id),
            FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE,
            FOREIGN KEY(dismissed_id) REFERENCES items(id) ON DELETE CASCADE
        )
    """)
    con.commit()


def get_suggested_links(con, item_id, limit=8):
    """Gợi ý các bài có thể liên quan dựa trên nhãn chung và từ khóa."""
    ensure_dismissed_table(con)

    cur_row = con.execute(
        "SELECT id, name, description FROM items WHERE id=? AND status!='trashed' AND deleted_at IS NULL",
        (item_id,)
    ).fetchone()
    if not cur_row:
        return []

    cur_id, cur_name, cur_desc = cur_row[0], cur_row[1], cur_row[2] or ""

    # Nhãn của bài hiện tại
    tag_rows = con.execute(
        "SELECT t.id, t.name FROM tags t JOIN item_tags it ON it.tag_id=t.id WHERE it.item_id=?",
        (item_id,)
    ).fetchall()
    orig_tag_ids = {r[0] for r in tag_rows}
    orig_tag_names = {r[0]: r[1] for r in tag_rows}

    # Các bài đã liên kết (hai chiều)
    linked_rows = con.execute(
        "SELECT target_id FROM item_links WHERE source_id=? UNION SELECT source_id FROM item_links WHERE target_id=?",
        (item_id, item_id)
    ).fetchall()
    linked_ids = {r[0] for r in linked_rows}

    # Các bài đã bị bỏ qua gợi ý
    dismissed_rows = con.execute(
        "SELECT dismissed_id FROM item_dismissed_suggestions WHERE item_id=?",
        (item_id,)
    ).fetchall()
    dismissed_ids = {r[0] for r in dismissed_rows}

    # Danh sách ứng viên active
    candidates = con.execute(
        "SELECT id, name, description, updated_at FROM items WHERE status!='trashed' AND deleted_at IS NULL AND id!=?",
        (item_id,)
    ).fetchall()

    kw_orig_title = extract_keywords(cur_name)
    kw_orig_desc = extract_keywords(cur_desc)
    kw_orig = kw_orig_title | kw_orig_desc

    results = []
    for cand in candidates:
        cand_id, cand_name, cand_desc, cand_updated = cand[0], cand[1], cand[2] or "", cand[3]
        if cand_id in linked_ids or cand_id in dismissed_ids:
            continue

        # Lấy nhãn của ứng viên
        c_tags = con.execute(
            "SELECT t.id, t.name FROM tags t JOIN item_tags it ON it.tag_id=t.id WHERE it.item_id=?",
            (cand_id,)
        ).fetchall()
        cand_tag_ids = {r[0] for r in c_tags}
        common_tag_ids = orig_tag_ids.intersection(cand_tag_ids)

        # Trích từ khóa ứng viên
        kw_cand_title = extract_keywords(cand_name)
        kw_cand_desc = extract_keywords(cand_desc)
        kw_cand = kw_cand_title | kw_cand_desc
        common_kws = kw_orig.intersection(kw_cand)

        score = 0
        reasons = []

        # Điểm nhãn chung (trọng số cao)
        if common_tag_ids:
            score += len(common_tag_ids) * 10
            c_names = [orig_tag_names[tid] for tid in common_tag_ids]
            reasons.append(van("item_suggestions.chung_nhan") + ", ".join(c_names))

        # Điểm từ khóa trùng (trọng số thấp)
        if common_kws:
            kw_score = 0
            for kw in common_kws:
                if kw in kw_orig_title and kw in kw_cand_title:
                    kw_score += 3
                elif kw in kw_orig_title or kw in kw_cand_title:
                    kw_score += 2
                else:
                    kw_score += 1
            score += kw_score
            def _kw_rank(kw):
                in_orig = kw in kw_orig_title
                in_cand = kw in kw_cand_title
                tier = 2 if (in_orig and in_cand) else (1 if (in_orig or in_cand) else 0)
                return (-tier, -len(kw), kw)
            kw_sample = sorted(common_kws, key=_kw_rank)[:3]
            reasons.append(van("item_suggestions.trung_tu_khoa") + ", ".join(kw_sample))

        if score >= MIN_SUGGESTION_SCORE:
            results.append({
                "id": cand_id,
                "name": cand_name,
                "description": cand_desc,
                "score": score,
                "reasons": reasons,
                "updated_at": cand_updated
            })

    results.sort(key=lambda x: (x["score"], x["updated_at"]), reverse=True)
    return results[:limit]


def dismiss_suggestion(con, item_id, dismissed_id):
    """Lưu đánh dấu bỏ qua gợi ý liên kết cho một bài."""
    ensure_dismissed_table(con)
    con.execute(
        "INSERT OR IGNORE INTO item_dismissed_suggestions(item_id, dismissed_id, created_at) VALUES(?,?,?)",
        (item_id, dismissed_id, now_iso())
    )
    con.commit()
    return True


def get_suggested_tags(con, item_id, limit=3):
    """Đề xuất từ 1 đến 3 nhãn có sẵn cho một bài viết dựa vào tên và mô tả."""
    cur_row = con.execute(
        "SELECT id, name, description FROM items WHERE id=? AND status!='trashed' AND deleted_at IS NULL",
        (item_id,)
    ).fetchone()
    if not cur_row:
        return []

    cur_name, cur_desc = cur_row[1], cur_row[2] or ""
    name_lower = cur_name.lower()
    desc_lower = cur_desc.lower()

    # Nhãn hiện có của bài
    existing_tags = con.execute(
        "SELECT tag_id FROM item_tags WHERE item_id=?",
        (item_id,)
    ).fetchall()
    existing_tag_ids = {r[0] for r in existing_tags}

    all_tags = con.execute("SELECT id, name, color FROM tags ORDER BY name").fetchall()

    results = []
    for t in all_tags:
        t_id, t_name, t_color = t[0], t[1], t[2]
        if t_id in existing_tag_ids:
            continue

        t_lower = t_name.lower()
        score = 0
        reasons = []

        # Tên nhãn xuất hiện trong tiêu đề
        if t_lower in name_lower:
            score += 10
            reasons.append(van("item_suggestions.ten_nhan_xuat_hien_trong_tieu"))
        elif t_lower in desc_lower:
            score += 5
            reasons.append(van("item_suggestions.ten_nhan_xuat_hien_trong_mo"))
        else:
            # Khớp từng từ khóa của nhãn
            t_kws = extract_keywords(t_name)
            if t_kws:
                matched = [w for w in t_kws if w in name_lower or w in desc_lower]
                if len(matched) == len(t_kws):
                    score += 4
                    reasons.append(van("item_suggestions.tat_ca_tu_khoa_cua_nhan"))
                elif len(matched) >= 1 and len(t_kws) > 1:
                    score += 2
                    reasons.append(van("item_suggestions.trung_tu_khoa_nhan") + ", ".join(matched))

        if score > 0:
            results.append({
                "tag_id": t_id,
                "name": t_name,
                "color": t_color,
                "score": score,
                "reason": "; ".join(reasons)
            })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:limit]


def get_project_maps(con):
    """Lấy danh sách các bài Bản đồ tài liệu dự án kèm nội dung và nhãn."""
    files_dir = DATA_FILES_DIR

    rows = con.execute("""
        SELECT i.id, i.name, i.content_file, it.tag_id
        FROM items i
        LEFT JOIN item_tags it ON it.item_id = i.id
        WHERE i.name LIKE 'Bản đồ tài liệu — Dự án%' AND i.status != 'trashed' AND i.deleted_at IS NULL
    """).fetchall()

    maps = {}
    for r in rows:
        m_id, m_name, m_file, t_id = r
        if m_id not in maps:
            content = ""
            if m_file:
                fp = files_dir / m_file
                if fp.exists():
                    try:
                        content = fp.read_text(encoding="utf-8")
                    except Exception:
                        content = ""
            maps[m_id] = {
                "id": m_id,
                "name": m_name,
                "tag_ids": set(),
                "content": content
            }
        if t_id:
            maps[m_id]["tag_ids"].add(t_id)
    return maps


def get_items_in_project_maps(con):
    """Tập hợp các item_id đã nằm trong nội dung Bản đồ dự án cùng nhãn ( H3)."""
    maps = get_project_maps(con)
    in_maps = set()
    for m in maps.values():
        content = m["content"]
        if not content:
            continue
        for t_id in m["tag_ids"]:
            tagged_items = con.execute(
                "SELECT item_id FROM item_tags WHERE tag_id=? AND item_id!=?",
                (t_id, m["id"])
            ).fetchall()
            for (it_id,) in tagged_items:
                if it_id in content:
                    in_maps.add(it_id)
    return in_maps


def get_map_outdated_info(con, map_item_id):
    """Kiểm tra một bài Bản đồ có bài mới cùng nhãn chưa được đưa vào bản đồ hay không ( H4)."""
    maps = get_project_maps(con)
    m = maps.get(map_item_id)
    if not m:
        return {"is_map": False, "unmapped_count": 0, "unmapped_items": []}

    content = m["content"]
    unmapped_dict = {}

    for t_id in m["tag_ids"]:
        tagged_items = con.execute("""
            SELECT i.id, i.name, i.type, i.updated_at
            FROM items i
            JOIN item_tags it ON it.item_id = i.id
            WHERE it.tag_id=? AND i.id!=? AND i.status != 'trashed' AND i.deleted_at IS NULL
            ORDER BY i.updated_at DESC
        """, (t_id, map_item_id)).fetchall()

        for it in tagged_items:
            it_id, it_name, it_type, it_updated = it
            if it_id not in content and it_id not in unmapped_dict:
                unmapped_dict[it_id] = {
                    "id": it_id,
                    "name": it_name,
                    "type": it_type,
                    "updated_at": it_updated
                }

    unmapped_list = list(unmapped_dict.values())
    return {
        "is_map": True,
        "unmapped_count": len(unmapped_list),
        "unmapped_items": unmapped_list
    }


def get_unclassified_summary_and_items(con, kind="all"):
    """Lấy danh sách và thống kê các bài chưa phân loại (chưa nhãn hoặc chưa liên kết).
 - unclassified_count: trả về no_tags_count (badge chính chỉ đếm việc cần làm)
 - no_links_count: đã loại trừ các bài đã nằm trong Bản đồ dự án (H3)
 """
    map_indexed_items = get_items_in_project_maps(con)

    items = con.execute("""
        SELECT i.id, i.type, i.name, i.description, i.updated_at,
               (SELECT COUNT(*) FROM item_tags it WHERE it.item_id = i.id) AS tag_count,
               (SELECT COUNT(*) FROM item_links il WHERE il.source_id = i.id OR il.target_id = i.id) AS link_count
        FROM items i
        WHERE i.status != 'trashed' AND i.deleted_at IS NULL
        ORDER BY i.updated_at DESC
    """).fetchall()

    total_no_tags = 0
    total_no_links = 0
    filtered_items = []

    for r in items:
        i_id, i_type, i_name, i_desc, i_updated, tag_count, link_count = r
        has_no_tags = (tag_count == 0)
        is_in_map = (i_id in map_indexed_items)
        # H3: Bài đã nằm trong Bản đồ dự án cùng nhãn thì KHÔNG tính vào Chưa liên kết
        has_no_links = (link_count == 0 and not is_in_map)

        if has_no_tags:
            total_no_tags += 1
        if has_no_links:
            total_no_links += 1

        include = False
        if kind == "no_tags" and has_no_tags:
            include = True
        elif kind == "no_links" and has_no_links:
            include = True
        elif kind == "all" and (has_no_tags or has_no_links):
            include = True

        if include:
            item_data = {
                "id": i_id,
                "type": i_type,
                "name": i_name,
                "description": i_desc or "",
                "updated_at": i_updated,
                "tag_count": tag_count,
                "link_count": link_count,
                "has_no_tags": has_no_tags,
                "has_no_links": has_no_links,
                "is_in_map": is_in_map,
            }
            if has_no_tags:
                item_data["suggested_tags"] = get_suggested_tags(con, i_id, limit=3)
            else:
                item_data["suggested_tags"] = []
            filtered_items.append(item_data)

    return {
        "unclassified_count": total_no_tags,
        "no_tags_count": total_no_tags,
        "no_links_count": total_no_links,
        "unlinked_count": total_no_links,
        "in_map_count": len(map_indexed_items),
        "items": filtered_items
    }
