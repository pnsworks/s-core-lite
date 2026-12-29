"""Đọc kết quả kiểm tra gần nhất trong data/ (ép nhẹ, không chặn).

Hai tệp JSON tùy chọn trong data/:
 kiem-tra-nhanh-gan-nhat.json {luc, loi, nhac, tong, bo_qua, ket_luan, day_du}
 kiem-tra-giao-dien-gan-nhat.json {toi: {luc, phep_do, lech, loi_script, ...}, sang: {...}}
Chỉ áp dụng khi sửa S Core Lite; dự án khác có công cụ riêng."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from thong_bao import van

from brand_config import APP_DIR_NAME, BRAND_CORE_MGR_SLUG, CARD_PREFIXES as TIEN_TO   # tiền tố mới đứng đầu; giữ tiền tố cũ để thẻ cũ vẫn được nhận
HAN_PHUT = 120
NOTICE_TIEN_TO = ("CV này chưa chạy công cụ kiểm tra", "Chưa chạy công cụ kiểm tra, chờ Chủ sở hữu chốt", "Chưa chạy kiểm tra (chờ Chủ sở hữu chốt)", "Chưa đủ kiểm tra trước bàn giao", "Chưa có Kiểm tra nhanh đạt trong")   # lưu ý do mục này đặt (cả câu chữ cũ): nhận ra để xóa khi đã đạt


def _dir():
    return Path(os.environ.get("S_CORE_LITE_KIEM_TRA_DIR") or (Path(__file__).resolve().parent / "data"))


def thuoc_s_core(title, files_changed):
    if str(title or "").strip().startswith(TIEN_TO):
        return True
    return any((f"{APP_DIR_NAME}/" in str(f) or f"{BRAND_CORE_MGR_SLUG}/" in str(f)) for f in (files_changed or []))


def doi_giao_dien(files_changed):
    return any((f"{APP_DIR_NAME}/static/" in str(f) or f"{BRAND_CORE_MGR_SLUG}/static/" in str(f) or str(f).startswith("static/")) for f in (files_changed or []))


def _doc(ten):
    try:
        d = json.loads((_dir() / ten).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _gio(luc, now):
    """(giờ địa phương HH:MM, số phút trước) hoặc (None, None) nếu thời điểm hỏng."""
    try:
        t = datetime.fromisoformat(str(luc).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return t.astimezone().strftime("%H:%M"), max(0, int((now - t).total_seconds() // 60))
    except Exception:
        return None, None


def danh_gia(title, files_changed, now=None):
    """Trả {'ap_dung': bool, 'dat': bool, 'dong': nhật ký một dòng, 'canh_bao': chữ Lưu ý khi chưa đạt}. Không ném lỗi."""
    if not thuoc_s_core(title, files_changed):
        return {"ap_dung": False, "dat": True, "dong": "", "canh_bao": ""}
    now = now or datetime.now(timezone.utc)
    cho, thieu = [], []
    n = _doc("kiem-tra-nhanh-gan-nhat.json")
    gio, phut = _gio((n or {}).get("luc"), now)
    if not n or gio is None:
        thieu.append(van("kiem_tra_gan_nhat.nhanh_thieu"))
    elif int(n.get("loi", 1)) != 0:
        thieu.append(van("kiem_tra_gan_nhat.nhanh_loi", gio=gio, loi=n.get("loi")))
    elif phut > HAN_PHUT:
        thieu.append(van("kiem_tra_gan_nhat.nhanh_cu", gio=gio, phut=phut, han=HAN_PHUT))
    elif not n.get("day_du", True):
        thieu.append(van("kiem_tra_gan_nhat.nhanh_rut_gon", gio=gio))
    else:
        cho.append(van("kiem_tra_gan_nhat.nhanh_dat", gio=gio, phut=phut, nhac=n.get("nhac", 0), tong=n.get("tong", 0)))
    if doi_giao_dien(files_changed):
        g = _doc("kiem-tra-giao-dien-gan-nhat.json") or {}
        for khoa, ten in (("toi", "tối"), ("sang", "sáng")):
            x = g.get(khoa) if isinstance(g.get(khoa), dict) else None
            gg, pp = _gio((x or {}).get("luc"), now)
            if not x or gg is None or pp > HAN_PHUT:
                thieu.append(van("kiem_tra_gan_nhat.gd_chua", nen=ten, han=HAN_PHUT))
            elif int(x.get("lech", 1)) != 0 or int(x.get("loi_script", 0)) != 0:
                thieu.append(van("kiem_tra_gan_nhat.gd_lech", nen=ten, lech=x.get("lech"), gio=gg))
            else:
                cho.append(van("kiem_tra_gan_nhat.gd_dat", nen=ten, lech=x.get("lech", 0), gio=gg))
    if thieu:
        chi_tiet = "; ".join(thieu + cho)
        return {"ap_dung": True, "dat": False, "dong": van("kiem_tra_gan_nhat.dong_chua", chi_tiet=chi_tiet),
                "canh_bao": van("kiem_tra_gan_nhat.canh_bao")}
    return {"ap_dung": True, "dat": True, "dong": van("kiem_tra_gan_nhat.dong_dat", chi_tiet="; ".join(cho)), "canh_bao": ""}
