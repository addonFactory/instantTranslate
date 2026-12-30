# tinytranslate/__init__.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


import threading

from ..translators.base import userDataPath
from .binding import Library, TinytranslateError
from .engine import Engine
from .packs import PackStore, Pin

STORE_DIR = "tinytranslate"

_lock = threading.Lock()
_engine = None


def getEngine():
    global _engine
    with _lock:
        if _engine is None:
            try:
                pin = Pin.load()
            except (OSError, ValueError, KeyError) as error:
                raise TinytranslateError(
                    f"cannot read the list of language packs: {error}"
                ) from error
            _engine = Engine(PackStore(pin, userDataPath(STORE_DIR)), Library.load())
        return _engine


def loadedEngine():
    with _lock:
        return _engine
