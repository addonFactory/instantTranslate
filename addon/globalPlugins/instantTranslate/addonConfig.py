# addonConfig.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# ruslan <ru2020slan@yandex.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import addonHandler
import languageHandler

SECTION = addonHandler.getCodeAddon().name.lower()


def getDefaultTargetLanguage():
    lang = languageHandler.getLanguage()
    if lang == "zh_HK":
        return "zh-TW"
    if lang.startswith("zh_"):
        return lang.replace("_", "-")
    return lang.split("_")[0]


confspec = {
    "from": "string(default=auto)",
    "into": "string(default=%s)" % getDefaultTargetLanguage(),
    "swap": "string(default=en)",
    "copytranslatedtext": "boolean(default=true)",
    "autoswap": "boolean(default=true)",
    "isautoswapped": "boolean(default=false)",
    "replaceUnderscores": "boolean(default=false)",
    "progressbeeps": "boolean(default=true)",
    "pairs": "string_list(default=list())",
    "provider": "string(default=google)",
    "announcestart": "boolean(default=true)",
}


class ConfigOption:
    def __init__(self, key):
        if key not in confspec:
            raise KeyError("%r is not an Instant Translate configuration key" % (key,))
        self.key = key

    def __get__(self, owner, ownerType=None):
        if owner is None:
            return self
        return owner.addonConf[self.key]

    def __set__(self, owner, value):
        owner.addonConf[self.key] = value
