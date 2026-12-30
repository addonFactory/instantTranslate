# languageChoice.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

FALLBACK_LANGUAGE = "en"


class LanguageChoice:
    def __init__(self, control, languages):
        self.control = control
        self.codes = []
        self.setLanguages(languages)

    def setLanguages(self, languages):
        previous = self.code if self.codes else None
        self.codes = list(languages.values())
        self.control.Set(list(languages))
        self.select(previous)

    def select(self, code):
        for candidate in (code, FALLBACK_LANGUAGE):
            if candidate in self.codes:
                self.control.SetSelection(self.codes.index(candidate))
                return
        self.control.SetSelection(0)

    @property
    def code(self):
        return self.codes[max(0, self.control.GetSelection())]
