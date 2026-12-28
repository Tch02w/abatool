"""Hold a verified file pair against writers during optional Windows cleanup."""
from __future__ import annotations

import ctypes
import msvcrt
import os
import stat
from _winapi import GENERIC_READ, OPEN_EXISTING, CloseHandle, CreateFile
from ctypes import wintypes
from pathlib import Path
from typing import BinaryIO

_DELETE = 0x10000
_SHARE_READ = 1
_OPEN_REPARSE_POINT = 0x00200000
_FILE_DISPOSITION_INFO = 4


def open_for_cleanup(path: Path, *, source: bool) -> BinaryIO:
    # Never request delete-on-close. Cancellation, a crash or a bad digest must
    # leave the file intact. Deny concurrent write/delete access on both handles.
    access = GENERIC_READ | (_DELETE if source else 0)
    handle = CreateFile(str(path), access, _SHARE_READ, 0, OPEN_EXISTING, _OPEN_REPARSE_POINT, 0)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        CloseHandle(handle)
        raise
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError(f"归档清理对象不是普通文件或含重解析点：{path}")
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


def remove_verified_source(stream: BinaryIO) -> None:
    """Mark only the already checked source handle for removal on close."""
    set_info = ctypes.WinDLL("kernel32", use_last_error=True).SetFileInformationByHandle
    set_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    set_info.restype = wintypes.BOOL
    delete = ctypes.c_ubyte(1)
    if not set_info(msvcrt.get_osfhandle(stream.fileno()), _FILE_DISPOSITION_INFO,
                    ctypes.byref(delete), ctypes.sizeof(delete)):
        raise ctypes.WinError(ctypes.get_last_error())
