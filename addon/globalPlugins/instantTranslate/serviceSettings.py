# serviceSettings.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


from collections.abc import Callable
from dataclasses import dataclass

CHECKBOX = "checkbox"
TEXT = "text"
CHOICE = "choice"


@dataclass(frozen=True)
class ServiceOption:
    key: str
    kind: str
    label: str
    default: bool | str
    validate: Callable[[str], str | None] | None = None
    choices: tuple[tuple[str, str], ...] = ()


def optionSpec(option):
    if option.kind == CHECKBOX:
        return f"boolean(default={str(option.default).lower()})"
    return f'string(default="{option.default}")'


def serviceSpecs(providers):
    return {
        provider.providerId: {
            option.key: optionSpec(option) for option in provider.settings
        }
        for provider in providers
        if provider.settings
    }


def requestOptions(provider, addonConf):
    return tuple(
        (option.key, addonConf[provider.providerId][option.key])
        for option in provider.settings
    )
