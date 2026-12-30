# localLanguagesDialog.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


from locale import strxfrm

import addonHandler
import gui.guiHelper
import wx
from gui.message import DialogType, MessageDialog
from gui.nvdaControls import CustomCheckListBox

from .languageNames import getLanguageName
from .localTranslation import askYesNo, downloadErrorMessage, formatSize
from .tinytranslate.packs import DownloadCancelled, PackDownload

addonHandler.initTranslation()

PROGRESS_TIMER_MILLISECONDS = 250


def languageItems(store):
    installed = store.installed()
    outdated = {pack.name for pack in store.outdatedPacks()}
    items = []
    for language in store.pin.languages:
        name = getLanguageName(language.code)
        isInstalled = store.isLanguageInstalled(language, installed)
        if isInstalled and outdated.intersection(language.files):
            # Translators: an item of the local languages list. {language} is a language name.
            label = _("{language}, update available").format(language=name)
        elif isInstalled:
            # Translators: an item of the local languages list. {language} is a language name.
            label = _("{language}, installed").format(language=name)
        else:
            size = sum(store.pin.packs[file].size for file in language.files)
            # Translators: an item of the local languages list. {language} is a language name,
            # {size} its download size, such as "20 MB".
            label = _("{language}, {size}").format(language=name, size=formatSize(size))
        items.append((language, label, isInstalled))
    return sorted(items, key=lambda item: strxfrm(item[1]))


def planChanges(items, checked):
    install = [
        language
        for index, (language, label, installed) in enumerate(items)
        if index in checked and not installed
    ]
    remove = [
        language
        for index, (language, label, installed) in enumerate(items)
        if installed and index not in checked
    ]
    return install, remove


class LocalLanguagesDialog(wx.Dialog):
    def __init__(self, parent, engine):
        # Translators: title of the dialog managing the languages of local translation.
        super().__init__(parent, title=_("Local languages"))
        self.engine = engine
        self.store = engine.store
        self.download = None
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.onTimer, self.timer)
        mainSizer = wx.BoxSizer(wx.VERTICAL)
        helper = gui.guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
        self.languageList = helper.addLabeledControl(
            # Translators: label of the list of the local languages; checked ones are installed.
            _(
                "&Languages translated on this computer (check to install, uncheck to remove):"
            ),
            CustomCheckListBox,
            choices=[],
        )
        buttons = gui.guiHelper.ButtonHelper(wx.HORIZONTAL)
        # Translators: a button of the local languages dialog, downloading the changed packs.
        self.updateButton = buttons.addButton(self, label=_("&Update all"))
        self.updateButton.Bind(wx.EVT_BUTTON, self.onUpdate)
        helper.addItem(buttons)
        self.refreshList()
        helper.addDialogDismissButtons(self.CreateButtonSizer(wx.OK | wx.CANCEL))
        self.Bind(wx.EVT_BUTTON, self.onOk, id=wx.ID_OK)
        mainSizer.Add(
            helper.sizer, border=gui.guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL
        )
        mainSizer.Fit(self)
        self.SetSizer(mainSizer)
        self.CentreOnScreen()
        self.languageList.SetFocus()

    def onUpdate(self, event):
        self.startDownload(self.store.outdatedPacks())

    def onOk(self, event):
        install, remove = planChanges(
            self.items, set(self.languageList.GetCheckedItems())
        )
        if remove and not self.confirmRemoval(remove):
            return
        if remove:
            self.engine.unloadLanguages({language.code for language in remove})
            self.store.remove(remove)
        packs = self.store.missingPacks(install) if install else []
        if packs:
            self.startDownload(packs)
            return
        self.EndModal(wx.ID_OK)

    def confirmRemoval(self, languages):
        names = ", ".join(getLanguageName(language.code) for language in languages)
        return askYesNo(
            self,
            # Translators: question asked before removing local languages. {languages} lists their names.
            _("Remove these languages from this computer: {languages}?").format(
                languages=names
            ),
            # Translators: title of the question asked before removing local languages.
            _("Remove languages"),
        )

    def startDownload(self, packs):
        self.download = PackDownload(
            self.store, packs, lambda error: wx.CallAfter(self.onDownloaded, error)
        )
        self.progress = wx.ProgressDialog(
            # Translators: title of the window showing the download of language packs.
            _("Downloading languages"),
            # Translators: shown while language packs download. {size} is their size, such as "45 MB".
            _("Downloading {size}").format(size=formatSize(self.download.total)),
            maximum=100,
            parent=self,
            style=wx.PD_CAN_ABORT | wx.PD_APP_MODAL | wx.PD_AUTO_HIDE,
        )
        self.timer.Start(PROGRESS_TIMER_MILLISECONDS)
        self.download.start()

    def onTimer(self, event):
        if self.download is None:
            return
        keepGoing, skip = self.progress.Update(min(self.download.percent, 99))
        if not keepGoing:
            self.download.cancel()

    def onDownloaded(self, error):
        self.timer.Stop()
        self.progress.Destroy()
        self.download = None
        if error is None:
            self.EndModal(wx.ID_OK)
            return
        if not isinstance(error, DownloadCancelled):
            MessageDialog(
                self,
                downloadErrorMessage(error),
                # Translators: title of the message telling that language packs could not be downloaded.
                _("Download failed"),
                DialogType.ERROR,
            ).ShowModal()
        self.refreshList()
        self.languageList.SetFocus()

    def refreshList(self):
        self.items = languageItems(self.store)
        self.languageList.Set([label for language, label, installed in self.items])
        self.languageList.SetCheckedItems(
            [
                index
                for index, (language, label, installed) in enumerate(self.items)
                if installed
            ]
        )
        self.languageList.SetSelection(0)
        self.updateButton.Enable(bool(self.store.outdatedPacks()))
