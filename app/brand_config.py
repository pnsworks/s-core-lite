"""Cấu hình tên nhận diện & khóa lưu trữ trung tâm.

Nguồn khai báo duy nhất cho toàn bộ tên hiển thị, mã định danh, khóa Keychain,
định dạng sao lưu, email git cục bộ và đường dẫn thư mục động.
Khi chuyển giao hoặc đổi tên hệ thống sau này, chỉ cần sửa các hằng số tại đây
(và đối tượng window.BRAND tương ứng ở đầu static/chu.js).
"""
import os
import re
from pathlib import Path

# 1. Đường dẫn thư mục động (tự động nhận theo vị trí thực tế trên ổ cứng)
APP_ROOT_PATH = Path(__file__).resolve().parent
WS_ROOT_PATH = Path(
    os.environ.get("S_CORE_LITE_WORKSPACE_ROOT")
    or APP_ROOT_PATH.parent
).resolve()

APP_DIR_NAME = APP_ROOT_PATH.name
WS_DIR_NAME = WS_ROOT_PATH.name

# 2. Tên thương hiệu hiển thị
BRAND_CORE = os.environ.get("S_CORE_LITE_BRAND_CORE") or "S Core Lite"
BRAND_CORE_SLUG = os.environ.get("S_CORE_LITE_BRAND_CORE_SLUG") or "s-core-lite"
BRAND_CORE_UPPER = BRAND_CORE.upper()
BRAND_CORE_MGR = os.environ.get("S_CORE_LITE_BRAND_CORE_MGR") or "S Core Lite"
BRAND_CORE_MGR_SLUG = os.environ.get("S_CORE_LITE_BRAND_CORE_MGR_SLUG") or "s-core-lite"

# 3. Mã định danh dự án lõi & Tiền tố thẻ sửa bộ
CORE_PROJECT_ID = os.environ.get("S_CORE_LITE_CORE_PROJECT_ID") or "s-core"
CARD_PREFIX = f"[Sửa bộ {BRAND_CORE}]"
CARD_PREFIXES = (
    f"[Sửa bộ {BRAND_CORE}]",
    f"[Sửa {BRAND_CORE}]",
    f"[Sửa bộ {BRAND_CORE_SLUG}]",
    f"[Sửa {BRAND_CORE_SLUG}]",
)

# 4. Khóa lưu trữ macOS Keychain
KEYCHAIN_PREFIX = os.environ.get("S_CORE_LITE_KEYCHAIN_PREFIX") or "s-core"
KEYCHAIN_MCP_SERVICE = f"{KEYCHAIN_PREFIX}.MCP.BearerToken"
KEYCHAIN_AI_SERVICE_FMT = f"{KEYCHAIN_PREFIX}.AI.%s.APIKey"

# 5. Định dạng Sao lưu, Xuất dữ liệu, CSDL, Git cục bộ & HTTP Header
DB_SLUG = CORE_PROJECT_ID.replace("-", "_")
DB_FILENAME = os.environ.get("S_CORE_LITE_DB_FILENAME") or f"{DB_SLUG}.db"
BACKUP_FORMAT = f"{CORE_PROJECT_ID}-full-backup-v1"
EXPORT_FORMAT = f"{CORE_PROJECT_ID}-export-v1"
SYSTEM_BACKUP_PREFIX = f"{BRAND_CORE_SLUG}-system-"

GIT_EMAIL_DOMAIN = f"{CORE_PROJECT_ID}.local"
GIT_AUTO_CONFIG_KEY = "s-core.auto"

SERVER_USER_AGENT = f"{KEYCHAIN_PREFIX}-local/1.0"
MCP_CLIENT_NAME = BRAND_CORE_MGR_SLUG
DEFAULT_PORT_ENV = "S_CORE_PORT"

# 6. Ứng dụng thông báo macOS (Notifier) & LaunchAgent
NOTIFIER_APP_NAME = f"{BRAND_CORE_SLUG}-notifier.app"
NOTIFIER_SUPPORT_DIR = f"{BRAND_CORE_SLUG}-notifier"
NOTIFIER_BUNDLE_ID = f"vn.pns.{CORE_PROJECT_ID}-notifier"


def apply_brand_text(text: str) -> str:
    """Đồng bộ động tên thương hiệu trong chuỗi theo cấu hình hiện hành."""
    if not isinstance(text, str):
        return text
    # One pass prevents a newly substituted name being substituted again.
    replacements={
        'S Core Lite':BRAND_CORE,'S Core':BRAND_CORE,
        'S CORE LITE':BRAND_CORE_UPPER,'S CORE':BRAND_CORE_UPPER,
        's-core-lite':BRAND_CORE_SLUG,'s-core':BRAND_CORE_SLUG,
    }
    pattern='|'.join(re.escape(k) for k in sorted(replacements,key=len,reverse=True))
    return re.sub(pattern,lambda match:replacements[match.group()],text)
