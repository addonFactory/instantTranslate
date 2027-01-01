# tinytranslate/binding.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


import ctypes
import os
import platform
import sys
import sysconfig

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
LIBRARY_NAME = "tinytranslate"
LIBRARY_PREFIXES = {"win": "", "linux": "lib"}
LIBRARY_SUFFIXES = {"win": ".dll", "linux": ".so"}
PLATFORMS = {
    "win32": ("win", "x86"),
    "win-amd64": ("win", "x64"),
    "win-arm64": ("win", "arm64"),
    "linux-x86_64-64bit": ("linux", "x64"),
    "linux-aarch64-64bit": ("linux", "arm64"),
}
ERROR_BUFFER_SIZE = 512
LANGUAGE_CODE_SIZE = 16


class TinytranslateError(Exception):
    pass


class Detection(ctypes.Structure):
    _fields_ = [
        ("lang", ctypes.c_char * LANGUAGE_CODE_SIZE),
        ("probability", ctypes.c_float),
    ]


def is64Bit():
    return ctypes.sizeof(ctypes.c_void_p) == 8


def platformTag():
    if sys.platform == "win32":
        return sysconfig.get_platform()
    bits = 64 if is64Bit() else 32
    return f"{sys.platform}-{platform.machine().lower()}-{bits}bit"


def libraryFileName(system):
    return f"{LIBRARY_PREFIXES[system]}{LIBRARY_NAME}{LIBRARY_SUFFIXES[system]}"


def libraryPath():
    tag = platformTag()
    if tag not in PLATFORMS:
        raise TinytranslateError(f"no tinytranslate library for {tag}")
    system, architecture = PLATFORMS[tag]
    return os.path.join(PACKAGE_DIR, system, architecture, libraryFileName(system))


HANDLE = ctypes.c_void_p
TEXT = ctypes.c_char_p
SIZE = ctypes.c_size_t
SIGNATURES = {
    "tinytranslate_version": (ctypes.c_uint32, ()),
    "tinytranslate_ctrl_mask_for_locale": (ctypes.c_uint16, (TEXT,)),
    "tinytranslate_core_load_file": (HANDLE, (TEXT, ctypes.c_char_p, SIZE)),
    "tinytranslate_core_free": (None, (HANDLE,)),
    "tinytranslate_load_file": (
        HANDLE,
        (HANDLE, TEXT, TEXT, TEXT, TEXT, ctypes.c_char_p, SIZE),
    ),
    "tinytranslate_free": (None, (HANDLE,)),
    "tinytranslate_set_threads": (None, (HANDLE, ctypes.c_uint32)),
    "tinytranslate_translate_ex": (
        ctypes.c_void_p,
        (
            HANDLE,
            TEXT,
            SIZE,
            ctypes.c_int,
            ctypes.c_uint32,
            ctypes.c_uint16,
            HANDLE,
            ctypes.POINTER(SIZE),
        ),
    ),
    "tinytranslate_string_free": (None, (ctypes.c_void_p,)),
    "tinytranslate_cancel_new": (HANDLE, ()),
    "tinytranslate_cancel_set": (None, (HANDLE,)),
    "tinytranslate_cancel_free": (None, (HANDLE,)),
    "tinytranslate_detector_load": (
        HANDLE,
        (ctypes.c_char_p, SIZE, ctypes.c_char_p, SIZE),
    ),
    "tinytranslate_detect": (
        SIZE,
        (HANDLE, TEXT, SIZE, ctypes.POINTER(Detection), SIZE),
    ),
}


def encodePath(path):
    return os.fspath(path).encode("utf-8")


def encodeText(text):
    return text.encode("utf-8", "replace")


class Library:
    def __init__(self, dll):
        self._dll = dll
        for name, (restype, argtypes) in SIGNATURES.items():
            function = getattr(dll, name)
            function.restype = restype
            function.argtypes = argtypes

    @classmethod
    def load(cls, path=None):
        path = path or libraryPath()
        try:
            dll = ctypes.CDLL(path)
        except OSError as error:
            raise TinytranslateError(f"cannot load {path}: {error}") from error
        try:
            return cls(dll)
        except AttributeError as error:
            raise TinytranslateError(
                f"{path} is not a compatible tinytranslate: {error}"
            ) from error

    def version(self):
        return self._dll.tinytranslate_version()

    def ctrlMaskForLocale(self, locale):
        return self._dll.tinytranslate_ctrl_mask_for_locale(locale.encode("ascii"))

    def _load(self, what, function, *args):
        error = ctypes.create_string_buffer(ERROR_BUFFER_SIZE)
        handle = function(*args, error, ERROR_BUFFER_SIZE)
        if not handle:
            reason = error.value.decode("utf-8", "replace") or "unknown error"
            raise TinytranslateError(f"cannot load {what}: {reason}")
        return handle

    def loadCore(self, path):
        return self._load(
            os.path.basename(path),
            self._dll.tinytranslate_core_load_file,
            encodePath(path),
        )

    def freeCore(self, handle):
        self._dll.tinytranslate_core_free(handle)

    def loadTranslator(
        self, core, sourceEmbedding, sourceInput, targetEmbedding, targetOutput
    ):
        paths = (sourceEmbedding, sourceInput, targetEmbedding, targetOutput)
        return self._load(
            f"{os.path.basename(sourceInput)} and {os.path.basename(targetOutput)}",
            self._dll.tinytranslate_load_file,
            core,
            *map(encodePath, paths),
        )

    def freeTranslator(self, handle):
        self._dll.tinytranslate_free(handle)

    def setThreads(self, handle, threads):
        self._dll.tinytranslate_set_threads(handle, threads)

    def translate(self, handle, text, beam, ctrlMask, cancel=None):
        data = encodeText(text)
        if not data:
            return ""
        length = SIZE(0)
        result = self._dll.tinytranslate_translate_ex(
            handle, data, len(data), 0, beam, ctrlMask, cancel, ctypes.byref(length)
        )
        if not result:
            if cancel is not None and cancel.isSet:
                return None
            raise TinytranslateError("the translation failed")
        try:
            return ctypes.string_at(result, length.value).decode("utf-8", "replace")
        finally:
            self._dll.tinytranslate_string_free(result)

    def newCancel(self):
        cancel = self._dll.tinytranslate_cancel_new()
        if not cancel:
            raise TinytranslateError("cannot create a cancel flag")
        return CancelFlag(self, cancel)

    def loadDetector(self, data):
        return self._load(
            "the language detector",
            self._dll.tinytranslate_detector_load,
            data,
            len(data),
        )

    def detect(self, handle, text, maxResults):
        data = encodeText(text)
        if not data:
            return []
        results = (Detection * maxResults)()
        count = self._dll.tinytranslate_detect(
            handle, data, len(data), results, maxResults
        )
        return [
            (result.lang.decode("ascii"), float(result.probability))
            for result in results[: min(count, maxResults)]
        ]


class CancelFlag:
    def __init__(self, library, handle):
        self._library = library
        self._handle = handle
        self.isSet = False

    @property
    def _as_parameter_(self):
        return self._handle

    def set(self):
        self.isSet = True
        self._library._dll.tinytranslate_cancel_set(self._handle)

    def free(self):
        handle, self._handle = self._handle, None
        if handle:
            self._library._dll.tinytranslate_cancel_free(handle)
