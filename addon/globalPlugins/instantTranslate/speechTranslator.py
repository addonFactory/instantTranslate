# speechTranslator.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from speechViewer import SPEECH_ITEM_SEPARATOR

from .output import speechSequence


class SpeechTranslator:
    def __init__(self, speak, translations, makeRequest, onTranslated, dispatch):
        self._speak = speak
        self._translations = translations
        self._makeRequest = makeRequest
        self._onTranslated = onTranslated
        self._dispatch = dispatch
        self.enabled = False
        self.lastSpokenText = ""
        self._generation = 0
        self._pending = None

    def speak(self, sequence, *args, **kwargs):
        textItems = [item for item in sequence if isinstance(item, str)]
        self.lastSpokenText = SPEECH_ITEM_SEPARATOR.join(textItems)
        if not (self.enabled and textItems):
            self._speak(sequence, *args, **kwargs)
            return
        self._translate(sequence, args, kwargs)

    def cancel(self):
        self._generation += 1
        pending, self._pending = self._pending, None
        if pending is not None:
            pending.stop()

    def _translate(self, sequence, args, kwargs):
        self.cancel()
        generation = self._generation

        def isCurrent():
            return generation == self._generation

        def succeeded(result):
            if not isCurrent():
                return
            self._pending = None
            self._speak(
                speechSequence(result.translation, result.langTo), *args, **kwargs
            )
            self._onTranslated(result)

        def failed(translator):
            if not isCurrent():
                return
            self._pending = None
            self._speak(sequence, *args, **kwargs)

        translator = self._translations.translate(
            self._makeRequest(self.lastSpokenText),
            self._dispatch(succeeded),
            self._dispatch(failed),
            beep=False,
        )
        if isCurrent():
            self._pending = translator
