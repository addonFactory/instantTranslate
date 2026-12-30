# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from uuid import uuid4

import addonHandler
import languageHandler

from .base import BaseTranslator, LanguageCache

BASE_URL = "https://translate.yandex.net/api/v1/tr.json"
TRANSLATE_URL = f"{BASE_URL}/translate"
LANGUAGES_URL = f"{BASE_URL}/getLangs"
SERVICE = "android"
CLIENT_ID = f"{uuid4().hex}-0-0"
DETECT_OPTION = "1"
SUCCESS_CODE = 200
LANGUAGES_FILE = "yandex_langs.json"

addonHandler.initTranslation()


class Yandex(BaseTranslator):
    # Translators: the name of a translation service, presented when switching between services.
    providerName = _("Yandex Translate")
    position = 40
    maxChunkSize = 5000

    def translateChunk(self, chunk, langTo):
        params = {
            "id": CLIENT_ID,
            "srv": SERVICE,
            "lang": langTo if self.langFrom == "auto" else f"{self.langFrom}-{langTo}",
            "options": DETECT_OPTION,
        }
        response = self.fetchJson(TRANSLATE_URL, params, form={"text": chunk})
        return parseTranslation(response, self.langFrom)


def parseTranslation(response, langFrom):
    if response.get("code") != SUCCESS_CODE:
        raise ValueError(
            f"yandex returned code {response.get('code')!r}: {response.get('message')!r}"
        )
    detected = (response.get("detected") or {}).get("lang") or langFrom
    return "".join(response["text"]), detected


def displayLanguage():
    return languageHandler.getLanguage().split("_")[0]


def fetchLanguages():
    params = {"ui": displayLanguage(), "srv": SERVICE}
    return parseLanguages(Yandex.session.fetchJson(LANGUAGES_URL, params))


def parseLanguages(response):
    languages = {
        code: name
        for code, name in (response.get("langs") or {}).items()
        if code and name
    }
    return {"source": languages, "target": dict(languages)}


Yandex.languageCache = LanguageCache(LANGUAGES_FILE, fetchLanguages, displayLanguage)
