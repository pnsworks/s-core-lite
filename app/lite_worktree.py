"""Create a worktree for one trusted project, without an HTTP write endpoint."""
import argparse
from pathlib import Path
import worktree_manager as wt


def create(project, task):
    repo = Path(project).resolve(strict=True)
    if not (repo / '.git').is_dir() or (repo / '.git').is_symlink():
        raise ValueError('Select a local Git project root')
    code = wt.ma_the_chuan(task)
    runs = repo.parent / ('.' + repo.name + '-worktrees')
    if runs.is_symlink() or getattr(runs, 'is_junction', lambda: False)():
        raise ValueError('Unsafe worktree directory')
    runs.mkdir(exist_ok=True)
    dest = runs / code
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    branch = wt.ten_nhanh(code)
    result = wt._chay_git(['worktree','add','-b',branch,str(dest),'HEAD'], cwd=repo)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('task')
    args = parser.parse_args()
    print(create(args.project, args.task))
