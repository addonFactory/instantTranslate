import importlib.util
import os.path
import sys

import addonHandler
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
        f"{addon.name}_donateDialog", DONATE_DIALOG_PATH
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def onInstall():
    wx.CallAfter(loadDonateDialog().requestDonations, None)
