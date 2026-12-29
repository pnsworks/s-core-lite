"""Chọn màu cho nhãn mới: lấy màu ít được dùng nhất trong bảng màu."""
BANG_MAU = ['#ef4444', '#f97316', '#eab308', '#84cc16', '#059669', '#06b6d4', '#2563eb', '#8b5cf6', '#ec4899', '#92400e']


def chon_mau_it_dung(con, bang="tags"):
    if bang not in ("tags", "task_tags"):
        bang = "tags"
    dem = {c: 0 for c in BANG_MAU}
    try:
        for r in con.execute(f"SELECT LOWER(color) FROM {bang}"):
            if r[0] in dem:
                dem[r[0]] += 1
    except Exception:
        pass
    return min(BANG_MAU, key=lambda c: dem[c])
