# recentLanguages.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from .languageNames import AUTO

RECENT_LIMIT = 5


def remember(recent, codes):
    return [code for code in dict.fromkeys([*codes, *recent]) if code != AUTO][
        :RECENT_LIMIT
    ]


def withRecentFirst(languages, recent):
    names = {code: name for name, code in languages.items()}
    leading = {
        names[code]: code for code in dict.fromkeys([AUTO, *recent]) if code in names
    }
    return leading | languages
