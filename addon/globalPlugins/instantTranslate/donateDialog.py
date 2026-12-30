# donateDialog.py
# Copyright (C) 2022-2023 Beqa Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

import webbrowser

import addonHandler
from gui.message import DialogType, MessageDialog, ReturnCode

addonHandler.initTranslation()

DONATION_PAGES = (
    # Translators: a button of the donation dialog, opening the PayPal donation page.
    (ReturnCode.CUSTOM_1, _("Donate via Paypal"), "https://paypal.me/gozaltech"),
    (
        ReturnCode.CUSTOM_2,
        # Translators: a button of the donation dialog, opening the YooMoney donation page.
        _("Donate via Yoomoney"),
        "https://yoomoney.ru/to/4100117727255296",
    ),
)


def requestDonations(parentWindow):
    name = addonHandler.getCodeAddon().name
    dialog = MessageDialog(
        parentWindow,
        # Translators: message of the donation dialog. {name} is the name of the add-on.
        _(
            "{name} is a free add-on for NVDA.\n"
            "You can make a donation to its author to support further development of this and other free projects.\n"
            "Do you want to donate now? Choose one of the available payment methods. You will be redirected to the corresponding website to complete a donation"
        ).format(name=name),
        # Translators: title of the donation dialog. {name} is the name of the add-on.
        _("Request for contributions to {name}").format(name=name),
        DialogType.WARNING,
        buttons=None,
    )
    for returnCode, label, url in DONATION_PAGES:
        dialog.addButton(
            returnCode,
            label=label,
            callback=lambda payload, url=url: webbrowser.open(url),
        )
    return dialog.addCancelButton(fallbackAction=True).ShowModal()
