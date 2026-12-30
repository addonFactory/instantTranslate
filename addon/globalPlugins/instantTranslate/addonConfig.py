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

OUTPUT_SPEECH = "speech"
OUTPUT_WINDOW = "window"
OUTPUT_BOTH = "both"


def getDefaultTargetLanguage():
    lang = languageHandler.getLanguage()
    if lang == "zh_HK":
        return "zh-TW"
    if lang.startswith("zh_"):
        return lang.replace("_", "-")
    return lang.split("_")[0]


confspec = {
    "sourceLanguage": "string(default=auto)",
    "targetLanguage": f"string(default={getDefaultTargetLanguage()})",
    "swapLanguage": "string(default=en)",
    "copyTranslation": "boolean(default=true)",
    "autoSwap": "boolean(default=true)",
    "isAutoSwapped": "boolean(default=false)",
    "replaceUnderscores": "boolean(default=false)",
    "progressBeeps": "boolean(default=true)",
    "languagePairs": "string_list(default=list())",
    "provider": "string(default=google)",
    "announceStart": "boolean(default=true)",
    "announceDetectedLanguage": "boolean(default=false)",
    "recentSourceLanguages": "string_list(default=list())",
    "recentTargetLanguages": "string_list(default=list())",
    "offlineFallback": "boolean(default=false)",
    "outputMode": f'option("{OUTPUT_SPEECH}", "{OUTPUT_WINDOW}", "{OUTPUT_BOTH}", default="{OUTPUT_SPEECH}")',
}

RENAMED_KEYS = {
    "from": "sourceLanguage",
    "into": "targetLanguage",
    "swap": "swapLanguage",
    "copytranslatedtext": "copyTranslation",
    "autoswap": "autoSwap",
    "isautoswapped": "isAutoSwapped",
    "progressbeeps": "progressBeeps",
    "pairs": "languagePairs",
    "announcestart": "announceStart",
}


def migrateProfiles(profiles):
    for profile in profiles:
        section = profile.get(SECTION, {})
        for oldKey, newKey in RENAMED_KEYS.items():
            if oldKey in section:
                section.setdefault(newKey, section.pop(oldKey))


class ConfigOption:
    def __set_name__(self, ownerType, name):
        self.key = name

    def __get__(self, owner, ownerType=None):
        if owner is None:
            return self
        return owner.addonConf[self.key]

    def __set__(self, owner, value):
        owner.addonConf[self.key] = value
