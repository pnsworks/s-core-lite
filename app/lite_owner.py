"""Windows owner verification. Credentials stay in native memory, never HTTP/logs.

Uses the Windows credentials dialog and LogonUser, then compares token SIDs.
A password is required; a Windows Hello PIN is not a password. Cancel, another
account, a hidden desktop or an API error all deny approval.
"""
import ctypes as C
from ctypes import wintypes as W
import sys


def verify(reason):
    if sys.platform != 'win32':
        return False
    try:
        return _verify_windows(str(reason)[:500])
    except (OSError, ValueError):
        return False


def _verify_windows(reason):
    kernel = C.WinDLL('kernel32', use_last_error=True)
    advapi = C.WinDLL('advapi32', use_last_error=True)
    user = C.WinDLL('user32', use_last_error=True)
    cred = C.WinDLL('credui', use_last_error=True)
    ole = C.WinDLL('ole32', use_last_error=True)

    class Info(C.Structure):
        _fields_ = [('cbSize', W.DWORD), ('hwndParent', W.HWND),
                    ('pszMessageText', W.LPCWSTR), ('pszCaptionText', W.LPCWSTR),
                    ('hbmBanner', W.HBITMAP)]

    class Flags(C.Structure):
        _fields_ = [('fInherit', W.BOOL), ('fReserved', W.BOOL), ('dwFlags', W.DWORD)]

    class TokenUser(C.Structure):
        _fields_ = [('Sid', C.c_void_p), ('Attributes', W.DWORD)]

    kernel.GetCurrentProcess.restype = W.HANDLE
    kernel.CloseHandle.argtypes = [W.HANDLE]
    user.GetProcessWindowStation.restype = W.HANDLE
    user.GetUserObjectInformationW.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.POINTER(W.DWORD)]
    flags, needed = Flags(), W.DWORD()
    if not user.GetUserObjectInformationW(user.GetProcessWindowStation(), 1, C.byref(flags), C.sizeof(flags), C.byref(needed)) or not flags.dwFlags & 1:
        return False
    advapi.OpenProcessToken.argtypes = [W.HANDLE, W.DWORD, C.POINTER(W.HANDLE)]
    advapi.GetTokenInformation.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.POINTER(W.DWORD)]
    advapi.EqualSid.argtypes = [C.c_void_p, C.c_void_p]
    advapi.LogonUserW.argtypes = [W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, W.DWORD, W.DWORD, C.POINTER(W.HANDLE)]
    cred.CredUIPromptForWindowsCredentialsW.argtypes = [C.POINTER(Info), W.DWORD, C.POINTER(W.ULONG), C.c_void_p, W.ULONG, C.POINTER(C.c_void_p), C.POINTER(W.ULONG), C.POINTER(W.BOOL), W.DWORD]
    cred.CredUIPromptForWindowsCredentialsW.restype = W.DWORD
    cred.CredUnPackAuthenticationBufferW.argtypes = [W.DWORD, C.c_void_p, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD), W.LPWSTR, C.POINTER(W.DWORD), W.LPWSTR, C.POINTER(W.DWORD)]
    ole.CoTaskMemFree.argtypes = [C.c_void_p]

    current, verified = W.HANDLE(), W.HANDLE()
    blob, size, package, save = C.c_void_p(), W.ULONG(), W.ULONG(), W.BOOL(False)
    buffers = []
    try:
        if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 8, C.byref(current)):
            return False
        info = Info(C.sizeof(Info), None, reason + '\nNhập mật khẩu tài khoản Windows đang chạy Lite (không dùng mã PIN).', 'S Core Lite — xác thực chủ sở hữu', None)
        # GENERIC returns a username/password; no save checkbox, no credential storage.
        if cred.CredUIPromptForWindowsCredentialsW(C.byref(info), 0, C.byref(package), None, 0, C.byref(blob), C.byref(size), C.byref(save), 1) != 0:
            return False
        lengths = [W.DWORD(1024), W.DWORD(1024), W.DWORD(1024)]
        buffers = [C.create_unicode_buffer(n.value) for n in lengths]
        if not cred.CredUnPackAuthenticationBufferW(0, blob, size, buffers[0], C.byref(lengths[0]), buffers[1], C.byref(lengths[1]), buffers[2], C.byref(lengths[2])):
            return False
        # Never convert the password buffer to a Python string.
        if not advapi.LogonUserW(buffers[0], buffers[1].value or None, buffers[2], 2, 0, C.byref(verified)):
            return False
        def sid_buffer(token):
            length = W.DWORD()
            advapi.GetTokenInformation(token, 1, None, 0, C.byref(length))
            if not length.value:
                raise OSError('Token information unavailable')
            buf = C.create_string_buffer(length.value)
            if not advapi.GetTokenInformation(token, 1, buf, length, C.byref(length)):
                raise OSError('Token information unavailable')
            return buf
        left, right = sid_buffer(current), sid_buffer(verified)
        return bool(advapi.EqualSid(C.cast(left, C.POINTER(TokenUser)).contents.Sid, C.cast(right, C.POINTER(TokenUser)).contents.Sid))
    finally:
        for buf in buffers:
            C.memset(C.addressof(buf), 0, C.sizeof(buf))
        if blob:
            C.memset(blob, 0, size.value)
            ole.CoTaskMemFree(blob)
        for handle in (current, verified):
            if handle:
                kernel.CloseHandle(handle)
