"""Keep the Anthropic API key in Windows Credential Manager, so it is entered only once
and shared by every project on this PC.

The key sits in your Windows account's credential vault (제어판 → 자격 증명 관리자 →
Windows 자격 증명 → "Anthropic/APIKey"), not in any file. Nothing here prints it.
On other systems (GitHub Actions) load() returns None and the ANTHROPIC_API_KEY secret is used.

Another project: copy this file next to its code, then
    import anthropic, os, keystore
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY") or keystore.load())
"""
import ctypes, sys

TARGET = "Anthropic/APIKey"  # one key for all projects on this PC

if sys.platform == "win32":
    from ctypes import wintypes as W

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [("Flags", W.DWORD), ("Type", W.DWORD), ("TargetName", W.LPWSTR), ("Comment", W.LPWSTR),
                    ("LastWritten", W.FILETIME), ("CredentialBlobSize", W.DWORD),
                    ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", W.DWORD),
                    ("AttributeCount", W.DWORD), ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", W.LPWSTR), ("UserName", W.LPWSTR)]

    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _GENERIC, _PERSIST_LOCAL_MACHINE = 1, 2


def save(key, target=TARGET):
    if sys.platform != "win32":
        raise OSError("Windows only")
    b = key.encode("utf-16-le")
    buf = (ctypes.c_ubyte * len(b)).from_buffer_copy(b)
    c = CREDENTIAL(Type=_GENERIC, TargetName=target, CredentialBlobSize=len(b),
                   CredentialBlob=ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)),
                   Persist=_PERSIST_LOCAL_MACHINE, UserName="anthropic")
    if not _adv.CredWriteW(ctypes.byref(c), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def load(target=TARGET):
    if sys.platform != "win32":
        return None
    p = ctypes.POINTER(CREDENTIAL)()
    if not _adv.CredReadW(target, _GENERIC, 0, ctypes.byref(p)):
        return None
    try:
        c = p.contents
        return ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-16-le") or None
    finally:
        _adv.CredFree(p)


def delete(target=TARGET):
    if sys.platform == "win32":
        _adv.CredDeleteW(target, _GENERIC, 0)
