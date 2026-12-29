"""Nhận biết hoạt động thật của AI.
Hai nguồn, chỉ lấy THỜI ĐIỂM, không đọc nội dung nhật ký phiên của AI:
1. Thời điểm sửa gần nhất của các tệp nhật ký phiên theo khai báo activity_paths của từng AI trong ai_registry.json (chỉ stat).
2. Sự kiện System Flow theo tên AI (PNS, lệnh AI chạy trực tiếp, lượt chạy ngầm).
AI mới khai báo activity_paths trong ai_registry.json là tự có, không sửa mã (tinh thần )."""
import glob
import os
import re
import time
from datetime import datetime, timezone

MAX_FILES = 6000          # mỗi mẫu đường dẫn chỉ xét tối đa chừng này tệp
CACHE_SEC = 2.0
_CACHE = {"t": 0.0, "v": None, "sig": None}


def newest_mtime(patterns):
    """Thời điểm sửa gần nhất (giây) của mọi tệp khớp các mẫu đường dẫn; 0 nếu không có. Chỉ gọi stat."""
    best = 0.0
    for pat in patterns or []:
        n = 0
        for p in glob.iglob(os.path.expanduser(str(pat)), recursive=True):
            n += 1
            if n > MAX_FILES:
                break
            try:
                m = os.stat(p).st_mtime
            except OSError:
                continue
            if m > best:
                best = m
    return best


def _key(s):
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def _parse_ts(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except Exception:
        return 0.0


def snapshot(members, flow_events=None, now=None, force=False):
    """{id AI: {"last_at": iso hoặc None, "age_sec": số giây hoặc None, "nguon": "phien" | "flow" | ""}} cho mọi AI có nguồn."""
    now = time.time() if now is None else now
    sig = tuple(sorted((str(m.get("id")), tuple(m.get("activity_paths") or ())) for m in members or []))
    if not force and _CACHE["v"] is not None and now - _CACHE["t"] < CACHE_SEC and _CACHE["sig"] == sig and flow_events is None:
        return _CACHE["v"]
    flow_last = {}
    for ev in flow_events or []:
        k = _key(ev.get("server"))
        t = _parse_ts(ev.get("timestamp"))
        if k and t > flow_last.get(k, 0.0):
            flow_last[k] = t
    out = {}
    for m in members or []:
        mid = str(m.get("id") or "")
        if not mid:
            continue
        t_file = newest_mtime(m.get("activity_paths"))
        t_flow = max(flow_last.get(_key(mid), 0.0), flow_last.get(_key(m.get("name")), 0.0))
        t, src = (t_file, "phien") if t_file >= t_flow else (t_flow, "flow")
        if t <= 0:
            out[mid] = {"last_at": None, "age_sec": None, "nguon": ""}
            continue
        out[mid] = {"last_at": datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds"), "age_sec": max(0, int(now - t)), "nguon": src}
    if flow_events is None:
        _CACHE.update(t=now, v=out, sig=sig)
    return out
