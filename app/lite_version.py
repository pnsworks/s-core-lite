import platform, sys
VERSION='0.2.13'
SEQUENCE=17

def platform_id():
    return sys.platform + '-' + platform.machine().lower()
