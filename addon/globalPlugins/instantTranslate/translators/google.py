# Copyright (C) 2013 - 2024 Mesar Hameed <mhameed@src.gnome.org>, Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import addonHandler
import languageHandler

from ..serviceSettings import CHECKBOX, ServiceOption
from .base import (
    BaseTranslator,
    DictionaryEntry,
    DictionaryTerm,
    LanguageCache,
    encodedLength,
)

API_KEY = "AIzaSyDLEeFI5OtFBwYBIoK_jj5m32rZK5CkCXA"
CLIENT_NAME = "gtx"
TRANSLATE_URL = "https://translate-pa.googleapis.com/v1/translate"
LANGUAGES_URL = "https://translate-pa.googleapis.com/v1/supportedLanguages"
DATA_TYPES = ("TRANSLATION", "SENTENCE_SPLITS")
DICTIONARY_DATA_TYPE = "BILINGUAL_DICTIONARY_FULL"
DICTIONARY_INDEX = 3
MAX_DICTIONARY_TERMS = 10
HEADERS = {"Content-Type": "application/json+protobuf"}
LANGUAGES_FILE = "gt_langs.json"

addonHandler.initTranslation()


class Google(BaseTranslator):
    # Translators: the name of a translation service, presented when switching between services.
    providerName = _("Google Translate")
    position = 10
    measureChunk = staticmethod(encodedLength)
    settings = (
        ServiceOption(
            "showDictionary",
            CHECKBOX,
            # Translators: A setting of the Google Translate service, in addon settings dialog.
            _("Show other translations of a single word in the translation window"),
            True,
        ),
    )

    def translateChunk(self, chunk, langTo):
        params = [
            ("params.client", CLIENT_NAME),
            ("query.source_language", self.langFrom),
            ("query.target_language", langTo),
            ("query.display_language", displayLanguage()),
            ("query.text", chunk),
            ("key", API_KEY),
        ]
        withDictionary = self.options["showDictionary"] and len(chunk.split()) == 1
        dataTypes = (
            DATA_TYPES + (DICTIONARY_DATA_TYPE,) if withDictionary else DATA_TYPES
        )
        params += [("data_types", dataType) for dataType in dataTypes]
        response = self.fetchJson(TRANSLATE_URL, params, HEADERS)
        self.dictionary = parseDictionary(response) if withDictionary else ()
        sentences = response[1] if len(response) > 1 else None
        if sentences:
            translation = "".join(
                sentence[0] for sentence in sentences if sentence and sentence[0]
            )
        else:
            translation = response[0] or ""
        detected = response[5] if len(response) > 5 and response[5] else self.langFrom
        return translation, detected


def _listAt(sequence, index):
    item = (
        sequence[index]
        if isinstance(sequence, list) and len(sequence) > index
        else None
    )
    return item if isinstance(item, list) else []


def parseDictionary(response):
    entries = []
    for group in _listAt(response, DICTIONARY_INDEX):
        partOfSpeech = group[0] if isinstance(group, list) and group else None
        terms = tuple(
            DictionaryTerm(
                term[0],
                term[4] if len(term) > 4 and isinstance(term[4], str) else "",
                tuple(
                    meaning for meaning in _listAt(term, 1) if isinstance(meaning, str)
                ),
            )
            for term in _listAt(group, 2)[:MAX_DICTIONARY_TERMS]
            if isinstance(term, list) and term and isinstance(term[0], str)
        )
        if isinstance(partOfSpeech, str) and terms:
            entries.append(DictionaryEntry(partOfSpeech, terms))
    return tuple(entries)


def displayLanguage():
    return languageHandler.getLanguage().replace("_", "-")


def fetchLanguages():
    params = [
        ("client", CLIENT_NAME),
        ("display_language", displayLanguage()),
        ("key", API_KEY),
    ]
    response = Google.session.fetchJson(LANGUAGES_URL, params, HEADERS)
    return {
        "source": _asLanguageDict(response[0]),
        "target": _asLanguageDict(response[1]),
    }


def _asLanguageDict(languages):
    return {
        BaseTranslator.legacyCodes.get(code, code): name
        for code, name in languages
        if code and name
    }


languageCache = Google.languageCache = LanguageCache(
    LANGUAGES_FILE, fetchLanguages, displayLanguage
)
