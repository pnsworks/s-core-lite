"""One process per data root; duplicate launches reopen the existing UI."""
from pathlib import Path
import json,os,subprocess,sys,webbrowser
import lite_file_lock

def acquire(root,no_browser=False):
    path=Path(root)/'.runtime.lock'
    if path.is_symlink():raise ValueError('Tệp khóa không hợp lệ.')
    handle=path.open('a+b')
    try:lite_file_lock.flock(handle,lite_file_lock.LOCK_EX|lite_file_lock.LOCK_NB)
    except BlockingIOError:
        handle.close()
        try:
            value=json.loads((Path(root)/'runtime.json').read_text());port=int(value['port'])
            if 1024 <= port <= 65535:
                url = 'http://127.0.0.1:' + str(port)
                print('S Core Lite:', url, flush=True)
                if not no_browser:
                    open_window(url)
        except (OSError,ValueError,KeyError):pass
        return None
    return handle


def open_window(url):
    if sys.platform != 'win32':
        return webbrowser.open(url)
    local = Path(os.environ['LOCALAPPDATA'])
    roots = [Path(os.environ[key]) for key in ('ProgramFiles(x86)', 'ProgramFiles') if os.environ.get(key)]
    roots.append(local)
    for relative in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe'):
        for root in roots:
            exe = root / relative
            if not exe.is_file():
                continue
            profile = local / 'SCoreLite-Window' / exe.stem
            try:
                subprocess.Popen([str(exe), '--app=' + url, '--user-data-dir=' + str(profile),
                                  '--no-first-run', '--no-default-browser-check'], close_fds=True)
                return True
            except OSError:
                continue
    from tkinter import messagebox
    messagebox.showerror('S Core Lite', 'Không mở được cửa sổ. Hãy kiểm tra Microsoft Edge hoặc Google Chrome rồi mở lại S Core Lite.')
    return False
