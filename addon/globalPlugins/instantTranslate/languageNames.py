# languageNames.py
# Copyright (C) 2012-2024 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# ruslan <ru2020slan@yandex.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from locale import strxfrm

import addonHandler
import languageHandler

from .translators.google import languageCache

addonHandler.initTranslation()

AUTO = "auto"

FORCED_NAMES = {
    # Translators: An option to automatically detect source language for translation.
    AUTO: _("Automatically detect language"),
    # Translators: The name of a language supported by this add-on.
    "ckb": _("Kurdish (Sorani)"),
}

ADDON_NAMES = {
    # Translators: The name of a language supported by this add-on.
    "ak": _("Twi (Akan)"),
    # Translators: The name of a language supported by this add-on.
    "ay": _("Aymara"),
    # Translators: The name of a language supported by this add-on.
    "bho": _("Bhojpuri"),
    # Translators: The name of a language supported by this add-on.
    "bm": _("Bambara"),
    # Translators: The name of a language supported by this add-on.
    "ceb": _("Cebuano"),
    # Translators: The name of a language supported by this add-on.
    "doi": _("Dogri"),
    # Translators: The name of a language supported by this add-on.
    "ee": _("Ewe"),
    # Translators: The name of a language supported by this add-on.
    "eo": _("Esperanto"),
    # Translators: The name of a language supported by this add-on.
    "gom": _("Konkani"),
    # Translators: The name of a language supported by this add-on.
    "haw": _("Hawaiian"),
    # Translators: The name of a language supported by this add-on.
    "hmn": _("Hmong"),
    # Translators: The name of a language supported by this add-on.
    "ht": _("Creole Haiti"),
    # Translators: The name of a language supported by this add-on.
    "ilo": _("Ilocano"),
    # Translators: The name of a language supported by this add-on.
    "jv": _("Javanese"),
    # Translators: The name of a language supported by this add-on.
    "kri": _("Krio"),
    # Translators: The name of a language supported by this add-on.
    "ku": _("Kurdish"),
    # Translators: The name of a language supported by this add-on.
    "la": _("Latin"),
    # Translators: The name of a language supported by this add-on.
    "lg": _("Luganda"),
    # Translators: The name of a language supported by this add-on.
    "ln": _("Lingala"),
    # Translators: The name of a language supported by this add-on.
    "lus": _("Mizo"),
    # Translators: The name of a language supported by this add-on.
    "mai": _("Maithili"),
    # Translators: The name of a language supported by this add-on.
    "mg": _("Malagasy"),
    # Translators: The name of a language supported by this add-on.
    "mni-Mtei": _("Meiteilon (Manipuri)"),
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


def getLanguageName(code, short=False, reportedName=None):
    if short and code == AUTO:
        # Translators: A short description for "Automatically detect language" language choice, reported when
        # the user requests or swaps the current configuration.
        return _("Automatic")
    name = (
        FORCED_NAMES.get(code)
        or languageHandler.getLanguageDescription(code)
        or ADDON_NAMES.get(code)
        or reportedName
    )
    if name:
        return name
    languages = languageCache.get(refresh=False)
    return languages["target"].get(code) or languages["source"].get(code) or code


def _codesOf(kind, cache, refresh=True):
    return (cache.get(refresh=refresh) or languageCache.get(refresh=False))[kind]


def _ordered(kind, codes):
    languages = _byName(codes)
    if kind != "source":
        return languages
    others = {name: code for name, code in languages.items() if code != AUTO}
    return {getLanguageName(AUTO): AUTO, **others}


def getLanguages(kind, cache):
    return _ordered(kind, _codesOf(kind, cache))


def getLanguagesOfAll(kind, caches):
    codes = {}
    for cache in caches:
        for code, reportedName in _codesOf(kind, cache, refresh=False).items():
            codes[code] = codes.get(code) or reportedName
    return _ordered(kind, codes)


def _regionalName(code, plainName):
    name = languageHandler.getLanguageDescription(code.replace("-", "_", 1))
    if name and name != plainName:
        return name
    return f"{plainName} ({code})"


def _byName(codes):
    byName = {}
    for code in sorted(codes, key=lambda code: code.count("-")):
        name = getLanguageName(code, reportedName=codes[code])
        if name in byName and "-" in code:
            name = _regionalName(code, name)
        byName.setdefault(name, code)
    return dict(sorted(byName.items(), key=lambda item: strxfrm(item[0])))
