"""Owner-only planning of existing File-First mappings. Never accept client paths."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import shutil
import sys

import lite_storage
import lite_layout

RESERVE = 16 * 1024 ** 2


def suitable(drive):
    import ctypes
    if ctypes.windll.kernel32.GetDriveTypeW(str(drive)) != 3:
        return False
    target = drive / 's-core-lite'
    if target.exists() and (linked(target) or not target.is_dir() or any(target.iterdir())):
        return False
    return (os.access(target if target.exists() else drive, os.W_OK)
            and shutil.disk_usage(drive).free >= RESERVE)


def suggestion(home, windows, check=suitable):
    if windows:
        drive = type(home)('D:/')
        try:
            if check(drive):
                return drive / 's-core-lite'
        except OSError:
            pass
    return home / 's-core-lite'


def overlap(a, b):
    return a == b or a in b.parents or b in a.parents


def linked(p):
    return p.is_symlink() or getattr(p, 'is_junction', lambda: False)()


def plan(core, con, root, dest=None):
    engine = core.fwe
    cfg = engine.get_folder_settings(con)
    base = Path(cfg['workspace_root'])
    workspace = lite_layout.workspace(root)
    legacy = workspace != root
    flatten = legacy and dest is not None
    docs = []
    memory = (workspace / 'memory').resolve()
    errors, create, rows, seen = [], [], [], set()
    additions = {}
    free = shutil.disk_usage(root).free
    if free < RESERVE or not os.access(root, os.W_OK | os.X_OK):
        errors.append(f'Cần quyền ghi và ít nhất 16 MiB trống tại {root}')
    if (not legacy and linked(workspace/'projects')) or linked(workspace) or linked(workspace/'memory') or linked(workspace/'memory/entries'):
        errors.append(f'Kiểm tra liên kết trong {workspace} trước khi thiết lập.')
    if not base.is_absolute() or set(cfg['folders']) - set(engine.SECTION_NAMES):
        errors.append('Kiểm tra thư mục nguồn trong Tùy chỉnh nâng cao.')
    for key, name in engine.SECTION_NAMES.items():
        default = engine.DEFAULT_SETTINGS['folders'][key]
        rel = cfg['folders'].get(key)
        if not rel:
            rel = additions[key] = default if base == workspace else str(workspace/default)
        path = base / rel
        resolved = path.resolve()
        if resolved in seen or overlap(memory, resolved) or linked(path) or not path.is_absolute():
            errors.append(f'Nguồn trùng, liên kết hoặc chạm Bộ nhớ riêng tại {path}')
        seen.add(resolved)
        if not path.exists() and path == workspace/default and os.access(path.parent, os.W_OK | os.X_OK):
            create.append(str(path))
        elif not path.is_dir() or not os.access(path, os.R_OK | os.X_OK):
            errors.append(f'Không đọc được thư mục {path}')
        elif path == workspace/default and not os.access(path, os.W_OK):
            errors.append(f'Thiếu quyền ghi tại {path}')
        if path.is_dir():
            for file in engine._section_files(key, path):
                if not file.is_file() or not os.access(file, os.R_OK) or resolved not in file.resolve().parents:
                    errors.append(f'Kiểm tra tệp hoặc liên kết {file}')
                    break
        rows.append(dict(name=name, path=str(resolved), count=cfg['status'].get(key, {}).get('md_count', 0),
                         connect=key in additions))
    for extra in cfg['extra_rules_status']:
        path = Path(extra['abs_path'])
        if (not extra['exists'] or not extra['valid_target'] or not os.access(path, os.R_OK | os.X_OK)
                or overlap(memory, path)):
            errors.append(f'Kiểm tra nguồn bổ sung {path}')
        elif any(path not in f.resolve().parents or not os.access(f, os.R_OK)
                 for f, _ in engine._extra_rule_files(path, extra['filenames'])):
            errors.append(f'Kiểm tra tệp hoặc liên kết trong {path}')
        rows.append(dict(name=engine.SECTION_NAMES.get(extra['target_section'],'Nguồn bổ sung')+' · '+', '.join(extra['filenames']),
                         path=str(path), count=extra['md_count'], extra=True))
    private = workspace/'memory/entries'
    if not private.exists() and os.access(private.parent if private.parent.exists() else workspace, os.W_OK | os.X_OK):
        create.append(str(private))
    elif not private.is_dir():
        errors.append(f'Kiểm tra {private}')
    target = suggestion(Path.home(), sys.platform == 'win32')
    if dest:
        try:
            if linked(dest) or dest.resolve() != dest:
                raise ValueError('Đích là liên kết. Hãy chọn thư mục cục bộ khác.')
            if flatten:
                docs = lite_layout.migration(root)
                targets = {r['target_section'] for r in cfg['extra_rules']}
                for key, names in lite_layout.PROJECT_RULES.items():
                    if key not in targets:
                        rows.append(dict(name=engine.SECTION_NAMES[key]+' · '+', '.join(names),
                                         path=str(workspace/'projects'), extra=True, connect=True,
                                         count=len(engine._extra_rule_files(workspace/'projects', names))))
            info = lite_storage.preview(root, dest, allow_new=dest in (target, Path.home() / "s-core-lite"))
            if shutil.disk_usage(dest if dest.exists() else dest.parent).free < 2 * info['bytes'] + RESERVE:
                raise ValueError('Không đủ dung lượng dự phòng cho bản sao và dữ liệu.')
        except (ValueError, OSError) as exc:
            errors.append(f'{dest} · {exc}')
    for row in rows:
        p = Path(row['path'])
        after = lite_layout.mapped(p, root, dest, flatten) if dest else p
        if flatten and not row.get('extra') and p == workspace/'projects':
            after = after/'md'
        row['after'] = str(after)
    result = dict(root=str(root), destination=str(dest or root), suggested=str(target),
                  rows=rows, create=create, errors=errors, additions=additions, legacy=legacy, docs=docs)
    result['revision'] = hashlib.sha256(json.dumps([result, cfg], sort_keys=True).encode()).hexdigest()
    result['free'] = free
    return result


def setup(core, root, dest=None, revision=None):
    with closing(core.connect()) as con:
        before = plan(core, con, root, dest)
        if revision is None:
            return before
        if before['errors'] or revision != before['revision']:
            raise ValueError('Thư mục đã thay đổi hoặc có xung đột. Hãy xem trước lại.')
        for name in before['create']:
            Path(name).mkdir(parents=True, exist_ok=True)
        if before['additions']:
            core.fwe.save_folder_settings(con, {'folders': before['additions']})
        stats = core.fwe.scan_and_index_files(con, files_dir=core.FILES, force=True, prune=False)
        after = plan(core, con, root, dest)
        if (after['errors'] or after['create'] or after['additions'] or stats['errors']
                or [r['path'] for r in before['rows']] != [r['path'] for r in after['rows']]):
            raise ValueError('Chưa xác minh được toàn bộ nguồn sau quét. Kiểm tra quyền và xem trước lại.')
        after['stats'] = stats
    if dest:
        after['transfer'] = lite_storage.relocate(core, root, dest, flatten=before['legacy'])
    return after
