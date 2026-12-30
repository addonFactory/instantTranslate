# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from uuid import uuid4

import addonHandler

from .base import BaseTranslator, StaticLanguages

addonHandler.initTranslation()

TRANSLATE_URL = "https://oneshot-free.www.deepl.com/v1/storefront/translate"
LANGUAGE_MODEL = "next-gen"
USAGE_TYPE = "Translate"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
    " Chrome/151.0.0.0 Safari/537.36 Edg/151.0.0.0"
)
HEADERS = {
    "Accept": "*/*",
    "Content-Type": "application/json",
    "Origin": "https://www.deepl.com",
    "Referer": "https://www.deepl.com/",
    "User-agent": USER_AGENT,
}

APP_INFORMATION = {
    "instance_id": str(uuid4()),
    "app_build": "Edge",
    "os": "Windows",
    "app_version": "any",
    "os_version": "any",
}


LANGUAGES = (
    "ar", "bg", "cs", "da", "de", "el", "en", "es", "et", "fi", "fr", "he", "hu", "id", "it",
    "ja", "ko", "lt", "lv", "nb", "nl", "pl", "pt", "ro", "ru", "sk", "sl", "sv", "th", "tr",
    "uk", "vi", "zh",
)  # fmt: skip


class Deepl(BaseTranslator):
    # Translators: the name of a translation service, presented when switching between services.
    providerName = _("DeepL")
    position = 30
    maxChunkSize = 500
    languageCache = StaticLanguages(LANGUAGES)

    def translateChunk(self, chunk, langTo):
        body = {
            "text": [chunk],
            "source_lang": self.langFrom,
            "target_lang": langTo,
            "language_model": LANGUAGE_MODEL,
            "usage_type": USAGE_TYPE,
            "app_information": APP_INFORMATION,
        }
        response = self.fetchJson(TRANSLATE_URL, headers=HEADERS, body=body)
        translation = response["translations"][0]
        detected = translation.get("detected_source_language") or self.langFrom
        return translation["text"], detected.lower()
