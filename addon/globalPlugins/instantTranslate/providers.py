# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import importlib
import pkgutil

from logHandler import log

from . import translators
from .translators.base import BaseTranslator


def definedProviders(module):
    return [
        member
        for member in vars(module).values()
        if isinstance(member, type)
        and issubclass(member, BaseTranslator)
        and member is not BaseTranslator
        and member.__module__ == module.__name__
    ]


def discoverProviders():
    found = []
    for module in pkgutil.iter_modules(translators.__path__):
        try:
            loaded = importlib.import_module(f".{module.name}", translators.__name__)
        except Exception:
            log.exception(f"Instant Translate: cannot load the {module.name} service")
            continue
        found += definedProviders(loaded)
    found.sort(key=lambda provider: (provider.position, provider.providerId))
    return {provider.providerId: provider for provider in found}


PROVIDERS = discoverProviders()
DEFAULT_PROVIDER = "google" if "google" in PROVIDERS else next(iter(PROVIDERS))


def closeSessions():
    for provider in PROVIDERS.values():
        provider.session.close()


def getProvider(providerId):
    return PROVIDERS.get(providerId, PROVIDERS[DEFAULT_PROVIDER])


def nextProvider(providerId):
    providerIds = list(PROVIDERS)
    if providerId not in providerIds:
        return DEFAULT_PROVIDER
    return providerIds[(providerIds.index(providerId) + 1) % len(providerIds)]
