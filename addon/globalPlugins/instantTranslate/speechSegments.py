# speechSegments.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import re
import unicodedata
from dataclasses import dataclass

from .languageMapping import isSameLanguage

COMMA, SENTENCE = "comma", "sentence"
SENTENCE_ENDS = ".!?;:。！？"
BREAK_PATTERN = re.compile(rf"(\n+|(?<=[{re.escape(SENTENCE_ENDS)}])\s+|,\s+|\s{{2,}})")
SCRIPT_ALIASES = {"HIRAGANA": "HAN", "KATAKANA": "HAN", "CJK": "HAN"}
TARGET_LIKELY = 0.1


@dataclass(frozen=True)
class SpeechUnit:
    text: str
    source: str | None


def scriptOf(text):
    counts = {}
    for char in text:
        if char.isalpha():
            name = unicodedata.name(char, "").split(" ", 1)[0]
            script = SCRIPT_ALIASES.get(name, name)
            counts[script] = counts.get(script, 0) + 1
    return max(counts, key=counts.get) if counts else None


def _breakKind(piece, separator):
    lastChar = piece.rstrip()[-1:]
    if "\n" in separator or (lastChar and lastChar in SENTENCE_ENDS):
        return SENTENCE
    return COMMA


def splitSegments(text):
    parts = BREAK_PATTERN.split(text)
    segments = []
    pending = ""
    for index in range(0, len(parts), 2):
        piece = pending + parts[index]
        separator = parts[index + 1] if index + 1 < len(parts) else ""
        if not piece.strip():
            pending = piece + separator
            continue
        pending = ""
        segments.append((piece + separator, _breakKind(piece, separator)))
    if pending and segments:
        lastText, kind = segments[-1]
        segments[-1] = (lastText + pending, kind)
    return segments


def _runsByScript(segments):
    runs = []
    leading = []
    for segment in segments:
        script = scriptOf(segment[0])
        if script is None:
            if runs:
                runs[-1][1].append(segment)
            else:
                leading.append(segment)
            continue
        if runs and runs[-1][0] == script:
            runs[-1][1].append(segment)
        else:
            runs.append((script, leading + [segment]))
            leading = []
    if leading and runs:
        runs[-1][1].extend(leading)
    return [run for _script, run in runs]


def _sentences(run):
    sentence = ""
    for text, kind in run:
        sentence += text
        if kind == SENTENCE:
            yield sentence
            sentence = ""
    if sentence:
        yield sentence


def _isTarget(detections, target):
    return any(
        probability >= TARGET_LIKELY and isSameLanguage(code, target)
        for code, probability in detections
    )


def planUnits(text, target, detect, chooseSource):
    units = []
    for run in _runsByScript(splitSegments(text)):
        runText = "".join(segmentText for segmentText, _kind in run)
        detections = detect(runText)
        source = None if _isTarget(detections, target) else chooseSource(detections)
        if not source:
            units.append(SpeechUnit(runText, None))
            continue
        units.extend(SpeechUnit(sentence, source) for sentence in _sentences(run))
    return _mergeKept(units)


def _mergeKept(units):
    merged = []
    for unit in units:
        if unit.source is None and merged and merged[-1].source is None:
            merged[-1] = SpeechUnit(merged[-1].text + unit.text, None)
        else:
            merged.append(unit)
    return merged
