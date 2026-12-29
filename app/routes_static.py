"""Tệp tĩnh của Handler: js, css, favicon, icon System Flow (tách từ server.py)."""
import re
from urllib.parse import urlparse, parse_qs, unquote

S = None   # module server, gắn bằng bind
NOT_HANDLED = object()   # hàm nhóm trả giá trị này khi không có đường dẫn nào khớp


def bind(server_module):
    global S
    S = server_module


# app.js, shared-data.js, tasks.js đã tách thành các tệp con <nhóm>.<tên>.js nằm ngay trong static/.
_TEP_CON = re.compile(r"/(app|shared-data|tasks)\.[a-z0-9-]+\.js")


def _tep_con(self, path, nhom):
    """Gửi tệp con của một nhóm nếu tên hợp lệ và tệp có thật; không thì trả NOT_HANDLED."""
    m = _TEP_CON.fullmatch(path)
    if m and m.group(1) == nhom and (S.STATIC / path[1:]).is_file():
        return self.send_file(S.STATIC / path[1:], "text/javascript; charset=utf-8")
    return NOT_HANDLED


def get_1(self):
    parsed = urlparse(self.path)
    if parsed.path in ("/knowledge-canvas.js", "/knowledge-overview.js", "/knowledge-overview.css"):
        mime = "text/css" if parsed.path.endswith(".css") else "text/javascript"
        return self.send_file(S.STATIC / parsed.path[1:], mime + "; charset=utf-8")
    if parsed.path == "/chu.js":   # chữ giao diện dùng chung
        return self.send_file(S.STATIC / "chu.js", "text/javascript; charset=utf-8")
    if parsed.path == "/ai-enter.js":
        return self.send_file(S.STATIC / "ai-enter.js", "text/javascript; charset=utf-8")
    if parsed.path.startswith("/tasks."):
        r = _tep_con(self, parsed.path, "tasks")
        if r is not NOT_HANDLED:
            return r
    if parsed.path == "/tasks.css":
        return self.send_file(S.STATIC / "tasks.css", "text/css; charset=utf-8")
    if parsed.path == "/tasks-modal.css":
        return self.send_file(S.STATIC / "tasks-modal.css", "text/css; charset=utf-8")
    if parsed.path == "/tasks-views.css":
        return self.send_file(S.STATIC / "tasks-views.css", "text/css; charset=utf-8")
    return NOT_HANDLED


def get_2(self):
    parsed = urlparse(self.path)
    if parsed.path in ("/", "/index.html"):
        extra = None
        if not S.verify_ui_session_cookie(self.headers.get("Cookie", "")):
            extra = [("Set-Cookie", f"{S.UI_SESSION_COOKIE}={S.issue_ui_session_cookie()}; HttpOnly; SameSite=Strict; Path=/")]
        return self.send_file(S.STATIC / "index.html", "text/html; charset=utf-8", extra_headers=extra)
    if parsed.path.startswith("/app."):
        r = _tep_con(self, parsed.path, "app")
        if r is not NOT_HANDLED:
            return r
    if parsed.path == "/style.css":
        return self.send_file(S.STATIC / "style.css", "text/css; charset=utf-8")
    if parsed.path == "/dialogs.css":
        return self.send_file(S.STATIC / "dialogs.css", "text/css; charset=utf-8")
    if parsed.path == "/reader.css":
        return self.send_file(S.STATIC / "reader.css", "text/css; charset=utf-8")
    if parsed.path == "/skill-browser.css":
        return self.send_file(S.STATIC / "skill-browser.css", "text/css; charset=utf-8")
    if parsed.path.startswith("/shared-data."):
        r = _tep_con(self, parsed.path, "shared-data")
        if r is not NOT_HANDLED:
            return r
    if parsed.path == "/shared-data.css":
        return self.send_file(S.STATIC / "shared-data.css", "text/css; charset=utf-8")
    if parsed.path == "/overview-greet.js":
        return self.send_file(S.STATIC / "overview-greet.js", "text/javascript; charset=utf-8")
    if parsed.path == "/overview-greet.css":
        return self.send_file(S.STATIC / "overview-greet.css", "text/css; charset=utf-8")
    if parsed.path == "/memory.js":   # -
        return self.send_file(S.STATIC / "memory.js", "text/javascript; charset=utf-8")
    if parsed.path == "/memory.css":   # -
        return self.send_file(S.STATIC / "memory.css", "text/css; charset=utf-8")
    if parsed.path == "/favicon.svg":
        return self.send_file(S.STATIC / "favicon.svg", "image/svg+xml; charset=utf-8")
    if parsed.path in ("/apple-touch-icon.png", "/apple-touch-icon-precomposed.png"):
        return self.send_file(S.STATIC / "apple-touch-icon.png", "image/png")
    if parsed.path.startswith("/assets/icons/"):
        # Read-only icons for System Flow: PNG files inside assets/icons only (no traversal).
        icon_root = (S.ROOT / "assets" / "icons").resolve()
        target = (icon_root / unquote(parsed.path[len("/assets/icons/"):])).resolve()
        if target.suffix.lower() == ".png" and target.is_file() and icon_root in target.parents:
            return self.send_file(target, "image/png")
        return self.send_json({"error": "Not found"}, 404)
    return NOT_HANDLED
