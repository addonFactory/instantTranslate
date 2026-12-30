# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from dataclasses import dataclass

from logHandler import log
import addonHandler

from .languageNames import getLanguageName

addonHandler.initTranslation()

PAIR_KEYS = "1234567890"
MAX_PAIRS = len(PAIR_KEYS)
SEPARATOR = ":"


@dataclass(frozen=True)
class LanguagePair:
    langFrom: str
    langTo: str

    @classmethod
    def parse(cls, value):
        langFrom, separator, langTo = value.partition(SEPARATOR)
        if not langFrom or not langTo:
            return None
        return cls(langFrom, langTo)

    def format(self):
        return f"{self.langFrom}{SEPARATOR}{self.langTo}"

    @property
    def label(self):
        # Translators: a language pair, listed in the language pairs dialog.
        return _("{lang1} to {lang2}").format(
            lang1=getLanguageName(self.langFrom, short=True),
            lang2=getLanguageName(self.langTo, short=True),
        )


def parsePairs(values):
    pairs = []
    for value in values or ():
        pair = LanguagePair.parse(value)
        if pair is None:
            log.warning(
                f"Instant translate: ignoring the malformed language pair {value!r}"
            )
            continue
        pairs.append(pair)
        if len(pairs) == MAX_PAIRS:
            break
    return pairs


def formatPairs(pairs):
    return [pair.format() for pair in pairs[:MAX_PAIRS]]


def slotLabel(index, pair):
    # Translators: an entry of the language pairs list. {key} is the key of the layer activating the
    # pair, {pair} the pair, such as "German to English".
    return _("{key}: {pair}").format(key=PAIR_KEYS[index], pair=pair.label)
