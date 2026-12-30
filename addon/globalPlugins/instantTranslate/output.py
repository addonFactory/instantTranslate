# output.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# Copyright (C) 2023-2024 Cyrille Bougot (speech on-demand support)
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from dataclasses import dataclass
from functools import partial
from html import escape

import addonHandler
import braille
import queueHandler

from speech import speak
from speech.commands import LangChangeCommand
from speech.speech import SpeechMode, getState, setSpeechMode

from .languageNames import getLanguageName
from .translationManager import TranslationResult

addonHandler.initTranslation()


@dataclass(frozen=True)
class Translation:
    original: str
    result: TranslationResult


def onMainThread(function):
    return partial(queueHandler.queueFunction, queueHandler.eventQueue, function)


def isSpeechModeOnDemand():
    return getState().speechMode == SpeechMode.onDemand


def executeWithSpeakOnDemand(function, *args, **kwargs):
    if not isSpeechModeOnDemand():
        return function(*args, **kwargs)
    try:
        setSpeechMode(SpeechMode.talk)
        return function(*args, **kwargs)
    finally:
        setSpeechMode(SpeechMode.onDemand)


def speechSequence(text, language):
    return [LangChangeCommand(language), text, LangChangeCommand(None)]


def announce(text, language):
    speak(speechSequence(text, language))
    braille.handler.message(text)


def _htmlSection(heading, text, language):
    paragraphs = "".join(
        f"<p>{escape(line)}</p>" for line in text.split("\n") if line.strip()
    )
    return (
        f'<h2>{escape(heading)}</h2><div lang="{escape(language)}">{paragraphs}</div>'
    )


def translationHtml(translation):
    result = translation.result
    return _htmlSection(
        # Translators: heading of the translated text in the translation window.
        # {language} is the name of the language translated into.
        _("Translation into {language}").format(
            language=getLanguageName(result.langTo)
        ),
        result.translation,
        result.langTo,
    ) + _htmlSection(
        # Translators: heading of the original text in the translation window.
        # {language} is the name of the language of the original text.
        _("Original in {language}").format(
            language=getLanguageName(result.detectedLanguage)
        ),
        translation.original,
        result.detectedLanguage,
    )
