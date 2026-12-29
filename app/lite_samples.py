"""Owner-confirmed, one-time practice set. Never import from user-supplied paths."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import shutil
import uuid

import lite_folders
import projects_registry as registry

SOURCE = Path(__file__).resolve().parent / 'du-lieu-mau'
PID = 'cua-hang-thoi-trang'
TITLE = '[Dữ liệu mẫu] Cửa hàng thời trang'
KEY = 'lite_samples_v1'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def state(con):
    row = con.execute('SELECT value FROM app_settings WHERE key=?', (KEY,)).fetchone()
    return json.loads(row[0]) if row else {}


def record(con, data):
    con.execute('INSERT OR REPLACE INTO app_settings VALUES (?,?,CURRENT_TIMESTAMP)',
                (KEY, json.dumps(data, ensure_ascii=False)))


def location(cfg, root, name):
    section, _, leaf = name.partition('/')
    if section == 'projects' and leaf.startswith(PID+'/'):
        return root / name
    return Path(cfg['workspace_root']) / cfg['folders'][section] / Path(leaf).name


def safe(path):
    return path.is_absolute() and not any(lite_folders.linked(p) for p in (path, *path.parents))


def snapshot(con, tid):
    row = con.execute('SELECT * FROM tasks WHERE id=?', (tid,)).fetchone()
    events = con.execute('SELECT * FROM task_events WHERE task_id=? ORDER BY id', (tid,))
    return [dict(row) if row else {}, [dict(e) for e in events]]


def add_card(con, card, day):
    stamp = f'2024-04-{day:02}T09:00:00+07:00'
    who = card['assignee']
    status = card['status']
    values = {k:card[k] for k in ('title','goal','description','status','assignee','handoff','question')}
    values.update(project=PID, created_by='Chủ cửa hàng (mẫu)', created_at=stamp, updated_at=stamp,
                  claimed_at=stamp if who else '', closed_at=stamp if status=='xong' else '',
                  steps_json=json.dumps(card['steps'], ensure_ascii=False),
                  links_json=json.dumps(card['links'], ensure_ascii=False), lite_sample=1)
    tid = con.execute(f"INSERT INTO tasks({','.join(values)}) VALUES ({','.join('?' for _ in values)})",
                      tuple(values.values())).lastrowid
    con.executemany('INSERT INTO task_events(task_id,at,actor,action,detail) VALUES (?,?,?,?,?)',
                    [(tid,stamp,*event) for event in card['events']])
    return str(tid), snapshot(con, tid)


def check_registry():
    path = registry.registry_path()
    if not safe(path):
        raise ValueError('Kiểm tra đường dẫn sổ dự án.')
    raw = json.loads(path.read_bytes()) if path.exists() else {'projects':[]}
    if not isinstance(raw,dict) or not isinstance(raw.get('projects'),list):
        raise ValueError('Kiểm tra sổ dự án trước khi tiếp tục.')
    return registry.load_registry(auto_discover=False)


def install(core, root, revision):
    with closing(core.connect()) as con:
        if state(con).get('phase') in ('ready','cleaned'):
            return
    plan = lite_folders.setup(core, root, revision=revision)
    if plan['legacy']:
        raise ValueError('Bộ mẫu cần cây thư mục mới.')
    pack = json.loads((SOURCE/'cong-viec-mau.json').read_bytes())
    folder = root/'projects'/PID
    with closing(core.connect()) as con:
        data = state(con)
        cfg = core.fwe.get_folder_settings(con)
        files = pack['files']
        if (pack['version'] != 1 or set(files)!={f'lite_demo_v1_{n}' for n in range(9)}
                or len(pack['cards'])!=8 or len(set(files.values()))!=9
                or any(not (SOURCE/name).resolve().is_relative_to(SOURCE.resolve())
                       or not name.endswith('.md') for name in files.values())):
            raise ValueError('Bộ mẫu thiếu dữ liệu.')
        if any(link['target'] not in {'/api/ai-read?id='+i for i in files}
               for c in pack['cards'] for link in c['links']):
            raise ValueError('Liên kết mẫu không hợp lệ.')
        paths = {i:location(cfg,root,name) for i,name in files.items()}
        originals = {i:(SOURCE/name).read_bytes() for i,name in files.items()}
        if any(core.fwe.parse_frontmatter(raw.decode('utf-8'))[0].get('id')!=i for i,raw in originals.items()):
            raise ValueError('Kiểm tra mã tài liệu mẫu.')
        if len(set(paths.values()))!=len(paths) or any(not safe(p) for p in paths.values()):
            raise ValueError('Kiểm tra nguồn trùng hoặc liên kết.')
        if not data:
            for row in con.execute("SELECT config_json FROM items"):
                old = json.loads(row[0] or "{}").get("source_file")
                if old and Path(old) in paths.values():
                    raise ValueError(f"Không ghi đè nguồn đã lập chỉ mục tại {old}. Quét lại nếu đã chuyển tệp.")
            if folder.exists() or any(p['id']==PID or Path(p['duong_dan']).resolve()==folder
                                      for p in check_registry()['projects']):
                raise ValueError('Dự án cùng tên đã có. Giữ nguyên và bỏ chọn mẫu.')
            if con.execute('SELECT 1 FROM tasks WHERE project=?',(PID,)).fetchone():
                raise ValueError('Đã có việc gắn với mã dự án mẫu.')
            for i,p in paths.items():
                if (not safe(p) or p.exists() or (core.FILES/(i+'.md')).exists()
                        or con.execute('SELECT 1 FROM items WHERE id=?',(i,)).fetchone()):
                    raise ValueError(f'Không ghi đè hoặc đi qua liên kết tại {p}')
            data = dict(version=1, phase='copy', files={}, cards={}, folder=str(folder))
            folder.mkdir()
            record(con,data)
            con.commit()
        if str(folder)!=data['folder'] or not folder.is_dir():
            raise ValueError('Đường dẫn dự án đã thay đổi.')
        for i,p in paths.items():
            raw = originals[i]
            if not safe(p):
                raise ValueError(f'Kiểm tra liên kết tại {p}')
            if i in data['files']:
                if not unchanged(p,data['files'][i]):
                    raise ValueError(f'Đã thay đổi {p}. Giữ nguyên tệp.')
                continue
            # An existing destination always wins.
            with p.open('xb') as out:
                out.write(raw)
            if digest(p.read_bytes())!=digest(raw):
                raise ValueError(f'Không xác minh được {p}')
            data['files'][i] = dict(name=files[i], sha=digest(raw), inode=p.stat().st_ino, path=str(p))
            record(con,data)
            con.commit()
        stats = core.fwe.scan_and_index_files(con, files_dir=core.FILES, force=True, prune=False)
        for i,p in paths.items():
            row = con.execute('SELECT config_json FROM items WHERE id=? AND status="active"',(i,)).fetchone()
            if stats['errors'] or not row or Path(json.loads(row[0])['source_file'])!=p.resolve():
                raise ValueError(f'Chưa quét được {p}. Kiểm tra nguồn rồi thử lại.')
            data['files'][i]['cache'] = digest((core.FILES/(i+'.md')).read_bytes())
        record(con,data)
        con.commit()
        if not data.get('project'):
            if any(pr['id']==PID for pr in check_registry()['projects']):
                raise ValueError('Mã dự án đã có.')
            data['project'] = registry.them_du_an(str(folder),id=PID,ten=TITLE,co_tu_lam=False)
            record(con,data)
            con.commit()
        with con:
            data['cards'] = dict(add_card(con,c,n) for n,c in enumerate(pack['cards'],1))
            data['phase'] = 'ready'
            record(con,data)


def unchanged(p, info):
    return (safe(p) and str(p)==info['path'] and p.is_file() and p.stat().st_ino==info['inode']
            and p.stat().st_nlink==1 and digest(p.read_bytes())==info['sha'])


def preview(core, root, con, data):
    cfg = core.fwe.get_folder_settings(con)
    cards, files = [], {}
    for tid,original in data['cards'].items():
        if (snapshot(con,tid)==original and original[0].get('lite_sample')==1
                and not con.execute('SELECT 1 FROM task_leases WHERE task_id=?',(tid,)).fetchone()):
            cards.append(tid)
    kept = [dict(r) for r in con.execute('SELECT * FROM tasks') if str(r['id']) not in cards]
    refs = json.dumps(kept,ensure_ascii=False)
    refs += ''.join(r[0] for r in con.execute('SELECT links_json FROM memory_entries'))
    for row in con.execute('SELECT id,config_json FROM items'):
        source = json.loads(row['config_json'] or '{}').get('source_file')
        if not source:
            continue
        p = Path(source)
        if row['id'] in data['files'] and unchanged(p,data['files'][row['id']]):
            continue
        if safe(p) and p.is_file() and p.suffix.lower()=='.md':
            refs += p.read_text(encoding='utf-8',errors='replace')
    # A surviving card may reference another card or a document.
    for tid in cards.copy():
        if 'CV-'+tid in refs or '/tasks/'+tid in refs:
            cards.remove(tid)
            refs += str(data['cards'][tid])
    for i,info in data['files'].items():
        p = location(cfg,root,info['name'])
        row = con.execute('SELECT * FROM items WHERE id=?',(i,)).fetchone()
        if not unchanged(p,info):
            continue
        if i in refs or p.name in refs or str(p) in refs:
            continue
        if not row and data['phase']=='copy':
            files[i]=str(p)
            continue
        if (not row or row['status']!='active' or row['pinned'] or row['pin_locked']
                or not row['enabled'] or row['history_json'] not in ('[]',None,'')):
            continue
        if Path(json.loads(row['config_json'])['source_file'])!=p.resolve():
            continue
        cache = core.FILES/(i+'.md')
        if not safe(cache) or not cache.is_file() or digest(cache.read_bytes())!=info.get('cache'):
            continue
        if con.execute('SELECT 1 FROM item_links WHERE source_id=? OR target_id=?',(i,i)).fetchone():
            continue
        if con.execute('SELECT 1 FROM item_tags WHERE item_id=?',(i,)).fetchone():
            continue
        files[i] = str(p)
    folder = root/'projects'/PID
    project = (data.get('project') in check_registry()['projects'] and safe(folder) and folder.is_dir()
               and not any(str(p) not in files.values() for p in folder.iterdir())
               and not (root/'project-data'/PID).exists() and PID not in refs
               and not con.execute('SELECT 1 FROM memory_entries WHERE project=?',(PID,)).fetchone())
    result = dict(cards=cards, files=files, project=bool(project),
                  kept=len(data['cards'])+len(data['files'])-len(cards)-len(files))
    result['revision'] = digest(json.dumps(result,sort_keys=True).encode())
    return result


def cleanup(core,root,confirm=None):
    with closing(core.connect()) as con, con:
        con.execute('BEGIN IMMEDIATE')
        data = state(con)
        if not data or data['phase']=='cleaned':
            raise ValueError('Không còn bộ mẫu để dọn.')
        result = preview(core,root,con,data)
        if confirm is None:
            return result
        if result['revision']!=confirm:
            raise ValueError('Dữ liệu đã đổi. Xem trước lại.')
        backup = root/'backups'/('mau-'+uuid.uuid4().hex)
        if not safe(backup):
            raise ValueError('Kiểm tra đường dẫn sao lưu.')
        backup.mkdir(parents=True)
        (backup/'original.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        moved = []
        reg = check_registry()
        try:
            for i,name in result['files'].items():
                p = Path(name)
                if not unchanged(p,data['files'][i]):
                    raise ValueError('Tệp đã đổi.')
                target = backup/(i+'.md')
                shutil.move(p,target)
                moved.append((p,target))
                if digest(target.read_bytes())!=data['files'][i]['sha']:
                    raise ValueError('Tệp thay đổi khi dọn.')
                cache = core.FILES/(i+'.md')
                if data['files'][i].get('cache') and safe(cache) and cache.exists():
                    saved = backup/(i+'.cache')
                    shutil.move(cache,saved)
                    moved.append((cache,saved))
                con.execute('DELETE FROM items WHERE id=?',(i,))
            for tid in result['cards']:
                con.execute('DELETE FROM tasks WHERE id=? AND lite_sample=1',(tid,))
            if result['project']:
                registry.save_registry(dict(reg,projects=[x for x in reg['projects'] if x!=data['project']]))
            data['phase']='cleaned'
            record(con,data)
            con.commit()
        except Exception:
            con.rollback()
            for p,hidden in moved:
                if not p.exists():
                    shutil.move(hidden,p)
            if result['project'] and data.get('project') not in check_registry()['projects']:
                registry.save_registry(reg)
            raise
        folder = root/'projects'/PID
        if result['project'] and safe(folder):
            try:
                folder.rmdir()  # only if still empty
            except OSError:
                pass
        return dict(ok=True,backup=str(backup))
