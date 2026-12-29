import platform, sys
VERSION='0.2.11'
SEQUENCE=17

def platform_id():
    return sys.platform + '-' + platform.machine().lower()
