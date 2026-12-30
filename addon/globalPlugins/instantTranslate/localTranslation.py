# localTranslation.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


import threading
from urllib.error import HTTPError, URLError

import addonHandler
import wx
from gui.message import MessageDialog, ReturnCode
from logHandler import log

from . import tinytranslate
from .languageNames import AUTO, getLanguageName
from .output import onMainThread
from .tinytranslate.binding import TinytranslateError
from .tinytranslate.packs import DownloadCancelled, NotEnoughSpace, PackDownload
from .translationManager import ProgressBeeper
from .translators.local import CONFIDENT_DETECTION, failureMessage, languageNames

addonHandler.initTranslation()

MEGABYTE = 1024 * 1024


def formatSize(size):
    # Translators: a size of downloaded data. {size} is a number of megabytes.
    return _("{size} MB").format(size=max(1, round(size / MEGABYTE)))


def downloadErrorMessage(error):
    if isinstance(error, NotEnoughSpace):
        # Translators: message presented when language packs cannot be downloaded for lack of disk space.
        # {size} is the space needed, such as "120 MB".
        return _("Not enough disk space for the language packs: {size} needed").format(
            size=formatSize(error.required)
        )
    if isinstance(error, URLError | TimeoutError) and not isinstance(error, HTTPError):
        # Translators: message presented when language packs cannot be downloaded, usually for lack of internet.
        return _("Cannot download the language packs: no connection to the server")
    # Translators: message presented when downloading language packs failed. {reason} tells why, in English.
    return _("Cannot download the language packs: {reason}").format(reason=error)


def askYesNo(parent, question, title):
    dialog = MessageDialog(parent, question, title, buttons=None)
    dialog.addYesButton().addNoButton(fallbackAction=True)
    return dialog.ShowModal() == ReturnCode.YES


def identificationMessage(detections):
    if not detections:
        # Translators: message presented when the language of a text cannot be identified.
        return _("Cannot identify the language")
    code, probability = detections[0]
    name = getLanguageName(code)
    if probability >= CONFIDENT_DETECTION:
        return name
    # Translators: message presented when the language of a text is identified without certainty.
    # {language} is the name of the likeliest language.
    return _("Probably {language}").format(language=name)


class LocalTranslation:
    def __init__(self, message, beepsEnabled):
        self.message = message
        self.beepsEnabled = beepsEnabled
        self.download = None
        self._beeper = ProgressBeeper(
            lambda: self.download.percent if self.download else 0
        )
        self.offeredForSpeech = False

    def offerDownload(self, error, onInstalled=None):
        if self.download is not None:
            # Translators: message presented when language packs are needed while others are downloading.
            self.message(_("Language packs are being downloaded, please wait"))
            return
        # Translators: question asked when local translation needs language packs.
        # {languages} is a list of language names, {size} the download size, such as "45 MB".
        question = _(
            "Local translation needs these languages: {languages}. Download them now ({size})?"
        ).format(
            languages=languageNames(error.languages),
            size=formatSize(sum(pack.size for pack in error.packs)),
        )
        wx.CallAfter(self._ask, question, error.packs, onInstalled)

    def _ask(self, question, packs, onInstalled):
        # Translators: title of the question asking to download language packs.
        if askYesNo(None, question, _("Download languages")):
            self.startDownload(packs, onInstalled)

    def startDownload(self, packs, onInstalled=None):
        self.download = PackDownload(
            tinytranslate.getEngine().store,
            packs,
            onMainThread(lambda error: self._finished(error, onInstalled)),
        )
        if self.beepsEnabled():
            self._beeper.start()
        # Translators: message presented when language packs start downloading.
        self.message(_("Downloading languages"))
        self.download.start()

    def _finished(self, error, onInstalled):
        self._beeper.stop()
        self.download = None
        if isinstance(error, DownloadCancelled):
            # Translators: message presented when the download of language packs was cancelled.
            self.message(_("Download cancelled"))
        elif error is not None:
            self.message(downloadErrorMessage(error))
        else:
            # Translators: message presented when language packs finished downloading.
            self.message(_("Languages installed"))
            if onInstalled is not None:
                onInstalled()

    def cancelDownload(self):
        if self.download is None:
            return False
        self.download.cancel()
        return True

    def identify(self, text):
        try:
            detections = tinytranslate.getEngine().detect(text)
        except TinytranslateError as error:
            self.message(failureMessage(error))
            return
        self.message(identificationMessage(detections))

    def isInstalled(self, langFrom, langTo):
        try:
            store = tinytranslate.getEngine().store
        except TinytranslateError:
            return False
        return all(
            code == AUTO or store.isInstalled(code) for code in (langFrom, langTo)
        )

    def preload(self, langFrom, langTo):
        if langFrom == AUTO or not self.isInstalled(langFrom, langTo):
            return
        engine = tinytranslate.getEngine()
        source, target = map(engine.store.pin.language, (langFrom, langTo))

        def run():
            try:
                engine.preload(source, target)
            except TinytranslateError:
                log.warning(
                    "Instant translate: cannot load the local models", exc_info=True
                )

        threading.Thread(
            target=run, daemon=True, name="InstantTranslatePreload"
        ).start()

    def unload(self):
        engine = tinytranslate.loadedEngine()
        if engine is not None:
            engine.unload()

    def status(self):
        if self.download is not None:
            # Translators: message presented when asked about progress while language packs download.
            # {percent} is a percentage.
            return _("Downloading languages: {percent}%").format(
                percent=self.download.percent
            )
        engine = tinytranslate.loadedEngine()
        pairs = engine.loadedPairs if engine is not None else []
        if not pairs:
            return None
        # Translators: message presented when asked about progress while no translation runs.
        # {pairs} lists language pairs, such as "German to English".
        return _("Local languages ready: {pairs}").format(
            pairs=", ".join(
                # Translators: a language pair. {source} and {target} are language names.
                _("{source} to {target}").format(
                    source=getLanguageName(source), target=getLanguageName(target)
                )
                for source, target in pairs
            )
        )
