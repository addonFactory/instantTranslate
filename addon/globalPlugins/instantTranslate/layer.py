# layer.py
# Copyright (C) 2012-2026 Aleksey Sadovoy AKA Lex <lex@progger.ru>,
# Beka Gozalishvili <beqaprogger@gmail.com>
# The layer toggling came from Tyler Spivey's code, with enhancements by Joseph Lee.
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


from collections import namedtuple
from functools import wraps
from html import escape

import scriptHandler

SCRIPT_PREFIX = "script_"

LayerCommand = namedtuple(
    "LayerCommand", ("keys", "label", "scriptName", "description")
)


def layerScript(key, description, label=None, **scriptKwargs):
    keys = (key,) if isinstance(key, str) else tuple(key)
    if not keys:
        raise ValueError("A layer command needs at least one key")

    def decorate(script):
        script = scriptHandler.script(description=description, **scriptKwargs)(script)
        script.layerKeys = keys
        script.layerLabel = label or ", ".join(keys)
        return script

    return decorate


def getLayerCommands(pluginType):
    commands = {}
    for pluginClass in reversed(pluginType.__mro__):
        for name, member in vars(pluginClass).items():
            keys = getattr(member, "layerKeys", None)
            if keys is None or not name.startswith(SCRIPT_PREFIX):
                continue
            commands[name] = LayerCommand(
                keys,
                member.layerLabel,
                name[len(SCRIPT_PREFIX) :],
                member.__doc__ or "",
            )
    return list(commands.values())


def getLayerGestures(pluginType):
    return {
        "kb:%s" % key: command.scriptName
        for command in getLayerCommands(pluginType)
        for key in command.keys
    }


def getLayerHelp(pluginType):
    items = "".join(
        "<li><strong>%s</strong>: %s</li>"
        % (escape(command.label), escape(command.description))
        for command in getLayerCommands(pluginType)
    )
    return "<ul>%s</ul>" % items


def finally_(func, final):
    @wraps(func)
    def new(*args, **kwargs):
        try:
            func(*args, **kwargs)
        finally:
            final()

    return new
