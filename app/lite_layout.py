"""Shared disk layout. Opening an older profile never migrates it."""
from pathlib import Path

SECTIONS = ('projects','rules','knowledge','guides','skills','tasks','memory')
REGISTRIES = ('projects_registry.json','ai_registry.json')
FLAT = ('data', *SECTIONS, 'project-data', *REGISTRIES)
PROJECT_RULES = {
    'guides': ['README.md'],
    'skills': ['SKILL.md','AGENTS.md'],
    'knowledge': ['DESIGN.md','SPEC.md','ARCHITECTURE.md'],
}


def workspace(root):
    root = Path(root)
    old = root/'workspace'
    if old.is_symlink() or getattr(old,'is_junction',lambda:False)():
        raise ValueError(f'Kiểm tra liên kết {old}')
    if old.exists() and (root/'projects/md').is_dir() and (root/'rules').is_dir():
        raise ValueError(f'Có cả hai cây thư mục tại {root}. Kiểm tra kho gốc trước khi mở.')
    if old.exists():
        if not old.is_dir():
            raise ValueError(f'Không mở được {old}')
        return old
    return root


def managed(root):
    return ('data','workspace') if workspace(root) != root else FLAT


def project_rules(source='projects'):
    return [dict(source=str(source), filenames=list(names), target_section=key)
            for key, names in PROJECT_RULES.items()]


def initialize(root):
    ws = workspace(root)
    for name in SECTIONS:
        folder = ws/name
        if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
            raise ValueError(f'Kiểm tra liên kết {folder}')
        folder.mkdir(parents=True, exist_ok=True)
    (ws/'memory/entries').mkdir(exist_ok=True)
    if ws == root:
        md = ws/'projects/md'
        if md.is_symlink() or getattr(md,'is_junction',lambda:False)():
            raise ValueError(f'Kiểm tra liên kết {md}')
        md.mkdir(exist_ok=True)
    return ws


def migration(root):
    """Validate the old tree before copying. Never merge a pre-existing md project."""
    ws = root/'workspace'
    unknown = [p.name for p in ws.iterdir() if p.name not in FLAT[1:] and p.name != '.DS_Store']
    if unknown:
        raise ValueError(f'Cần kiểm tra mục riêng trong {ws}: {unknown[0]}')
    projects = ws/'projects'
    if any(p.name.casefold() == 'md' for p in projects.iterdir()):
        raise ValueError(f'Đã có mục md trong {projects}. Giữ kho cũ và kiểm tra trước khi chuyển.')
    return sorted(p.name for p in projects.iterdir() if p.is_file() and p.suffix.lower()=='.md')


def mapped(path, root, dest, flatten=False):
    if not path.is_relative_to(root):
        return path
    if flatten and path.is_relative_to(root/'workspace'):
        rel = path.relative_to(root/'workspace')
        if rel.parent == Path('projects') and rel.suffix.lower()=='.md' and path.is_file():
            return dest/'projects/md'/rel.name
        return dest/rel
    rel = path.relative_to(root)
    if rel.parts and rel.parts[0] not in (*managed(root),'backups'):
        return path
    return dest/rel


def flatten_stage(stage, docs):
    ws = stage/'workspace'
    for p in ws.iterdir():
        if p.name != '.DS_Store':
            p.rename(stage/p.name)
    md = stage/'projects/md'
    md.mkdir()
    for name in docs:
        (stage/'projects'/name).rename(md/name)


def convert_settings(cfg, dest):
    base = Path(cfg.get('workspace_root', dest))
    folders = cfg.setdefault('folders', {})
    if (base / folders.get('projects','projects')).resolve() == dest/'projects':
        folders['projects'] = 'projects/md' if base == dest else str(dest/'projects/md')
    extras = cfg.setdefault('extra_rules', [])
    targets = {rule['target_section'] for rule in extras}
    for rule in project_rules('projects' if base == dest else dest/'projects'):
        if rule['target_section'] not in targets:
            extras.append(rule)
    return cfg
