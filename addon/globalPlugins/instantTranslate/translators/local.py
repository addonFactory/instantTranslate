# translators/local.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


import os
import threading

import addonHandler
import wx
from gui.message import DialogType, MessageDialog
from logHandler import log

from .. import tinytranslate
from ..languageNames import AUTO, getLanguageName
from ..serviceSettings import CHECKBOX, CHOICE, ServiceOption
from ..speechSegments import planUnits
from ..tinytranslate.binding import TinytranslateError
from ..translationErrors import ServiceError
from .base import BaseTranslator

addonHandler.initTranslation()

FAST, BALANCED, BEST = "fast", "balanced", "best"
BEAMS = {FAST: 1, BALANCED: 2, BEST: 4}
AUTOMATIC_THREADS = "0"
FEMALE, MALE, FORMAL, INFORMAL = "female", "male", "formal", "informal"
CONTROL_BITS = {
    ("speakerGender", FEMALE): 1 << 0,
    ("formality", INFORMAL): 1 << 1,
    ("formality", FORMAL): 1 << 2,
    ("pluralYou", True): 1 << 3,
    ("addresseeGender", FEMALE): 1 << 4,
    ("speakerGender", MALE): 1 << 5,
    ("addresseeGender", MALE): 1 << 6,
}
CONFIDENT_DETECTION = 0.6
LIKELY_DETECTION = 0.1
FALLBACK_SOURCE = "fallbackSource"


class MissingPacks(ServiceError):
    expected = True

    def __init__(self, message, languages, packs):
        super().__init__(message)
        self.languages = languages
        self.packs = packs


class LocalLanguages:
    def __init__(self):
        self._languages = None

    def get(self, refresh=True):
        if self._languages is None:
            try:
                self._languages = self._load()
            except TinytranslateError:
                log.warning("Instant translate: no local languages", exc_info=True)
        return self._languages

    @staticmethod
    def _load():
        engine = tinytranslate.getEngine()
        sources = {}
        targets = {}
        for language in engine.store.pin.languages:
            sources[language.code] = None
            masks = {}
            for code in language.codes:
                if engine.store.pin.language(code) is language:
                    masks.setdefault(engine.ctrlMask(code), code)
            masks[0] = language.code
            targets.update(dict.fromkeys(masks.values()))
        return {"source": sources, "target": targets}


def threadChoices():
    # Translators: a choice of the threads setting of local translation.
    choices = [(AUTOMATIC_THREADS, _("Automatic (1 thread per 2 processors)"))]
    return tuple(
        choices
        + [(str(count), str(count)) for count in range(1, (os.cpu_count() or 1) + 1)]
    )


def controlMask(options):
    return sum(
        bit for (key, value), bit in CONTROL_BITS.items() if options[key] == value
    )


def chooseSource(detections, isInstalled, fallback):
    if not detections:
        return fallback
    best, probability = detections[0]
    if probability < CONFIDENT_DETECTION and fallback:
        return fallback
    if isInstalled(best):
        return best
    for code, probability in detections[1:]:
        if probability >= LIKELY_DETECTION and isInstalled(code):
            return code
    return best


def languageNames(languages):
    return ", ".join(getLanguageName(language.code) for language in languages)


def failureMessage(error):
    # Translators: message presented when local translation fails. {reason} tells why, in English.
    return _("Local translation failed: {reason}").format(reason=error)


GENDER_CHOICES = (
    # Translators: a choice of the gender settings of local translation.
    (AUTO, _("Automatic")),
    # Translators: a choice of the gender settings of local translation.
    (FEMALE, _("Female")),
    # Translators: a choice of the gender settings of local translation.
    (MALE, _("Male")),
)


class TinyTranslate(BaseTranslator):
    # Translators: the name of a translation service working on this computer, without internet.
    providerName = _("Local (tinytranslate)")
    position = 20
    maxChunkSize = 1000
    languageCache = LocalLanguages()
    speechOptions = {"quality": FAST}
    settings = (
        ServiceOption(
            "quality",
            CHOICE,
            # Translators: a setting of local translation.
            _("Translation &quality:"),
            BALANCED,
            choices=(
                # Translators: a choice of the quality setting of local translation.
                (FAST, _("Fast")),
                # Translators: a choice of the quality setting of local translation.
                (BALANCED, _("Balanced")),
                # Translators: a choice of the quality setting of local translation.
                (BEST, _("Best, slowest")),
            ),
        ),
        ServiceOption(
            "threads",
            CHOICE,
            # Translators: a setting of local translation: how many processors a translation uses.
            _("Processor &threads:"),
            AUTOMATIC_THREADS,
            choices=threadChoices(),
        ),
        ServiceOption(
            "formality",
            CHOICE,
            # Translators: a setting of local translation, for languages with formal and informal forms of address.
            _("&Formality:"),
            AUTO,
            choices=(
                # Translators: a choice of the formality setting of local translation.
                (AUTO, _("Automatic")),
                # Translators: a choice of the formality setting of local translation.
                (FORMAL, _("Formal")),
                # Translators: a choice of the formality setting of local translation.
                (INFORMAL, _("Informal")),
            ),
        ),
        ServiceOption(
            "speakerGender",
            CHOICE,
            # Translators: a setting of local translation: the gender used for "I".
            _("Gender of the &speaker:"),
            AUTO,
            choices=GENDER_CHOICES,
        ),
        ServiceOption(
            "addresseeGender",
            CHOICE,
            # Translators: a setting of local translation: the gender used for "you".
            _("Gender of the &person addressed:"),
            AUTO,
            choices=GENDER_CHOICES,
        ),
        ServiceOption(
            "pluralYou",
            CHECKBOX,
            # Translators: a setting of local translation.
            _('Translate "you" as addressing several &people'),
            False,
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._cancel = None
        self._cancelLock = threading.Lock()
        self._source = None

    @classmethod
    def contextOptions(cls, addonConf):
        recent = [code for code in addonConf["recentSourceLanguages"] if code != AUTO]
        return ((FALLBACK_SOURCE, recent[0] if recent else ""),)

    @classmethod
    def languageNote(cls, code):
        try:
            store = tinytranslate.getEngine().store
        except TinytranslateError:
            return None
        if store.pin.language(code) is None or store.isInstalled(code):
            return None
        # Translators: shown after a language name in the lists of the settings, when its
        # local translation pack is not downloaded yet.
        return _("not installed")

    @classmethod
    def speechUnits(cls, text, langFrom, langTo, addonConf):
        try:
            engine = tinytranslate.getEngine()
        except TinytranslateError:
            log.debug(
                "Instant translate: no local engine to plan speech", exc_info=True
            )
            return None
        fallback = dict(cls.contextOptions(addonConf))[FALLBACK_SOURCE]

        def source(detections):
            if langFrom != AUTO:
                return langFrom
            return chooseSource(detections, engine.store.isInstalled, fallback)

        try:
            return planUnits(text, langTo, engine.detect, source)
        except TinytranslateError:
            log.debug(
                "Instant translate: cannot detect the speech languages", exc_info=True
            )
            return None

    @classmethod
    def addSettingsControls(cls, panel, parent, helper):
        # Translators: a button of the local translation settings, opening the dialog managing its languages.
        button = helper.addItem(wx.Button(parent, label=_("Local &languages...")))
        button.Bind(wx.EVT_BUTTON, lambda event: cls.manageLanguages(panel))

    @classmethod
    def manageLanguages(cls, panel):
        from ..localLanguagesDialog import LocalLanguagesDialog

        try:
            engine = tinytranslate.getEngine()
        except TinytranslateError as error:
            MessageDialog(
                panel,
                failureMessage(error),
                # Translators: title of the dialog managing the languages of local translation.
                _("Local languages"),
                DialogType.ERROR,
            ).ShowModal()
            return
        with LocalLanguagesDialog(panel, engine) as dialog:
            dialog.ShowModal()
        panel.onProviderSelect(None)

    def stop(self):
        super().stop()
        with self._cancelLock:
            if self._cancel is not None:
                self._cancel.set()

    def translateChunk(self, chunk, langTo):
        try:
            return self._translateChunk(chunk, langTo)
        except TinytranslateError as error:
            raise ServiceError(failureMessage(error)) from error

    def _translateChunk(self, chunk, langTo):
        engine = tinytranslate.getEngine()
        pin = engine.store.pin
        source = self._sourceLanguage(engine)
        target = pin.language(langTo)
        if source is None or target is None:
            raise TinytranslateError(
                f"no language pack for {self.langFrom if source is None else langTo}"
            )
        missing = [
            language
            for language in dict.fromkeys((source, target))
            if not engine.store.isLanguageInstalled(language)
        ]
        if missing:
            raise MissingPacks(
                # Translators: message presented when local translation needs language packs
                # which are not downloaded. {languages} is a list of language names.
                _(
                    "Local translation needs these languages to be installed: {languages}"
                ).format(languages=languageNames(missing)),
                missing,
                engine.store.missingPacks(missing),
            )
        ctrlMask = engine.ctrlMask(langTo) | controlMask(self.options)
        if source == target and not ctrlMask:
            return chunk, source.code
        engine.setThreads(int(self.options["threads"]))
        translation = self._run(engine, source, target, chunk, ctrlMask)
        return translation, source.code

    def _run(self, engine, source, target, chunk, ctrlMask):
        cancel = engine.newCancel()
        with self._cancelLock:
            self._cancel = cancel
            if self.shouldStop:
                cancel.set()
        try:
            translation = engine.translate(
                source, target, chunk, BEAMS[self.options["quality"]], ctrlMask, cancel
            )
        finally:
            with self._cancelLock:
                self._cancel = None
            cancel.free()
        if translation is None:
            raise TinytranslateError("the translation was stopped")
        return translation

    def _sourceLanguage(self, engine):
        pin = engine.store.pin
        if self.langFrom != AUTO:
            return pin.language(self.langFrom)
        if self._source is None:
            code = chooseSource(
                engine.detect(self.text),
                engine.store.isInstalled,
                self.options.get(FALLBACK_SOURCE, ""),
            )
            if not code:
                raise ServiceError(
                    # Translators: message presented when local translation cannot tell the language of the text.
                    _("Local translation cannot recognize the language of the text")
                )
            self._source = pin.language(code)
        return self._source
