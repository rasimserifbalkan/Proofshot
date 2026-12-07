"""Windows Job Object: every process started inside dies when the job handle closes.

Why: Popen.terminate() stops only Edge's launcher; the real browser and its children kept running
(experiments left ~70 orphan msedge.exe, 2026-09-29). With JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE the whole tree
goes, even if Proofshot itself crashes (Windows closes the handle then).
"""

import ctypes
import logging
import subprocess
import time
from ctypes import wintypes

_log = logging.getLogger(__name__)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_ntdll = ctypes.WinDLL("ntdll")
_ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JobObjectExtendedLimitInformation = 9
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001
PROCESS_SUSPEND_RESUME = 0x0800
CREATE_SUSPENDED = 0x00000004


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [(ad, ctypes.c_ulonglong) for ad in ("ro", "wo", "oo", "rt", "wt", "ot")]


class _BASIC(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _EXTENDED(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BASIC), ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


JobObjectBasicProcessIdList = 3
SYNCHRONIZE = 0x00100000
_k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_k32.WaitForSingleObject.restype = wintypes.DWORD
_k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                           ctypes.c_void_p]
_k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
_k32.CreateJobObjectW.restype = wintypes.HANDLE
_k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


class IsNesnesi:
    """Start a process tree that cannot outlive this object. Use as a context manager or call kapat()."""

    def __init__(self):
        self._tutamac = _k32.CreateJobObjectW(None, None)
        if not self._tutamac:
            raise ctypes.WinError(ctypes.get_last_error())
        bilgi = _EXTENDED()
        bilgi.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not _k32.SetInformationJobObject(self._tutamac, JobObjectExtendedLimitInformation,
                                            ctypes.byref(bilgi), ctypes.sizeof(bilgi)):
            hata = ctypes.WinError(ctypes.get_last_error())
            _k32.CloseHandle(self._tutamac)
            raise hata

    def baslat(self, komut):
        """Start `komut` suspended, put it in the job, then let it run: no child can be created before
        the job holds the process, so no child can escape it."""
        # stdin too: a windowed (console-less) build has no valid stdin to inherit (talimat §18, OSError winerror 6)
        try:
            surec = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=CREATE_SUSPENDED)
        except OSError as hata:  # codes only: the command line holds the user's profile path
            _log.error("process start failed: winerror=%s errno=%s", getattr(hata, "winerror", None), hata.errno)
            raise
        tut = _k32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_SUSPEND_RESUME, False, surec.pid)
        try:
            if not tut or not _k32.AssignProcessToJobObject(self._tutamac, tut):
                hata = ctypes.WinError(ctypes.get_last_error())
                surec.kill()
                raise hata
            if _ntdll.NtResumeProcess(tut) != 0:  # Popen does not keep the main thread handle to resume
                surec.kill()
                raise OSError("process could not be resumed")
        finally:
            if tut:
                _k32.CloseHandle(tut)
        return surec

    def surec_kimlikleri(self):
        """Process ids currently in the job."""
        sinif = type("_LISTE", (ctypes.Structure,), {"_fields_": [
            ("NumberOfAssignedProcesses", wintypes.DWORD), ("NumberOfProcessIdsInList", wintypes.DWORD),
            ("ProcessIdList", ctypes.c_size_t * 1024)]})
        liste = sinif()
        if not _k32.QueryInformationJobObject(self._tutamac, JobObjectBasicProcessIdList, ctypes.byref(liste),
                                              ctypes.sizeof(liste), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return [int(liste.ProcessIdList[i]) for i in range(liste.NumberOfProcessIdsInList)]

    def kapat(self, bekle=10):
        """End every process of the job and wait until each one has really exited, then close the handle.
        Waiting matters: a browser that is still ending holds its profile, and the next start with the same
        profile hands over to it and quits, so the DevTools port never opens (back-to-back starts failed 5 of 10
        times after 30 s, 2026-09-30). The job's active-process count drops at once and is not an exit signal:
        the process handles are waited on instead."""
        if not self._tutamac:
            return
        tutamaclar = [t for t in (_k32.OpenProcess(SYNCHRONIZE, False, k) for k in self.surec_kimlikleri()) if t]
        _k32.TerminateJobObject(self._tutamac, 1)
        son = time.monotonic() + bekle
        kalan = 0
        for tut in tutamaclar:
            if _k32.WaitForSingleObject(tut, max(0, int((son - time.monotonic()) * 1000))) != 0:
                kalan += 1
            _k32.CloseHandle(tut)
        if kalan:
            _log.warning("job: %d processes still ending after %s s", kalan, bekle)
        _k32.CloseHandle(self._tutamac)
        self._tutamac = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kapat()
