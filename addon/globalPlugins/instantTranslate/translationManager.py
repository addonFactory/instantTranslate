# translationManager.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from collections import OrderedDict
from dataclasses import dataclass
import threading

from tones import beep

from .providers import getProvider

TRANSLATION_CACHE_SIZE = 100

PROGRESS_BEEP_INTERVAL = 1
PROGRESS_BEEP_START_PITCH = 400
PROGRESS_BEEP_END_PITCH = 1000
PROGRESS_BEEP_DURATION = 100


@dataclass(frozen=True)
class TranslationRequest:
    provider: str
    text: str
    langFrom: str
    langTo: str
    langSwap: str | None = None
    options: tuple = ()


@dataclass(frozen=True)
class TranslationResult:
    translation: str
    langTo: str
    detectedLanguage: str
    dictionary: tuple = ()


@dataclass(frozen=True)
class TranslationProgress:
    done: int
    total: int
    remaining: int
    percent: int


def progressPitch(percent):
    percent = min(100, max(0, percent))
    return PROGRESS_BEEP_START_PITCH + (
        (PROGRESS_BEEP_END_PITCH - PROGRESS_BEEP_START_PITCH) * percent // 100
    )


class ProgressBeeper:
    def __init__(self, getPercent, interval=PROGRESS_BEEP_INTERVAL):
        self.getPercent = getPercent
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
                beep(progressPitch(self.getPercent()), PROGRESS_BEEP_DURATION)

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
        self._beeper = beeper or ProgressBeeper(self._percentDone)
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
                translator.translation,
                translator.langTo,
                translator.detectedLanguage,
                translator.dictionary,
            )
            self._remember(request, result)
            onSuccess(result)

        translator = getProvider(request.provider)(
            request.langFrom,
            request.langTo,
            request.text,
            request.langSwap,
            options=dict(request.options),
            onSuccess=succeeded,
            onError=onError,
            onFinished=self._finished,
        )
        self._start(translator, beep)
        return translator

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

    def _percentDone(self):
        progress = self.progress()
        return progress.percent if progress is not None else 0

    def stopAll(self):
        translators = self._activeTranslators()
        for translator in translators:
            translator.stop()
        self._beeper.stop()
        return len(translators)

    def clearCache(self):
        with self._lock:
            self._cache.clear()
