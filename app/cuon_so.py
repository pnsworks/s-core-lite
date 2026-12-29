"""Cuốn sổ tự động: app tự chuyển mục cũ của docs/CHANGELOG.md sang trang cũ và mở trang mới cho nhật ký Tasks khi đầy.

AI vẫn viết như trước, không phải nhớ gì. Việc cuốn là của app:
 - docs/CHANGELOG.md quá 20 mục hoặc 30 KB: giữ 10 mục mới nhất, chuyển phần còn lại NGUYÊN VĂN sang docs/changelog/CHANGELOG-<N>.md.
 - Nhật ký Tasks: mỗi AI một tệp cố định nhat-ky-cong-viec-voi-<ai>.md; quá 60 KB, 300 dòng hoặc 40 việc thì chép nguyên văn mục cũ sang trang cất ...-<ai>-<N>.md, giữ 10 việc mới nhất.
Chỉ cuốn tệp đã được ghi git (không ai đang sửa dở), rồi ghi git một lần ghi riêng cho đúng các tệp đó. Lỗi thì bỏ qua, không làm hỏng gì.
Cũng dùng được từ dòng lệnh: tools/cuon_changelog.py, tools/cuon_nhat_ky.py.
"""
import contextlib
import lite_file_lock as fcntl
import hashlib
import os
import re
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path

NGUONG_MUC = 20
NGUONG_KB = 30
GIU_MAC_DINH = 10
DAU_CAC_MUC = "## Các mục"
NHAT_KY_KB = 60
NHAT_KY_DONG = 300
NHAT_KY_VIEC = 40
NHAT_KY_RE = re.compile(r"nhat-ky-cong-viec-voi-(.+)-(\d+)\.md")
TEN_AI = {"claude": "Claude", "antigravity": "Antigravity", "chatgpt": "ChatGPT", "codex": "Codex", "gemini": "Gemini", "grok": "Grok Build", "cursor": "Cursor"}


# ---------------------------------------------------------------- khóa tệp
# Nhiều cuộc trò chuyện của cùng một AI, hoặc app đang cuốn, có thể ghi cùng một tệp cùng lúc: mọi lệnh ghi giữ chung một khóa theo đường dẫn tệp, ghi lần lượt, không bao giờ ghi đè cả tệp khi người khác vừa ghi thêm.
_HOOK_SAU_DOC = None      # chỉ dùng trong bài thử: gọi sau khi đọc tệp, trước khi xin khóa


def _thu_muc_khoa():
    return Path(os.environ.get("S_CORE_LITE_LOCK_DIR") or (Path(__file__).resolve().parent / "data" / "locks"))


@contextlib.contextmanager
def khoa_tep(path, cho_giay=30):
    """Khóa độc quyền theo đường dẫn tệp; chờ tối đa cho_giay giây rồi ném TimeoutError."""
    d = _thu_muc_khoa()
    d.mkdir(parents=True, exist_ok=True)
    f = open(d / (hashlib.sha1(str(Path(path).resolve()).encode("utf-8")).hexdigest()[:16] + ".lock"), "a+")
    t0 = time.time()
    try:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.time() - t0 > cho_giay:
                    raise TimeoutError("không xin được khóa tệp %s sau %d giây" % (Path(path).name, cho_giay))
                time.sleep(0.05)
        yield
    finally:
        try:
            fcntl.flock(f, fcntl.LOCK_UN)
        finally:
            f.close()


# ---------------------------------------------------------------- CHANGELOG
def tach(text):
    """(phần đầu đến hết dòng giới thiệu của '## Các mục', [các mục '### ...' nguyên văn]). Mục cuối kéo đến hết tệp."""
    i = text.find("\n" + DAU_CAC_MUC + "\n")
    if i < 0:
        raise ValueError('không thấy dòng "%s" trong CHANGELOG.md' % DAU_CAC_MUC)
    j = text.find("\n### ", i)
    if j < 0:
        return text, []
    dau = text[: j + 1]
    cac = [x for x in re.split(r"(?m)^(?=### )", text[j + 1:]) if x]
    return dau, cac


def so_cv(tieu_de):
    return [int(x) for x in re.findall(r"CV-(\d+)", tieu_de)]


def khoang_cv(cac):
    """'CV-a đến CV-b' từ tiêu đề mục đầu và mục cuối (kể cả dòng gạch đầu dòng tóm tắt cũ ở cuối mục cuối)."""
    dau = next((so_cv(m.split("\n", 1)[0]) for m in cac if so_cv(m.split("\n", 1)[0])), [])
    cuoi = []
    for m in reversed(cac):
        ids = so_cv(m.split("\n", 1)[0])
        if "## Các mục cũ hơn" in m:
            ids += [n for line in m.split("\n") if re.match(r"^- \d{2}/\d{2}/\d{4} · CV-", line) for n in so_cv(line)]
        if ids:
            cuoi = ids
            break
    if not dau or not cuoi:
        return "các mục cũ"
    a, b = max(dau), min(cuoi)
    return "CV-%d đến CV-%d" % (a, b) if a != b else "CV-%d" % a


def ngay_cua(muc):
    m = re.match(r"### (\d{2}/\d{2}/\d{4})", muc)
    return m.group(1) if m else ""


def trang_cu_co_san(thu_muc):
    n = [int(m.group(1)) for p in Path(thu_muc).glob("CHANGELOG-*.md") for m in [re.fullmatch(r"CHANGELOG-(\d+)\.md", p.name)] if m]
    return max(n) if n else 0


def cuon_changelog(goc, giu=GIU_MAC_DINH, ep=False, ghi=False, noi=print):
    """Trả {'viec': 'khong'|'xem'|'da_ghi', 'tep': [đường dẫn đã ghi]}. Ném lỗi nếu không ghép lại đúng nguyên văn."""
    goc = Path(goc).resolve()
    cl = goc / "docs" / "CHANGELOG.md"
    thu_muc = goc / "docs" / "changelog"
    text = cl.read_text(encoding="utf-8")
    dau, cac = tach(text)
    kb = len(text.encode("utf-8")) / 1024.0
    noi("CHANGELOG.md: %d mục, %.1f KB (ngưỡng %d mục, %d KB)" % (len(cac), kb, NGUONG_MUC, NGUONG_KB))
    if not ep and len(cac) <= NGUONG_MUC and kb <= NGUONG_KB:
        noi("ĐẠT     chưa vượt ngưỡng, không cần chuyển")
        return {"viec": "khong", "tep": []}
    if len(cac) <= giu:
        noi("Không có gì để chuyển (chỉ %d mục, giữ %d)." % (len(cac), giu))
        return {"viec": "khong", "tep": []}
    giu_lai, chuyen = cac[:giu], cac[giu:]
    n = trang_cu_co_san(thu_muc) + 1
    ten = "CHANGELOG-%d.md" % n
    dich = thu_muc / ten
    kc = khoang_cv(chuyen)
    ngay = ngay_cua(chuyen[0])
    dau_trang = (
        "# Sổ thay đổi S Core Lite — trang cũ %d\n\n"
        "Trang cũ của `docs/CHANGELOG.md` (xem quy tắc \"Khi quá dài\" ở đó). Giữ nguyên văn, không sửa. "
        "Các mục từ %s (%s), chuyển lúc docs/CHANGELOG.md đạt %d mục / %.0f KB (%s).\n\n"
        "## Các mục\n\n" % (n, kc, ngay, len(cac), kb, datetime.now().strftime("%d/%m/%Y"))
    )
    noi_dung_cu = dau_trang + "".join(chuyen)
    mo_ta = "`docs/changelog/%s` (%s, %s)" % (ten, kc, ngay)
    m = re.search(r"(?m)^Trang cũ: (.*)$", dau)
    if not m:
        raise ValueError('không thấy dòng "Trang cũ:" ở đầu CHANGELOG.md')
    moi = dau[: m.start()] + "Trang cũ: " + mo_ta + "; " + m.group(1) + dau[m.end():] + "".join(giu_lai)
    if "".join(giu_lai) + "".join(chuyen) != "".join(cac) or len(giu_lai) + len(chuyen) != len(cac):
        raise RuntimeError("ghép lại không khớp nguyên văn, dừng")
    noi("Sẽ giữ %d mục mới nhất, chuyển %d mục (%s, từ %s) sang docs/changelog/%s (%.1f KB)." % (
        len(giu_lai), len(chuyen), kc, ngay, ten, len(noi_dung_cu.encode("utf-8")) / 1024.0))
    noi("CHANGELOG.md sau khi chuyển: %.1f KB" % (len(moi.encode("utf-8")) / 1024.0))
    if not ghi:
        noi("XEM TRƯỚC (chưa ghi gì). Thêm --chay để ghi thật.")
        return {"viec": "xem", "tep": []}
    if _HOOK_SAU_DOC:
        _HOOK_SAU_DOC()
    with khoa_tep(cl):
        if cl.read_text(encoding="utf-8") != text:        # vừa có người ghi thêm, đừng ghi đè
            noi("CHANGELOG.md vừa có người ghi thêm, bỏ qua lượt này")
            return {"viec": "khong", "tep": []}
        thu_muc.mkdir(parents=True, exist_ok=True)
        if dich.exists():
            raise FileExistsError("%s đã có, không ghi đè" % dich)
        with open(dich, "x", encoding="utf-8") as f:
            f.write(noi_dung_cu)
        tam = cl.with_name(cl.name + ".dang-lam")
        tam.write_text(moi, encoding="utf-8")
        if dich.read_text(encoding="utf-8") != noi_dung_cu or tam.read_text(encoding="utf-8") != moi:
            tam.unlink(missing_ok=True)
            raise RuntimeError("tệp ghi ra không khớp, đã dừng (trang cũ mới tạo: %s)" % dich)
        os.replace(tam, cl)
    noi("ĐÃ GHI  docs/changelog/%s và cập nhật docs/CHANGELOG.md." % ten)
    return {"viec": "da_ghi", "tep": [str(dich), str(cl)]}


# ---------------------------------------------------------------- nhật ký Tasks (tệp cố định)
# Mỗi AI ghi vào MỘT tệp cố định không có số: nhat-ky-cong-viec-voi-<ai>.md. Khi đầy, app chép nguyên văn các mục cũ sang
# trang cất nhat-ky-cong-viec-voi-<ai>-<N>.md và để ở đầu tệp cố định dòng "Trang cũ:" cùng một đoạn tóm tắt cho AI.
NHAT_KY_CO_DINH_RE = re.compile(r"nhat-ky-cong-viec-voi-([a-z0-9]+)\.md")
GIU_VIEC = 10
VIEC_RE = r"(?:CV|Thẻ CV)-(\d+)"
BAT_DAU_MUC = re.compile(r"^(?:## |(?:\d{2}/\d{2}/\d{4} \d{2}:\d{2} · )?[-*#\s\[]*" + VIEC_RE + ")")


def ten_co_dinh(ai):
    return "nhat-ky-cong-viec-voi-%s.md" % ai


def ten_trang(ai, n):
    return "nhat-ky-cong-viec-voi-%s-%d.md" % (ai, n)


def thu_muc_ai(tasks_dir, ai):
    """Thư mục riêng chứa trang nhật ký cũ (đã cuốn) của một AI: tasks/<ai>/."""
    return Path(tasks_dir) / ai


def cac_ai(tasks_dir):
    """{ai: {'live': Path hoặc None, 'trang': {số: Path}}}. Tệp cố định chỉ ở gốc Tasks; trang cất ở gốc (cũ) hoặc tasks/<thư mục con>/."""
    kq = {}
    goc = Path(tasks_dir)
    cho = [goc]
    try:
        cho += sorted(d for d in goc.iterdir() if d.is_dir() and not d.name.startswith("."))
    except OSError:
        pass
    for thu in cho:
        for p in thu.glob("nhat-ky-cong-viec-voi-*.md"):
            m = NHAT_KY_RE.fullmatch(p.name)
            if m:
                d = kq.setdefault(m.group(1), {"live": None, "trang": {}})
                n = int(m.group(2))
                if n not in d["trang"] or thu == goc:     # trùng số thì lấy bản ở gốc (chưa gom)
                    d["trang"][n] = p
                continue
            m = NHAT_KY_CO_DINH_RE.fullmatch(p.name)
            if m and thu == goc:
                kq.setdefault(m.group(1), {"live": None, "trang": {}})["live"] = p
    return kq


def so_viec(text):
    """Số việc (CV) khác nhau mở đầu một mục trong trang."""
    ids = set()
    for dong in text.split("\n"):
        if BAT_DAU_MUC.match(dong):
            m = re.search(VIEC_RE, dong)
            if m:
                ids.add(m.group(1))
    return len(ids)


def do_trang(path):
    text = Path(path).read_text(encoding="utf-8")
    return {"kb": len(text.encode("utf-8")) / 1024.0, "dong": text.count("\n") + 1, "viec": so_viec(text), "text": text}


def vuot_nguong(d):
    ly_do = []
    if d["kb"] > NHAT_KY_KB:
        ly_do.append("%.0f KB, quá %d KB" % (d["kb"], NHAT_KY_KB))
    if d["dong"] > NHAT_KY_DONG:
        ly_do.append("%d dòng, quá %d" % (d["dong"], NHAT_KY_DONG))
    if d["viec"] > NHAT_KY_VIEC:
        ly_do.append("%d việc, quá %d" % (d["viec"], NHAT_KY_VIEC))
    return ly_do


def _tach_dau_yaml(text):
    """(phần đầu YAML kể cả hai dấu ---, phần thân). Không có YAML thì ('', text)."""
    if text.startswith("---\n"):
        k = text.find("\n---\n", 4)
        if k > 0:
            return text[: k + 5], text[k + 5:]
    return "", text


def _tach_than(than):
    """(phần đầu trước mục đầu tiên, [các mục nguyên văn]). Ghép lại đúng bằng thân."""
    dong = than.split("\n")
    vi_tri = [i for i, x in enumerate(dong) if BAT_DAU_MUC.match(x)]
    if not vi_tri:
        return than, []
    dau = "\n".join(dong[: vi_tri[0]])
    dau = dau + "\n" if vi_tri[0] > 0 else ""
    cac = []
    for k, i in enumerate(vi_tri):
        j = vi_tri[k + 1] if k + 1 < len(vi_tri) else len(dong)
        cac.append("\n".join(dong[i:j]) + ("\n" if j < len(dong) else ""))
    return dau, cac


def _ma_viec(muc):
    m = re.search(VIEC_RE, muc.split("\n", 1)[0])
    return m.group(1) if m else None


def _chon_giu(cac):
    """Giữ lại các mục mới nhất, đủ GIU_VIEC việc khác nhau (mục 'bổ sung' của cùng việc đi cùng). Trả (chuyển, giữ)."""
    thay, vua = set(), len(cac)
    for i in range(len(cac) - 1, -1, -1):
        ma = _ma_viec(cac[i])
        if ma is not None and ma not in thay and len(thay) >= GIU_VIEC:
            break
        if ma is not None:
            thay.add(ma)
        vua = i
    if len(thay) < GIU_VIEC:      # trang ít việc mà vẫn quá to: giữ phần cuối nặng khoảng 15 KB
        tong, vua = 0, len(cac)
        for i in range(len(cac) - 1, -1, -1):
            tong += len(cac[i].encode("utf-8"))
            if tong > 15 * 1024 and vua < len(cac):
                break
            vua = i
    return cac[:vua], cac[vua:]


def _gan_nhat(cac, so_luong=4):
    dong_viec, seen = [], set()
    for m_ in cac:
        dau = m_.split("\n", 1)[0]
        ma = _ma_viec(m_)
        if ma is None or ma in seen:
            continue
        seen.add(ma)
        phan = re.sub(r"^## \[[^\]]*\]\s*", "", dau)
        phan = re.sub(r"^(?:\d{2}/\d{2}/\d{4} \d{2}:\d{2} · )?[-*#\s]*(?:CV|Thẻ CV)-\d+\s*[:·-]?\s*", "", phan)
        dong_viec.append("CV-%s %s" % (ma, _cat_gon(phan)))
    return dong_viec[-so_luong:]


def _ngay_dmy(x):
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", x)
    return "%s/%s/%s" % (m.group(3), m.group(2), m.group(1)) if m else x


def _cat_gon(t, gioi_han=60):
    """Lấy phần đầu câu, bỏ 'Chủ sở hữu giao:', cắt ở ranh giới từ, thêm dấu ba chấm nếu cắt."""
    t = re.sub(r"^(?:Chủ sở hữu giao|theo Chủ sở hữu[^:.]*)[:,]?\s*", "", t.strip(), flags=re.I)
    t = re.split(r"\s\(\d{4}-\d{2}-\d{2}\)|[.;]\s", t)[0].strip(" ·:-*")
    if len(t) <= gioi_han:
        return t
    return t[:gioi_han].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"


def _khoang(chuyen):
    ids = [int(_ma_viec(m)) for m in chuyen if _ma_viec(m)]
    ngay = [_ngay_dmy(x) for m in chuyen for x in re.findall(r"\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b", m)]
    cv = ("CV-%d đến CV-%d" % (min(ids), max(ids)) if min(ids) != max(ids) else "CV-%d" % min(ids)) if ids else "các mục cũ"
    nd = ("ngày %s đến %s" % (ngay[0], ngay[-1]) if ngay[0] != ngay[-1] else "ngày %s" % ngay[0]) if ngay else ""
    return cv, nd, len(set(ids))


def _id_rieng(ai, n, cac_text_trang):
    """Mã mục cho trang cất: tasks__<ai>_<n>, nếu trùng mã đã có thì dùng mã ngẫu nhiên."""
    da_co = set()
    for t in cac_text_trang:
        m = re.search(r'(?m)^id:\s*"?([^"\n]+)"?\s*$', _tach_dau_yaml(t)[0])
        if m:
            da_co.add(m.group(1).strip())
    ma = "tasks__%s_%d" % (ai, n)
    return ma if ma not in da_co else "tasks__%s" % uuid.uuid4().hex[:12]


def _yaml_trang_cat(yaml, ai, n, mo_ta, ma):
    dong = []
    for line in yaml.split("\n"):
        if line.startswith("id:"):
            line = 'id: "%s"' % ma
        elif line.startswith("title:"):
            t, k1 = re.subn(r"\(Tệp \d+\)", "(Tệp %d)" % n, line)
            t, k2 = re.subn(r"(?i)\b(trang) \d+\b", r"\1 %d" % n, t)
            if not (k1 or k2):
                t = line.rstrip().rstrip('"') + ' (Tệp %d)"' % n
            line = t
        elif line.startswith("description:"):
            line = 'description: "> %s"' % mo_ta.replace('"', "'")
        elif line.startswith(("created_at:", "updated_at:")):
            line = '%s "%s"' % (line.split(":")[0] + ":", datetime.now().astimezone().isoformat(timespec="seconds"))
        elif line.startswith(("pinned:", "pin_locked:")):
            line = line.split(":")[0] + ": false"
        elif line.startswith("pinned_at:"):
            line = 'pinned_at: ""'
        dong.append(line)
    return "\n".join(dong)


def _dau_moi(dau_cu, trang_cu_dong, tom_tat):
    """Phần đầu của tệp cố định sau khi cuốn: bỏ dòng 'Trang cũ:'/'Tóm tắt trang'/'Trang N, mở...' cũ, thêm dòng mới sau tiêu đề."""
    dong = []
    trang_cu_truoc = ""
    for x in dau_cu.split("\n"):
        if x.startswith("Trang cũ: "):
            trang_cu_truoc = x[len("Trang cũ: "):]
            continue
        if x.startswith("Tóm tắt trang ") or re.match(r"^>?\s*Trang \d+, (mở|từ) ", x):
            continue
        dong.append(x)
    tren = [re.sub(r"\s*[—-]\s*(?i:trang)\s+\d+\s*$", " — hiện hành", x) if x.startswith("# ") else x for x in dong]
    # chèn sau dòng tiêu đề đầu tiên (nếu có), ngược lại đầu phần đầu
    k = next((i + 1 for i, x in enumerate(tren) if x.startswith("#")), 0)
    them = ["", "Trang cũ: " + trang_cu_dong + ("; " + trang_cu_truoc if trang_cu_truoc else ""), "", tom_tat]
    tren = tren[:k] + them + tren[k:]
    out = "\n".join(tren)
    return re.sub(r"\n{3,}", "\n\n", out).rstrip("\n") + "\n\n"


def kiem_tra_ai(tasks_dir, ai):
    """Trạng thái một AI: live, các trang cất, thước đo của tệp cố định (nếu có)."""
    d = cac_ai(tasks_dir).get(ai)
    if not d:
        return None
    kq = {"ai": ai, "live": d["live"], "trang": d["trang"], "do": None, "ly_do": []}
    if d["live"]:
        kq["do"] = do_trang(d["live"])
        kq["ly_do"] = vuot_nguong(kq["do"])
    return kq


def chuyen_thanh_co_dinh(tasks_dir, ai, ghi=False, noi=print):
    """AI chưa có tệp cố định: trang số lớn nhất thành tệp cố định (đổi tên, giữ nguyên nội dung). Trả {'tu','den'} hoặc None."""
    d = cac_ai(tasks_dir).get(ai)
    if not d or d["live"] or not d["trang"]:
        return None
    n = max(d["trang"])
    tu = d["trang"][n]
    den = Path(tasks_dir) / ten_co_dinh(ai)
    if den.exists():
        return None
    noi("%-12s chưa có tệp cố định: trang %d thành %s" % (ai, n, den.name))
    if ghi:
        os.rename(str(tu), str(den))
    return {"tu": str(tu), "den": str(den), "ai": ai, "n": n}


def gom_trang_cu(tasks_dir, ai, ghi=False, chi_tep=None, noi=print):
    """Trang nhật ký cũ (số) của AI đang nằm ở gốc Tasks thì đưa vào tasks/<ai>/. chi_tep: chỉ gom các tệp này. Trả [{'tu','den'}]."""
    d = cac_ai(tasks_dir).get(ai)
    if not d:
        return []
    goc = Path(tasks_dir)
    kq = []
    for n, p in sorted(d["trang"].items()):
        if p.parent != goc or (chi_tep is not None and str(p) not in chi_tep):
            continue
        den = thu_muc_ai(tasks_dir, ai) / p.name
        if den.exists():
            continue
        noi("%-12s gom trang %d vào %s/" % (ai, n, ai))
        if ghi:
            den.parent.mkdir(parents=True, exist_ok=True)
            os.rename(str(p), str(den))
        kq.append({"tu": str(p), "den": str(den)})
    return kq


def cuon_nhat_ky(tasks_dir, ai=None, ghi=False, ep=False, noi=print):
    """Cuốn tệp cố định của từng AI nếu vượt ngưỡng: mục cũ nguyên văn sang trang cất, giữ 10 việc mới nhất. Trả danh sách việc."""
    kq = []
    for a in sorted(cac_ai(tasks_dir)):
        if ai and a != ai.lower():
            continue
        t = kiem_tra_ai(tasks_dir, a)
        if not t["live"]:
            noi("%-12s chưa có tệp cố định (%d trang cũ)" % (a, len(t["trang"])))
            continue
        d = t["do"]
        noi("%-12s tệp cố định: %.0f KB, %d dòng, %d việc%s" % (a, d["kb"], d["dong"], d["viec"], "  → VƯỢT: " + ", ".join(t["ly_do"]) if t["ly_do"] else ""))
        if not t["ly_do"] and not ep:
            continue
        text = d["text"]
        yaml, than = _tach_dau_yaml(text)
        dau, cac = _tach_than(than)
        chuyen, giu = _chon_giu(cac)
        if not chuyen:
            noi("             không có mục cũ nào để chuyển")
            continue
        if dau + "".join(chuyen) + "".join(giu) != than:
            raise RuntimeError("tách mục không ghép lại đúng nguyên văn, dừng (%s)" % a)
        n = (max(t["trang"]) if t["trang"] else 0) + 1
        cat = thu_muc_ai(tasks_dir, a) / ten_trang(a, n)
        cv, nd, soviec = _khoang(chuyen)
        gan = _gan_nhat(chuyen)
        ly = ", ".join(t["ly_do"] or ["được yêu cầu cuốn"])
        phan = ["%d việc (%s)" % (soviec, cv) if soviec else cv] + ([nd] if nd else [])
        tom_tat = "Tóm tắt trang %d: %s; tệp cố định đã vượt ngưỡng (%s) nên cuốn sang trang cũ." % (n, ", ".join(phan), ly)
        if gan:
            tom_tat += " Việc gần nhất: " + "; ".join(gan) + "."
        mo_ta = "Trang cũ %d: %s%s, cuốn từ tệp cố định ngày %s." % (n, cv, (" (" + nd + ")") if nd else "", datetime.now().strftime("%d/%m/%Y"))
        if yaml:
            tat_ca = [Path(x).read_text(encoding="utf-8") for x in list(t["trang"].values()) + [t["live"]]]
            yaml_cat = _yaml_trang_cat(yaml[4:yaml.rfind("\n---\n")], a, n, mo_ta, _id_rieng(a, n, tat_ca))
            noi_dung_cat = "---\n" + yaml_cat + "\n---\n" + dau + "".join(chuyen)
        else:
            dau_cat = re.sub(r"(?i)(—\s*trang|trang)\s+\d+", lambda m: "%s %d" % (m.group(1), n), dau, count=1) if re.search(r"(?i)trang\s+\d+", dau.split("\n", 1)[0]) else dau
            noi_dung_cat = dau_cat + "".join(chuyen)
        trang_cu_dong = "`%s/%s` (%s%s)" % (cat.parent.name, cat.name, cv, (", " + nd) if nd else "")
        yaml_live = re.sub(r'(?m)^(title: ".*?)\s*[-—]?\s*\(Tệp \d+\)"', r'\1 (hiện hành)"', yaml, count=1) if yaml else yaml
        if yaml_live:
            yaml_live = re.sub(r'(?m)^description: ".*"$', 'description: "> Nhật ký hiện hành; mục cũ đã cuốn sang các trang cất, xem dòng Trang cũ ở đầu tệp."', yaml_live, count=1)
        noi_dung_live = yaml_live + _dau_moi(dau, trang_cu_dong, tom_tat) + "".join(giu)
        item = {"ai": a, "n": n, "ly_do": t["ly_do"], "cat": str(cat), "live": str(t["live"]), "viec": "xem", "chuyen": len(chuyen), "giu": len(giu)}
        noi("             sẽ chuyển %d mục (%s) sang %s, giữ %d mục mới nhất" % (len(chuyen), cv, cat.name, len(giu)))
        if ghi:
            if _HOOK_SAU_DOC:
                _HOOK_SAU_DOC()
            with khoa_tep(t["live"]):
                if t["live"].read_text(encoding="utf-8") != text:        # vừa có người ghi thêm, đừng ghi đè
                    noi("             tệp cố định vừa có người ghi thêm, bỏ qua lượt này")
                    continue
                if cat.exists():
                    raise FileExistsError("%s đã có, không ghi đè" % cat)
                cat.parent.mkdir(parents=True, exist_ok=True)
                with open(cat, "x", encoding="utf-8") as f:
                    f.write(noi_dung_cat)
                tam = t["live"].with_name(t["live"].name + ".dang-lam")
                tam.write_text(noi_dung_live, encoding="utf-8")
                if cat.read_text(encoding="utf-8") != noi_dung_cat or tam.read_text(encoding="utf-8") != noi_dung_live:
                    tam.unlink(missing_ok=True)
                    raise RuntimeError("tệp ghi ra không khớp, dừng (%s)" % a)
                os.replace(tam, t["live"])
            item["viec"] = "da_ghi"
            noi("ĐÃ CUỐN  %s" % cat.name)
        kq.append(item)
    return kq


# ---------------------------------------------------------------- tự động trong app
def _git(ws, *args, timeout=30):
    return subprocess.run(["git", "-C", str(ws), "-c", "core.quotepath=false", *args], capture_output=True, text=True, timeout=timeout)


def _sach_git(ws, path):
    """Tệp đã ghi git và không bị sửa dở (không ai đang làm), hoặc không phải kho git."""
    r = _git(ws, "status", "--porcelain", "--", str(path))
    return r.returncode == 0 and not r.stdout.strip()


def _ghi_git(ws, paths, msg):
    rels = [str(Path(p).resolve().relative_to(Path(ws).resolve())) for p in paths]
    a = _git(ws, "add", "-A", "--", *rels)
    if a.returncode != 0:
        return False
    c = _git(ws, "-c", "user.name=S Core", "-c", "user.email=ai@s-core.local", "commit", "-m", msg, "--only", "--", *rels, timeout=60)
    return c.returncode == 0


def _yen(path, idle_giay):
    try:
        return (time.time() - Path(path).stat().st_mtime) >= idle_giay
    except OSError:
        return False


def chay_tu_dong(goc, ws, tasks_dir, idle_giay=120, noi=print):
    """Một lượt: cuốn CHANGELOG và nhật ký Tasks nếu vượt ngưỡng và tệp đã ghi git và yên, rồi ghi git riêng. Trả danh sách việc đã làm."""
    goc, ws, tasks_dir = Path(goc), Path(ws), Path(tasks_dir)
    lam = []
    if _git(ws, "rev-parse", "--git-dir").returncode != 0:
        return lam
    cl = goc / "docs" / "CHANGELOG.md"
    try:
        if cl.is_file() and _yen(cl, idle_giay) and _sach_git(ws, cl) and _sach_git(ws, goc / "docs" / "changelog"):
            r = cuon_changelog(goc, ghi=False, noi=lambda *_: None)
            if r["viec"] == "xem":
                r = cuon_changelog(goc, ghi=True, noi=lambda *_: None)
                if r["tep"]:
                    ok = _ghi_git(ws, r["tep"], "Hệ thống: cuốn sổ thay đổi, chuyển mục cũ sang trang cũ")
                    lam.append("CHANGELOG" + ("" if ok else " (chưa ghi git)"))
    except Exception as exc:
        noi("Cuốn CHANGELOG bỏ qua: %s %s" % (type(exc).__name__, str(exc)[:80]))
    try:
        for a, d in sorted(cac_ai(tasks_dir).items()):
            if not d["live"] and d["trang"]:
                tu = d["trang"][max(d["trang"])]
                if _yen(tu, idle_giay) and _sach_git(ws, tu):
                    r = chuyen_thanh_co_dinh(tasks_dir, a, ghi=True, noi=lambda *_: None)
                    if r:
                        ok = _ghi_git(ws, [r["tu"], r["den"]], "Hệ thống: nhật ký %s dùng tệp cố định (trang %d đổi tên)" % (a, r["n"]))
                        lam.append("nhật ký %s dùng tệp cố định" % a + ("" if ok else " (chưa ghi git)"))
            d2 = cac_ai(tasks_dir).get(a)
            if d2 and d2["live"]:
                dang_o_goc = [str(p) for p in d2["trang"].values() if p.parent == tasks_dir]
                san = [x for x in dang_o_goc if _yen(x, idle_giay) and _sach_git(ws, x)]
                if san:
                    mv = gom_trang_cu(tasks_dir, a, ghi=True, chi_tep=set(san), noi=lambda *_: None)
                    if mv:
                        ok = _ghi_git(ws, [x for m in mv for x in (m["tu"], m["den"])], "Hệ thống: gom %d trang nhật ký cũ của %s vào thư mục %s" % (len(mv), a, a))
                        lam.append("nhật ký %s: gom %d trang cũ vào thư mục riêng" % (a, len(mv)) + ("" if ok else " (chưa ghi git)"))
                d2 = cac_ai(tasks_dir).get(a)
                lv = d2["live"]
                if vuot_nguong(do_trang(lv)) and _yen(lv, idle_giay) and _sach_git(ws, lv):
                    for it in cuon_nhat_ky(tasks_dir, ai=a, ghi=True, noi=lambda *_: None):
                        if it["viec"] == "da_ghi":
                            ok = _ghi_git(ws, [it["cat"], it["live"]], "Hệ thống: cuốn nhật ký %s, mục cũ sang trang %d" % (a, it["n"]))
                            lam.append("nhật ký %s cuốn sang trang %d" % (a, it["n"]) + ("" if ok else " (chưa ghi git)"))
    except Exception as exc:
        noi("Cuốn nhật ký bỏ qua: %s %s" % (type(exc).__name__, str(exc)[:80]))
    return lam
