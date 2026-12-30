# textSources.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


import textInfos

TEXT_ERRORS = (RuntimeError, NotImplementedError, LookupError)


def _nonBlank(text):
    return text if text and not text.isspace() else None


def selectedText(obj):
    try:
        info = obj.makeTextInfo(textInfos.POSITION_SELECTION)
    except TEXT_ERRORS:
        return None
    return None if info.isCollapsed else _nonBlank(info.text)


def unitText(info, unit):
    info = info.copy()
    try:
        info.expand(unit)
    except TEXT_ERRORS:
        return None
    return _nonBlank(info.text)


def caretLineText(obj):
    try:
        info = obj.makeTextInfo(textInfos.POSITION_CARET)
    except TEXT_ERRORS:
        return None
    return unitText(info, textInfos.UNIT_LINE)


def objectText(obj):
    parts = []
    for part in (obj.name, obj.value, obj.description):
        part = _nonBlank(part)
        if part is not None and part not in parts:
            parts.append(part)
    if parts:
        return "\n".join(parts)
    try:
        return _nonBlank(obj.makeTextInfo(textInfos.POSITION_ALL).text)
    except TEXT_ERRORS:
        return None


def textAtCaret(caretObject, focusObject):
    return (
        selectedText(caretObject)
        or caretLineText(caretObject)
        or objectText(focusObject)
    )
