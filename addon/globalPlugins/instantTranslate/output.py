# output.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# Copyright (C) 2023-2024 Cyrille Bougot (speech on-demand support)
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import threading

import braille
import config
import core
import ui

from speech import speak

try:
    from speech import speech
except ImportError:
    import speech

try:
    from speech.commands import LangChangeCommand
except ImportError:
    from speech import LangChangeCommand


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


def isLanguageSwitchingEnabled():
    return config.conf["speech"]["autoLanguageSwitching"]


def speechSequence(text, language):
    if isLanguageSwitchingEnabled():
        return [LangChangeCommand(language), text]
    return [text]


def announce(text, language):
    if not isLanguageSwitchingEnabled():
        ui.message(text)
        return
    speak(speechSequence(text, language))
    braille.handler.message(text)
