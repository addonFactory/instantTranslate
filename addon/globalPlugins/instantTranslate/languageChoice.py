# languageChoice.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from .languageMapping import mapLanguage

FALLBACK_LANGUAGE = "en"


class LanguageChoice:
    def __init__(
        self,
        control,
        languages,
        hint=None,
        describeKept=None,
        onHintChanged=None,
        onChange=None,
    ):
        self.control = control
        self.hint = hint
        self.describeKept = describeKept
        self.onHintChanged = onHintChanged
        self.onChange = onChange
        self.codes = []
        self.kept = None
        self.setLanguages(languages)
        self.showHint()

    def setLanguages(self, languages):
        previous = self.code if self.codes else None
        self.codes = list(languages.values())
        self.control.Set(list(languages))
        self.select(previous)

    def select(self, code):
        listed = None if code is None else mapLanguage(code, self.codes)
        if listed in self.codes:
            self.control.SetSelection(self.codes.index(listed))
            self._keep(None)
            return
        fallback = FALLBACK_LANGUAGE if FALLBACK_LANGUAGE in self.codes else None
        self.control.SetSelection(self.codes.index(fallback) if fallback else 0)
        self._keep(code)

    def onChoice(self, event):
        self._keep(None)
        if self.onChange is not None:
            self.onChange()

    def _keep(self, code):
        wasShown = self.kept is not None
        self.kept = code
        if self.hint is None:
            return
        self.hint.SetLabel("" if code is None else self.describeKept(code))
        if wasShown != (code is not None):
            self.showHint()
            if self.onHintChanged is not None:
                self.onHintChanged()

    def showHint(self):
        if self.hint is not None:
            self.hint.Show(self.kept is not None)

    @property
    def code(self):
        if self.kept is not None:
            return self.kept
        return self.codes[max(0, self.control.GetSelection())]
