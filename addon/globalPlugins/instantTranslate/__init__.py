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
import inputCore
import gui
import scriptHandler
import textInfos
import tones
import ui
import wx
from speech import speech
from speech.extensions import speechCanceled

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
from .languageMapping import SOURCE, TARGET, providerCode, unsupportedLanguages
from .layer import finally_, getLayerHelp, layerGestures, layerScript
from .output import (
    Translation,
    announce,
    executeWithSpeakOnDemand,
    isSpeechModeOnDemand,
    onMainThread,
    translationHtml,
)
from .recentLanguages import remember
from .speechTranslator import SpeechTranslator, nvdaControlWords
from .textSources import objectText, selectedText, textAtCaret, unitText
from .providers import PROVIDERS, getProvider, nextProvider
from .serviceSettings import requestOptions, serviceSpecs
from .translationErrors import errorMessage
from .translationManager import TranslationManager, TranslationRequest
from .translators.google import languageCache

_addonSummary = addonHandler.getCodeAddon().manifest["summary"]
IDENTIFY_SAMPLE_LENGTH = 500
addonHandler.initTranslation()


def startMessage(translator):
    if translator.totalChunks > 1 and len(translator.text) > translator.maxChunkSize:
        # Translators: message presented when the translation of a long text has been requested,
        # unless the corresponding setting has been unchecked. {count} is the number of parts
        # the text is translated in, as reported by the command announcing the progress.
        return ngettext(
            "Translation started in {count} part, please wait",
            "Translation started in {count} parts, please wait",
            translator.totalChunks,
        ).format(count=translator.totalChunks)
    # Translators: message presented when a translation has been requested and its result is
    # awaited, unless the corresponding setting has been unchecked.
    return _("Translation started, please wait")


def gestureDisplayName(identifier):
    try:
        source, name = inputCore.getDisplayTextForGestureIdentifier(identifier)
    except LookupError:
        return identifier
    return name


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
    recentSourceLanguages = ConfigOption()
    recentTargetLanguages = ConfigOption()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if globalVars.appArgs.secure:
            self.clearGestureBindings()
            return
        config.conf.spec[SECTION] = {**confspec, **serviceSpecs(PROVIDERS.values())}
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
            nvdaControlWords(),
        )
        speech.speak = self.speechTranslator.speak
        speechCanceled.register(self.speechTranslator.cancel)
        languageCache.get()
        self.refreshProviderLanguages()

    def refreshProviderLanguages(self):
        cache = getProvider(self.provider).languageCache
        if cache is not None:
            cache.get()

    def message(self, text):
        with self.speechTranslator.paused():
            ui.message(text)

    def getScript(self, gesture):
        if not self.toggling:
            return super().getScript(gesture)
        gestures = {**layerGestures(type(self)), "kb:escape": "leaveLayer"}
        name = next(
            filter(None, map(gestures.get, gesture.normalizedIdentifiers)), "error"
        )
        return finally_(getattr(self, f"script_{name}"), self.finish)

    def finish(self):
        self.toggling = False

    def script_leaveLayer(self, gesture):
        pass

    def script_error(self, gesture):
        tones.beep(120, 100)

    @scriptHandler.script(
        # Translators: Description of the command opening the Instant Translate layer, presented in input help mode.
        description=_(
            "Instant Translate layer commands. Then press h to list available commands."
        )
    )
    def script_ITLayer(self, gesture):
        if self.toggling:
            self.script_error(gesture)
            return
        self.toggling = True
        tones.beep(100, 10)

    def onConfigProfileSwitch(self):
        migrateProfiles(config.conf.profiles)

    def terminate(self):
        if not globalVars.appArgs.secure:
            self.translations.stopAll()
            config.post_configProfileSwitch.unregister(self.onConfigProfileSwitch)
            gui.settingsDialogs.NVDASettingsDialog.categoryClasses.remove(
                InstantTranslateSettingsPanel
            )
            speech.speak = self._speak
            speechCanceled.unregister(self.speechTranslator.cancel)
            self.speechTranslator.cancel()
        super().terminate()

    @layerScript(
        "shift+t",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the clipboard text from one language to another."),
        speakOnDemand=True,
    )
    def script_translateClipboardText(self, gesture):
        try:
            text = api.getClipData()
        except OSError:
            text = ""
        if not text or text.isspace():
            # Translators: message presented when user presses the shortcut key for translating clipboard text but the clipboard is empty.
            self.message(_("There is no text on the clipboard"))
        else:
            self.translate(text)

    @layerScript(
        "t",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_(
            "Translates the selected text, or the current line when nothing is selected."
        ),
        speakOnDemand=True,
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
            self.message(_("No text to translate"))
        return bool(text)

    @layerScript(
        "g",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the navigator object."),
        speakOnDemand=True,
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
        speakOnDemand=True,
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
        speakOnDemand=True,
    )
    def script_translateReviewWord(self, gesture):
        self.translateReview(textInfos.UNIT_WORD)

    def translateReview(self, unit):
        self.translateOrReport(unitText(api.getReviewPosition(), unit))

    def swapLanguageFor(self, langFrom):
        return self.swapLanguage if langFrom == AUTO and self.autoSwap else None

    def makeRequest(self, text, langFrom, langTo, langSwap=None):
        provider = getProvider(self.provider)
        if unsupportedLanguages(provider, langFrom, langTo):
            return None
        if langSwap is not None and unsupportedLanguages(provider, AUTO, langSwap):
            langSwap = None
        if self.replaceUnderscores:
            text = text.replace("_", " ")
        return TranslationRequest(
            self.provider,
            text,
            providerCode(provider, langFrom, SOURCE),
            providerCode(provider, langTo, TARGET),
            None if langSwap is None else providerCode(provider, langSwap, TARGET),
            requestOptions(provider, self.addonConf),
        )

    def translate(self, text):
        request = self.makeRequest(
            text,
            self.sourceLanguage,
            self.targetLanguage,
            self.swapLanguageFor(self.sourceLanguage),
        )
        if request is None:
            self.announceUnsupported(self.sourceLanguage, self.targetLanguage)
            return
        translator = self.translations.translate(
            request,
            onMainThread(
                lambda result: self.announceTranslation(Translation(text, result))
            ),
            onMainThread(self.translationFailed),
            beep=self.progressBeeps,
        )
        if translator is not None and self.announceStart:
            self.message(startMessage(translator))

    def translationFailed(self, translator):
        error = translator.error if translator is not None else None
        executeWithSpeakOnDemand(self.message, errorMessage(error))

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
            self.message,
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
        self.recentSourceLanguages = remember(self.recentSourceLanguages, [langFrom])
        self.recentTargetLanguages = remember(self.recentTargetLanguages, [langTo])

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
        self.message(_("Languages swapped"))
        self.announceLanguages()
        self.translateSelectionUnlessOnDemand()

    def translateSelectionUnlessOnDemand(self):
        if isSpeechModeOnDemand():
            return
        text = selectedText(api.getCaretObject())
        if text:
            self.translate(text)

    def announceLanguages(self):
        self.message(
            # Translators: message presented to announce the current source and target languages.
            _("Translate: from {lang1} to {lang2}").format(
                lang1=getLanguageName(self.sourceLanguage, short=True),
                lang2=getLanguageName(self.targetLanguage, short=True),
            )
        )
        self.announceUnsupported()

    def announceUnsupported(self, langFrom=None, langTo=None):
        provider = getProvider(self.provider)
        langFrom = langFrom or self.sourceLanguage
        langTo = langTo or self.targetLanguage
        for code in unsupportedLanguages(provider, langFrom, langTo):
            self.message(
                # Translators: message presented when the translation service lists no language chosen in the settings. {provider} is the name of the service, {language} the name of the language.
                _("{provider} does not support {language}").format(
                    provider=provider.providerName, language=getLanguageName(code)
                )
            )

    def useLanguagePair(self, slot):
        pairs = parsePairs(self.languagePairs)
        if slot >= len(pairs):
            self.message(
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
        speakOnDemand=True,
    )
    def script_nextProvider(self, gesture):
        self.provider = nextProvider(self.provider)
        self.refreshProviderLanguages()
        self.announceProvider()

    def announceProvider(self):
        self.message(
            # Translators: message presented when switching to another translation service.
            _("Using service: {provider}").format(
                provider=getProvider(self.provider).providerName
            )
        )
        self.announceUnsupported()

    @layerScript(
        "a",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Announces the current source and target languages."),
        speakOnDemand=True,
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
            self.message(_("Last translation copied in clipboard"))
        else:
            # Translators: message presented to announce no previous translation disponibility
            self.message(_("No stored translation"))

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
            self.message(_("No stored translation"))

    @layerScript(
        "i",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_(
            "Identifies the language of the selected text, or of the current line when nothing is selected."
        ),
        speakOnDemand=True,
    )
    def script_identifyLanguage(self, gesture):
        text = self.getTextAtCaret()
        if not self.reportIfNoText(text):
            return
        request = self.makeRequest(
            text[:IDENTIFY_SAMPLE_LENGTH], AUTO, self.targetLanguage
        )
        if request is None:
            self.announceUnsupported(AUTO, self.targetLanguage)
            return
        # Translators: message presented while the language of the text is being identified.
        self.message(_("Language is..."))
        self.translations.translate(
            request,
            onMainThread(self.languageIdentified),
            onMainThread(self.translationFailed),
            beep=self.progressBeeps,
        )

    def languageIdentified(self, result):
        language = result.detectedLanguage
        if not language:
            self.translationFailed(None)
            return
        executeWithSpeakOnDemand(self.message, getLanguageName(language))

    @layerScript(
        "l",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Translates the last spoken text."),
        speakOnDemand=True,
    )
    def script_translateLastSpokenText(self, gesture):
        if self.speechTranslator.lastSpokenText:
            self.translate(self.speechTranslator.lastSpokenText)

    @layerScript(
        "p",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Announces how far the translation in progress has got."),
        speakOnDemand=True,
    )
    def script_translationStatus(self, gesture):
        progress = self.translations.progress()
        if progress is None:
            # Translators: message presented when the user asks about a translation, but none is running.
            self.message(_("No translation in progress"))
            return
        self.message(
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
        speakOnDemand=True,
    )
    def script_stopTranslation(self, gesture):
        if self.translations.stopAll():
            # Translators: message presented to announce that the translations in progress were cancelled.
            self.message(_("Translation stopped"))
        else:
            # Translators: message presented when the user asks to stop translating, but nothing is running.
            self.message(_("No translation in progress"))

    @layerScript(
        "r",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Clears the cache of recent translations."),
        speakOnDemand=True,
    )
    def script_clearTranslationCache(self, gesture):
        self.translations.clearCache()
        # Translators: message presented to announce that the cache of recent translations has been emptied.
        self.message(_("Translation cache cleared"))

    def assignedGestures(self):
        gestures = {}
        userGestures = inputCore.manager.userGestureMap.getScriptsForAllGestures()
        for cls, identifier, scriptName in userGestures:
            if scriptName and isinstance(self, cls):
                gestures.setdefault(scriptName, []).append(
                    gestureDisplayName(identifier)
                )
        return gestures

    @layerScript(
        "h",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Announces all available layer commands."),
        speakOnDemand=True,
    )
    def script_displayHelp(self, gesture):
        ui.browseableMessage(
            getLayerHelp(type(self), self.assignedGestures()),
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
        wx.CallAfter(
            gui.mainFrame.popupSettingsDialog,
            gui.settingsDialogs.NVDASettingsDialog,
            InstantTranslateSettingsPanel,
        )

    @layerScript(
        "v",
        # Translators: Description of a layer command, presented in input help mode and in the command list.
        description=_("Toggles automatic translation of speech output."),
    )
    def script_toggleAutoTranslate(self, gesture):
        enable = not self.speechTranslator.enabled
        self.speechTranslator.enabled = enable
        if enable:
            # Translators: message presented to announce that automatic translation is enabled.
            self.message(_("Automatic translation enabled"))
        else:
            self.speechTranslator.cancel()
            # Translators: message presented to announce that automatic translation is disabled.
            self.message(_("Automatic translation disabled"))

    __gestures = {
        "kb:NVDA+shift+t": "ITLayer",
    }


def makeLanguagePairScript(slot):
    def script(self, gesture):
        self.useLanguagePair(slot)

    script.__name__ = f"script_useLanguagePair{slot + 1}"
    return layerScript(
        PAIR_KEYS[slot],
        # Translators: Description of a layer command, presented in input help mode and in the command
        # list. {number} is the number of the language pair, from 1 to 10.
        description=_(
            "Switches to the language pair {number} configured in the settings."
        ).format(number=slot + 1),
        speakOnDemand=True,
    )(script)


for _slot in range(MAX_PAIRS):
    _pairScript = makeLanguagePairScript(_slot)
    setattr(GlobalPlugin, _pairScript.__name__, _pairScript)
del _slot, _pairScript
