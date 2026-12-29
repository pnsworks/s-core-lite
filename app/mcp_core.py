"""Kết nối MCP của S Core: cấu hình stdio, phiên stdio, máy khách HTTP, Keychain Bearer, tự kết nối lại (tách từ server.py)."""
from pathlib import Path
from urllib.request import Request, urlopen
import json, sqlite3, uuid, shutil, os, sys, base64, io, zipfile, re, hashlib, stat, tempfile, subprocess, threading, select, time, atexit, queue, shlex
from urllib.parse import urlsplit
from thong_bao import cau, doan, van

S = None   # module server, gắn bằng bind() để đọc đường dẫn và hàm dùng chung đúng lúc chạy (kể cả khi bài thử ghi đè)


def bind(server_module):
    global S
    S = server_module


        # Keep rollback leftovers if rollback did not finish; they are a manual recovery source.


MCP_SESSIONS = {}


MCP_REQUEST_ID = 0


MCP_STDIO_TIMEOUT = 15


MCP_STDIO_MAX_ARGS = 100


MCP_STDIO_MAX_ARG_LENGTH = 4000


# Manual stop/disconnect suppresses retries only for this backend runtime.
MCP_MANUAL_SUPPRESS = set()


MCP_MANUAL_SUPPRESS_LOCK = threading.Lock()


MCP_RECONNECT_MIN_SECONDS = 15


MCP_RECONNECT_MAX_SECONDS = 300


MCP_MASK = "********"


MCP_SECRET_KEY_RE = re.compile(
    r"(authorization|cookie|token|secret|password|passwd|pwd|api[_-]?key|access[_-]?key|private[_-]?key|client[_-]?secret|bearer|credential|x-auth)",
    re.IGNORECASE,
)


MCP_FORBIDDEN_HTTP_HEADERS = frozenset({"host", "content-length", "transfer-encoding", "connection", "content-type", "accept"})


MCP_TEMPLATE_PLACEHOLDER_RE = re.compile(
    r"(DAN_TOKEN|DAN_LONG_LIVED|DIA_CHI_IP_HOAC_TEN_MIEN|DUONG_DAN_FILE_HOAC_THAM_SO|LENH_CHAY|"
    r"YOUR_TOKEN|YOUR_API_KEY|YOUR_SECRET|YOUR_HOST|YOUR_URL|YOUR_ENDPOINT|YOUR_COMMAND|"
    r"REPLACE_ME|CHANGE_ME|CHANGEME|/path/to/|/duong/dan/toi|"
    r"<(?:token|api[_-]?key|secret|host|port|url|endpoint|command|arg|your_[^>\s]+)>)",
    re.IGNORECASE,
)

MCP_TEMPLATE_NAMES = frozenset({
    "tên mcp server",
    "ten mcp server",
    "your-mcp-server",
    "your_mcp_server",
    "<ten-mcp>",
    "<server-name>",
})


def is_mcp_secret_key(key):
    return bool(isinstance(key, str) and MCP_SECRET_KEY_RE.search(key.strip()))


def is_mcp_unfilled_placeholder(val):
    if not isinstance(val, str):
        return False
    s = val.strip()
    if not s:
        return False
    if MCP_TEMPLATE_PLACEHOLDER_RE.search(s):
        return True
    if re.search(r":PORT(?:/|$|\?)", s, re.IGNORECASE):
        return True
    return False


def is_mcp_template_name(name):
    if not isinstance(name, str):
        return False
    low = name.strip().casefold()
    if low in MCP_TEMPLATE_NAMES:
        return True
    return bool(MCP_TEMPLATE_PLACEHOLDER_RE.search(name))


def is_mcp_placeholder_secret(val):
    if not isinstance(val, str):
        return False
    s = val.strip()
    return (not s) or (MCP_MASK in s) or is_mcp_unfilled_placeholder(s)


def sanitize_mcp_config_for_api(config):
    """Mask any secret values in headers/env before returning Tool config over API."""
    if not isinstance(config, dict):
        return {}
    out = dict(config)
    if isinstance(out.get("headers"), dict):
        masked_h = {}
        for k, v in out["headers"].items():
            ks = str(k)
            if is_mcp_secret_key(ks):
                masked_h[ks] = ("Bearer " + MCP_MASK) if ks.lower() == "authorization" else MCP_MASK
            else:
                masked_h[ks] = v
        out["headers"] = masked_h
    if isinstance(out.get("env"), dict):
        masked_e = {}
        for k, v in out["env"].items():
            ks = str(k)
            masked_e[ks] = MCP_MASK if is_mcp_secret_key(ks) else v
        out["env"] = masked_e
    return out


def strip_mcp_secrets_from_config(config):
    """Strip any secret header/env values so SQLite never stores plaintext secrets."""
    if not isinstance(config, dict):
        return {}, None, {}, {}
    out = dict(config)
    bearer = None
    sec_headers = {}
    sec_env = {}
    sec_h_keys = list(out.get("secret_header_keys") or []) if isinstance(out.get("secret_header_keys"), list) else []
    sec_e_keys = list(out.get("secret_env_keys") or []) if isinstance(out.get("secret_env_keys"), list) else []

    if isinstance(out.get("headers"), dict):
        clean_h = {}
        for k, v in out["headers"].items():
            ks = str(k).strip()
            vs = str(v) if v is not None else ""
            if not ks:
                continue
            if ks.lower() == "authorization":
                m = re.match(r"^Bearer\s+(.+)$", vs.strip(), re.IGNORECASE)
                if m:
                    tok = m.group(1).strip().strip("\"'").strip()
                    if not is_mcp_placeholder_secret(tok):
                        bearer = tok
                elif not is_mcp_placeholder_secret(vs):
                    sec_headers[ks] = vs.strip()
                    if ks not in sec_h_keys:
                        sec_h_keys.append(ks)
            elif is_mcp_secret_key(ks):
                if not is_mcp_placeholder_secret(vs):
                    sec_headers[ks] = vs.strip()
                if ks not in sec_h_keys:
                    sec_h_keys.append(ks)
            else:
                clean_h[ks] = vs
        if clean_h:
            out["headers"] = clean_h
        else:
            out.pop("headers", None)

    if isinstance(out.get("env"), dict):
        clean_e = {}
        for k, v in out["env"].items():
            ks = str(k).strip()
            vs = str(v) if v is not None else ""
            if not ks:
                continue
            if is_mcp_secret_key(ks):
                if not is_mcp_placeholder_secret(vs):
                    sec_env[ks] = vs
                if ks not in sec_e_keys:
                    sec_e_keys.append(ks)
            else:
                clean_e[ks] = vs
        out["env"] = clean_e

    if sec_h_keys:
        out["secret_header_keys"] = sorted(set(str(x) for x in sec_h_keys if x))
    else:
        out.pop("secret_header_keys", None)
    if sec_e_keys:
        out["secret_env_keys"] = sorted(set(str(x) for x in sec_e_keys if x))
    else:
        out.pop("secret_env_keys", None)
    return out, bearer, sec_headers, sec_env


def mcp_extra_secrets(item_id):
    """Load secret HTTP headers and secret stdio env vars from macOS Keychain."""
    try:
        raw = keychain_secret("get", f"{item_id}:secrets")
    except Exception:
        return {"headers": {}, "env": {}}
    if not raw:
        return {"headers": {}, "env": {}}
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return {"headers": {}, "env": {}}
        hdrs = parsed.get("headers") if isinstance(parsed.get("headers"), dict) else {}
        env = parsed.get("env") if isinstance(parsed.get("env"), dict) else {}
        return {
            "headers": {str(k): str(v) for k, v in hdrs.items() if k and v is not None},
            "env": {str(k): str(v) for k, v in env.items() if k and v is not None},
        }
    except Exception:
        return {"headers": {}, "env": {}}


def save_mcp_extra_secrets(item_id, headers_map, env_map):
    """Persist secret HTTP headers and stdio env vars in macOS Keychain (never SQLite)."""
    hdrs = {str(k): str(v) for k, v in (headers_map or {}).items() if k and v is not None and str(v) != ""}
    env = {str(k): str(v) for k, v in (env_map or {}).items() if k and v is not None and str(v) != ""}
    slot = f"{item_id}:secrets"
    if not hdrs and not env:
        try:
            keychain_secret("delete", slot)
        except Exception:
            pass
        return True
    payload = json.dumps({"headers": hdrs, "env": env}, ensure_ascii=False, separators=(",", ":"))
    return keychain_secret("set", slot, payload)


def delete_mcp_all_secrets(item_id):
    """Xóa toàn bộ bí mật của MCP Server trong Keychain (Bearer token + secret headers/env)."""
    kc_fn = getattr(S, "keychain_secret", None) or keychain_secret
    for slot in (item_id, f"{item_id}:secrets"):
        try:
            kc_fn("delete", slot)
        except Exception:
            pass


def mcp_http_headers(item_id, config):
    """Merge non-secret HTTP headers from config with secret headers from Keychain."""
    merged = {}
    has_bearer = bool(isinstance(config, dict) and config.get("has_bearer_token"))
    if isinstance(config, dict) and isinstance(config.get("headers"), dict):
        for k, v in config["headers"].items():
            ks = str(k).strip()
            if ks and not is_mcp_secret_key(ks) and v is not None:
                merged[ks] = str(v)
    extra = mcp_extra_secrets(item_id).get("headers", {})
    for k, v in extra.items():
        ks = str(k).strip()
        if not ks or v is None:
            continue
        if has_bearer and ks.lower() == "authorization":
            continue
        merged[ks] = str(v)
    return merged


def resolve_command_path(cmd):
    if not isinstance(cmd, str) or not cmd:
        return cmd
    if os.path.isabs(cmd):
        return cmd
    extra_paths = [
        "/opt/homebrew/bin",
        "/opt/homebrew/sbin",
        "/usr/local/bin",
        os.path.expanduser("~/.npm-global/bin"),
        os.path.expanduser("~/.local/bin"),
        os.path.expanduser("~/.cargo/bin"),
    ]
    current_path = os.environ.get("PATH", "")
    full_path = os.pathsep.join([p for p in extra_paths if os.path.isdir(p)] + [current_path])
    resolved = shutil.which(cmd, path=full_path)
    return resolved or cmd


def mcp_config_signature(config):
    protocol = config.get("protocol", "mcp")
    if protocol == "stdio":
        relevant = {
            "protocol": protocol,
            "command": config.get("command"),
            "args": config.get("args", []),
            "env": config.get("env", {}),
            "secret_env_keys": config.get("secret_env_keys", []),
        }
    else:
        relevant = {
            "protocol": protocol,
            "endpoint": config.get("endpoint"),
            "headers": config.get("headers", {}),
            "secret_header_keys": config.get("secret_header_keys", []),
            "has_bearer_token": bool(config.get("has_bearer_token")),
        }
    return hashlib.sha256(json.dumps(relevant,sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest()


def validate_stdio_config(config):
    command = config.get("command")
    args = config.get("args", [])
    if not isinstance(command,str) or not command or len(command)>1000:
        raise ValueError(cau("mcp_core.mcp_stdio_can_command_dang_chuoi_hop"))
    command = resolve_command_path(command)
    executable = Path(command)
    if not executable.is_file() or not os.access(str(executable),os.X_OK):
        raise ValueError(doan("mcp_core.khong_tim_thay_command_mcp_stdio_hoac") + str(command))
    if not isinstance(args,list) or len(args)>MCP_STDIO_MAX_ARGS or any(not isinstance(x,str) or len(x)>MCP_STDIO_MAX_ARG_LENGTH for x in args):
        raise ValueError(cau("mcp_core.mcp_stdio_args_phai_la_mang_chuoi"))
    return command,args


def _stdio_stdout_reader(session):
    stream = session["process"].stdout
    responses = session["response_queue"]
    try:
        for line in iter(stream.readline, ""):
            if not line.strip():
                continue
            try:
                message=json.loads(line)
                if not isinstance(message,dict):
                    raise ValueError("JSON-RPC message is not an object")
                responses.put(message)
            except Exception:
                responses.put({"_stdio_error":van("mcp_core.mcp_stdio_stdout_chua_du_lieu")})
    finally:
        responses.put({"_stdio_error":van("mcp_core.mcp_stdio_da_dong_stdout_tien")})


def _stdio_stderr_reader(session):
    # Drain stderr separately so a verbose MCP server cannot block on a full pipe.
    try:
        for line in iter(session["process"].stderr.readline, ""):
            session["stderr_tail"].append(line.rstrip()[:1000])
            del session["stderr_tail"][:-30]
    except Exception:
        pass


def mcp_stdio_write(session, method, params=None, notification=False, timeout=MCP_STDIO_TIMEOUT):
    global MCP_REQUEST_ID
    proc=session.get("process")
    if not proc or proc.poll() is not None:
        raise RuntimeError("MCP stdio process has exited; reconnect the Tool.")
    with session["rpc_lock"]:
        rpc={"jsonrpc":"2.0","method":method}
        if not notification:
            MCP_REQUEST_ID += 1
            rpc["id"]=MCP_REQUEST_ID
        if params is not None:
            rpc["params"]=params
        try:
            proc.stdin.write(json.dumps(rpc,ensure_ascii=False,separators=(",",":"))+"\n")
            proc.stdin.flush()
        except Exception as exc:
            raise RuntimeError("Cannot write to MCP stdio process.") from exc
        if notification:
            return None
        deadline=time.monotonic()+max(0.1,min(float(timeout),60.0))
        request_id=rpc["id"]
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0:
                raise TimeoutError("MCP stdio request timed out after "+str(timeout)+" seconds")
            try:
                message=session["response_queue"].get(timeout=remaining)
            except __import__("queue").Empty:
                raise TimeoutError("MCP stdio request timed out after "+str(timeout)+" seconds")
            if message.get("_stdio_error"):
                raise RuntimeError(message["_stdio_error"])
            # Ignore server notifications and responses to other request IDs.
            if message.get("id") != request_id:
                continue
            if message.get("jsonrpc") != "2.0":
                raise RuntimeError("MCP stdio returned an invalid JSON-RPC envelope.")
            if isinstance(message.get("error"),dict):
                err=message["error"]
                raise RuntimeError("MCP JSON-RPC error: "+str(err.get("message","unknown error"))[:300])
            if "result" not in message:
                raise RuntimeError("MCP stdio response did not contain a result.")
            return message["result"]


def start_mcp_stdio(item_id, row, config):
    command,args=validate_stdio_config(config)
    proc_env=dict(os.environ)
    extra_paths = ["/opt/homebrew/bin","/opt/homebrew/sbin","/usr/local/bin",os.path.expanduser("~/.npm-global/bin"),os.path.expanduser("~/.local/bin"),os.path.expanduser("~/.cargo/bin")]
    cur_p = proc_env.get("PATH","")
    proc_env["PATH"] = os.pathsep.join([p for p in extra_paths if os.path.isdir(p)] + [cur_p])
    if isinstance(config.get("env"),dict):
        proc_env.update({str(k):str(v) for k,v in config["env"].items() if not is_mcp_secret_key(str(k))})
    secret_env = mcp_extra_secrets(item_id).get("env", {})
    if secret_env:
        proc_env.update({str(k):str(v) for k,v in secret_env.items()})
    proc=subprocess.Popen([command,*args],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          text=True,encoding="utf-8",errors="replace",bufsize=1,cwd=str(S.ROOT),shell=False,env=proc_env)
    session={"process":proc,"response_queue":__import__("queue").Queue(),"rpc_lock":threading.Lock(),
             "stderr_tail":[],"session_id":None,"protocol_version":"2025-03-26","mode":"stdio",
             "endpoint":None,"config_protocol":"stdio","config_signature":mcp_config_signature(config),
             "server_info":{},"capabilities":{},"tools":[]}
    threading.Thread(target=_stdio_stdout_reader,args=(session,),daemon=True,name="mcp-stdio-out-"+item_id[:8]).start()
    threading.Thread(target=_stdio_stderr_reader,args=(session,),daemon=True,name="mcp-stdio-err-"+item_id[:8]).start()
    try:
        init=mcp_stdio_write(session,"initialize",{"protocolVersion":"2025-03-26","capabilities":{},
            "clientInfo":{"name":"s-core-lite","version":"1.0"}})
        if not isinstance(init,dict) or not isinstance(init.get("protocolVersion"),str):
            raise RuntimeError("MCP stdio initialize returned an invalid result.")
        session["protocol_version"]=init["protocolVersion"]
        session["server_info"]=init.get("serverInfo",{}) if isinstance(init.get("serverInfo",{}),dict) else {}
        session["capabilities"]=init.get("capabilities",{}) if isinstance(init.get("capabilities",{}),dict) else {}
        mcp_stdio_write(session,"notifications/initialized",notification=True)
        listed=mcp_stdio_write(session,"tools/list",{})
        tools_list=listed.get("tools",[]) if isinstance(listed,dict) else None
        if not isinstance(tools_list,list) or len(tools_list)>500:
            raise RuntimeError("MCP stdio tools/list is invalid or exceeds 500 tools.")
        safe=[]
        for item in tools_list:
            if not isinstance(item,dict) or not isinstance(item.get("name"),str) or not item["name"]:
                raise RuntimeError("MCP stdio returned invalid tool metadata.")
            safe.append({"name":item["name"][:200],"title":str(item.get("title",""))[:200],
                         "description":str(item.get("description",""))[:4000],
                         "inputSchema":item.get("inputSchema",{"type":"object","properties":{}})})
        session["tools"]=safe
        MCP_SESSIONS[item_id]=session
        with S.connect() as con:
            S.log(con,"mcp_connected",item_id,row["name"],"MCP stdio; protocol="+session["protocol_version"]+"; tools="+str(len(safe)))
        return {"ok":True,"server":row["name"],"server_info":session["server_info"],
                "protocol_version":session["protocol_version"],"transport_mode":"stdio","count":len(safe),"tools":safe}
    except Exception:
        try:
            proc.terminate(); proc.wait(timeout=2)
        except Exception:
            try: proc.kill()
            except Exception: pass
        raise


def close_mcp_session(item_id):
    session=MCP_SESSIONS.pop(item_id,None)
    if not session: return
    proc=session.get("process")
    if proc and proc.poll() is None:
        try: proc.terminate()
        except Exception: pass
        try: proc.wait(timeout=2)
        except Exception:
            try: proc.kill()
            except Exception: pass
            try: proc.wait(timeout=2)
            except Exception: pass
    if proc:
        for stream_name in ("stdin","stdout","stderr"):
            try:
                stream=getattr(proc,stream_name,None)
                if stream: stream.close()
            except Exception: pass


def close_all_mcp_sessions():
    for item_id in list(MCP_SESSIONS):
        close_mcp_session(item_id)


KEYCHAIN_SERVICE = "s-core.MCP.BearerToken"


def keychain_secret(operation, item_id, secret=None):
    """Read/write MCP bearer credentials through macOS Keychain; never persist them in Workspace data."""
    if not isinstance(item_id, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,200}", item_id):
        raise ValueError(cau("mcp_core.tool_id_khong_hop_le_cho_keychain"))
    if not S.KEYCHAIN_HELPER.is_file() or not Path("/usr/bin/swift").is_file():
        raise RuntimeError(cau("mcp_core.khong_tim_thay_swift_keychain_helper_khong"))
    if operation == "set" and (not isinstance(secret, str) or not secret or len(secret) > 8192 or "\r" in secret or "\n" in secret):
        raise ValueError(cau("mcp_core.bearer_token_phai_co_1_8192_ky"))
    try:
        result = subprocess.run(["/usr/bin/swift", str(S.KEYCHAIN_HELPER), operation, item_id],
            input=(secret if operation == "set" else ""), text=True, capture_output=True, timeout=20, check=False)
    except Exception:
        raise RuntimeError(cau("mcp_core.khong_the_truy_cap_macos_keychain")) from None
    if result.returncode != 0:
        if operation == "get" and result.returncode == 4:
            return None
        raise RuntimeError(cau("mcp_core.thao_tac_macos_keychain_that_bai"))
    return result.stdout.rstrip("\n") if operation == "get" else True


def mcp_bearer_token(item_id):
    return keychain_secret("get", item_id)


def mcp_http_request(endpoint, method, params=None, session_id=None, protocol_version=None, notification=False, modern=False, bearer_token=None, extra_headers=None):
    """Minimal Streamable HTTP MCP client. Does not follow redirects or execute local commands."""
    global MCP_REQUEST_ID
    if not isinstance(endpoint, str) or len(endpoint) > 2000:
        raise ValueError("MCP endpoint is missing or too long")
    parts = urlsplit(endpoint)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        raise ValueError("MCP endpoint must be an http(s) URL without embedded credentials")
    if parts.fragment:
        raise ValueError("MCP endpoint must not contain a URL fragment")
    MCP_REQUEST_ID += 1
    rpc = {"jsonrpc":"2.0","method":method}
    if not notification:
        rpc["id"] = MCP_REQUEST_ID
    request_params = dict(params) if isinstance(params,dict) else params
    if modern:
        if notification:
            raise ValueError("Modern MCP Streamable HTTP does not use the legacy initialized notification")
        request_params = request_params or {}
        request_params["_meta"] = {
            "io.modelcontextprotocol/protocolVersion":"2026-07-28",
            "io.modelcontextprotocol/clientInfo":{"name":"s-core-lite","version":"1.0"},
            "io.modelcontextprotocol/clientCapabilities":{},
        }
    if request_params is not None:
        rpc["params"] = request_params
    headers = {
        "Content-Type":"application/json",
        "Accept":"application/json, text/event-stream",
        "User-Agent":"s-core-local/1.0",
    }
    if isinstance(extra_headers, dict):
        for hk, hv in extra_headers.items():
            hks = str(hk).strip()
            hvs = str(hv) if hv is not None else ""
            if not hks or hks.lower() in MCP_FORBIDDEN_HTTP_HEADERS:
                continue
            if "\r" in hks or "\n" in hks or "\r" in hvs or "\n" in hvs:
                raise ValueError("HTTP header không hợp lệ (chứa ký tự xuống dòng)")
            headers[hks] = hvs
    if bearer_token is not None:
        if not isinstance(bearer_token, str) or not bearer_token or len(bearer_token) > 8192 or "\r" in bearer_token or "\n" in bearer_token:
            raise ValueError(cau("mcp_core.mcp_bearer_token_khong_hop_le"))
        for existing_k in [k for k in headers if k.lower() == "authorization"]:
            headers.pop(existing_k, None)
        headers["Authorization"] = "Bearer " + bearer_token
    if modern:
        headers["MCP-Protocol-Version"] = "2026-07-28"
        headers["Mcp-Method"] = method
        if method == "tools/call":
            tool_name = str((params or {}).get("name",""))
            if not tool_name or not tool_name.isascii():
                raise ValueError("MCP tool call requires a non-empty ASCII tool name for HTTP metadata")
            headers["Mcp-Name"] = tool_name
    else:
        if session_id:
            headers["MCP-Session-Id"] = session_id
        if protocol_version:
            headers["MCP-Protocol-Version"] = protocol_version
    request = Request(endpoint, data=json.dumps(rpc).encode("utf-8"), headers=headers, method="POST")
    class NoRedirect(__import__("urllib.request", fromlist=["HTTPRedirectHandler"]).HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = __import__("urllib.request", fromlist=["build_opener"]).build_opener(NoRedirect)
    try:
        response = opener.open(request, timeout=15)
    except Exception as exc:
        status = getattr(exc, "code", None)
        if notification and status in (200, 202, 204):
            return None, session_id, protocol_version, status
        marker = ""
        detail = type(exc).__name__
        if status:
            try:
                error_body = json.loads(exc.read(4096).decode("utf-8"))
                rpc_error = error_body.get("error", {}) if isinstance(error_body, dict) else {}
                message = str(rpc_error.get("message", ""))[:200]
                code = rpc_error.get("code")
                if code == -32601:
                    marker = "MCP_METHOD_NOT_FOUND"
                if any(token in message.lower() for token in ("unsupportedprotocolversion", "unsupported protocol version", "headermismatch", "header mismatch")):
                    marker = "MCP_MODERN_PROTOCOL_ERROR"
                detail = (marker + ": " if marker else "") + message if message else detail
            except Exception:
                pass
            raise RuntimeError("MCP_HTTP_" + str(status) + ": " + detail)
        raise RuntimeError("MCP request failed (" + type(exc).__name__ + "); endpoint response unavailable")
    with response:
        status = response.status
        new_session = response.headers.get("Mcp-Session-Id") or session_id
        new_protocol = response.headers.get("MCP-Protocol-Version") or protocol_version
        content_type = response.headers.get("Content-Type", "").lower()
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise RuntimeError("MCP response exceeds 2 MB")
    if notification:
        if status not in (200, 202, 204):
            raise RuntimeError(f"MCP notification returned HTTP {status}")
        return None, new_session, new_protocol, status
    try:
        if "text/event-stream" in content_type:
            messages=[]
            for line in raw.decode("utf-8",errors="replace").splitlines():
                if line.startswith("data:"):
                    payload=line[5:].strip()
                    if payload and payload != "[DONE]":
                        try: messages.append(json.loads(payload))
                        except json.JSONDecodeError: pass
            result = next((x for x in reversed(messages) if x.get("id") == rpc["id"]), messages[-1] if messages else None)
        else:
            result=json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("MCP server returned an invalid JSON/SSE response: " + str(exc)[:150])
    if not isinstance(result,dict):
        raise RuntimeError(f"MCP server returned HTTP {status} without a JSON-RPC response")
    if result.get("error"):
        err=result["error"]
        message=str(err.get("message","unknown error"))[:300]
        if err.get("code") == -32601:
            raise RuntimeError("MCP_METHOD_NOT_FOUND: " + message)
        if any(token in message.lower() for token in ("unsupportedprotocolversion", "unsupported protocol version", "headermismatch", "header mismatch")):
            raise RuntimeError("MCP_MODERN_PROTOCOL_ERROR: " + message)
        raise RuntimeError("MCP JSON-RPC error: " + message)
    if result.get("id") != rpc["id"] or "result" not in result:
        raise RuntimeError("MCP server response did not match the JSON-RPC request")
    return result["result"], new_session, new_protocol, status


def mcp_tool_config(item_id):
    with S.connect() as con:
        row=con.execute("SELECT * FROM items WHERE id=? AND type='Tool'",(item_id,)).fetchone()
        if not row:
            raise LookupError(cau("mcp_core.khong_tim_thay_ban_ghi_tool"))
        if row["status"] != "active":
            raise PermissionError(cau("mcp_core.chi_tool_dang_hoat_dong_moi_duoc"))
        if not row["enabled"]:
            raise PermissionError(cau("mcp_core.tool_dang_tat_hay_bat_tool_truoc"))
        try:
            config=json.loads(row["config_json"] or "{}")
        except json.JSONDecodeError:
            raise ValueError(cau("mcp_core.cau_hinh_tool_khong_phai_json_hop"))
        protocol=config.get("protocol")
        if protocol not in ("mcp", "streamable-http", "stdio"):
            raise ValueError(cau("mcp_core.chon_protocol_mcp_streamable_http_voi_endpoint"))
        if protocol == "stdio":
            validate_stdio_config(config)
        return row, config


def _auto_connect_one_mcp(item_id, port, max_attempts=4):
    """Reconnect one MCP without invoking tools; manual stops suppress retries."""
    payload = json.dumps({"confirm": True}).encode("utf-8")
    endpoint = f"http://127.0.0.1:{port}/api/tools/{item_id}/mcp/connect"
    max_attempts = max(1, min(int(max_attempts), 4))
    for attempt in range(max_attempts):
        with MCP_MANUAL_SUPPRESS_LOCK:
            if item_id in MCP_MANUAL_SUPPRESS:
                return False
        try:
            request = Request(endpoint, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
            if result.get("ok") is True:
                print(f"MCP auto-connect: connected item={item_id} tools={result.get('count', 0)}")
                return True
            raise RuntimeError(str(result.get("error", "MCP connection failed"))[:200])
        except Exception as exc:
            if attempt == max_attempts - 1:
                print(f"MCP auto-connect: failed item={item_id} after {max_attempts} attempt(s) ({type(exc).__name__})")
                return False
            time.sleep((2, 4, 8)[attempt])
    return False


def _watch_one_mcp(item_id, port):
    """Probe a connected MCP and recover unexpected failures with bounded exponential backoff."""
    failures = 0
    time.sleep(30)  # avoid racing the startup connect sequence
    while True:
        with MCP_MANUAL_SUPPRESS_LOCK:
            suppressed = item_id in MCP_MANUAL_SUPPRESS
        if suppressed:
            time.sleep(5)
            continue
        try:
            with S.connect() as con:
                row = con.execute(
                    "SELECT config_json FROM items WHERE id=? AND type='Tool' AND status='active' AND enabled=1",
                    (item_id,),
                ).fetchone()
            if not row:
                time.sleep(30)
                continue
            config = json.loads(row["config_json"] or "{}")
            protocol = config.get("protocol")
            if protocol not in ("mcp", "streamable-http", "stdio"):
                time.sleep(30)
                continue
            session = MCP_SESSIONS.get(item_id)
            if session:
                try:
                    probe = Request(f"http://127.0.0.1:{port}/api/tools/{item_id}/mcp/tools", method="GET")
                    with urlopen(probe, timeout=20) as response:
                        payload = json.loads(response.read().decode("utf-8"))
                    if payload.get("ok") is True:
                        failures = 0
                        time.sleep(30)
                        continue
                except Exception:
                    pass
                close_mcp_session(item_id)
            delay = min(MCP_RECONNECT_MAX_SECONDS, MCP_RECONNECT_MIN_SECONDS * (2 ** min(failures, 5)))
            time.sleep(delay)
            with MCP_MANUAL_SUPPRESS_LOCK:
                if item_id in MCP_MANUAL_SUPPRESS:
                    continue
            if _auto_connect_one_mcp(item_id, port, max_attempts=1):
                failures = 0
            else:
                failures = min(failures + 1, 5)
        except Exception as exc:
            print(f"MCP reconnect watcher: item={item_id} error={type(exc).__name__}")
            failures = min(failures + 1, 5)
        time.sleep(5)


def start_mcp_auto_connect(port):
    """Restore every active MCP Tool at startup and supervise unexpected disconnects."""
    def discover_and_connect():
        # A backend restart clears temporary manual stops and restores configured Tools.
        time.sleep(1)
        with MCP_MANUAL_SUPPRESS_LOCK:
            MCP_MANUAL_SUPPRESS.clear()
        try:
            with S.connect() as con:
                rows = con.execute(
                    "SELECT id, config_json FROM items WHERE type='Tool' AND status='active' AND enabled=1 ORDER BY created_at"
                ).fetchall()
            for row in rows:
                # HTTP MCPs can be initialized safely; auto-start stdio only for the
                # two explicitly read-only integrations, never arbitrary user commands.
                try:
                    config = json.loads(row["config_json"] or "{}")
                except (TypeError, json.JSONDecodeError):
                    continue
                protocol = config.get("protocol")
                if protocol in ("mcp", "streamable-http"):
                    if not isinstance(config.get("endpoint"), str) or not config["endpoint"].startswith(("http://", "https://")):
                        continue
                elif protocol == "stdio":
                    continue
                else:
                    continue
                threading.Thread(
                    target=_auto_connect_one_mcp,
                    args=(row["id"], port),
                    daemon=True,
                    name="mcp-auto-connect-" + row["id"][:8],
                ).start()
                threading.Thread(
                    target=_watch_one_mcp,
                    args=(row["id"], port),
                    daemon=True,
                    name="mcp-watch-" + row["id"][:8],
                ).start()
        except Exception as exc:
            print(f"MCP auto-connect: unable to load enabled Tools ({type(exc).__name__})")

    threading.Thread(target=discover_and_connect, daemon=True, name="mcp-auto-connect-discovery").start()


def _validate_http_endpoint(ep):
    if not isinstance(ep, str) or not ep.strip() or len(ep.strip()) > 2000:
        raise ValueError("MCP HTTP cần trường url/endpoint hợp lệ (tối đa 2000 ký tự)")
    ep = ep.strip()
    if is_mcp_unfilled_placeholder(ep):
        raise ValueError("URL MCP còn chứa giá trị mẫu bắt buộc chưa điền")
    parts = urlsplit(ep)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("URL MCP phải bắt đầu bằng http:// hoặc https:// và có tên máy chủ")
    if parts.username or parts.password:
        raise ValueError("URL MCP không được chứa tên đăng nhập hoặc mật khẩu trực tiếp")
    if parts.fragment:
        raise ValueError("URL MCP không được chứa phần #fragment")
    return ep


def parse_and_validate_mcp_json(raw_payload, existing_rows, edit_row=None):
    """Parse & validate toàn bộ cấu hình MCP JSON trước khi lưu (dùng chung cho nhập tệp và nhập tay)."""
    if isinstance(raw_payload, str):
        raw_str = raw_payload.strip()
        if not raw_str:
            raise ValueError("Chưa có nội dung JSON cấu hình MCP")
        try:
            parsed = json.loads(raw_str)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Lỗi cú pháp JSON: {exc.msg} (dòng {exc.lineno}, cột {exc.colno})")
    elif isinstance(raw_payload, dict):
        parsed = raw_payload
    else:
        raise ValueError("Dữ liệu cấu hình MCP phải là đối tượng JSON")

    if not isinstance(parsed, dict):
        raise ValueError("JSON gốc phải là đối tượng (object)")

    if isinstance(parsed.get("mcpServers"), dict):
        servers_obj = parsed["mcpServers"]
    elif isinstance(parsed.get("servers"), dict):
        servers_obj = parsed["servers"]
    elif any(k in parsed for k in ("command", "url", "endpoint")):
        fallback_name = (edit_row["name"] if edit_row else None) or str(parsed.get("name") or "mcp-server").strip()
        servers_obj = {fallback_name: parsed}
    else:
        servers_obj = parsed

    if not isinstance(servers_obj, dict) or not servers_obj:
        raise ValueError("JSON chưa có cấu hình MCP Server nào")

    entries = list(servers_obj.items())
    if edit_row is not None and len(entries) != 1:
        raise ValueError("Khi sửa cấu hình chỉ được chứa đúng 1 MCP Server trong JSON")

    existing_names = {}
    for r in existing_rows:
        if edit_row is not None and r["id"] == edit_row["id"]:
            continue
        existing_names[str(r["name"] or "").strip().casefold()] = r["name"]

    seen_in_payload = set()
    prepared = []

    old_cfg = {}
    if edit_row is not None:
        try:
            old_cfg = json.loads(edit_row["config_json"] or "{}") or {}
        except Exception:
            old_cfg = {}

    for raw_name, s_cfg in entries:
        name = str(raw_name or "").strip()
        if not name or len(name) > 120:
            raise ValueError("Tên MCP Server bắt buộc và tối đa 120 ký tự")
        if is_mcp_template_name(name):
            raise ValueError(f"Tên MCP Server '{name}' còn là giá trị mẫu, hãy đặt tên thật")
        low_name = name.casefold()
        if low_name in seen_in_payload:
            raise ValueError(f"Tên MCP Server bị trùng trong cùng JSON: {name}")
        seen_in_payload.add(low_name)
        if low_name in existing_names:
            raise ValueError(f"MCP Server đã tồn tại: {existing_names[low_name]} (không cho nhập trùng)")
        if not isinstance(s_cfg, dict):
            raise ValueError(f"Cấu hình của MCP '{name}' phải là đối tượng JSON")

        if "disabled" in s_cfg and not isinstance(s_cfg["disabled"], bool):
            raise ValueError(f"Trường 'disabled' của MCP '{name}' phải là true hoặc false")
        if "disabled" in s_cfg:
            enabled = 0 if s_cfg["disabled"] else 1
        elif edit_row is not None:
            enabled = 1 if edit_row["enabled"] else 0
        else:
            enabled = 1

        if "description" in s_cfg:
            if s_cfg["description"] is not None and not isinstance(s_cfg["description"], str):
                raise ValueError(f"Mô tả của MCP '{name}' phải là chuỗi")
            desc_val = str(s_cfg["description"] or "").strip()
            if len(desc_val) > 4000:
                raise ValueError(f"Mô tả của MCP '{name}' vượt quá 4000 ký tự")
            description = desc_val or (edit_row["description"] if edit_row else f"{name} (MCP)")
        else:
            description = (edit_row["description"] if edit_row and edit_row["description"] else f"{name} (MCP)")

        is_stdio = "command" in s_cfg and s_cfg.get("command") is not None
        has_http = ("url" in s_cfg and s_cfg.get("url") is not None) or ("endpoint" in s_cfg and s_cfg.get("endpoint") is not None)
        proto_decl = str(s_cfg.get("protocol") or "").strip().lower()
        if is_stdio and has_http:
            raise ValueError(f"MCP '{name}' không được khai báo đồng thời cả stdio ('command') và HTTP ('url'/'endpoint')")
        if proto_decl == "stdio" and has_http:
            raise ValueError(f"MCP '{name}' khai báo protocol 'stdio' nhưng lại có 'url'/'endpoint' HTTP")
        if proto_decl in ("mcp", "streamable-http") and is_stdio:
            raise ValueError(f"MCP '{name}' khai báo protocol '{proto_decl}' nhưng lại có 'command' stdio")
        if not is_stdio and not has_http:
            raise ValueError(f"MCP '{name}' cần khai báo 'command' (stdio) hoặc 'url'/'endpoint' (HTTP)")

        # Preserve unknown/extra non-secret fields from old_cfg (on edit) and incoming s_cfg
        reserved = {"command", "args", "env", "url", "endpoint", "headers", "description", "disabled", "protocol",
                    "secret_header_keys", "secret_env_keys", "has_bearer_token"}
        extra_meta = {}
        if edit_row is not None:
            for k, v in old_cfg.items():
                if k not in reserved:
                    extra_meta[k] = v
        for k, v in s_cfg.items():
            if k not in reserved and not is_mcp_secret_key(str(k)):
                extra_meta[k] = v

        bearer_action = None  # None = untouched/keep, "" = delete, "<str>" = set
        secret_headers = {}
        secret_env = {}
        keep_secret_headers = set()
        keep_secret_env = set()

        if is_stdio:
            cmd = s_cfg.get("command")
            if not isinstance(cmd, str) or not cmd.strip() or len(cmd.strip()) > 1000:
                raise ValueError(f"MCP '{name}' cần 'command' là chuỗi hợp lệ (tối đa 1000 ký tự)")
            if is_mcp_unfilled_placeholder(cmd):
                raise ValueError(f"MCP '{name}': 'command' còn chứa giá trị mẫu bắt buộc chưa điền")
            args = s_cfg.get("args", [])
            if args is None:
                args = []
            if not isinstance(args, list) or len(args) > MCP_STDIO_MAX_ARGS or any(not isinstance(a, str) or len(a) > MCP_STDIO_MAX_ARG_LENGTH for a in args):
                raise ValueError(f"MCP '{name}': 'args' phải là mảng chuỗi hợp lệ")
            for a in args:
                if is_mcp_unfilled_placeholder(a):
                    raise ValueError(f"MCP '{name}': 'args' còn chứa giá trị mẫu bắt buộc chưa điền")
            raw_env = s_cfg.get("env", {})
            if raw_env is None:
                raw_env = {}
            if not isinstance(raw_env, dict):
                raise ValueError(f"MCP '{name}': 'env' phải là đối tượng JSON")
            clean_env = {}
            sec_env_keys = []
            for ek, ev in raw_env.items():
                eks = str(ek).strip()
                if not eks:
                    continue
                if ev is not None and not isinstance(ev, (str, int, float, bool)):
                    raise ValueError(f"MCP '{name}': giá trị env '{eks}' phải là chuỗi/số/boolean")
                evs = "" if ev is None else str(ev)
                if is_mcp_secret_key(eks):
                    if MCP_MASK in evs:
                        if edit_row is None:
                            raise ValueError(f"MCP '{name}': biến môi trường bí mật '{eks}' không được để giá trị che '{MCP_MASK}' khi tạo mới")
                        keep_secret_env.add(eks)
                        sec_env_keys.append(eks)
                    elif is_mcp_unfilled_placeholder(evs):
                        raise ValueError(f"MCP '{name}': biến môi trường bí mật '{eks}' còn chứa giá trị mẫu chưa điền")
                    elif evs.strip():
                        secret_env[eks] = evs
                        sec_env_keys.append(eks)
                else:
                    if is_mcp_unfilled_placeholder(evs):
                        raise ValueError(f"MCP '{name}': biến môi trường '{eks}' còn chứa giá trị mẫu chưa điền")
                    clean_env[eks] = evs
            config = dict(extra_meta)
            config.update({"protocol": "stdio", "command": cmd.strip(), "args": args, "env": clean_env})
            if sec_env_keys:
                config["secret_env_keys"] = sorted(set(sec_env_keys))
        else:
            ep = _validate_http_endpoint(s_cfg.get("url") if s_cfg.get("url") is not None else s_cfg.get("endpoint"))
            proto_raw = str(s_cfg.get("protocol") or (old_cfg.get("protocol") if edit_row else "") or "mcp").strip()
            protocol = proto_raw if proto_raw in ("mcp", "streamable-http") else "mcp"
            raw_headers = s_cfg.get("headers", {})
            if raw_headers is None:
                raw_headers = {}
            if not isinstance(raw_headers, dict):
                raise ValueError(f"MCP '{name}': 'headers' phải là đối tượng JSON")
            clean_headers = {}
            sec_header_keys = []
            has_auth_header = False
            for hk, hv in raw_headers.items():
                hks = str(hk).strip()
                if not hks:
                    continue
                if not isinstance(hv, str):
                    raise ValueError(f"MCP '{name}': giá trị header '{hks}' phải là chuỗi")
                if "\r" in hks or "\n" in hks or "\r" in hv or "\n" in hv:
                    raise ValueError(f"MCP '{name}': header '{hks}' chứa ký tự xuống dòng không hợp lệ")
                if hks.lower() == "authorization":
                    has_auth_header = True
                    auth = hv.strip()
                    m = re.match(r"^Bearer(?:\s+(.*))?$", auth, re.IGNORECASE)
                    if m:
                        tok = (m.group(1) or "").strip().strip("\"'").strip()
                        if not tok or is_mcp_unfilled_placeholder(tok):
                            raise ValueError(f"MCP '{name}': Authorization Bearer còn trống hoặc chứa giá trị mẫu chưa điền")
                        if MCP_MASK in tok:
                            if edit_row is None:
                                raise ValueError(f"MCP '{name}': Authorization Bearer không được để giá trị che '{MCP_MASK}' khi tạo mới")
                            bearer_action = None  # keep existing bearer in Keychain
                        else:
                            bearer_action = tok
                    else:
                        # Đổi sang phương thức Authorization khác (Basic/ApiKey/Token...) -> phải xóa Bearer cũ
                        bearer_action = ""
                        if not auth or is_mcp_unfilled_placeholder(auth):
                            raise ValueError(f"MCP '{name}': header Authorization còn trống hoặc chứa giá trị mẫu chưa điền")
                        if MCP_MASK in auth:
                            if edit_row is None:
                                raise ValueError(f"MCP '{name}': header Authorization không được để giá trị che '{MCP_MASK}' khi tạo mới")
                            keep_secret_headers.add(hks)
                            sec_header_keys.append(hks)
                        else:
                            secret_headers[hks] = auth
                            sec_header_keys.append(hks)
                elif is_mcp_secret_key(hks):
                    val_s = hv.strip()
                    if not val_s or is_mcp_unfilled_placeholder(val_s):
                        raise ValueError(f"MCP '{name}': header bí mật '{hks}' còn trống hoặc chứa giá trị mẫu chưa điền")
                    if MCP_MASK in val_s:
                        if edit_row is None:
                            raise ValueError(f"MCP '{name}': header bí mật '{hks}' không được để giá trị che '{MCP_MASK}' khi tạo mới")
                        keep_secret_headers.add(hks)
                        sec_header_keys.append(hks)
                    else:
                        secret_headers[hks] = val_s
                        sec_header_keys.append(hks)
                else:
                    if is_mcp_unfilled_placeholder(hv):
                        raise ValueError(f"MCP '{name}': header '{hks}' còn chứa giá trị mẫu chưa điền")
                    clean_headers[hks] = hv.strip()
            if edit_row is not None and not has_auth_header:
                bearer_action = ""  # explicitly removed Authorization header (or omitted headers)
            config = dict(extra_meta)
            config.update({"protocol": protocol, "endpoint": ep})
            if clean_headers:
                config["headers"] = clean_headers
            if sec_header_keys:
                config["secret_header_keys"] = sorted(set(sec_header_keys))

        prepared.append({
            "name": name,
            "description": description,
            "enabled": enabled,
            "config": config,
            "bearer_action": bearer_action,
            "secret_headers": secret_headers,
            "secret_env": secret_env,
            "keep_secret_headers": keep_secret_headers,
            "keep_secret_env": keep_secret_env,
        })

    return prepared


def apply_mcp_json_config(raw_payload, edit_item_id=None, author="Người dùng"):
    """Validate toàn bộ rồi lưu nguyên khối (atomic SQLite + Keychain rollback) cho MCP JSON."""
    with S.connect() as con:
        existing_rows = con.execute("SELECT * FROM items WHERE type='Tool' AND status='active'").fetchall()
        edit_row = None
        if edit_item_id:
            edit_row = con.execute("SELECT * FROM items WHERE id=? AND type='Tool'", (edit_item_id,)).fetchone()
            if not edit_row:
                raise LookupError("Không tìm thấy MCP Server cần sửa")
            if edit_row["status"] == "trashed":
                raise PermissionError("Hãy khôi phục MCP Server khỏi Thùng rác trước khi sửa")

        prepared = parse_and_validate_mcp_json(raw_payload, existing_rows, edit_row=edit_row)

        # Resolve final Keychain payloads & capture previous Keychain state for rollback
        kc_plan = []
        created_files = []
        old_config_sig = None
        if edit_row is not None:
            try:
                old_config_sig = mcp_config_signature(json.loads(edit_row["config_json"] or "{}"))
            except Exception:
                old_config_sig = None

        for entry in prepared:
            target_id = edit_row["id"] if edit_row is not None else str(uuid.uuid4())
            entry["id"] = target_id

            prev_bearer = None
            prev_extra = {"headers": {}, "env": {}}
            if edit_row is not None:
                try:
                    prev_bearer = mcp_bearer_token(target_id)
                except Exception:
                    prev_bearer = None
                prev_extra = mcp_extra_secrets(target_id)

            # Merge kept masked secrets with newly provided secrets
            final_sec_headers = {}
            for k in entry["keep_secret_headers"]:
                if k in prev_extra.get("headers", {}):
                    final_sec_headers[k] = prev_extra["headers"][k]
            final_sec_headers.update(entry["secret_headers"])

            final_sec_env = {}
            for k in entry["keep_secret_env"]:
                if k in prev_extra.get("env", {}):
                    final_sec_env[k] = prev_extra["env"][k]
            final_sec_env.update(entry["secret_env"])

            # Update secret key lists in config to reflect actual stored secrets
            if final_sec_headers:
                entry["config"]["secret_header_keys"] = sorted(final_sec_headers.keys())
            else:
                entry["config"].pop("secret_header_keys", None)
            if final_sec_env:
                entry["config"]["secret_env_keys"] = sorted(final_sec_env.keys())
            else:
                entry["config"].pop("secret_env_keys", None)

            if entry["config"].get("protocol") != "stdio":
                if entry["bearer_action"] is None:
                    final_bearer = prev_bearer
                elif entry["bearer_action"] == "":
                    final_bearer = None
                else:
                    final_bearer = entry["bearer_action"]
                if final_bearer:
                    entry["config"]["has_bearer_token"] = True
                else:
                    entry["config"].pop("has_bearer_token", None)
            else:
                final_bearer = None
                entry["config"].pop("has_bearer_token", None)

            kc_plan.append({
                "id": target_id,
                "prev_bearer": prev_bearer,
                "final_bearer": final_bearer,
                "prev_extra": prev_extra,
                "final_sec_headers": final_sec_headers,
                "final_sec_env": final_sec_env,
                "bearer_changed": (final_bearer != prev_bearer) if edit_row is not None else bool(final_bearer),
                "extra_changed": (
                    (final_sec_headers != prev_extra.get("headers", {}) or final_sec_env != prev_extra.get("env", {}))
                    if edit_row is not None
                    else bool(final_sec_headers or final_sec_env)
                ),
            })

        # Step 1: Apply Keychain updates (with per-operation rollback tracking)
        applied_kc_ops = []
        try:
            for kp in kc_plan:
                if kp["bearer_changed"]:
                    if kp["final_bearer"]:
                        keychain_secret("set", kp["id"], kp["final_bearer"])
                        applied_kc_ops.append(("bearer", kp))
                    elif kp["prev_bearer"]:
                        keychain_secret("delete", kp["id"])
                        applied_kc_ops.append(("bearer", kp))
                    else:
                        try:
                            keychain_secret("delete", kp["id"])
                        except Exception:
                            pass
                if kp["extra_changed"]:
                    save_mcp_extra_secrets(kp["id"], kp["final_sec_headers"], kp["final_sec_env"])
                    applied_kc_ops.append(("extra", kp))

            # Step 2: Atomic SQLite transaction for all entries
            stamp = S.now()
            cols_items = {r[1] for r in con.execute("PRAGMA table_info(items)").fetchall()}
            has_author_cols = {"created_by", "updated_by", "history_json"}.issubset(cols_items)
            saved_ids = []

            if edit_row is not None:
                entry = prepared[0]
                cfg_json = json.dumps(entry["config"], ensure_ascii=False)
                if has_author_cols:
                    con.execute(
                        "UPDATE items SET name=?, description=?, enabled=?, config_json=?, updated_at=?, updated_by=? WHERE id=?",
                        (entry["name"], entry["description"], entry["enabled"], cfg_json, stamp, author, entry["id"]),
                    )
                else:
                    con.execute(
                        "UPDATE items SET name=?, description=?, enabled=?, config_json=?, updated_at=? WHERE id=?",
                        (entry["name"], entry["description"], entry["enabled"], cfg_json, stamp, entry["id"]),
                    )
                S.log(con, "updated", entry["id"], entry["name"], "Updated MCP configuration via JSON")
                saved_ids.append(entry["id"])
            else:
                for entry in prepared:
                    filename = entry["id"] + ".txt"
                    fpath = S.safe_content_path(filename)
                    fpath.write_text("", encoding="utf-8")
                    created_files.append(fpath)
                    cfg_json = json.dumps(entry["config"], ensure_ascii=False)
                    if has_author_cols:
                        init_hist = json.dumps([{"at": stamp[:16].replace("T", " "), "by": author, "action": "Thêm MCP Server"}], ensure_ascii=False)
                        con.execute(
                            "INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json,created_by,updated_by,history_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (entry["id"], "Tool", entry["name"], entry["description"], "active", filename, stamp, stamp, None, entry["enabled"], cfg_json, author, author, init_hist),
                        )
                    else:
                        con.execute(
                            "INSERT INTO items (id,type,name,description,status,content_file,created_at,updated_at,deleted_at,enabled,config_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (entry["id"], "Tool", entry["name"], entry["description"], "active", filename, stamp, stamp, None, entry["enabled"], cfg_json),
                        )
                    S.log(con, "created", entry["id"], entry["name"], "Imported/created MCP Server via JSON")
                    saved_ids.append(entry["id"])

            con.commit()
            saved_items = [S.item_dict(con.execute("SELECT * FROM items WHERE id=?", (sid,)).fetchone()) for sid in saved_ids]
        except Exception:
            try:
                con.rollback()
            except Exception:
                pass
            for fpath in created_files:
                try:
                    if fpath.exists():
                        fpath.unlink()
                except Exception:
                    pass
            for op_kind, kp in reversed(applied_kc_ops):
                if op_kind == "extra":
                    try:
                        save_mcp_extra_secrets(kp["id"], kp["prev_extra"].get("headers", {}), kp["prev_extra"].get("env", {}))
                    except Exception:
                        pass
                elif op_kind == "bearer":
                    try:
                        if kp["prev_bearer"]:
                            keychain_secret("set", kp["id"], kp["prev_bearer"])
                        else:
                            keychain_secret("delete", kp["id"])
                    except Exception:
                        pass
            raise

    # Close session ONLY for the edited item if disabled or config changed (never touch other MCPs)
    if edit_row is not None:
        entry = prepared[0]
        new_sig = mcp_config_signature(entry["config"])
        if not entry["enabled"]:
            close_mcp_session(entry["id"])
            with MCP_MANUAL_SUPPRESS_LOCK:
                MCP_MANUAL_SUPPRESS.add(entry["id"])
        elif old_config_sig != new_sig or any(kp["bearer_changed"] or kp["extra_changed"] for kp in kc_plan):
            close_mcp_session(entry["id"])

    return {"ok": True, "mode": "edit" if edit_row is not None else "create", "count": len(saved_items), "items": saved_items}


EXPORTS = {n: globals()[n] for n in (
    'KEYCHAIN_SERVICE',
    'MCP_FORBIDDEN_HTTP_HEADERS',
    'MCP_MANUAL_SUPPRESS',
    'MCP_MANUAL_SUPPRESS_LOCK',
    'MCP_MASK',
    'MCP_RECONNECT_MAX_SECONDS',
    'MCP_RECONNECT_MIN_SECONDS',
    'MCP_REQUEST_ID',
    'MCP_SECRET_KEY_RE',
    'MCP_SESSIONS',
    'MCP_STDIO_MAX_ARGS',
    'MCP_STDIO_MAX_ARG_LENGTH',
    'MCP_STDIO_TIMEOUT',
    '_auto_connect_one_mcp',
    '_stdio_stderr_reader',
    '_stdio_stdout_reader',
    '_watch_one_mcp',
    'apply_mcp_json_config',
    'close_all_mcp_sessions',
    'close_mcp_session',
    'delete_mcp_all_secrets',
    'is_mcp_placeholder_secret',
    'is_mcp_secret_key',
    'is_mcp_template_name',
    'is_mcp_unfilled_placeholder',
    'keychain_secret',
    'mcp_bearer_token',
    'mcp_config_signature',
    'mcp_extra_secrets',
    'mcp_http_headers',
    'mcp_http_request',
    'mcp_stdio_write',
    'mcp_tool_config',
    'parse_and_validate_mcp_json',
    'resolve_command_path',
    'sanitize_mcp_config_for_api',
    'save_mcp_extra_secrets',
    'start_mcp_auto_connect',
    'start_mcp_stdio',
    'strip_mcp_secrets_from_config',
    'validate_stdio_config',
)}
