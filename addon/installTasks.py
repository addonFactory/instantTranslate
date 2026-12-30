import importlib.util
import os.path

import addonHandler
import gui
import wx

addon = addonHandler.getCodeAddon()
DONATE_DIALOG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "globalPlugins",
    addon.name,
    "donateDialog.py",
)

addonHandler.initTranslation()


def loadDonateDialog():
    spec = importlib.util.spec_from_file_location(
        "%s_donateDialog" % addon.name, DONATE_DIALOG_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def onInstall():
    requestDonations = loadDonateDialog().requestDonations
    gui.mainFrame.prePopup()
    wx.CallAfter(requestDonations, gui.mainFrame)
    gui.mainFrame.postPopup()
