# languageMapping.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from .languageNames import AUTO

ALIASES = {
    "zh-CN": "zh-Hans",
    "zh-Hans": "zh-CN",
    "zh-TW": "zh-Hant",
    "zh-Hant": "zh-TW",
    "no": "nb",
    "nb": "no",
}
SOURCE = "source"
TARGET = "target"


def mapLanguage(code, supported):
    if code == AUTO or code in supported:
        return code
    for candidate in (ALIASES.get(code), code.split("-")[0]):
        if candidate in supported:
            return candidate
    return None


def isSameLanguage(code, otherCode):
    return code.split("-")[0].lower() == otherCode.split("-")[0].lower()


def supportedLanguages(provider, kind):
    codes = (provider.languageCache.get(refresh=False) or {}).get(kind)
    return set(codes) if codes else None


def providerCode(provider, code, kind):
    supported = supportedLanguages(provider, kind)
    if supported is None:
        return code
    return mapLanguage(code, supported) or code


def unsupportedLanguages(provider, langFrom, langTo):
    unsupported = []
    for code, kind in ((langFrom, SOURCE), (langTo, TARGET)):
        supported = supportedLanguages(provider, kind)
        if supported is not None and mapLanguage(code, supported) is None:
            unsupported.append(code)
    return unsupported
