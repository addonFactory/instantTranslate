# languageNames.py
# Copyright (C) 2012-2024 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# ruslan <ru2020slan@yandex.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from locale import strxfrm

import languageHandler
from logHandler import log
import addonHandler

from .translators.google import languageCache

addonHandler.initTranslation()


def getLanguageDescription(code, short=False):
    """Return a description for the language code passed as parameter. The first found code is returned.
    The check order is the following:
    - the code in the forced codes list, i.e. codes for which NVDA/Windows do not return a satisfactory description
    - the code is in NVDA/Windows language description
    - the code in the list of needed codes, i.e. codes not available in some versions of Windows
    If all these checks fail, return the code.
    If short is True, returns a more compact description for the "auto" special code.
    """
    if short and code == "auto":
        # Translators: A short description for "Automatically detect language" language choice, reported when
        # the user requests or swaps the current configuration.
        return _("Automatic")
    if code in forced_codes:
        return forced_codes[code]
    res = languageHandler.getLanguageDescription(code)
    if res is not None:
        return res
    if code in needed_codes:
        return needed_codes[code]
    return code


forced_codes = {
    # Translators: The name of a language supported by this add-on.
    "ckb": _("Kurdish (Sorani)"),
}

needed_codes = {
    # Translators: An option to automatically detect source language for translation.
    "auto": _("Automatically detect language"),
    # Translators: The name of a language supported by this add-on.
    "ak": _("Twi (Akan)"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "ay": _("Aymara"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "bho": _("Bhojpuri"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "bm": _("Bambara"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "ceb": _("Cebuano"),
    # Translators: The name of a language supported by this add-on.
    "doi": _("Dogri"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "ee": _("Ewe"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "eo": _("Esperanto"),
    # Translators: The name of a language supported by this add-on.
    "gom": _("Konkani"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "haw": _("Hawaiian"),
    # Translators: The name of a language supported by this add-on.
    "hmn": _("Hmong"),
    # Translators: The name of a language supported by this add-on.
    "ht": _("Creole Haiti"),
    # Translators: The name of a language supported by this add-on.
    "ilo": _("Ilocano"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "jv": _("Javanese"),
    # Translators: The name of a language supported by this add-on.
    "kri": _("Krio"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "ku": _("Kurdish"),
    # Translators: The name of a language supported by this add-on.
    "la": _("Latin"),
    # Translators: The name of a language supported by this add-on.
    "lg": _("Luganda"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "ln": _("Lingala"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "lus": _("Mizo"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "mai": _("Maithili"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "mg": _("Malagasy"),
    # Translators: The name of a language supported by this add-on.
    "mni-Mtei": _("Meiteilon (Manipuri)"),  # Missing, tested on Windows 10 22H2
    # Translators: The name of a language supported by this add-on.
    "my": _("Myanmar (Burmese)"),
    # Translators: The name of a language supported by this add-on.
    "ny": _("Chichewa"),
    # Translators: The name of a language supported by this add-on.
    "sd": _("Sindhi"),
    # Translators: The name of a language supported by this add-on.
    "sm": _("Samoan"),
    # Translators: The name of a language supported by this add-on.
    "sn": _("Shona"),
    # Translators: The name of a language supported by this add-on.
    "so": _("Somali"),
    # Translators: The name of a language supported by this add-on.
    "st": _("Sesotho"),
    # Translators: The name of a language supported by this add-on.
    "su": _("Sundanese"),
    # Translators: The name of a language supported by this add-on.
    "tl": _("Tagalog"),
    # Translators: The name of a language supported by this add-on.
    "yi": _("Yiddish"),
}

fallback_codes = [
    "auto",
    "af",
    "ak",
    "am",
    "ar",
    "as",
    "ay",
    "az",
    "be",
    "bg",
    "bho",
    "bm",
    "bn",
    "bs",
    "ca",
    "ceb",
    "ckb",
    "co",
    "cs",
    "cy",
    "da",
    "de",
    "doi",
    "dv",
    "ee",
    "el",
    "en",
    "eo",
    "es",
    "et",
    "eu",
    "fa",
    "fi",
    "fil",
    "fr",
    "fy",
    "ga",
    "gd",
    "gl",
    "gn",
    "gom",
    "gu",
    "ha",
    "haw",
    "he",
    "hi",
    "hmn",
    "hr",
    "ht",
    "hu",
    "hy",
    "id",
    "ig",
    "ilo",
    "is",
    "it",
    "ja",
    "jv",
    "ka",
    "kk",
    "km",
    "kn",
    "ko",
    "kri",
    "ku",
    "ky",
    "la",
    "lb",
    "lg",
    "ln",
    "lo",
    "lt",
    "lus",
    "lv",
    "mai",
    "mg",
    "mi",
    "mk",
    "ml",
    "mn",
    "mni-Mtei",
    "mr",
    "ms",
    "mt",
    "my",
    "ne",
    "nl",
    "no",
    "nso",
    "ny",
    "om",
    "or",
    "pa",
    "pl",
    "ps",
    "pt",
    "qu",
    "ro",
    "ru",
    "rw",
    "sa",
    "sd",
    "si",
    "sk",
    "sl",
    "sm",
    "sn",
    "so",
    "sq",
    "sr",
    "st",
    "su",
    "sv",
    "sw",
    "ta",
    "te",
    "tg",
    "th",
    "ti",
    "tk",
    "tl",
    "tr",
    "ts",
    "tt",
    "ug",
    "uk",
    "ur",
    "uz",
    "vi",
    "xh",
    "yi",
    "yo",
    "zh-CN",
    "zh-TW",
    "zu",
]

AUTO = "auto"
SOURCE_ONLY_CODES = frozenset([AUTO])
TARGET_ONLY_CODES = frozenset(["zh-TW"])


def getLanguages(kind, cache=None):
    if kind not in ("source", "target"):
        raise ValueError(f'kind has to be "source" or "target", got {kind!r}')
    languages = cache.get() if cache is not None else None
    codes = languages.get(kind) if languages else None
    if not codes:
        excluded = TARGET_ONLY_CODES if kind == "source" else SOURCE_ONLY_CODES
        codes = {code: None for code in fallback_codes if code not in excluded}
    languages = _byName(codes)
    if kind == "source":
        return _withAutoFirst(languages)
    return languages


def _withAutoFirst(languages):
    others = {name: code for name, code in languages.items() if code != AUTO}
    return dict([(getLanguageDescription(AUTO), AUTO)] + list(others.items()))


def _byName(codes):
    byName = {}
    for code, reportedName in codes.items():
        name = getLanguageDescription(code)
        if name == code and reportedName:
            name = reportedName
        if name in byName:
            log.error(
                f'Unable to add "{name}" (code "{code}"): this language name already exists for code "{byName[name]}".'
            )
            continue
        byName[name] = code
    return dict(sorted(byName.items(), key=lambda item: strxfrm(item[0])))


def getLanguageName(code, short=False):
    name = getLanguageDescription(code, short=short)
    if name != code:
        return name
    languages = languageCache.get(refresh=False) or {}
    for kind in ("target", "source"):
        reportedName = (languages.get(kind) or {}).get(code)
        if reportedName:
            return reportedName
    return code
