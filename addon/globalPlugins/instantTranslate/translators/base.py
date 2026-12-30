# Copyright (C) 2013 - 2024 Mesar Hameed <mhameed@src.gnome.org>, Beka gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from bisect import bisect_right
from dataclasses import dataclass
import json
import os
import re
import threading
from time import time
from urllib.parse import urlencode

import globalVars
from logHandler import log

from .. import httpClient
from ..translationErrors import isTransientError

# Each group has to be a class of possible breaking points for the writing script.
# Usually this is the major syntax marks, such as: full stop, comma, exclaim, question, etc.
ARABIC_BREAKS = "[،؛؟]"
# Thanks to Talori in the NVDA irc room:
# U+3000 to U+303F, U+FE10 to U+FE1F, U+FE30 to U+FE6F, U+FF01 to U+FF60
CHINESE_BREAKS = "[　-〿︐-︟︰-﹯！-｠]"
LATIN_BREAKS = r"[.,!?;:]"
RETRY_DELAY = 1

WORD_BREAKS = (" ", "\t", "\u3000")
LINE_ENDING_PATTERN = re.compile(r"\r\n|\r")

LINE_RUN_PATTERN = re.compile(r"(\n+)")

SPLIT_PATTERN = re.compile("|".join((ARABIC_BREAKS, CHINESE_BREAKS, LATIN_BREAKS)))


USER_DATA_DIR = "instantTranslate"
LANGUAGES_TTL = 86400


@dataclass(frozen=True)
class DictionaryTerm:
    word: str
    article: str
    meanings: tuple[str, ...]


@dataclass(frozen=True)
class DictionaryEntry:
    partOfSpeech: str
    terms: tuple[DictionaryTerm, ...]


def bundledPath(fileName):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), fileName)


def userDataPath(fileName):
    return os.path.join(globalVars.appArgs.configPath, USER_DATA_DIR, fileName)


def encodedLength(text):
    return len(urlencode({"q": text})) - 2


def splitChunks(text, chunkSize, measure=len):
    sizes = [0]
    for char in text:
        sizes.append(sizes[-1] + measure(char))

    def sizeOf(start, end):
        return sizes[end] - sizes[start]

    def cutBySize(start, end):
        while sizeOf(start, end) > chunkSize:
            stop = max(start + 1, bisect_right(sizes, sizes[start] + chunkSize) - 1)
            space = max(text.rfind(char, start + 1, stop) for char in WORD_BREAKS)
            if space > start:
                stop = space + 1
            yield text[start:stop]
            start = stop

    breaks = [mark.end() for mark in SPLIT_PATTERN.finditer(text)]
    breaks.append(len(text))
    start = 0
    lastFit = None
    for breakPos in breaks:
        if sizeOf(start, breakPos) <= chunkSize:
            lastFit = breakPos
            continue
        if lastFit is not None and lastFit > start:
            yield text[start:lastFit]
            start = lastFit
        for chunk in cutBySize(start, breakPos):
            yield chunk
            start += len(chunk)
        lastFit = breakPos
    if start < len(text):
        yield text[start:]


def normalizeLineEndings(text):
    found = LINE_ENDING_PATTERN.search(text)
    return LINE_ENDING_PATTERN.sub("\n", text), found.group() if found else "\n"


def splitLineRuns(text):
    return [part for part in LINE_RUN_PATTERN.split(text) if part]


def splitEdges(text):
    stripped = text.strip()
    if not stripped:
        return text, "", ""
    return text[: len(text) - len(text.lstrip())], stripped, text[len(text.rstrip()) :]


class LanguageCache:
    def __init__(self, fileName, fetch, getContext, ttl=LANGUAGES_TTL):
        self.path = userDataPath(fileName)
        self.ttl = ttl
        self.fetch = fetch
        self.getContext = getContext
        self._lock = threading.RLock()
        self._refreshing = False
        self._languages = None
        self._timestamp = 0
        self._context = None
        if not self._loadFrom(self.path):
            self._loadFrom(bundledPath(fileName))

    def _loadFrom(self, path):
        try:
            with open(path, encoding="utf-8") as cacheFile:
                cached = json.load(cacheFile)
        except FileNotFoundError:
            return False
        except Exception:
            log.warning(
                f"Instant translate: unreadable language cache {path}",
                exc_info=True,
            )
            return False
        self._languages = cached.get("languages")
        self._timestamp = cached.get("timestamp", 0)
        self._context = cached.get("context")
        return True

    def _save(self):
        cached = {
            "timestamp": self._timestamp,
            "context": self._context,
            "languages": self._languages,
        }
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as cacheFile:
                json.dump(
                    cached, cacheFile, ensure_ascii=False, indent="\t", sort_keys=True
                )
        except Exception:
            log.warning(
                f"Instant translate: cannot write language cache {self.path}",
                exc_info=True,
            )

    @property
    def isStale(self):
        if self._languages is None:
            return True
        if self._context != self.getContext():
            return True
        return abs(time() - self._timestamp) > self.ttl

    def get(self, refresh=True):
        with self._lock:
            if refresh and self.isStale:
                self.refreshInBackground()
            return self._languages

    def refresh(self):
        try:
            languages = self.fetch()
        except Exception:
            log.warning(
                "Instant translate: cannot fetch the supported languages", exc_info=True
            )
            return False
        if not languages:
            log.warning(
                "Instant translate: the supported languages request returned nothing"
            )
            return False
        with self._lock:
            self._languages = languages
            self._timestamp = time()
            self._context = self.getContext()
            self._save()
        return True

    def refreshInBackground(self):
        with self._lock:
            if self._refreshing:
                return
            self._refreshing = True

        def run():
            try:
                self.refresh()
            finally:
                with self._lock:
                    self._refreshing = False

        threading.Thread(
            target=run, daemon=True, name="InstantTranslateLanguages"
        ).start()


class StaticLanguages:
    def __init__(self, codes):
        self._languages = {
            "source": dict.fromkeys(codes),
            "target": dict.fromkeys(codes),
        }

    def get(self, refresh=True):
        return self._languages


class BaseTranslator(threading.Thread):
    providerId = "base"
    providerName = "base"
    position = 100
    languageCache = None
    maxChunkSize = 12000
    measureChunk = staticmethod(len)
    legacyCodes = {"iw": "he", "jw": "jv"}
    settings = ()
    speechOptions = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls.providerId = vars(cls).get("providerId", cls.__name__.lower())
        cls.session = httpClient.Session()

    def __init__(
        self,
        langFrom,
        langTo,
        text,
        langSwap=None,
        onSuccess=None,
        onError=None,
        onFinished=None,
        options=None,
    ):
        super().__init__(name=f"InstantTranslate{type(self).__name__}", daemon=True)
        self.langFrom = langFrom
        self.langTo = langTo
        self.text, self.lineEnding = normalizeLineEndings(text)
        self.langSwap = langSwap
        self.onSuccess = onSuccess
        self.onError = onError
        self.onFinished = onFinished
        self.options = {setting.key: setting.default for setting in self.settings}
        self.options.update(options or {})
        self.chunks = []
        for part in splitLineRuns(self.text):
            if part.startswith("\n"):
                self.chunks.append(part)
            else:
                self.chunks.extend(
                    splitChunks(part, self.maxChunkSize, self.measureChunk)
                )
        self.completedChunks = 0
        self.translation = ""
        self.detectedLanguage = ""
        self.dictionary = ()
        self.error = None
        self._cancellation = httpClient.Cancellation()

    @classmethod
    def contextOptions(cls, addonConf):
        return ()

    @classmethod
    def languageNote(cls, code):
        return None

    @classmethod
    def speechUnits(cls, text, langFrom, langTo, addonConf):
        return None

    @classmethod
    def addSettingsControls(cls, panel, parent, helper):
        pass

    @property
    def totalChunks(self):
        return len(self.chunks)

    def stop(self):
        self._cancellation.set()

    @property
    def shouldStop(self):
        return self._cancellation.is_set()

    def fetchJson(self, url, *args, **kwargs):
        return self.session.fetchJson(
            url, *args, cancellation=self._cancellation, **kwargs
        )

    def run(self):
        try:
            self._translateChunks()
        finally:
            self._reportOutcome()

    def _translateChunks(self):
        isFirst = True
        for index, chunk in enumerate(self.chunks):
            if self.shouldStop:
                return
            leading, stripped, trailing = splitEdges(chunk)
            if not stripped:
                self.translation += chunk
                self.completedChunks = index + 1
                continue
            try:
                translation, detected = self._requestChunk(stripped, self.langTo)
                self.detectedLanguage = self.legacyCodes.get(detected, detected)
                if isFirst and self.shouldSwap():
                    self.langTo = self.langSwap
                    translation, detected = self._requestChunk(stripped, self.langTo)
                isFirst = False
                translation = leading + translation + trailing
            except Exception as error:
                if self.shouldStop:
                    return
                self._logFailure(error, len(chunk))
                self.error = error
                return
            self.translation += translation
            self.completedChunks = index + 1
        if self.lineEnding != "\n":
            self.translation = self.translation.replace("\n", self.lineEnding)

    def _logFailure(self, error, length):
        message = (
            f"Instant translate: {self.providerId} cannot translate a part of"
            f" {length} characters"
        )
        if getattr(error, "expected", False):
            log.info(f"{message}: {error}")
        else:
            log.exception(message)

    def _requestChunk(self, chunk, langTo):
        try:
            return self.translateChunk(chunk, langTo)
        except Exception as error:
            if self.shouldStop or not isTransientError(error):
                raise
            log.debug(
                f"Instant translate: {self.providerId} retries after {error!r}",
            )
            if self._cancellation.wait(RETRY_DELAY):
                raise
        return self.translateChunk(chunk, langTo)

    def _reportOutcome(self):
        if not self.shouldStop:
            self._report(self.onError if self.error is not None else self.onSuccess)
        self._report(self.onFinished)

    def _report(self, callback):
        if callback is None:
            return
        try:
            callback(self)
        except Exception:
            log.exception(f"Instant translate: a {self.providerId} callback failed")

    def shouldSwap(self):
        return (
            self.langSwap is not None
            and self.langFrom == "auto"
            and self.detectedLanguage == self.langTo
        )

    def translateChunk(self, chunk, langTo):
        raise NotImplementedError
