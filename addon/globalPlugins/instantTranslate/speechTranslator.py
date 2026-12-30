# speechTranslator.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from contextlib import contextmanager
from itertools import chain

import controlTypes
from speechViewer import SPEECH_ITEM_SEPARATOR

from .output import speechSequence
from .languageMapping import isSameLanguage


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


def replaceTranslated(sequence, isTranslated, replacement):
    result = []
    replaced = False
    for item in sequence:
        if isinstance(item, str) and isTranslated(item):
            if not replaced:
                result.extend(replacement)
                replaced = True
            continue
        result.append(item)
    return result


class SpeechTranslator:
    def __init__(
        self,
        speak,
        translations,
        makeRequest,
        onTranslated,
        dispatch,
        controlWords=frozenset(),
    ):
        self._speak = speak
        self._translations = translations
        self._makeRequest = makeRequest
        self._onTranslated = onTranslated
        self._dispatch = dispatch
        self._controlWords = controlWords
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
        request = self._makeRequest(text)
        if request is None:
            self._speak(sequence, *args, **kwargs)
            return
        generation = self._generation

        def isCurrent():
            return generation == self._generation

        def succeeded(result):
            if not isCurrent():
                return
            self._pending = None
            if isSameLanguage(result.detectedLanguage, result.langTo):
                self._speak(sequence, *args, **kwargs)
                return
            replacement = speechSequence(result.translation, result.langTo)
            self._speak(
                replaceTranslated(sequence, self._isTranslated, replacement),
                *args,
                **kwargs,
            )
            self._onTranslated(result)

        def failed(translator):
            if not isCurrent():
                return
            self._pending = None
            self._speak(sequence, *args, **kwargs)

        translator = self._translations.translate(
            request,
            self._dispatch(succeeded),
            self._dispatch(failed),
            beep=False,
        )
        if isCurrent():
            self._pending = translator
