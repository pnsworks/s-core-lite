"""Provision product rules once; preserve existing or intentionally removed rules."""
import json,sqlite3,uuid
from contextlib import closing
from pathlib import Path

RULE_NAME = 'quy-tac-0-doc-truoc-va-chi-doc.md'
RULE_TEXT = '''# Quy tắc 0 — S Core Lite

1. Đọc quy tắc này trước khi nhận việc. Nếu không đọc được thì dừng và báo người sử dụng.
2. Chưa được giao việc thì chỉ đọc. Việc được giao chỉ cho phép làm đúng phạm vi đã thống nhất.
3. Trước khi sửa, sao lưu phần cần sửa; thử bằng dữ liệu giả hoặc trên bản sao. Không tự xóa dữ liệu.
4. Mỗi dự án có mã riêng. Kiểm đúng dự án, thư mục và công việc trước khi làm; không trộn dữ liệu giữa các dự án.
5. Không đưa mật khẩu, khóa, cookie hoặc dữ liệu riêng vào mã, nhật ký, bàn giao hay gửi ra ngoài.
6. Ghi nhớ mới là đề xuất chờ người sử dụng duyệt. Ghi nhớ riêng tư không tự đi vào bản bàn giao.
7. Ghi lại kết quả, phần chưa kiểm và bước tiếp theo. Người sử dụng tự nghiệm thu công việc.
8. Chỉ sửa hoặc khôi phục Quy tắc 0 qua giao diện, sau xác thực chủ sở hữu; mỗi lần duyệt gắn với đúng nội dung và chỉ dùng một lần.
9. Bản sao lưu quản lý bảo vệ dữ liệu của Lite. Mã/sản phẩm ở thư mục dự án bên ngoài phải được sao lưu riêng.
'''


RULE_TEXT_EN = '# Rule 0 — S Core Lite\n\n1. Read this rule before taking a task. If it cannot be read, stop and tell the owner.\n2. Without an assigned task, use read-only access. An assignment authorizes only its agreed scope.\n3. Before editing, back up the affected material and test on synthetic data or a copy. Do not delete user data on your own.\n4. Each project has its own identifier. Check the project, directory and task before working; do not mix data between projects.\n5. Do not put passwords, keys, cookies or private data in code, logs or handoffs, or send them outside the computer.\n6. New AI memories are proposals awaiting owner review. Private memories do not automatically enter handoffs.\n7. Record results, unverified points and the next step. The owner accepts the work.\n8. Edit or restore Rule 0 only through the interface after owner verification. Each approval is bound to the exact content and can be used once.\n9. Managed backups protect Lite workspace data. Code and products in external project directories must be backed up separately.\n'

def initialize(root, language='vi'):
    root = Path(root)
    marker = root / 'data/lite-initialized.json'
    if marker.exists():
        return
    import lite_layout
    target = lite_layout.workspace(root) / 'rules' / RULE_NAME
    database = root / 'data/s_core_lite.db'
    provision = not target.exists() and not target.is_symlink()
    backup = ''
    if database.exists() and provision:
        # Preview 1 had no default rule. Provision that version once, with an
        # SQLite backup. An existing canonical index means the rule was removed
        # or moved deliberately: deny recreation even without the new marker.
        with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)) as con:
            if con.execute("SELECT 1 FROM sqlite_master WHERE name='items'").fetchone():
                for (raw,) in con.execute('SELECT config_json FROM items'):
                    cfg=json.loads(raw or '{}')
                    rel=str(cfg.get('source_rel') or '').replace('\\','/').strip('/').lower()
                    path=str(cfg.get('source_file') or '').replace('\\','/').lower()
                    canonical='rules/'+RULE_NAME
                    if rel==canonical or path==canonical or path.endswith('/'+canonical):
                        provision=False;break
            if provision:
                backup='backups/before-rule0-'+uuid.uuid4().hex+'.sqlite3'
                (root/'backups').mkdir(parents=True,exist_ok=True)
                with closing(sqlite3.connect(root/backup)) as dest:
                    con.backup(dest)
                    if dest.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                        raise ValueError('Không kiểm tra được bản sao trước thiết lập Quy tắc 0.')
    if provision:
        if target.parent.is_symlink():raise ValueError('Thư mục quy tắc không được là liên kết mềm.')
        try:
            with target.open('x', encoding='utf-8') as out:
                out.write(RULE_TEXT_EN if language == 'en' else RULE_TEXT)
        except FileExistsError:
            pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({'product': 'S Core Lite', 'version': 1,'initial_rule_backup':backup}), encoding='utf-8')


def retire_sample_guide(core):
    """Only move a known, byte-identical Lite seed into recoverable app trash."""
    import hashlib
    from lite_folders import linked
    key = 'lite_retired_sample_guide_v1'
    folder = core.WORKSPACE_ROOT / 'guides'
    doc = folder / 'ket-noi-ai.md'
    hashes = {
        'bfeb8f0cc3936648be777b28f4a631d092ddf9c925a7af7f1d6880aad75b9162',
        'c6847af8954f1c9d081324a6fc00b7cc1176a9a8ddcd7914b00000da4b5a1a27',
    }
    with closing(core.connect()) as con:
        if con.execute('SELECT 1 FROM app_settings WHERE key=?',(key,)).fetchone():
            return
        seed = con.execute("SELECT updated_at FROM app_settings WHERE key='lite_user_guide_v1' AND value='1'").fetchone()
        if not seed or linked(folder) or linked(doc) or linked(core.TRASH) or not doc.is_file():
            return
        settings = core.fwe.get_folder_settings(con)
        source = Path(settings['workspace_root']) / settings['folders'].get('guides','guides')
        if source.resolve()!=folder.resolve() or doc.stat().st_nlink!=1 or doc.stat().st_size>65536:
            return
        rows = con.execute("""SELECT id,name,config_json FROM items
            WHERE type='Skill' AND status='active' AND json_valid(config_json)
            AND json_extract(config_json,'$.source_file')=?
            AND abs(unixepoch(created_at)-unixepoch(?))<=60""",(str(doc),seed[0])).fetchall()
        if len(rows)!=1:
            return
        row = rows[0]
        cfg = json.loads(row['config_json'])
        if cfg.get('workspace_section')!='guides' or cfg.get('source_rel')!='guides/ket-noi-ai.md':
            return
        if hashlib.sha256(doc.read_bytes()).hexdigest() not in hashes:
            return
        moved, name = core._move_source_to_app_trash(row['id'],str(doc))
        if not moved:
            return
        try:
            if hashlib.sha256((core.TRASH/name).read_bytes()).hexdigest() not in hashes:
                raise ValueError('Tệp đã thay đổi')
            cfg['trashed_source_file'] = name
            now = core.now()
            result = con.execute("""UPDATE items SET status='trashed',status_before_trash='active',
                deleted_at=?,updated_at=?,config_json=? WHERE id=? AND status='active' AND config_json=?""",
                (now,now,json.dumps(cfg,ensure_ascii=False),row['id'],row['config_json']))
            if result.rowcount!=1:
                raise ValueError('Thẻ đã thay đổi')
            con.execute("INSERT INTO app_settings(key,value,updated_at) VALUES (?, '1', ?)",(key,now))
            core.log(con,'trashed',row['id'],row['name'],'Chuyển hướng dẫn mẫu cũ vào Thùng rác')
            con.commit()
        except Exception:
            con.rollback()
            core._restore_source_from_app_trash(str(doc),name)
            raise
