# output.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# Copyright (C) 2023-2024 Cyrille Bougot (speech on-demand support)
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from collections import namedtuple
from html import escape

import threading

import addonHandler
import braille
import core

from speech import speak

try:
    from speech import speech
except ImportError:
    import speech

try:
    from speech.commands import LangChangeCommand
except ImportError:
    from speech import LangChangeCommand

from .languageNames import getLanguageName

addonHandler.initTranslation()

Translation = namedtuple("Translation", ("original", "result"))


def _isSpeechOnDemandAvailable():
    # NVDA 2024.1+
    speechMode = getattr(speech, "SpeechMode", None)
    return speechMode is not None and hasattr(speechMode, "onDemand")


SPEAK_ON_DEMAND = {"speakOnDemand": True} if _isSpeechOnDemandAvailable() else {}


def isSpeechModeOnDemand():
    return (
        _isSpeechOnDemandAvailable()
        and speech.getState().speechMode == speech.SpeechMode.onDemand
    )


def executeWithSpeakOnDemand(function, *args, **kwargs):
    if threading.get_ident() != core.mainThreadId:
        raise RuntimeError(
            "This function should only be executed from the main thread."
        )
    if not isSpeechModeOnDemand():
        return function(*args, **kwargs)
    try:
        speech.setSpeechMode(speech.SpeechMode.talk)
        return function(*args, **kwargs)
    finally:
        speech.setSpeechMode(speech.SpeechMode.onDemand)


def speechSequence(text, language):
    return [LangChangeCommand(language), text, LangChangeCommand(None)]


def announce(text, language):
    speak(speechSequence(text, language))
    braille.handler.message(text)


def _htmlSection(heading, text, language):
    paragraphs = "".join(
        "<p>%s</p>" % escape(line) for line in text.split("\n") if line.strip()
    )
    return '<h2>%s</h2><div lang="%s">%s</div>' % (
        escape(heading),
        escape(language),
        paragraphs,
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
