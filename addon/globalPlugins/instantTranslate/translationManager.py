# translationManager.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from collections import OrderedDict, namedtuple
import threading

from tones import beep

from .providers import getProvider

TRANSLATION_CACHE_SIZE = 100

PROGRESS_BEEP_INTERVAL = 1
PROGRESS_BEEP_PITCH = 500
PROGRESS_BEEP_DURATION = 100

TranslationRequest = namedtuple(
    "TranslationRequest", ("provider", "text", "langFrom", "langTo", "langSwap")
)
TranslationResult = namedtuple(
    "TranslationResult", ("translation", "langTo", "detectedLanguage")
)
TranslationProgress = namedtuple(
    "TranslationProgress", ("done", "total", "remaining", "percent")
)


class ProgressBeeper:
    def __init__(self, interval=PROGRESS_BEEP_INTERVAL):
        self.interval = interval
        self._lock = threading.Lock()
        self._stopEvent = None

    def start(self):
        with self._lock:
            if self._stopEvent is not None:
                return
            stopEvent = self._stopEvent = threading.Event()

        def tick():
            while not stopEvent.wait(self.interval):
                beep(PROGRESS_BEEP_PITCH, PROGRESS_BEEP_DURATION)

        threading.Thread(
            target=tick, daemon=True, name="InstantTranslateProgressBeeper"
        ).start()

    def stop(self):
        with self._lock:
            stopEvent, self._stopEvent = self._stopEvent, None
        if stopEvent is not None:
            stopEvent.set()


class TranslationManager:
    def __init__(self, cacheSize=TRANSLATION_CACHE_SIZE, beeper=None):
        self._cacheSize = cacheSize
        self._cache = OrderedDict()
        self._beeper = beeper or ProgressBeeper()
        self._lock = threading.Lock()
        self._active = set()
        self._beeping = set()

    def translate(self, request, onSuccess, onError, beep=True):
        cached = self._cached(request)
        if cached is not None:
            onSuccess(cached)
            return None

        def succeeded(translator):
            result = TranslationResult(
                translator.translation, translator.langTo, translator.detectedLanguage
            )
            self._remember(request, result)
            onSuccess(result)

        translator = getProvider(request.provider)(
            request.langFrom,
            request.langTo,
            request.text,
            request.langSwap,
            onSuccess=succeeded,
            onError=onError,
            onFinished=self._finished,
        )
        self._start(translator, beep)
        return translator

    def translateAndWait(self, request, beep=True):
        results = []
        translator = self.translate(
            request, results.append, lambda translator: None, beep=beep
        )
        if translator is not None:
            translator.join()
        return results[0] if results else None

    def _cached(self, request):
        with self._lock:
            if request in self._cache:
                self._cache.move_to_end(request)
            return self._cache.get(request)

    def _remember(self, request, result):
        with self._lock:
            self._cache[request] = result
            self._cache.move_to_end(request)
            if len(self._cache) > self._cacheSize:
                self._cache.popitem(last=False)

    def _start(self, translator, beep):
        with self._lock:
            self._active.add(translator)
            if beep:
                self._beeping.add(translator)
        if beep:
            self._beeper.start()
        translator.start()

    def _finished(self, translator):
        with self._lock:
            self._active.discard(translator)
            self._beeping.discard(translator)
            isBeeping = bool(self._beeping)
        if not isBeeping:
            self._beeper.stop()

    def _activeTranslators(self):
        with self._lock:
            return [
                translator for translator in self._active if not translator.shouldStop
            ]

    def progress(self):
        translators = self._activeTranslators()
        if not translators:
            return None
        done = sum(translator.completedChunks for translator in translators)
        total = sum(translator.totalChunks for translator in translators)
        percent = 100 if not total else int(round(done * 100.0 / total))
        return TranslationProgress(done, total, total - done, percent)

    def stopAll(self):
        translators = self._activeTranslators()
        for translator in translators:
            translator.stop()
        self._beeper.stop()
        return len(translators)

    def clearCache(self):
        with self._lock:
            self._cache.clear()
