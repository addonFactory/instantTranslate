# tinytranslate/engine.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


from collections import OrderedDict
import gzip
import os
import threading
from time import perf_counter

from logHandler import log

from .binding import PACKAGE_DIR, TinytranslateError, architecture
from .packs import CORE

DETECTOR_PATH = os.path.join(PACKAGE_DIR, "detect.ttpack.gz")
MAX_DETECTIONS = 3
MAX_PAIRS = {"x64": 2, "x86": 1}


def automaticThreads():
    return max(1, (os.cpu_count() or 2) // 2)


class Engine:
    def __init__(self, store, library):
        self.store = store
        self.library = library
        self._lock = threading.Lock()
        self._detectorLock = threading.Lock()
        self._core = None
        self._pairs = OrderedDict()
        self._detector = None
        self._threads = automaticThreads()

    @property
    def loadedPairs(self):
        with self._lock:
            return list(self._pairs)

    def setThreads(self, threads):
        threads = threads or automaticThreads()
        with self._lock:
            self._threads = threads
            for handle in self._pairs.values():
                self.library.setThreads(handle, threads)

    def _translator(self, source, target):
        key = (source.code, target.code)
        handle = self._pairs.get(key)
        if handle is not None:
            self._pairs.move_to_end(key)
            return handle
        library = self.library
        if self._core is None:
            self._core = library.loadCore(self.store.path(CORE))
        while len(self._pairs) >= MAX_PAIRS[architecture()]:
            library.freeTranslator(self._pairs.popitem(last=False)[1])
        started = perf_counter()
        handle = library.loadTranslator(
            self._core,
            self.store.path(source.embedding),
            self.store.path(source.input),
            self.store.path(target.embedding),
            self.store.path(target.output),
        )
        library.setThreads(handle, self._threads)
        self._pairs[key] = handle
        log.debug(
            f"Instant translate: loaded the local pair {key[0]} to {key[1]}"
            f" in {perf_counter() - started:.2f} s"
        )
        return handle

    def preload(self, source, target):
        with self._lock:
            self._translator(source, target)

    def translate(self, source, target, text, beam, ctrlMask, cancel=None):
        with self._lock:
            handle = self._translator(source, target)
            started = perf_counter()
            translation = self.library.translate(handle, text, beam, ctrlMask, cancel)
        log.debug(
            f"Instant translate: translated {len(text)} characters locally with beam {beam}"
            f" in {perf_counter() - started:.2f} s"
        )
        return translation

    def newCancel(self):
        return self.library.newCancel()

    def ctrlMask(self, locale):
        return self.library.ctrlMaskForLocale(locale)

    def detect(self, text):
        with self._detectorLock:
            if self._detector is None:
                try:
                    with gzip.open(DETECTOR_PATH, "rb") as file:
                        data = file.read()
                except OSError as error:
                    raise TinytranslateError(
                        f"cannot read the language detector: {error}"
                    ) from error
                self._detector = self.library.loadDetector(data)
            return self.library.detect(self._detector, text, MAX_DETECTIONS)

    def unloadLanguages(self, codes):
        with self._lock:
            for key in [
                key for key in self._pairs if key[0] in codes or key[1] in codes
            ]:
                self.library.freeTranslator(self._pairs.pop(key))

    def unload(self):
        with self._lock:
            while self._pairs:
                self.library.freeTranslator(self._pairs.popitem()[1])
            if self._core is not None:
                self.library.freeCore(self._core)
                self._core = None
