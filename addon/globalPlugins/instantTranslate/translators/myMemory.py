# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import re

import addonHandler

from ..serviceSettings import TEXT, ServiceOption
from ..translationErrors import QuotaExceeded
from .base import BaseTranslator, StaticLanguages

TRANSLATE_URL = "https://api.mymemory.translated.net/get"
AUTO_DETECT = "autodetect"
SUCCESS_STATUS = "200"
TOO_MANY_REQUESTS_STATUS = "429"
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

LANGUAGES = (
    "af", "ar", "az", "be", "bg", "bn", "bs", "ca", "cs", "cy", "da", "de", "el", "en", "eo",
    "es", "et", "eu", "fa", "fi", "fr", "ga", "gl", "gu", "he", "hi", "hr", "ht", "hu", "hy",
    "id", "is", "it", "ja", "ka", "kk", "km", "kn", "ko", "ku", "ky", "la", "lb", "lo", "lt",
    "lv", "mk", "ml", "mn", "mr", "ms", "mt", "my", "ne", "nl", "no", "pa", "pl", "ps", "pt",
    "ro", "ru", "si", "sk", "sl", "so", "sq", "sr", "sv", "sw", "ta", "te", "tg", "th", "tk",
    "tl", "tr", "uk", "ur", "uz", "vi", "xh", "yi", "zh-CN", "zh-TW", "zu",
)  # fmt: skip

addonHandler.initTranslation()


def validateEmail(email):
    if not email or EMAIL_PATTERN.fullmatch(email):
        return None
    # Translators: message presented when the email entered for the MyMemory service is invalid.
    return _("The email for MyMemory does not look like an email address.")


def utf8Length(text):
    return len(text.encode("utf-8"))


class MyMemory(BaseTranslator):
    # Translators: the name of a translation service, presented when switching between services.
    providerName = _("MyMemory")
    position = 50
    measureChunk = staticmethod(utf8Length)
    maxChunkSize = 500
    languageCache = StaticLanguages(LANGUAGES)
    settings = (
        ServiceOption(
            "email",
            TEXT,
            # Translators: A setting of the MyMemory service, in addon settings dialog.
            _(
                "Email sent to MyMemory with each request, for a larger free quota (optional):"
            ),
            "",
            validateEmail,
        ),
    )

    def translateChunk(self, chunk, langTo):
        langFrom = AUTO_DETECT if self.langFrom == "auto" else self.langFrom
        params = {"q": chunk, "langpair": f"{langFrom}|{langTo}"}
        email = self.options["email"]
        if email:
            params["de"] = email
        response = self.fetchJson(TRANSLATE_URL, params)
        return parseTranslation(response, self.langFrom)


def parseTranslation(response, langFrom):
    status = str(response.get("responseStatus"))
    if response.get("quotaFinished") or status == TOO_MANY_REQUESTS_STATUS:
        raise QuotaExceeded("mymemory: the free daily quota is used up")
    if status != SUCCESS_STATUS:
        raise ValueError(
            f"mymemory returned status {status}: {response.get('responseDetails')!r}"
        )
    data = response["responseData"]
    return data["translatedText"], data.get("detectedLanguage") or langFrom
