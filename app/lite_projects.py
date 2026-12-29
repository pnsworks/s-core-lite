"""Project registration retained independently of the removed AI runner."""
import projects_registry as registry
from pathlib import Path
import uuid
import os
PATHS={'/api/agent/projects','/api/agent/projects/add','/api/agent/projects/rename'}
def list_projects():
    result=registry.liet_ke()
    for project in result.get('projects',[]): project['co_tu_lam']=False
    return result
def update(path,data):
    if path.endswith('/add'):
        folder=Path(str(data.get('path') or '')).expanduser()
        if not str(data.get('path') or '').strip():raise ValueError('Chọn thư mục dự án.')
        reserved = registry.projects_dir()/'md'
        if registry.projects_dir().parent == Path(os.environ["S_CORE_LITE_DATA"]) and folder.resolve() == reserved.resolve():
            raise ValueError('projects/md dành cho tài liệu. Chọn tên dự án khác.')
        if data.get('create_folder'):
            if folder.exists():raise ValueError('Thư mục đã tồn tại; hãy chọn dùng thư mục có sẵn.')
            folder.mkdir(parents=True)
        for old in registry.load_registry().get('projects',[]):
            if Path(old.get('duong_dan','')).resolve()==folder.resolve():return {'ok':True,'project':old}
        pid=str(data.get('id') or ('project-'+uuid.uuid4().hex[:12]))
        if registry.get_project(pid):raise ValueError('Mã dự án đã tồn tại.')
        project=registry.them_du_an(str(folder),id=pid,ten=data.get('name'),co_tu_lam=False)
    elif path.endswith('/rename'):
        project=registry.doi_ten_hien_thi(str(data.get('id') or ''),str(data.get('ten') or data.get('name') or ''))
    else: raise ValueError('Thao tác dự án không hợp lệ.')
    return {'ok':True,'project':project}
