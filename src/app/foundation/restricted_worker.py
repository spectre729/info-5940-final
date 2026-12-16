"""Windows review worker: remove admin access before starting Python.

The collector opens a private duplex Win32 pipe pair. Only the application
endpoint is inherited. No listener, service install or network credential.
"""
import ctypes as c
import os
import subprocess
import sys
from ctypes import wintypes as w
from multiprocessing import Pipe
from pathlib import Path

from app.foundation.review_budget import check

HANDLE = w.HANDLE
DWORD = w.DWORD
PTR = c.c_void_p


class Sid(c.Structure):
    _fields_ = [("sid", PTR), ("attributes", DWORD)]


class Startup(c.Structure):
    _fields_ = [("cb", DWORD), ("reserved", PTR), ("desktop", PTR), ("title", PTR),
                ("fields", DWORD * 8), ("show", w.WORD), ("size", w.WORD), ("more", PTR),
                ("stdin", HANDLE), ("stdout", HANDLE), ("stderr", HANDLE), ("attrs", PTR)]


class Process(c.Structure):
    _fields_ = [("process", HANDLE), ("thread", HANDLE), ("pid", DWORD), ("tid", DWORD)]


def ok(value):
    if not value:
        raise c.WinError(c.get_last_error())


def restricted_child(mode, journal):
    """Use an unprivileged primary token, not temporary thread impersonation."""
    check(os.name == "nt" and mode in ("verify", "provision", "open", "rehearse", "extend"))
    kernel = c.WinDLL("kernel32", use_last_error=True)
    adv = c.WinDLL("advapi32", use_last_error=True)
    parent, child = Pipe()
    original, reduced = HANDLE(), HANDLE()
    pi = Process()
    startup = Startup()
    startup.cb = c.sizeof(startup)
    desktop = c.create_unicode_buffer(r"winsta0\default")
    startup.desktop = c.addressof(desktop)
    try:
        ok(adv.OpenProcessToken(HANDLE(-1), 0x0002 | 0x0008 | 0x0001 | 0x0080, c.byref(original)))
        admin, size = c.create_string_buffer(68), DWORD(68)
        ok(adv.CreateWellKnownSid(26, None, admin, c.byref(size)))  # Builtin Administrators
        deny = Sid(c.addressof(admin), 0)
        user = c.create_string_buffer(1024)
        ok(adv.GetTokenInformation(original, 1, user, len(user), c.byref(size)))
        ok(adv.CreateRestrictedToken(original, 1, 1, c.byref(deny), 0, None, 0, None, c.byref(reduced)))
        # Elevated shells default new objects to Administrators-only. Grant
        # this worker access to its own startup objects and make it their owner.
        owner = PTR(Sid.from_buffer(user).sid)
        ok(adv.SetTokenInformation(reduced, 4, c.byref(owner), c.sizeof(owner)))
        user_sid = w.LPWSTR()
        ok(adv.ConvertSidToStringSidW(owner, c.byref(user_sid)))
        descriptor = PTR()
        try:
            permissions = f"D:(A;;GA;;;{user_sid.value})(A;;GA;;;SY)"
            ok(adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(
                permissions, 1, c.byref(descriptor), None))
            acl, present, defaulted = PTR(), w.BOOL(), w.BOOL()
            ok(adv.GetSecurityDescriptorDacl(descriptor, c.byref(present), c.byref(acl),
                                              c.byref(defaulted)))
            ok(adv.SetTokenInformation(reduced, 6, c.byref(acl), c.sizeof(acl)))
        finally:
            kernel.LocalFree(descriptor)
            kernel.LocalFree(user_sid)
        n = c.c_size_t()
        kernel.InitializeProcThreadAttributeList(None, 1, 0, c.byref(n))
        attrs = c.create_string_buffer(n.value)
        ok(kernel.InitializeProcThreadAttributeList(attrs, 1, 0, c.byref(n)))
        startup.attrs = c.addressof(attrs)
        handle = HANDLE(child.fileno())
        os.set_handle_inheritable(handle.value, True)
        ok(kernel.UpdateProcThreadAttribute(attrs, 0, 0x00020002, c.byref(handle),
                                            c.sizeof(handle), None, None))
        # The venv redirector may discard pipe handles. Use the same base
        # interpreter with the locked venv and the checkout explicitly selected.
        repo = Path(__file__).resolve().parents[3]
        paths = [str(repo / "src"), str(Path(sys.prefix) / "Lib" / "site-packages")]
        if mode == "rehearse":
            paths.append(str(repo / "tests" / "integration"))
        code = f"""import sys
sys.path[:0]={paths!r}
try:
    from app.academic_review import worker
    worker()
except Exception as exc:
    from multiprocessing.connection import PipeConnection
    import json
    PipeConnection(int(sys.argv[1])).send_bytes(json.dumps(["failure",type(exc).__name__,getattr(exc,"name",None)]).encode())
    raise SystemExit(1)
"""
        exe = sys._base_executable
        command = subprocess.list2cmdline(
            [exe, "-I", "-B", "-c", code, str(handle.value), mode, str(journal)])
        ok(adv.CreateProcessAsUserW(reduced, exe, c.create_unicode_buffer(command),
                                   None, None, True, 0x08080000, None, str(repo),
                                   c.byref(startup), c.byref(pi)))
        return parent, HANDLE(pi.process)
    finally:
        if startup.attrs:
            kernel.DeleteProcThreadAttributeList(attrs)
        for token in (original, reduced, HANDLE(pi.thread)):
            if token:
                kernel.CloseHandle(token)
        child.close()


def assert_isolated(journal):
    """Probe actual permissions, without changing any file or its contents."""
    check(not c.windll.shell32.IsUserAnAdmin())
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = HANDLE
    for path in (journal.parent, journal):
        # read, write, append, delete, edit ACL, take ownership
        for right in (1, 2, 4, 0x10000, 0x40000, 0x80000):
            handle = kernel.CreateFileW(str(path), right, 7, None, 3, 0x02000000, None)
            if handle != HANDLE(-1).value:
                kernel.CloseHandle(HANDLE(handle))
                raise PermissionError("Unprotected receipt store")
            check(c.get_last_error() == 5)
