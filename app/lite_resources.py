"""Windows memory counters, no extra dependency."""
import ctypes as C
from ctypes import wintypes as W
def memory_mb():
    class Counters(C.Structure):
        _fields_=[('cb',W.DWORD),('PageFaultCount',W.DWORD)]+[(n,C.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
    class Memory(C.Structure):
        _fields_=[('dwLength',W.DWORD),('dwMemoryLoad',W.DWORD)]+[(n,C.c_ulonglong) for n in ('ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual')]
    kernel=C.WinDLL('kernel32',use_last_error=True)
    psapi=C.WinDLL('psapi',use_last_error=True)
    kernel.GetCurrentProcess.restype=W.HANDLE
    psapi.GetProcessMemoryInfo.argtypes=[W.HANDLE,C.POINTER(Counters),W.DWORD]
    info=Counters(); info.cb=C.sizeof(info)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),C.byref(info),info.cb): raise C.WinError(C.get_last_error())
    mem=Memory(); mem.dwLength=C.sizeof(mem)
    kernel.GlobalMemoryStatusEx.argtypes=[C.POINTER(Memory)]
    if not kernel.GlobalMemoryStatusEx(C.byref(mem)): raise C.WinError(C.get_last_error())
    return info.WorkingSetSize/1048576,round(mem.ullTotalPhys/1048576)
