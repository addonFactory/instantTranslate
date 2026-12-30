# layer.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# The layer toggling came from Tyler Spivey's code, with enhancements by Joseph Lee.
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


from functools import wraps
from html import escape

import addonHandler
import scriptHandler

addonHandler.initTranslation()


def layerScript(key, **scriptKwargs):
    def decorate(script):
        script = scriptHandler.script(**scriptKwargs)(script)
        script.layerKey = key
        return script

    return decorate


def layerScripts(pluginType):
    return {
        name.removeprefix("script_"): script
        for name, script in vars(pluginType).items()
        if hasattr(script, "layerKey")
    }


def layerGestures(pluginType):
    return {
        f"kb:{script.layerKey}": name
        for name, script in layerScripts(pluginType).items()
    }


def getLayerHelp(pluginType, assignedGestures):
    items = []
    for name, script in layerScripts(pluginType).items():
        item = f"<strong>{escape(script.layerKey)}</strong>: {escape(script.__doc__)}"
        if gestures := assignedGestures.get(name):
            # Translators: in the list of layer commands, introduces the gestures the user
            # assigned to a command in the Input gestures dialog, such as "NVDA+control+t".
            item += escape(_(" Also: {gestures}.").format(gestures=", ".join(gestures)))
        items.append(f"<li>{item}</li>")
    return f"<ul>{''.join(items)}</ul>"


def finally_(func, final):
    @wraps(func)
    def new(*args, **kwargs):
        try:
            func(*args, **kwargs)
        finally:
            final()

    return new
