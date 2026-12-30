# speechTranslator.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from contextlib import contextmanager
from itertools import chain

import controlTypes
from speechViewer import SPEECH_ITEM_SEPARATOR

from .languageMapping import isSameLanguage
from .output import onMainThread, speechSequence
from .translationManager import TranslationResult


def nvdaControlWords():
    words = set()
    for member in chain(controlTypes.Role, controlTypes.State):
        name = member._displayStringLabels.get(member)
        if not name:
            continue
        words.add(name.lower())
        negativeName = getattr(member, "negativeDisplayString", None)
        if negativeName:
            words.add(negativeName.lower())
    return frozenset(words)


def isUntranslatable(item, controlWords):
    text = item.strip()
    return (
        len(text) <= 1
        or not any(char.isalpha() for char in text)
        or text.lower() in controlWords
    )


class SpeechTranslator:
    def __init__(
        self,
        speak,
        translations,
        plan,
        onTranslated,
        onFailed,
    ):
        self._speak = speak
        self._translations = translations
        self._plan = plan
        self._onTranslated = onTranslated
        self._controlWords = nvdaControlWords()
        self._onFailed = onFailed
        self.enabled = False
        self.lastSpokenText = ""
        self._generation = 0
        self._pending = None
        self._pauses = 0

    @contextmanager
    def paused(self):
        self._pauses += 1
        try:
            yield
        finally:
            self._pauses -= 1

    def speak(self, sequence, *args, **kwargs):
        if self._pauses:
            self._speak(sequence, *args, **kwargs)
            return
        textItems = [item for item in sequence if isinstance(item, str)]
        self.lastSpokenText = SPEECH_ITEM_SEPARATOR.join(textItems)
        translatedItems = [item for item in textItems if self._isTranslated(item)]
        if not (self.enabled and translatedItems):
            self._speak(sequence, *args, **kwargs)
            return
        self._translate(
            sequence, SPEECH_ITEM_SEPARATOR.join(translatedItems), args, kwargs
        )

    def _isTranslated(self, item):
        return not isUntranslatable(item, self._controlWords)

    def cancel(self):
        self._generation += 1
        pending, self._pending = self._pending, None
        if pending is not None:
            pending.stop()

    def _translate(self, sequence, text, args, kwargs):
        self.cancel()
        units = self._plan(text)
        if all(request is None for _text, request in units):
            self._speak(sequence, *args, **kwargs)
            return
        first = next(
            index
            for index, item in enumerate(sequence)
            if isinstance(item, str) and self._isTranslated(item)
        )
        prefix = list(sequence[:first])
        suffix = [
            item
            for item in sequence[first:]
            if not (isinstance(item, str) and self._isTranslated(item))
        ]
        remaining = list(units)
        buffered = []
        parts = []
        last = None
        generation = self._generation

        def isCurrent():
            return generation == self._generation

        def flush():
            nonlocal prefix
            if buffered:
                self._speak(prefix + buffered, *args, **kwargs)
                prefix = []
                buffered.clear()

        def finish():
            self._pending = None
            buffered.extend(suffix)
            flush()
            if last is not None:
                self._onTranslated(
                    TranslationResult(
                        "".join(parts), last.langTo, last.detectedLanguage
                    )
                )

        def advance():
            while remaining:
                unitText, request = remaining.pop(0)
                if request is not None:
                    start(unitText, request)
                    return
                buffered.append(unitText)
                parts.append(unitText)
            finish()

        def start(unitText, request):
            def succeeded(result):
                nonlocal last
                if not isCurrent():
                    return
                if isSameLanguage(result.detectedLanguage, result.langTo):
                    if len(units) == 1:
                        self._pending = None
                        self._speak(sequence, *args, **kwargs)
                        return
                    buffered.append(unitText)
                    parts.append(unitText)
                else:
                    buffered.extend(speechSequence(result.translation, result.langTo))
                    parts.append(result.translation)
                    last = result
                advance()

            def failed(translator):
                if not isCurrent():
                    return
                self._pending = None
                buffered.extend(
                    [unitText] + [text for text, _request in remaining] + suffix
                )
                remaining.clear()
                flush()
                self._onFailed(translator)

            translator = self._translations.translate(
                request,
                onMainThread(succeeded),
                onMainThread(failed),
                beep=False,
            )
            if translator is not None and isCurrent():
                self._pending = translator
                flush()

        advance()
