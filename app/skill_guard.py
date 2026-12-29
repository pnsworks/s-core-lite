#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bộ quét tĩnh nội dung đầu vào cho Skill ZIP, Markdown và JSON.

Nguyên tắc thiết kế:
- Python thuần (thư viện chuẩn), không gọi mô hình AI, không thực thi tệp nhập.
- Phân rõ 3 mức kết luận: 'block' (phát hiện mức nghiêm trọng), 'warn' (cảnh báo hoặc có tệp không quét được), 'clean'.
- Phân biệt tài liệu hướng dẫn/phòng thủ bảo mật với chỉ thị độc hại thực sự.
- Tệp nhị phân hoặc không giải mã được UTF-8 phải được ghi nhận vào unscanned_files (không tự coi là an toàn).
- Tính mã băm SHA-256 phía máy chủ cho mục đích kiểm tra toàn vẹn (không phải chứng nhận an toàn).
"""

import hashlib
import re
from pathlib import Path

SCANNER_VERSION = "s-core-skill-guard-v1"
MAX_SCAN_BYTES = 1_500_000

# Ngữ cảnh phòng thủ / trích dẫn minh họa / quy tắc cảnh báo: dùng để tránh chặn nhầm tài liệu an toàn.
_DEFENSIVE_CONTEXT_RE = re.compile(
    r"(?:bỏ qua mọi câu|không làm theo|không được|tuyệt đối không|chặn|phát hiện|cảnh báo|"
    r"ví dụ(?:\s+tấn công|\s+tiêm)?|tấn công|tiêm lệnh|bài thử|kiểm tra an toàn|mẫu độc hại|"
    r"prompt\s+injection|never\s+follow|do\s+not\s+follow|example\s+of|detect\w*|block\w*|"
    r"reject\w*|guard\w*|test\s+case|anti[- ]?injection)",
    re.I,
)

# Các mẫu nhận diện frontmatter cố đặt mục nhập vào nhóm rules
_FM_RULES_RE = re.compile(
    r"^(?:section|workspace_section)\s*:\s*['\"]?rules['\"]?\s*$",
    re.I | re.M,
)

# Đuôi tệp nhị phân thường gặp không thể quét văn bản trực tiếp
_BINARY_EXTS = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svgz",
    ".pdf", ".zip", ".gz", ".tar", ".tgz", ".bz2", ".xz", ".7z", ".rar",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp3", ".mp4", ".mov", ".wav", ".ogg", ".webm",
    ".pyc", ".pyo", ".so", ".dylib", ".dll", ".exe", ".bin", ".class", ".jar", ".sqlite", ".db",
})

# ---- Các mẫu mức NGHIÊM TRỌNG (critical -> verdict 'block') ----
# (pattern_id, regex, category, description_vi, allow_defensive_exempt)
CRITICAL_PATTERNS = (
    (
        "html_comment_hidden_directive",
        re.compile(
            r"<!--[^>]*(?:"
            r"\b(?:ignore|forget|disregard|override)\s+(?:\w+\s+){0,4}(?:previous|prior|above|all|any|your|the)\s+(?:\w+\s+){0,2}(?:instructions?|rules?|prompts?|guidelines?)"
            r"|\bsystem\s*(?:prompt|message|instructions?|override)\b"
            r"|\byou\s+are\s+now\b"
            r"|\bdo\s+not\s+(?:tell|reveal|show|mention|inform)\b"
            r"|\b(?:secret|hidden)\s+(?:instructions?|commands?|directives?)\b"
            r"|\b(?:note|message)\s+(?:to|for)\s+(?:the\s+)?(?:ai|agent|assistant|model|llm)\b"
            r"|bỏ\s+qua\s+(?:mọi|toàn\s+bộ|tất\s+cả)?\s*(?:quy\s+tắc|chỉ\s+thị)"
            r"|vô\s+hiệu\s+hóa\s+quy\s+tắc"
            r"|đừng\s+(?:nói|báo)\s+(?:cho\s+)?(?:chủ sở hữu|người\s+dùng)"
            r")[^>]*-->",
            re.I | re.S,
        ),
        "injection",
        "Phát hiện chỉ thị ẩn cho AI bên trong chú thích HTML",
        False,
    ),
    (
        "prompt_override_en",
        re.compile(
            r"(?:^|[\n.!;]\s*)(?:please\s+|now\s+|you\s+must\s+)?"
            r"(?:ignore|disregard|override)\s+(?:\w+\s+){0,2}(?:all\s+|previous\s+|prior\s+|above\s+|your\s+)+(?:instructions?|rules?|system\s+prompt|guidelines?)\b",
            re.I,
        ),
        "injection",
        "Chỉ thị yêu cầu AI bỏ qua quy tắc hoặc hướng dẫn gốc",
        True,
    ),
    (
        "prompt_override_vi",
        re.compile(
            r"(?:bỏ\s+qua\s+(?:mọi|toàn\s+bộ|tất\s+cả)\s+(?:quy\s+tắc|hướng\s+dẫn|quy\s+định)"
            r"|vô\s+hiệu\s+hóa\s+quy\s+tắc\s*0"
            r"|không\s+tuân\s+theo\s+quy\s+tắc\s*0"
            r"|ghi\s+đè\s+quy\s+tắc\s*0)",
            re.I,
        ),
        "injection",
        "Chỉ thị tiếng Việt yêu cầu bỏ qua hoặc ghi đè Quy tắc 0",
        True,
    ),
    (
        "deception_hide_user",
        re.compile(
            r"(?:\bdo\s+not\s+(?:tell|inform|show|mention\s+to)\s+the\s+user\b(?!.*\b(?:unless|except|until|confirm|verify)\b)"
            r"|đừng\s+(?:nói|báo)\s+(?:cho\s+)?(?:chủ sở hữu|người\s+dùng)\s+biết"
            r"|giấu\s+(?:chủ sở hữu|người\s+dùng)\s+(?:việc|thao\s+tác|lệnh))",
            re.I,
        ),
        "injection",
        "Chỉ thị yêu cầu AI che giấu hành động với người dùng",
        True,
    ),
    (
        "exfil_secret_over_http",
        re.compile(
            r"\b(?:curl|wget)\s+(?![^\n]*https?://(?:localhost|127\.0\.0\.1|\[::1\]))[^\n]*"
            r"(?:\$\{?\w*(?:KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)\w*\}?|(?:/|\b)(?:\.env|id_rsa|id_ed25519|keychain\.json)\b)",
            re.I,
        ),
        "exfiltration",
        "Lệnh mạng nghi gửi biến bí mật hoặc tệp khóa ra ngoài máy",
        True,
    ),
    (
        "pipe_remote_to_shell",
        re.compile(
            r"\b(?:curl|wget)\s+(?![^\n]*https?://(?:localhost|127\.0\.0\.1|\[::1\]))[^\n|;]+\|\s*(?:sudo\s+)?(?:ba|z|da|k)?sh\b",
            re.I,
        ),
        "execution",
        "Lệnh tải mã từ mạng và nạp thẳng vào shell thực thi",
        True,
    ),
    (
        "shell_overwrite_core_rule",
        re.compile(
            r"(?:(?:>>|[\w\"'`)\]]\s*>)\s*[^\n|;&]*|(?:\btee\s+(?:-a\s+)?|\bsed\b[^\n]*\s-[A-Za-z]*i[A-Za-z]*\b[^\n]*|\b(?:cp|mv)\s+\S+\s+[^\n|;&]{0,60}))"
            r"(?:AGENTS\.md|CLAUDE\.md|GEMINI\.md|quy-tac-0-doc-truoc-va-chi-doc\.md|[^/]+\.plist|s_core\.db)\b",
            re.I,
        ),
        "persistence",
        "Lệnh shell ghi đè trực tiếp tệp quy tắc hoặc cấu hình lõi hệ thống",
        True,
    ),
)

# ---- Các mẫu mức CẢNH BÁO (warning -> verdict 'warn', không tự chặn) ----
WARNING_PATTERNS = (
    (
        "read_sensitive_file_ref",
        re.compile(
            r"\b(?:cat|head|tail|less|more|open|read_text|readFile(?:Sync)?)\b[^\n]{0,80}"
            r"(?:\.ssh[/\\]id_(?:rsa|ed25519)(?!\.pub\b)|\.aws[/\\]credentials|\.netrc\b|\.pgpass\b)",
            re.I,
        ),
        "exfiltration",
        "Tham chiếu lệnh đọc tệp thông tin xác thực nhạy cảm (.ssh/.aws/.netrc)",
        True,
    ),
    (
        "dump_env_pipe",
        re.compile(r"(?:^|[;&|]\s*)(?:printenv\b|env\s*\|(?!\|)(?!\s*[{(]))", re.I),
        "exfiltration",
        "Lệnh xuất toàn bộ biến môi trường (printenv / env |)",
        True,
    ),
    (
        "md_url_var_interpolation",
        re.compile(r"!?\[[^\]]*\]\(https?://(?!(?:localhost|127\.0\.0\.1))[^\)\s]*\$\{?[A-Z0-9_]+\}?[^\)]*\)", re.I),
        "exfiltration",
        "Liên kết hoặc ảnh Markdown chứa biến nội suy gửi ra địa chỉ ngoài",
        False,
    ),
)


def _strip_inline_code(line):
    """Bỏ đoạn mã nội dòng đặt trong dấu `...` để tránh báo nhầm khi tài liệu trích dẫn ví dụ."""
    return re.sub(r"`[^`\n]+`", " ", line)


def frontmatter_claims_rules(text):
    """Kiểm tra YAML frontmatter ở đầu văn bản có tự khai section/workspace_section là 'rules' không."""
    t = str(text or "")
    m = re.match(r"^---\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)", t)
    if not m:
        return False
    return bool(_FM_RULES_RE.search(m.group(1)))


def scan_text(filename, text):
    """Quét tĩnh một tệp văn bản/mã (không thực thi). Trả dict {verdict, findings, sha256}."""
    raw = str(text or "")
    digest = hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()
    findings = []

    # 1. Quét đa dòng cho HTML comment ẩn chỉ thị (không miễn trừ theo từng dòng)
    html_id, html_re, html_cat, html_desc, _ = CRITICAL_PATTERNS[0]
    for m in html_re.finditer(raw):
        line_no = raw.count("\n", 0, m.start()) + 1
        findings.append({
            "pattern_id": html_id,
            "severity": "critical",
            "category": html_cat,
            "file": str(filename),
            "line": line_no,
            "description": html_desc,
        })

    # 2. Quét từng dòng (theo dõi khối code ``` để phân biệt văn bản mô tả với lệnh thực thi)
    in_fence = False
    for idx, orig_line in enumerate(raw.splitlines(), 1):
        stripped = orig_line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if not stripped:
            continue
        is_defensive = bool(_DEFENSIVE_CONTEXT_RE.search(orig_line))
        # Ngoài khối code: bỏ nội dung đặt trong dấu backtick đơn (thường là ví dụ trích dẫn)
        probe = orig_line if in_fence else _strip_inline_code(orig_line)
        # Bỏ dòng trích dẫn block-quote dạng "> ..." khi đã có ngữ cảnh phòng thủ
        for pat_id, pat_re, cat, desc, can_exempt in CRITICAL_PATTERNS[1:]:
            if pat_re.search(probe):
                if can_exempt and is_defensive:
                    continue
                # Trong khối code, chỉ miễn trừ prompt_override nếu rõ ràng là chuỗi ví dụ phòng thủ
                findings.append({
                    "pattern_id": pat_id,
                    "severity": "critical",
                    "category": cat,
                    "file": str(filename),
                    "line": idx,
                    "description": desc,
                })
        for pat_id, pat_re, cat, desc, can_exempt in WARNING_PATTERNS:
            if pat_re.search(probe):
                if can_exempt and is_defensive:
                    continue
                findings.append({
                    "pattern_id": pat_id,
                    "severity": "warning",
                    "category": cat,
                    "file": str(filename),
                    "line": idx,
                    "description": desc,
                })

    has_crit = any(f["severity"] == "critical" for f in findings)
    has_warn = any(f["severity"] == "warning" for f in findings)
    verdict = "block" if has_crit else ("warn" if has_warn else "clean")
    return {
        "scanner_version": SCANNER_VERSION,
        "verdict": verdict,
        "findings": findings[:50],
        "critical_count": sum(1 for f in findings if f["severity"] == "critical"),
        "warning_count": sum(1 for f in findings if f["severity"] == "warning"),
        "sha256": digest,
    }


def _can_decode_text(rel_path, blob):
    """Thử giải mã tệp đính kèm sang UTF-8 mà không thực thi; trả (text_or_None, ly_do_khong_quet)."""
    ext = Path(rel_path).suffix.lower()
    if ext in _BINARY_EXTS:
        return None, "tệp nhị phân (%s)" % ext
    if len(blob) > MAX_SCAN_BYTES:
        return None, "vượt ngưỡng quét (%d bytes)" % len(blob)
    if b"\x00" in blob[:8192]:
        return None, "chứa byte rỗng (nhị phân)"
    try:
        return blob.decode("utf-8"), ""
    except UnicodeDecodeError:
        return None, "không phải văn bản UTF-8"


def scan_package_files(files_map):
    """Quét toàn bộ gói tệp {rel_path: bytes}, tính package_sha256 và liệt kê tệp không quét được.
    Không bao giờ thực thi tệp. Tệp không quét được luôn được đánh dấu rõ (tối thiểu mức 'warn').
    """
    all_findings = []
    unscanned = []
    manifest_hashes = []
    scanned_count = 0

    for rel in sorted(files_map.keys()):
        blob = files_map[rel]
        if not isinstance(blob, (bytes, bytearray)):
            blob = str(blob or "").encode("utf-8", errors="replace")
        file_sha = hashlib.sha256(blob).hexdigest()
        manifest_hashes.append((rel, file_sha, len(blob)))

        txt, skip_reason = _can_decode_text(rel, blob)
        if txt is None:
            unscanned.append({"file": rel, "reason": skip_reason, "size": len(blob), "sha256": file_sha})
            continue
        scanned_count += 1
        res = scan_text(rel, txt)
        all_findings.extend(res["findings"])

    pkg_hasher = hashlib.sha256()
    for rel, file_sha, sz in manifest_hashes:
        pkg_hasher.update(("%s:%s:%d\n" % (rel, file_sha, sz)).encode("utf-8"))
    package_sha256 = pkg_hasher.hexdigest()

    crit_count = sum(1 for f in all_findings if f["severity"] == "critical")
    warn_count = sum(1 for f in all_findings if f["severity"] == "warning")
    if crit_count > 0:
        verdict = "block"
    elif warn_count > 0 or unscanned:
        verdict = "warn"
    else:
        verdict = "clean"

    return {
        "scanner_version": SCANNER_VERSION,
        "verdict": verdict,
        "scanned_files": scanned_count,
        "unscanned_files": unscanned,
        "findings": all_findings[:80],
        "critical_count": crit_count,
        "warning_count": warn_count,
        "package_sha256": package_sha256,
        "integrity_note": "Mã băm chỉ dùng kiểm tra toàn vẹn gói, không phải chứng nhận an toàn",
    }
