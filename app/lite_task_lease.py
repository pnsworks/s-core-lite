"""Lite task ownership. All state changes share the task write transaction."""
import hashlib
import json
import re


def ensure(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS task_leases(
      task_id INTEGER PRIMARY KEY REFERENCES tasks(id) ON DELETE CASCADE,
      holder TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS task_receipts(
      task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
      holder TEXT NOT NULL, request TEXT NOT NULL, fingerprint TEXT NOT NULL,
      PRIMARY KEY(task_id, holder, request));
    CREATE TRIGGER IF NOT EXISTS task_revision AFTER UPDATE ON tasks
    WHEN NEW.revision=OLD.revision BEGIN
      UPDATE tasks SET revision=OLD.revision+1 WHERE id=NEW.id;
      DELETE FROM task_leases WHERE task_id=NEW.id AND
        (NEW.status!='dang_lam' OR NEW.assignee!=OLD.assignee OR NEW.deleted_at!='' OR NEW.archived);
    END;
    """)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Client:
    def __init__(self, handler, server):
        import memory_access
        identity = memory_access.request_identity(handler, server)
        h = handler.headers
        self.ui = identity is None and bool(h.get("Origin")) and "X-Lite-Session" not in h
        self.verify = server.verify_local_owner
        self.actor = identity[0] if identity and identity[1]=="authenticated" else ""
        session = h.get("X-Lite-Session", "")
        self.candidate = ""
        self.grant = None
        self.creation = None
        if identity and identity[1] == "declared" and not h.get("Authorization"):
            self.candidate = identity[0]
        namespace = self.actor or ("grant:" + self.candidate)
        self.holder = digest(namespace + ":" + session) if re.fullmatch("[0-9a-f]{64}", session) else ""
        self.match = h.get("If-Match")
        self.key = h.get("Idempotency-Key", "")

    def authorize(self, con, method, task, action, data, error, takeover):
        if self.ui:
            if task and task["status"]=="dang_lam" and task["assignee"]:
                if not self.verify("Tiếp quản thẻ CV-%d đang có người giữ" % task["id"]):
                    raise error("Chưa xác nhận tiếp quản.", 403)
                takeover()
            data["actor"] = "Chủ sở hữu"
            return
        # Local AI sessions may work without a separate owner approval.
        # The session-bound lease below still prevents concurrent takeover.
        if self.candidate and self.holder and task is not None:
            self.actor = self.candidate
        if task is None and method=="POST" and not self.actor:
            if not self.candidate or not self.holder or not re.fullmatch(r"[a-zA-Z0-9._-]{16,128}", self.key):
                raise error("Đọc /api/ai-start. Dùng X-SCM-AI-Name, X-Lite-Session và Idempotency-Key để tạo CV. Không xin token của chủ máy.",401)
            if data.get("force") or data.get("actor",self.candidate)!=self.candidate or data.get("status","cho_lam")!="cho_lam":
                raise error("Chỉ được tạo thẻ Chờ làm bằng tên của phiên.",403)
            return self.prepare_creation(con, data, error)
        if not self.actor:
            raise error("Cần xác thực AI.", 401)
        if data.get("force") or method!="POST" or data.get("actor", self.actor)!=self.actor:
            raise error("Không được ghi thay hoặc ép tiếp quản.", 403)
        data["actor"] = self.actor
        if task is None:
            if data.get("status","cho_lam")!="cho_lam":
                raise error("Tạo thẻ Chờ làm rồi nhận việc.",403)
            return
        if action not in ("claim","step","note","handoff") or data.get("status")=="xong":
            raise error("Thao tác dành cho chủ sở hữu.",403)
        if not self.holder or not re.fullmatch(r'"[0-9]+"', self.match or "") or not re.fullmatch(r"[a-zA-Z0-9._-]{16,128}",self.key):
            raise error("Cần X-Lite-Session, If-Match và Idempotency-Key hợp lệ.",428)
        tid = task["id"]
        self.receipt = (tid,self.holder,digest(self.key))
        self.fingerprint = digest(json.dumps([action,self.match,data],sort_keys=True))
        prior = con.execute("SELECT fingerprint FROM task_receipts WHERE task_id=? AND holder=? AND request=?",self.receipt).fetchone()
        if prior:
            if prior[0]!=self.fingerprint:
                raise error("Mã yêu cầu đã dùng cho nội dung khác.",409)
            return {"ok":True,"replayed":True,"revision":task["revision"]}
        if self.grant and (self.grant["state"] != "active" or task["status"] not in ("cho_lam","lam_do","dang_lam")):
            raise error("Phiên đã bàn giao hoặc thẻ đã đóng.", 403)
        if self.match!='"%d"' % task["revision"]:
            raise error("Thẻ đã thay đổi. Hãy đọc lại.",409)
        active = task["status"]=="dang_lam" and task["assignee"]
        if active or action!="claim":
            row = con.execute("SELECT holder FROM task_leases WHERE task_id=?",(tid,)).fetchone()
            if not active or task["assignee"]!=self.actor or not row or row[0]!=self.holder:
                raise error("Phiên này không giữ thẻ.",409)

    def prepare_creation(self, con, data, error):
        # A declared name is attribution only. No assignment, side files or edit grant.
        allowed = {"title", "description", "goal", "steps", "links", "category", "project",
                   "priority", "status", "actor", "gon"}
        if data.keys() - allowed:
            raise error("Chỉ được thêm nội dung thẻ Chờ làm, chưa giao việc hoặc bàn giao.", 403)
        title = data.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 160:
            raise error("Cần tiêu đề từ 1 đến 160 ký tự.", 400)
        if len(str(data.get("goal") or "")) > 2000:
            raise error("Mục tiêu tối đa 2.000 ký tự. Hãy rút gọn hoặc dùng phần mô tả.", 400)
        steps = data.get("steps")
        if isinstance(steps, list) and any(isinstance(step, dict) and step.get("done") for step in steps):
            raise error("Các bước của thẻ mới phải ở trạng thái chưa làm.", 403)
        data["actor"] = self.candidate
        request = "create:" + digest(self.key)
        fingerprint = digest(json.dumps(data, sort_keys=True))
        prior = con.execute("SELECT task_id, fingerprint FROM task_receipts WHERE holder=? AND request=?",
                            (self.holder, request)).fetchone()
        if prior:
            if prior[1] != fingerprint:
                raise error("Mã yêu cầu đã dùng cho nội dung khác.", 409)
            return {"id": prior[0], "replayed": True, "ok": True}
        self.creation = (self.holder, request, fingerprint)

    def record(self, con, action):
        if self.ui:
            return
        if action=="claim":
            con.execute("INSERT OR REPLACE INTO task_leases VALUES(?,?)",self.receipt[:2])
        con.execute("INSERT INTO task_receipts VALUES(?,?,?,?)",(*self.receipt,self.fingerprint))
