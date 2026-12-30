# __init__.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# ruslan <ru2020slan@yandex.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# This addon was been repacked and optimized for executing without standalone Python by Outsider <outsidepro@rambler.ru>.
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import addonHandler
import api
import config
import globalPluginHandler
import globalVars
import gui
import queueHandler
import scriptHandler
import textInfos
import tones
import ui
import wx

from .addonConfig import (
    OUTPUT_BOTH,
    OUTPUT_SPEECH,
    OUTPUT_WINDOW,
    SECTION,
    ConfigOption,
    confspec,
    migrateProfiles,
)
from .settingsPanel import InstantTranslateSettingsPanel
from .languagePairs import MAX_PAIRS, PAIR_KEYS, parsePairs
from .languageNames import AUTO, getLanguageName
from .layer import (
    SCRIPT_PREFIX,
    finally_,
    getLayerGestures,
    getLayerHelp,
    layerScript,
)
from .output import (
    SPEAK_ON_DEMAND,
    Translation,
    announce,
    executeWithSpeakOnDemand,
    isSpeechModeOnDemand,
    speech,
    translationHtml,
)
from .speechTranslator import SpeechTranslator
from .textSources import objectText, selectedText, textAtCaret, unitText
from .providers import getProvider, nextProvider
from .translationErrors import errorMessage
from .translationManager import TranslationManager, TranslationRequest
from .translators.google import languageCache

_addonSummary = addonHandler.getCodeAddon().manifest["summary"]
IDENTIFY_SAMPLE_LENGTH = 500
addonHandler.initTranslation()


def popupSettingsDialog(panelClass):
    try:
        popup = gui.mainFrame.popupSettingsDialog
    except AttributeError:
        popup = gui.mainFrame._popupSettingsDialog
    popup(gui.settingsDialogs.NVDASettingsDialog, panelClass)


def onMainThread(function):

    def queue(*args):
        queueHandler.queueFunction(queueHandler.eventQueue, function, *args)

    return queue


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    scriptCategory = _addonSummary

    sourceLanguage = ConfigOption()
    targetLanguage = ConfigOption()
    swapLanguage = ConfigOption()
    copyTranslation = ConfigOption()
    autoSwap = ConfigOption()
    isAutoSwapped = ConfigOption()
    replaceUnderscores = ConfigOption()
    progressBeeps = ConfigOption()
    languagePairs = ConfigOption()
    provider = ConfigOption()
    announceStart = ConfigOption()
    outputMode = ConfigOption()
    announceDetectedLanguage = ConfigOption()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if globalVars.appArgs.secure:
            return
        config.conf.spec[SECTION] = confspec
        migrateProfiles(config.conf.profiles)
        config.post_configProfileSwitch.register(self.onConfigProfileSwitch)
        self.addonConf = config.conf[SECTION]
        self.toggling = False
        self.lastTranslation = None
        self.translations = TranslationManager()
        InstantTranslateSettingsPanel.addonConf = self.addonConf
        gui.settingsDialogs.NVDASettingsDialog.categoryClasses.append(
            InstantTranslateSettingsPanel
        )
        self._speak = speech.speak
        self.speechTranslator = SpeechTranslator(
            self._speak,
            self.translations,
            lambda text: self.makeRequest(
                text, self.sourceLanguage, self.targetLanguage
            ),
            lambda result: self.copyResult(result.translation),
            onMainThread,
        )
        speech.speak = self.speechTranslator.speak
        languageCache.get()

    def getScript(self, gesture):
        script = super().getScript(gesture)
        if not self.toggling:
            return script
        return finally_(script or self.script_error, self.finish)

    def finish(self):
        self.toggling = False
        self.clearGestureBindings()
        self.bindGestures(self.__gestures)

    def script_error(self, gesture):
        tones.beep(120, 100)

    @scriptHandler.script(
        # Translators: Description of the command opening the Instant Translate layer, presented in input help mode.
        description=_(
            "Instant Translate layer commands. Then press h to list available commands."
        )
    )
    def script_ITLayer(self, gesture):
        # A run-time binding will occur from which we can perform various layered translation commands.
        # First, check if a second press of the script was done.
        if self.toggling:
            self.script_error(gesture)
            return
        self.bindGestures(getLayerGestures(type(self)))
        self.toggling = True
        tones.beep(100, 10)

    def onConfigProfileSwitch(self):
        migrateProfiles(config.conf.profiles)

    def terminate(self):
        self.translations.stopAll()
        config.post_configProfileSwitch.unregister(self.onConfigProfileSwitch)
        gui.settingsDialogs.NVDASettingsDialog.categoryClasses.remove(
            InstantTranslateSettingsPanel
        )
        speech.speak = self._speak
        self.speechTranslator.cancel()

    @layerScript(
        "shift+t",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the clipboard text from one language to another."),
        **SPEAK_ON_DEMAND,
    )
    def script_translateClipboardText(self, gesture):
        try:
            text = api.getClipData()
        except OSError:
            text = ""
        if not text or text.isspace():
            # Translators: message presented when user presses the shortcut key for translating clipboard text but the clipboard is empty.
            ui.message(_("There is no text on the clipboard"))
        else:
            self.translate(text)

    @layerScript(
        "t",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_(
            "Translates the selected text, or the current line when nothing is selected."
        ),
        **SPEAK_ON_DEMAND,
    )
    def script_translateSelection(self, gesture):
        self.translateOrReport(self.getTextAtCaret())

    def getTextAtCaret(self):
        return textAtCaret(api.getCaretObject(), api.getFocusObject())

    def translateOrReport(self, text):
        if self.reportIfNoText(text):
            self.translate(text)

    def reportIfNoText(self, text):
        if not text:
            # Translators: message presented when the user asks to translate, but there is no text there.
            ui.message(_("No text to translate"))
        return bool(text)

    @layerScript(
        "g",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the navigator object."),
        **SPEAK_ON_DEMAND,
    )
    def script_translateNavigatorObject(self, gesture):
        self.translateOrReport(objectText(api.getNavigatorObject()))

    @layerScript(
        "w",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_(
            "Translates the line at the review cursor. Pressed 2 times when assigned to a gesture,"
            " translates the word at the review cursor."
        ),
        **SPEAK_ON_DEMAND,
    )
    def script_translateReviewLine(self, gesture):
        if scriptHandler.getLastScriptRepeatCount() > 0:
            self.translations.stopAll()
            self.translateReview(textInfos.UNIT_WORD)
        else:
            self.translateReview(textInfos.UNIT_LINE)

    @layerScript(
        "shift+w",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the word at the review cursor."),
        **SPEAK_ON_DEMAND,
    )
    def script_translateReviewWord(self, gesture):
        self.translateReview(textInfos.UNIT_WORD)

    def translateReview(self, unit):
        self.translateOrReport(unitText(api.getReviewPosition(), unit))

    def swapLanguageFor(self, langFrom):
        return self.swapLanguage if langFrom == AUTO and self.autoSwap else None

    def makeRequest(self, text, langFrom, langTo, langSwap=None):
        if self.replaceUnderscores:
            text = text.replace("_", " ")
        return TranslationRequest(self.provider, text, langFrom, langTo, langSwap)

    def translate(self, text):
        request = self.makeRequest(
            text,
            self.sourceLanguage,
            self.targetLanguage,
            self.swapLanguageFor(self.sourceLanguage),
        )
        translator = self.translations.translate(
            request,
            onMainThread(
                lambda result: self.announceTranslation(Translation(text, result))
            ),
            onMainThread(self.translationFailed),
            beep=self.progressBeeps,
        )
        if translator is not None and self.announceStart:
            # Translators: message presented when a translation has been requested and its result is
            # awaited, unless the corresponding setting has been unchecked.
            ui.message(_("Translation started, please wait"))

    def translationFailed(self, translator):
        error = translator.error if translator is not None else None
        executeWithSpeakOnDemand(ui.message, errorMessage(error))

    def announceTranslation(self, translation):
        self.lastTranslation = translation
        result = translation.result
        if self.outputMode in (OUTPUT_SPEECH, OUTPUT_BOTH):
            self.announceDetected(result)
            executeWithSpeakOnDemand(announce, result.translation, result.langTo)
        if self.outputMode in (OUTPUT_WINDOW, OUTPUT_BOTH):
            self.showTranslation(translation)
        self.copyResult(result.translation)

    def announceDetected(self, result):
        if not self.announceDetectedLanguage or self.sourceLanguage != AUTO:
            return
        if not result.detectedLanguage or result.detectedLanguage == AUTO:
            return
        executeWithSpeakOnDemand(
            ui.message,
            # Translators: message presented before a translation, when the source language is automatic.
            # {language} is the name of the language recognized in the translated text.
            _("Detected language: {language}").format(
                language=getLanguageName(result.detectedLanguage)
            ),
        )

    def showTranslation(self, translation):
        ui.browseableMessage(
            translationHtml(translation),
            # Translators: title of the window presenting a translation and its original text.
            _("Instant Translate: translation"),
            isHtml=True,
        )

    def copyResult(self, translation):
        if self.copyTranslation:
            api.copyToClip(translation)

    def setLanguages(self, langFrom, langTo):
        self.sourceLanguage, self.targetLanguage = langFrom, langTo

    @layerScript(
        "s",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Swaps the source and target languages."),
    )
    def script_swapLanguages(self, gesture):
        if self.sourceLanguage == AUTO:
            self.setLanguages(self.targetLanguage, self.swapLanguage)
            self.isAutoSwapped = True
        elif self.isAutoSwapped and self.targetLanguage == self.swapLanguage:
            self.setLanguages(AUTO, self.sourceLanguage)
            self.isAutoSwapped = False
        else:
            self.setLanguages(self.targetLanguage, self.sourceLanguage)
        # Translators: message presented to announce that the source and target languages have been swapped.
        ui.message(_("Languages swapped"))
        self.announceLanguages()
        self.translateSelectionUnlessOnDemand()

    def translateSelectionUnlessOnDemand(self):
        if isSpeechModeOnDemand():
            return
        text = selectedText(api.getCaretObject())
        if text:
            self.translate(text)

    def announceLanguages(self):
        ui.message(
            # Translators: message presented to announce the current source and target languages.
            _("Translate: from {lang1} to {lang2}").format(
                lang1=getLanguageName(self.sourceLanguage, short=True),
                lang2=getLanguageName(self.targetLanguage, short=True),
            )
        )

    def useLanguagePair(self, slot, gesture):
        pairs = parsePairs(self.languagePairs)
        if slot >= len(pairs):
            ui.message(
                # Translators: message presented when the user switches to a slot holding no language pair yet. {slot} is the number of that slot, from 1 to 10.
                _("No language pair in slot {slot}").format(slot=slot + 1)
            )
            return
        pair = pairs[slot]
        self.setLanguages(pair.langFrom, pair.langTo)
        self.isAutoSwapped = False
        self.announceLanguages()
        self.translateSelectionUnlessOnDemand()

    @layerScript(
        "n",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Switches to the next translation service."),
        **SPEAK_ON_DEMAND,
    )
    def script_nextProvider(self, gesture):
        self.provider = nextProvider(self.provider)
        self.announceProvider()

    def announceProvider(self):
        ui.message(
            # Translators: message presented when switching to another translation service.
            _("Using service: {provider}").format(
                provider=getProvider(self.provider).providerName
            )
        )

    @layerScript(
        "a",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Announces the current source and target languages."),
        **SPEAK_ON_DEMAND,
    )
    def script_announceLanguages(self, gesture):
        self.announceLanguages()

    @layerScript(
        "c",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Copies the last translation to the clipboard."),
    )
    def script_copyLastResult(self, gesture):
        if self.lastTranslation:
            api.copyToClip(self.lastTranslation.result.translation)
            # Translators: message presented to announce a successful copy
            ui.message(_("Last translation copied in clipboard"))
        else:
            # Translators: message presented to announce no previous translation disponibility
            ui.message(_("No stored translation"))

    @layerScript(
        "e",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Shows the last translation and its original text in a window."),
    )
    def script_showLastTranslation(self, gesture):
        if self.lastTranslation:
            self.showTranslation(self.lastTranslation)
        else:
            # Translators: message presented to announce no previous translation disponibility
            ui.message(_("No stored translation"))

    @layerScript(
        "i",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_(
            "Identifies the language of the selected text, or of the current line when nothing is selected."
        ),
        **SPEAK_ON_DEMAND,
    )
    def script_identifyLanguage(self, gesture):
        text = self.getTextAtCaret()
        if not self.reportIfNoText(text):
            return
        # Translators: message presented while the language of the text is being identified.
        ui.message(_("Language is..."))
        self.translations.translate(
            self.makeRequest(text[:IDENTIFY_SAMPLE_LENGTH], AUTO, self.targetLanguage),
            onMainThread(self.languageIdentified),
            onMainThread(self.translationFailed),
            beep=self.progressBeeps,
        )

    def languageIdentified(self, result):
        language = result.detectedLanguage
        if not language:
            self.translationFailed(None)
            return
        executeWithSpeakOnDemand(ui.message, getLanguageName(language))

    @layerScript(
        "l",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the last spoken text."),
        **SPEAK_ON_DEMAND,
    )
    def script_translateLastSpokenText(self, gesture):
        if self.speechTranslator.lastSpokenText:
            self.translate(self.speechTranslator.lastSpokenText)

    @layerScript(
        "p",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Announces how far the translation in progress has got."),
        **SPEAK_ON_DEMAND,
    )
    def script_translationStatus(self, gesture):
        progress = self.translations.progress()
        if progress is None:
            # Translators: message presented when the user asks about a translation, but none is running.
            ui.message(_("No translation in progress"))
            return
        ui.message(
            # Translators: message presented to announce how far the translation in progress has got.
            # {done} parts are translated out of {total}, {remaining} are left and {percent} is a percentage.
            _(
                "Translating: {done} of {total} parts done, {remaining} remaining, {percent}%"
            ).format(
                done=progress.done,
                total=progress.total,
                remaining=progress.remaining,
                percent=progress.percent,
            )
        )

    @layerScript(
        "x",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Stops the translations in progress."),
        **SPEAK_ON_DEMAND,
    )
    def script_stopTranslation(self, gesture):
        if self.translations.stopAll():
            # Translators: message presented to announce that the translations in progress were cancelled.
            ui.message(_("Translation stopped"))
        else:
            # Translators: message presented when the user asks to stop translating, but nothing is running.
            ui.message(_("No translation in progress"))

    @layerScript(
        "r",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Clears the cache of recent translations."),
        **SPEAK_ON_DEMAND,
    )
    def script_clearTranslationCache(self, gesture):
        self.translations.clearCache()
        # Translators: message presented to announce that the cache of recent translations has been emptied.
        ui.message(_("Translation cache cleared"))

    @layerScript(
        "h",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Announces all available layer commands."),
        **SPEAK_ON_DEMAND,
    )
    def script_displayHelp(self, gesture):
        ui.browseableMessage(
            getLayerHelp(type(self)),
            # Translators: title of the window listing the commands of the add-on.
            _("Instant Translate commands"),
            isHtml=True,
        )

    @layerScript(
        "o",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Opens the Instant Translate settings dialog."),
    )
    def script_showSettings(self, gesture):
        wx.CallAfter(popupSettingsDialog, InstantTranslateSettingsPanel)

    @layerScript(
        "v",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Toggles automatic translation of speech output."),
    )
    def script_toggleAutoTranslate(self, gesture):
        enable = not self.speechTranslator.enabled
        self.speechTranslator.enabled = False
        self.speechTranslator.cancel()
        if enable:
            # Translators: message presented to announce that automatic translation is enabled.
            ui.message(_("Automatic translation enabled"))
        else:
            # Translators: message presented to announce that automatic translation is disabled.
            ui.message(_("Automatic translation disabled"))
        self.speechTranslator.enabled = enable

    __gestures = {
        "kb:NVDA+shift+t": "ITLayer",
    }


def makeLanguagePairScript(slot):
    def script(self, gesture):
        self.useLanguagePair(slot, gesture)

    script.__name__ = "%suseLanguagePair%d" % (SCRIPT_PREFIX, slot + 1)
    return layerScript(
        PAIR_KEYS[slot],
        # Translators: Description of a layer command, presented in input help mode and in the command
        # list. {number} is the number of the language pair, from 1 to 10.
        description=_(
            "Switches to the language pair {number} configured in the settings."
        ).format(number=slot + 1),
        **SPEAK_ON_DEMAND,
    )(script)


for _slot in range(MAX_PAIRS):
    _pairScript = makeLanguagePairScript(_slot)
    setattr(GlobalPlugin, _pairScript.__name__, _pairScript)
del _slot, _pairScript
