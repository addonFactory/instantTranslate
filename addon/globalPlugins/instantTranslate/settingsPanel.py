# settingsPanel.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# ruslan <ru2020slan@yandex.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# other nvda contributors
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import addonHandler
import gui
import gui.guiHelper
import wx
from gui.settingsDialogs import SettingsPanel

from .addonConfig import OUTPUT_BOTH, OUTPUT_SPEECH, OUTPUT_WINDOW
from .languageChoice import LanguageChoice
from .languagePairs import MAX_PAIRS, LanguagePair, formatPairs, parsePairs, slotLabel
from .languageNames import AUTO, getLanguageName, getLanguages, getLanguagesOfAll
from .providers import PROVIDERS, getProvider
from .recentLanguages import remember, withRecentFirst
from .serviceSettings import CHECKBOX, TEXT

addonHandler.initTranslation()


def updatePanelLayout(panel):
    panel.Layout()
    sendLayoutUpdatedEvent = getattr(panel, "_sendLayoutUpdatedEvent", None)
    if sendLayoutUpdatedEvent is not None:
        sendLayoutUpdatedEvent()


def providerLanguages(providerId):
    cache = getProvider(providerId).languageCache
    return getLanguages("source", cache), getLanguages("target", cache)


def allServiceLanguages():
    caches = [provider.languageCache for provider in PROVIDERS.values()]
    return getLanguagesOfAll("source", caches), getLanguagesOfAll("target", caches)


def addLanguageChoice(helper, label, languages, code, **options):
    control = helper.addLabeledControl(label, wx.Choice, choices=[])
    if options.get("describeKept") is not None:
        options["hint"] = helper.addItem(wx.StaticText(control.GetParent(), label=""))
    choice = LanguageChoice(control, languages, **options)
    control.Bind(wx.EVT_CHOICE, choice.onChoice)
    choice.select(code)
    return choice


def addServiceOption(parent, helper, option, value):
    if option.kind == CHECKBOX:
        control = helper.addItem(wx.CheckBox(parent, label=option.label))
    elif option.kind == TEXT:
        control = helper.addLabeledControl(option.label, wx.TextCtrl)
    else:
        raise ValueError(f"{option.key}: unknown option kind {option.kind!r}")
    control.SetValue(value)
    return control


def serviceOptionValue(option, control):
    value = control.GetValue()
    return value.strip() if option.kind == TEXT else value


def addGroup(parent, helper, label):
    groupSizer = wx.StaticBoxSizer(wx.VERTICAL, parent, label=label)
    helper.addItem(groupSizer, flag=wx.EXPAND)
    return groupSizer, gui.guiHelper.BoxSizerHelper(
        groupSizer.GetStaticBox(), sizer=groupSizer
    )


LANGUAGES_GROUP = "languages"
SWAP_GROUP = "swap"
TEXT_GROUP = "text"
FEEDBACK_GROUP = "feedback"
GROUP_LABELS = {
    # Translators: A group of settings in addon settings dialog.
    LANGUAGES_GROUP: _("Service and languages"),
    # Translators: A group of settings in addon settings dialog, shown if source language is on auto.
    SWAP_GROUP: _("Swapping"),
    # Translators: A group of settings in addon settings dialog.
    TEXT_GROUP: _("Text and results"),
    # Translators: A group of settings in addon settings dialog.
    FEEDBACK_GROUP: _("Feedback"),
}

OUTPUT_MODES = (
    # Translators: A choice of the "Present translations" setting.
    (OUTPUT_SPEECH, _("Speak")),
    # Translators: A choice of the "Present translations" setting.
    (OUTPUT_WINDOW, _("Show in a window")),
    # Translators: A choice of the "Present translations" setting.
    (OUTPUT_BOTH, _("Speak and show in a window")),
)

CHECKBOXES = (
    (
        SWAP_GROUP,
        "autoSwap",
        # Translators: A setting in addon settings dialog, shown if source language is on auto.
        _("Swap automatically when the text is in the target language"),
    ),
    (
        TEXT_GROUP,
        "replaceUnderscores",
        # Translators: A setting in addon settings dialog.
        _("Replace underscores with spaces"),
    ),
    (
        TEXT_GROUP,
        "copyTranslation",
        # Translators: A setting in addon settings dialog.
        _("Copy translation result to clipboard"),
    ),
    (
        FEEDBACK_GROUP,
        "announceStart",
        # Translators: A setting in addon settings dialog.
        _("Announce when a translation starts"),
    ),
    (
        FEEDBACK_GROUP,
        "announceDetectedLanguage",
        # Translators: A setting in addon settings dialog.
        _("Announce the detected language when the source language is automatic"),
    ),
    (
        FEEDBACK_GROUP,
        "progressBeeps",
        # Translators: A setting in addon settings dialog.
        _("Beep while a translation is in progress"),
    ),
)


class InstantTranslateSettingsPanel(SettingsPanel):
    # Translators: name of the dialog.
    title = _("Instant Translate")

    def makeSettings(self, sizer):
        helper = gui.guiHelper.BoxSizerHelper(self, sizer=sizer)
        self.provider = self.addonConf["provider"]
        self.sourceLangs, self.targetLangs = providerLanguages(self.provider)
        self.recentSources = list(self.addonConf["recentSourceLanguages"])
        self.recentTargets = list(self.addonConf["recentTargetLanguages"])
        self.languagePairs = parsePairs(self.addonConf["languagePairs"])
        groups = {
            key: addGroup(self, helper, label) for key, label in GROUP_LABELS.items()
        }

        languagesHelper = groups[LANGUAGES_GROUP][1]
        self._providerChoice = languagesHelper.addLabeledControl(
            # Translators: A setting in addon settings dialog, selecting the translation service to use.
            _("Translation service:"),
            wx.Choice,
            choices=[provider.providerName for provider in PROVIDERS.values()],
        )
        self._providerChoice.SetSelection(
            list(PROVIDERS).index(self.provider) if self.provider in PROVIDERS else 0
        )
        self._providerChoice.Bind(wx.EVT_CHOICE, self.onProviderSelect)
        self.sourceChoice = addLanguageChoice(
            languagesHelper,
            # Translators: A setting in addon settings dialog.
            _("Source language:"),
            self.sourceLanguages(),
            self.addonConf["sourceLanguage"],
            describeKept=self.describeKeptLanguage,
            onHintChanged=self.updateLayout,
            onChange=self.updateSwapControls,
        )
        self.targetChoice = addLanguageChoice(
            languagesHelper,
            # Translators: A setting in addon settings dialog.
            _("Target language:"),
            self.targetLanguages(),
            self.addonConf["targetLanguage"],
            describeKept=self.describeKeptLanguage,
            onHintChanged=self.updateLayout,
        )

        self.swapGroup = groups[SWAP_GROUP][0]
        self.swapChoice = addLanguageChoice(
            groups[SWAP_GROUP][1],
            # Translators: A setting in addon settings dialog, shown if source language is on auto.
            _("Language for swapping:"),
            self.targetLanguages(),
            self.addonConf["swapLanguage"],
            describeKept=self.describeKeptLanguage,
            onHintChanged=self.updateLayout,
        )

        outputModes = [mode for mode, label in OUTPUT_MODES]
        self.outputModeChoice = groups[TEXT_GROUP][1].addLabeledControl(
            # Translators: A setting in addon settings dialog, choosing how translations are presented.
            _("Present translations:"),
            wx.Choice,
            choices=[label for mode, label in OUTPUT_MODES],
        )
        outputMode = self.addonConf["outputMode"]
        self.outputModeChoice.SetSelection(
            outputModes.index(outputMode) if outputMode in outputModes else 0
        )

        self.checkboxes = {}
        for group, key, label in CHECKBOXES:
            groupSizer, groupHelper = groups[group]
            checkbox = groupHelper.addItem(
                wx.CheckBox(groupSizer.GetStaticBox(), label=label)
            )
            checkbox.SetValue(self.addonConf[key])
            self.checkboxes[key] = checkbox
        self.addServiceSections(helper)

        buttons = gui.guiHelper.ButtonHelper(wx.HORIZONTAL)
        # Translators: A button in addon settings dialog, opening the language pairs dialog.
        self.pairsBtn = buttons.addButton(self, label=_("Language &pairs..."))
        self.pairsBtn.Bind(wx.EVT_BUTTON, self.onLanguagePairs)
        # Translators: A button in addon settings dialog, opening the donation dialog.
        self.donateBtn = buttons.addButton(self, label=_("Support an author..."))
        self.donateBtn.Bind(wx.EVT_BUTTON, self.onDonate)
        helper.addItem(buttons)
        self.updateSwapControls()
        self.updateServiceSections()

    def addServiceSections(self, helper):
        self.serviceSections = {}
        for providerId, provider in PROVIDERS.items():
            if not provider.settings:
                continue
            groupSizer, groupHelper = addGroup(
                self,
                helper,
                # Translators: A group of settings in addon settings dialog, holding the settings
                # of one translation service. {provider} is the name of the service.
                _("{provider} settings").format(provider=provider.providerName),
            )
            section = self.addonConf[providerId]
            controls = {
                option.key: addServiceOption(
                    groupSizer.GetStaticBox(), groupHelper, option, section[option.key]
                )
                for option in provider.settings
            }
            self.serviceSections[providerId] = (groupSizer, controls)

    def updateServiceSections(self):
        changed = False
        for providerId, (groupSizer, controls) in self.serviceSections.items():
            shown = providerId == self.provider
            if groupSizer.GetStaticBox().IsShown() == shown:
                continue
            groupSizer.GetStaticBox().Show(shown)
            groupSizer.ShowItems(shown)
            changed = True
        if changed:
            updatePanelLayout(self)

    def selectProvider(self, providerId):
        self._providerChoice.SetSelection(list(PROVIDERS).index(providerId))
        self.onProviderSelect(None)

    def invalidServiceOption(self):
        for providerId, (groupSizer, controls) in self.serviceSections.items():
            for option in PROVIDERS[providerId].settings:
                if option.validate is None:
                    continue
                control = controls[option.key]
                message = option.validate(serviceOptionValue(option, control))
                if message is not None:
                    return providerId, control, message
        return None

    def isValid(self):
        invalid = self.invalidServiceOption()
        if invalid is None:
            return True
        providerId, control, message = invalid
        self.selectProvider(providerId)
        # Translators: title of the message box telling that a setting is invalid.
        gui.messageBox(message, _("Invalid setting"), wx.OK | wx.ICON_ERROR, self)
        control.SetFocus()
        return False

    def sourceLanguages(self):
        return withRecentFirst(self.sourceLangs, self.recentSources)

    def targetLanguages(self):
        return withRecentFirst(self.targetLangs, self.recentTargets)

    def pairLanguages(self):
        sources, targets = allServiceLanguages()
        return (
            withRecentFirst(sources, self.recentSources),
            withRecentFirst(targets, self.recentTargets),
        )

    def describeKeptLanguage(self, code):
        return (
            # Translators: shown under a language list of the settings, when the language chosen
            # before is not supported by the selected service. {language} is the name of that
            # language, {provider} the name of the service.
            _(
                "{language} is kept for other services; {provider} does not support it"
            ).format(
                language=getLanguageName(code),
                provider=getProvider(self.provider).providerName,
            )
        )

    def updateLayout(self):
        updatePanelLayout(self)

    def rememberPair(self, pair):
        self.recentSources = remember(self.recentSources, [pair.langFrom])
        self.recentTargets = remember(self.recentTargets, [pair.langTo])

    def postInit(self):
        self.sourceChoice.control.SetFocus()

    def onDonate(self, evt):
        from .donateDialog import requestDonations

        requestDonations(self)

    def onLanguagePairs(self, evt):
        dialog = LanguagePairsDialog(
            self, self.languagePairs, self.pairLanguages, self.rememberPair
        )
        try:
            if dialog.ShowModal() == wx.ID_OK:
                self.languagePairs = dialog.pairs
        finally:
            dialog.Destroy()
        self.pairsBtn.SetFocus()

    def onProviderSelect(self, event):
        self.provider = list(PROVIDERS)[self._providerChoice.GetSelection()]
        self.sourceLangs, self.targetLangs = providerLanguages(self.provider)
        self.sourceChoice.setLanguages(self.sourceLanguages())
        self.targetChoice.setLanguages(self.targetLanguages())
        self.swapChoice.setLanguages(self.targetLanguages())
        self.updateSwapControls()
        self.updateServiceSections()

    def updateSwapControls(self):
        isAuto = self.sourceChoice.code == AUTO
        if self.swapGroup.GetStaticBox().IsShown() == isAuto:
            return
        self.swapGroup.GetStaticBox().Show(isAuto)
        self.swapGroup.ShowItems(isAuto)
        updatePanelLayout(self)

    def onSave(self):
        self.addonConf["provider"] = self.provider
        self.addonConf["sourceLanguage"] = self.sourceChoice.code
        self.addonConf["targetLanguage"] = self.targetChoice.code
        self.addonConf["swapLanguage"] = self.swapChoice.code
        self.addonConf["outputMode"] = OUTPUT_MODES[
            self.outputModeChoice.GetSelection()
        ][0]
        for key, checkbox in self.checkboxes.items():
            self.addonConf[key] = checkbox.GetValue()
        self.addonConf["languagePairs"] = formatPairs(self.languagePairs)
        self.addonConf["recentSourceLanguages"] = remember(
            self.recentSources, [self.sourceChoice.code]
        )
        targets = [self.targetChoice.code]
        if self.sourceChoice.code == AUTO:
            targets.append(self.swapChoice.code)
        self.addonConf["recentTargetLanguages"] = remember(self.recentTargets, targets)
        for providerId, (groupSizer, controls) in self.serviceSections.items():
            section = self.addonConf[providerId]
            for option in PROVIDERS[providerId].settings:
                section[option.key] = serviceOptionValue(option, controls[option.key])


class LanguagePairsDialog(wx.Dialog):
    def __init__(self, parent, pairs, languageLists, onPairChosen):
        # Translators: title of the dialog managing the language pairs.
        super().__init__(parent, title=_("Language pairs"))
        self.pairs = list(pairs)
        self.languageLists = languageLists
        self.onPairChosen = onPairChosen

        mainSizer = wx.BoxSizer(wx.VERTICAL)
        helper = gui.guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)

        # Translators: label of the list of language pairs, in the language pairs dialog.
        listLabel = _(
            "Language &pairs, activated by the keys 1 to 0 of the Instant Translate layer:"
        )
        self.pairsList = helper.addLabeledControl(
            listLabel, wx.ListBox, choices=[], style=wx.LB_SINGLE
        )
        self.pairsList.Bind(wx.EVT_LISTBOX, self.onSelect)
        self.pairsList.Bind(wx.EVT_LISTBOX_DCLICK, self.onEdit)

        buttonHelper = gui.guiHelper.ButtonHelper(wx.HORIZONTAL)
        # Translators: a button of the language pairs dialog.
        self.addBtn = buttonHelper.addButton(self, label=_("&Add"))
        # Translators: a button of the language pairs dialog.
        self.editBtn = buttonHelper.addButton(self, label=_("&Edit"))
        # Translators: a button of the language pairs dialog.
        self.removeBtn = buttonHelper.addButton(self, label=_("&Remove"))
        # Translators: a button of the language pairs dialog, moving a pair one slot up.
        self.upBtn = buttonHelper.addButton(self, label=_("Move &up"))
        # Translators: a button of the language pairs dialog, moving a pair one slot down.
        self.downBtn = buttonHelper.addButton(self, label=_("Move &down"))
        self.addBtn.Bind(wx.EVT_BUTTON, self.onAdd)
        self.editBtn.Bind(wx.EVT_BUTTON, self.onEdit)
        self.removeBtn.Bind(wx.EVT_BUTTON, self.onRemove)
        self.upBtn.Bind(wx.EVT_BUTTON, self.onMoveUp)
        self.downBtn.Bind(wx.EVT_BUTTON, self.onMoveDown)
        helper.addItem(buttonHelper)

        helper.addDialogDismissButtons(self.CreateButtonSizer(wx.OK | wx.CANCEL))
        mainSizer.Add(
            helper.sizer, border=gui.guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL
        )
        mainSizer.Fit(self)
        self.SetSizer(mainSizer)
        self.refresh(0 if self.pairs else wx.NOT_FOUND)
        self.CentreOnScreen()
        self.pairsList.SetFocus()

    def refresh(self, selection):
        self.pairsList.Set(
            [slotLabel(index, pair) for index, pair in enumerate(self.pairs)]
        )
        if self.pairs:
            self.pairsList.SetSelection(max(0, min(selection, len(self.pairs) - 1)))
        else:
            self.pairsList.SetSelection(wx.NOT_FOUND)
        self.updateButtons()

    def updateButtons(self):
        index = self.pairsList.GetSelection()
        hasSelection = index != wx.NOT_FOUND
        self.addBtn.Enable(len(self.pairs) < MAX_PAIRS)
        self.editBtn.Enable(hasSelection)
        self.removeBtn.Enable(hasSelection)
        self.upBtn.Enable(hasSelection and index > 0)
        self.downBtn.Enable(hasSelection and index < len(self.pairs) - 1)

    def onSelect(self, evt):
        self.updateButtons()

    def editPair(self, pair=None):
        dialog = LanguagePairDialog(self, *self.languageLists(), pair)
        try:
            if dialog.ShowModal() != wx.ID_OK:
                return None
            chosen = dialog.pair
        finally:
            dialog.Destroy()
        self.onPairChosen(chosen)
        return chosen

    def onAdd(self, evt):
        if len(self.pairs) >= MAX_PAIRS:
            return
        pair = self.editPair()
        if pair is not None:
            self.pairs.append(pair)
            self.refresh(len(self.pairs) - 1)
        self.pairsList.SetFocus()

    def onEdit(self, evt):
        index = self.pairsList.GetSelection()
        if index == wx.NOT_FOUND:
            return
        pair = self.editPair(self.pairs[index])
        if pair is not None:
            self.pairs[index] = pair
            self.refresh(index)
        self.pairsList.SetFocus()

    def onRemove(self, evt):
        index = self.pairsList.GetSelection()
        if index == wx.NOT_FOUND:
            return
        del self.pairs[index]
        self.refresh(index)
        self.pairsList.SetFocus()

    def onMoveUp(self, evt):
        self.move(-1)

    def onMoveDown(self, evt):
        self.move(1)

    def move(self, offset):
        index = self.pairsList.GetSelection()
        target = index + offset
        if index == wx.NOT_FOUND or not 0 <= target < len(self.pairs):
            return
        self.pairs[index], self.pairs[target] = self.pairs[target], self.pairs[index]
        self.refresh(target)
        self.pairsList.SetFocus()


class LanguagePairDialog(wx.Dialog):
    def __init__(self, parent, sourceLangs, targetLangs, pair=None):
        # Translators: title of the dialog adding or editing one language pair.
        super().__init__(parent, title=_("Language pair"))

        mainSizer = wx.BoxSizer(wx.VERTICAL)
        helper = gui.guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
        self.sourceChoice = addLanguageChoice(
            helper,
            # Translators: A setting in addon settings dialog.
            _("Source language:"),
            sourceLangs,
            pair.langFrom if pair else AUTO,
        )
        self.targetChoice = addLanguageChoice(
            helper,
            # Translators: A setting in addon settings dialog.
            _("Target language:"),
            targetLangs,
            pair.langTo if pair else None,
        )
        helper.addDialogDismissButtons(self.CreateButtonSizer(wx.OK | wx.CANCEL))
        mainSizer.Add(
            helper.sizer, border=gui.guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL
        )
        mainSizer.Fit(self)
        self.SetSizer(mainSizer)
        self.CentreOnScreen()
        self.sourceChoice.control.SetFocus()

    @property
    def pair(self):
        return LanguagePair(self.sourceChoice.code, self.targetChoice.code)
