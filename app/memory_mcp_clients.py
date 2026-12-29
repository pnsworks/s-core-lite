"""Quản lý kết nối MCP server Bộ nhớ AI (`s-core-lite-memory-mcp`) tới các app AI trên máy.

Nguyên tắc an toàn:
- Tự phát hiện các app AI hỗ trợ MCP đang cài trên máy (Antigravity, Claude Desktop, Claude Code,
 Codex, Cursor, Windsurf, Gemini CLI).
- Đọc/ghi cấu hình JSON và TOML theo cơ chế nguyên tử (ghi tệp tạm, kiểm chứng cú pháp bằng
 `json.loads` / `tomllib.loads` rồi mới `os.replace`), bảo toàn 100% nội dung các MCP khác.
- Chỉ gắn/gỡ đúng mục `s-core-lite-memory-mcp`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore

SERVER_KEY = "s-core-lite-memory-mcp"
DEFAULT_RUN_SCRIPT: Path | None = None

# Danh mục app AI hỗ trợ MCP phổ biến trên macOS
AI_CLIENT_CATALOG: list[dict[str, Any]] = [
    {
        "id": "antigravity",
        "name": "Antigravity",
        "ai_name": "Antigravity",
        "format": "json",
        "rel_config": ".gemini/config/mcp_config.json",
        "detect_apps": ["Antigravity.app"],
        "detect_paths": [".gemini/config"],
        "detect_bins": [],
    },
    {
        "id": "claude_code",
        "name": "Claude Code",
        "ai_name": "Claude",
        "format": "json",
        "rel_config": ".claude.json",
        "detect_apps": [],
        "detect_paths": [".claude.json", ".claude"],
        "detect_bins": ["claude"],
    },
    {
        "id": "codex",
        "name": "Codex",
        "ai_name": "Codex",
        "format": "toml",
        "rel_config": ".codex/config.toml",
        "detect_apps": ["Codex.app"],
        "detect_paths": [".codex"],
        "detect_bins": ["codex"],
    },
    {
        "id": "claude_desktop",
        "name": "Claude Desktop",
        "ai_name": "Claude",
        "format": "json",
        "rel_config": "Library/Application Support/Claude/claude_desktop_config.json",
        "detect_apps": ["Claude.app"],
        "detect_paths": ["Library/Application Support/Claude"],
        "detect_bins": [],
    },
    {
        "id": "cursor",
        "name": "Cursor",
        "ai_name": "Cursor",
        "format": "json",
        "rel_config": ".cursor/mcp.json",
        "detect_apps": ["Cursor.app"],
        "detect_paths": [".cursor"],
        "detect_bins": ["cursor"],
    },
    {
        "id": "windsurf",
        "name": "Windsurf",
        "ai_name": "Windsurf",
        "format": "json",
        "rel_config": ".codeium/windsurf/mcp_config.json",
        "detect_apps": ["Windsurf.app"],
        "detect_paths": [".codeium/windsurf"],
        "detect_bins": [],
    },
    {
        "id": "gemini_cli",
        "name": "Gemini CLI",
        "ai_name": "Gemini",
        "format": "json",
        "rel_config": ".gemini/settings.json",
        "detect_apps": [],
        "detect_paths": [".gemini/settings.json"],
        "detect_bins": ["gemini"],
    },
]


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode if path.exists() else 0o600
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_mem_mcp_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _is_installed(spec: dict[str, Any], home: Path, apps_dir: Path) -> bool:
    for app_name in spec.get("detect_apps") or []:
        if (apps_dir / app_name).exists():
            return True
    for rel in spec.get("detect_paths") or []:
        if (home / rel).exists():
            return True
    for b in spec.get("detect_bins") or []:
        if shutil.which(b):
            return True
    return False


def _is_json_configured(cfg_path: Path) -> bool:
    if not cfg_path.is_file():
        return False
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return False
    servers = data.get("mcpServers")
    return isinstance(servers, dict) and SERVER_KEY in servers


def _is_toml_configured(cfg_path: Path) -> bool:
    if not cfg_path.is_file():
        return False
    raw = cfg_path.read_text(encoding="utf-8", errors="replace")
    if tomllib is not None:
        try:
            data = tomllib.loads(raw)
            servers = data.get("mcp_servers")
            return isinstance(servers, dict) and SERVER_KEY in servers
        except Exception:
            pass
    return bool(re.search(rf"^\[mcp_servers\.{re.escape(SERVER_KEY)}\]\s*$", raw, re.M))


def _remove_toml_section(raw: str, key: str) -> str:
    """Xóa đúng các khối [mcp_servers.<key>] và [mcp_servers.<key>.*], giữ nguyên 100% dòng khác."""
    lines = raw.splitlines(keepends=True)
    out: list[str] = []
    skipping = False
    header_re = re.compile(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$")
    target_prefix = f"mcp_servers.{key}"
    for line in lines:
        m = header_re.match(line)
        if m:
            sec = m.group(1).strip()
            if sec == target_prefix or sec.startswith(target_prefix + "."):
                skipping = True
                continue
            else:
                skipping = False
        if not skipping:
            out.append(line)
    # Dọn dòng trống thừa ở cuối
    res = "".join(out)
    res = re.sub(r"\n{3,}$", "\n", res)
    return res


def list_clients(
    *,
    home: Path | None = None,
    apps_dir: Path | None = None,
) -> list[dict[str, Any]]:
    home_p = Path(home) if home is not None else Path.home()
    apps_p = Path(apps_dir) if apps_dir is not None else Path("/Applications")
    out: list[dict[str, Any]] = []
    for spec in AI_CLIENT_CATALOG:
        cfg_path = home_p / spec["rel_config"]
        installed = _is_installed(spec, home_p, apps_p)
        configured = (
            _is_toml_configured(cfg_path)
            if spec["format"] == "toml"
            else _is_json_configured(cfg_path)
        )
        if not installed and not configured:
            continue
        out.append(
            {
                "id": spec["id"],
                "name": spec["name"],
                "config_path": f"~/{spec['rel_config']}",
                "installed": installed,
                "configured": configured,
            }
        )
    return out


def get_ui_state(con) -> dict[str, list[str]]:
    try:
        row = con.execute("SELECT value FROM app_settings WHERE key=?", ("memory_mcp_clients_ui",)).fetchone()
    except Exception:
        row = None
    if not row:
        return {"added": [], "hidden": []}
    raw = row[0] if not hasattr(row, "keys") else row["value"]
    try:
        data = json.loads(raw) if raw else {}
        if not isinstance(data, dict):
            return {"added": [], "hidden": []}
        return {
            "added": [str(x) for x in (data.get("added") or []) if x],
            "hidden": [str(x) for x in (data.get("hidden") or []) if x],
        }
    except Exception:
        return {"added": [], "hidden": []}


def save_ui_state(con, state: dict[str, list[str]]) -> None:
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    payload = json.dumps(
        {
            "added": sorted(set(state.get("added") or [])),
            "hidden": sorted(set(state.get("hidden") or [])),
        },
        ensure_ascii=False,
    )
    con.execute(
        "INSERT INTO app_settings(key, value, updated_at) VALUES(?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        ("memory_mcp_clients_ui", payload, now),
    )
    con.commit()


def list_clients_split(
    con=None,
    *,
    home: Path | None = None,
    apps_dir: Path | None = None,
) -> dict[str, Any]:
    """Tách danh sách AI hiển thị chính và danh sách AI gợi ý (cho nút Tìm AI) giống Chrome DevTools MCP."""
    all_clients = list_clients(home=home, apps_dir=apps_dir)
    ui_state = get_ui_state(con) if con is not None else {"added": [], "hidden": []}
    added = set(ui_state["added"])
    hidden = set(ui_state["hidden"])

    visible: list[dict[str, Any]] = []
    hidden_candidates: list[dict[str, Any]] = []
    for c in all_clients:
        cid = c["id"]
        is_vis = (c["configured"] or cid in added) and (cid not in hidden)
        if is_vis:
            visible.append(c)
        elif c["installed"]:
            hidden_candidates.append(c)
    return {
        "clients": visible,
        "hidden_clients": hidden_candidates,
        "connected_count": sum(1 for c in visible if c.get("configured")),
    }


def hide_client(
    con,
    client_id: str,
    *,
    home: Path | None = None,
    run_script: Path | None = None,
) -> dict[str, Any]:
    """Tự ngắt MCP (nếu đang bật) rồi ẩn AI khỏi danh sách chính (giống nút Gỡ của DevTools)."""
    res = set_client_enabled(client_id, False, home=home, run_script=run_script)
    st = get_ui_state(con)
    st["added"] = [x for x in st["added"] if x != client_id]
    if client_id not in st["hidden"]:
        st["hidden"].append(client_id)
    save_ui_state(con, st)
    return res


def restore_client(con, client_id: str) -> dict[str, Any]:
    """Thêm AI từ khung Tìm AI vào danh sách chính (mặc định chưa bật gạt, giống DevTools)."""
    spec = next((s for s in AI_CLIENT_CATALOG if s["id"] == client_id), None)
    if spec is None:
        raise ValueError(f"Không tìm thấy ứng dụng AI: {client_id}")
    st = get_ui_state(con)
    st["hidden"] = [x for x in st["hidden"] if x != client_id]
    if client_id not in st["added"]:
        st["added"].append(client_id)
    save_ui_state(con, st)
    return {"id": spec["id"], "name": spec["name"]}


def set_client_enabled(
    client_id: str,
    enabled: bool,
    *,
    home: Path | None = None,
    run_script: Path | None = None,
) -> dict[str, Any]:
    spec = next((s for s in AI_CLIENT_CATALOG if s["id"] == client_id), None)
    if spec is None:
        raise ValueError(f"Không tìm thấy ứng dụng AI: {client_id}")

    home_p = Path(home) if home is not None else Path.home()
    cfg_path = home_p / spec["rel_config"]
    script = run_script or DEFAULT_RUN_SCRIPT
    if script is None:
        raise ValueError("MCP memory server script is not available in S Core Lite")
    cmd = str(script.resolve())

    if spec["format"] == "json":
        if cfg_path.is_file():
            raw = cfg_path.read_text(encoding="utf-8")
            data = json.loads(raw) if raw.strip() else {}
            if not isinstance(data, dict):
                raise ValueError(f"Tệp cấu hình không đúng dạng JSON object: ~/{spec['rel_config']}")
        else:
            if not enabled:
                return {"id": spec["id"], "name": spec["name"], "configured": False}
            data = {}
        servers = data.setdefault("mcpServers", {})
        if not isinstance(servers, dict):
            raise ValueError(f"Mục mcpServers không hợp lệ trong ~/{spec['rel_config']}")
        if enabled:
            servers[SERVER_KEY] = {"command": cmd, "env": {"S_CORE_AI_NAME": spec["ai_name"]}}
        else:
            servers.pop(SERVER_KEY, None)
        new_txt = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        json.loads(new_txt)  # kiểm chứng cú pháp trước khi ghi
        _write_atomic(cfg_path, new_txt)
        return {"id": spec["id"], "name": spec["name"], "configured": bool(enabled)}

    if spec["format"] == "toml":
        raw = cfg_path.read_text(encoding="utf-8") if cfg_path.is_file() else ""
        cleaned = _remove_toml_section(raw, SERVER_KEY)
        if enabled:
            block = (
                f"\n[mcp_servers.{SERVER_KEY}]\n"
                f'command = "{cmd}"\n\n'
                f"[mcp_servers.{SERVER_KEY}.env]\n"
                f'S_CORE_AI_NAME = "{spec["ai_name"]}"\n'
            )
            new_txt = (cleaned.rstrip() + "\n" + block) if cleaned.strip() else block.lstrip()
        else:
            new_txt = cleaned
        if tomllib is not None and new_txt.strip():
            tomllib.loads(new_txt)  # kiểm chứng cú pháp TOML trước khi ghi
        _write_atomic(cfg_path, new_txt)
        return {"id": spec["id"], "name": spec["name"], "configured": bool(enabled)}

    raise ValueError(f"Định dạng cấu hình không được hỗ trợ: {spec['format']}")
