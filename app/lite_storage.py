"""Verified copy of managed data; old location is retained, never deleted."""
from pathlib import Path
import hashlib,json,os,shutil,sqlite3,tempfile,uuid
from contextlib import closing
import lite_layout

def follow(root):
    root=Path(root).resolve();seen=set()
    while True:
        if root in seen:raise ValueError('Vòng lặp nơi lưu dữ liệu.')
        seen.add(root);pointer=root/'lite-data-location.json'
        if not pointer.exists():return root
        value=json.loads(pointer.read_text(encoding='utf-8'))
        if value.get('product')!='S Core Lite':raise ValueError('Cấu hình nơi lưu không hợp lệ.')
        root=Path(value['root']).resolve()
        if not root.is_dir():raise ValueError('Không tìm thấy ổ hoặc thư mục dữ liệu đã chọn. Không tạo dữ liệu trống thay thế.')


def relocate(core,root,destination,*,flatten=False):
    root=Path(root).resolve();dest=Path(destination).expanduser().resolve()
    if dest==root or root in dest.parents or dest in root.parents:raise ValueError('Chọn thư mục khác, không nằm trong nơi lưu hiện tại.')
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):raise ValueError('Thư mục đích phải trống. Dữ liệu có sẵn không bị ghi đè.')
    docs=lite_layout.migration(root) if flatten else []
    names=(*lite_layout.managed(root),'backups')
    dest.mkdir(parents=True,exist_ok=True)
    stage=dest/('.transfer-'+uuid.uuid4().hex);stage.mkdir()
    moved=[]
    try:
        backup=core.build_full_backup(reason='manual',name='Trước khi đổi nơi lưu')
        preview(root,dest,stage)
        for name in names:
            source=root/name
            if source.is_file():
                shutil.copy2(source,stage/name)
            elif source.exists():
                if any(p.is_symlink() for p in source.rglob('*')):raise ValueError('Không chuyển dữ liệu có liên kết mềm.')
                def skip_runtime(directory, names):
                    if Path(directory) != root/'data':
                        return set()
                    return set(names) & {core.DB.name+suffix for suffix in ('-wal','-shm','-journal')}
                shutil.copytree(source,stage/name,ignore=skip_runtime)
            elif name=='backups':(stage/name).mkdir()
        db=stage/'data'/core.DB.name
        connection=core.connect();target=sqlite3.connect(db)
        try:connection.backup(target);target.commit()
        finally:target.close();connection.close()
        # Rebase only managed path metadata, never arbitrary document content/history.
        def rebase(value):
            if isinstance(value,dict):return {k:rebase(v) for k,v in value.items()}
            if isinstance(value,list):return [rebase(v) for v in value]
            if isinstance(value,str):
                try:
                    if not Path(value).is_absolute():return value
                    return str(lite_layout.mapped(Path(value).resolve(),root,dest,flatten))
                except ValueError:return value
            return value
        with closing(sqlite3.connect(db)) as con:
            for ident,config in con.execute('SELECT id,config_json FROM items').fetchall():
                cfg=rebase(json.loads(config or '{}'))
                if flatten and cfg.get('source_file'):
                    source=Path(cfg['source_file'])
                    if source.is_relative_to(dest):
                        cfg['source_rel']=str(source.relative_to(dest))
                con.execute('UPDATE items SET config_json=? WHERE id=?',(json.dumps(cfg,ensure_ascii=False),ident))
            for key,value in con.execute("SELECT key,value FROM app_settings WHERE key='folder_mappings'").fetchall():
                cfg=rebase(json.loads(value))
                if flatten:lite_layout.convert_settings(cfg,dest)
                con.execute('UPDATE app_settings SET value=? WHERE key=?',(json.dumps(cfg,ensure_ascii=False),key))
            if 'memory_entries' in {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
                for ident,path in con.execute('SELECT id,file_path FROM memory_entries').fetchall():con.execute('UPDATE memory_entries SET file_path=? WHERE id=?',(rebase(path),ident))
            if con.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('Bản sao dữ liệu không toàn vẹn.')
            con.commit()
        registry=lite_layout.workspace(stage)/'projects_registry.json'
        if registry.exists():registry.write_text(json.dumps(rebase(json.loads(registry.read_text(encoding='utf-8'))),ensure_ascii=False),encoding='utf-8')
        # Verify every copied file not deliberately rebased against its original.
        changed={Path('data')/core.DB.name,registry.relative_to(stage)}
        for file in stage.rglob('*'):
            if file.is_file():
                rel=file.relative_to(stage);original=root/rel
                if rel not in changed and original.is_file():
                    if hashlib.sha256(file.read_bytes()).digest()!=hashlib.sha256(original.read_bytes()).digest():raise ValueError('Tệp thay đổi trong lúc chuyển: '+str(rel))
        if flatten:
            lite_layout.flatten_stage(stage,docs)
            names=(*lite_layout.FLAT,'backups')
        if any(p!=stage for p in dest.iterdir()):
            raise ValueError('Thư mục đích đã thay đổi. Dừng chuyển.')
        for name in names:
            if (stage/name).exists():
                (stage/name).rename(dest/name)
                moved.append(dest/name)
        pointer=root/'lite-data-location.json';temp=stage/'location.json'
        temp.write_text(json.dumps({'product':'S Core Lite','root':str(dest)}),encoding='utf-8');os.replace(temp,pointer)
        return {'ok':True,'root':str(dest),'previous':str(root),'backup':backup['path'],'restart':True}
    except Exception:
        for path in reversed(moved):path.rename(stage/path.name)
        raise
    finally:
        if stage.exists():shutil.rmtree(stage)


def select_folder():
    import subprocess, sys
    if sys.platform == 'darwin':
        command = ['/usr/bin/osascript', '-e', 'POSIX path of (choose folder with prompt "Chọn thư mục trống")']
    elif sys.platform == 'win32':
        command = [str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),
                   '-NoProfile', '-STA', '-Command',
                   'Add-Type -AssemblyName System.Windows.Forms; '
                   '$d=New-Object System.Windows.Forms.FolderBrowserDialog; '
                   'if ($d.ShowDialog() -eq "OK") { [Console]::OutputEncoding=[Text.Encoding]::UTF8; '
                   '[Console]::Write($d.SelectedPath) }']
    else:
        raise ValueError('Chưa hỗ trợ bộ chọn thư mục trên máy này.')
    result = subprocess.run(command, capture_output=True)
    if result.returncode or not result.stdout:
        return None
    return Path(result.stdout.decode('utf-8-sig').rstrip('\r\n')).resolve()


def preview(root, dest, stage=None, *, allow_new=False):
    root, dest = Path(root).resolve(), Path(dest).resolve()
    if root == dest or root in dest.parents or dest in root.parents:
        raise ValueError('Thư mục nguồn và đích phải tách biệt.')
    volume = dest
    if allow_new and not dest.exists() and dest.parent.is_dir() and os.access(dest.parent, os.W_OK):
        volume = dest.parent
    elif not dest.is_dir() or any(p != stage for p in dest.iterdir()) or not os.access(dest, os.W_OK):
        raise ValueError('Cần thư mục trống có quyền ghi.')
    total = 0
    for name in (*lite_layout.managed(root),'backups'):
        source = root/name
        if source.is_symlink() or getattr(source, 'is_junction', lambda:False)():
            raise ValueError('Không chuyển dữ liệu có liên kết mềm.')
        if source.is_file():total+=source.stat().st_size
        for entry in source.rglob('*'):
            if entry.is_symlink() or getattr(entry, 'is_junction', lambda:False)():
                raise ValueError('Không chuyển dữ liệu có liên kết.')
            if entry.is_file():
                total += entry.stat().st_size
    if shutil.disk_usage(volume).free < total:
        raise ValueError('Thư mục đích không đủ dung lượng.')
    return {'source':str(root), 'destination':str(dest), 'bytes':total}
