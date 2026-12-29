"""Managed data compatibility and explicit migrations, independent of user projects."""
from pathlib import Path
from contextlib import closing
import json,sqlite3
class UpdateError(ValueError): pass
MIN_SCHEMA=1
MAX_SCHEMA=2

def current(root):
    marker=Path(root)/'data/lite-schema.json'
    version=json.loads(marker.read_text(encoding='utf-8'))['version'] if marker.exists() else 1
    if type(version) is not int or version<1:raise UpdateError('Phiên bản dữ liệu không hợp lệ.')
    db=Path(root)/'data/s_core_lite.db'
    if db.exists():
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as con:
            has_table=con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lite_schema_version'").fetchone()
            row=con.execute('SELECT version FROM lite_schema_version WHERE id=1').fetchone() if has_table else None
            value=row[0] if row else 1
            if value!=version:raise UpdateError('Dấu phiên bản dữ liệu không khớp SQLite.')
    return version

def check(root):
    value=current(root)
    if not MIN_SCHEMA<=value<=MAX_SCHEMA:raise UpdateError('Dữ liệu mới hơn mức chương trình hiểu được. Hãy dùng bản phù hợp hoặc phục hồi cả bộ tương thích.')
    return value

def migrate(root,target,atomic_json):
    value=check(root)
    if target<value:raise UpdateError('Không tự hạ phiên bản dữ liệu.')
    if target>MAX_SCHEMA:raise UpdateError('Chưa có bước chuyển đổi dữ liệu này.')
    while value<target:
        if value!=1:raise UpdateError('Thiếu bước chuyển đổi dữ liệu.')
        db=Path(root)/'data/s_core_lite.db';db.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(db)) as con,con:
            if con.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise UpdateError('SQLite không toàn vẹn trước chuyển đổi.')
            con.execute('CREATE TABLE IF NOT EXISTS lite_schema_version(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL)')
            con.execute('INSERT OR REPLACE INTO lite_schema_version(id,version) VALUES(1,2)')
        atomic_json(Path(root)/'data/lite-schema.json',{'version':2})
        value=2
    return value


def rebuilt_database_metadata(root):
    """A missing index DB can be rebuilt from files without losing the data version."""
    marker=Path(root)/'data/lite-schema.json'
    version=json.loads(marker.read_text(encoding='utf-8'))['version'] if marker.exists() else 1
    if not MIN_SCHEMA<=version<=MAX_SCHEMA:raise UpdateError('Phiên bản dữ liệu chưa được hỗ trợ.')
    if version>1:
        with closing(sqlite3.connect(Path(root)/'data/s_core_lite.db')) as con,con:
            con.execute('CREATE TABLE IF NOT EXISTS lite_schema_version(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL)')
            con.execute('INSERT OR REPLACE INTO lite_schema_version(id,version) VALUES(1,?)',(version,))
