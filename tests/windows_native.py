"""Run source checks locally on an Intel/AMD Windows PC with Python 3.12."""
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows required. Native Windows validation has not run.')
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as cpu:
        vendor = winreg.QueryValueEx(cpu, 'VendorIdentifier')[0]
        cpu_name = winreg.QueryValueEx(cpu, 'ProcessorNameString')[0].strip()
    arch = os.environ.get('PROCESSOR_ARCHITEW6432') or os.environ.get('PROCESSOR_ARCHITECTURE', '')
    if vendor not in ('GenuineIntel', 'AuthenticAMD') or arch.upper() != 'AMD64':
        raise SystemExit('Intel or AMD x64 Windows required. Do not count Windows ARM emulation.')
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32 or sys.flags.optimize:
        raise SystemExit('Use 64-bit Python 3.12 without optimization.')
    if not shutil.which('git'):
        raise SystemExit('Git must be on PATH.')
    print(platform.platform(), cpu_name, platform.python_version(), sqlite3.sqlite_version, flush=True)
    root = Path(__file__).resolve().parents[1]
    subprocess.run(['git', '--version'], check=True)
    for script in ('assets.py', 'language_coverage.py', 'languages.py', 'smoke.py'):
        subprocess.run([sys.executable, '-X', 'utf8', '-B', str(root / 'tests' / script)], cwd=root, check=True)
    print('Automated checks passed. Confirm physical hardware and test both languages in a browser separately.')


if __name__ == '__main__':
    main()
