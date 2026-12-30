# translationErrors.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from urllib.error import HTTPError, URLError

import addonHandler

addonHandler.initTranslation()

TOO_MANY_REQUESTS = 429
REFUSED_STATUSES = (401, 403)


class QuotaExceeded(Exception):
    pass


class ServiceError(Exception):
    expected = False


def _isTimeout(error):
    if isinstance(error, URLError) and not isinstance(error, HTTPError):
        error = error.reason
    return isinstance(error, TimeoutError)


def isTransientError(error):
    if isinstance(error, HTTPError):
        return error.code >= 500
    return _isTimeout(error)


def isUnreachableError(error):
    if isinstance(error, QuotaExceeded):
        return True
    if isinstance(error, HTTPError):
        return error.code == TOO_MANY_REQUESTS or error.code >= 500
    return isinstance(error, URLError) or _isTimeout(error)


def errorMessage(error):
    if isinstance(error, ServiceError):
        return str(error)
    if isinstance(error, QuotaExceeded) or (
        isinstance(error, HTTPError) and error.code == TOO_MANY_REQUESTS
    ):
        # Translators: message presented when the translation service rejects a translation
        # because too many were requested.
        return _("Translation failed: too many requests, try again later")
    if isinstance(error, HTTPError):
        if error.code in REFUSED_STATUSES:
            # Translators: message presented when the translation service denies a translation.
            return _("Translation failed: the translation service refused the request")
        # Translators: message presented when the translation service answers with an error.
        # {code} is the HTTP status code of the answer, such as 404 or 500.
        return _(
            "Translation failed: the translation service returned error {code}"
        ).format(code=error.code)
    if _isTimeout(error):
        # Translators: message presented when the translation service takes too long to answer.
        return _("Translation failed: the translation service did not answer in time")
    if isinstance(error, OSError):
        # Translators: message presented when the translation service cannot be reached,
        # usually because there is no internet connection.
        return _("Translation failed: cannot reach the translation service")
    if error is not None:
        # Translators: message presented when the answer of the translation service cannot be understood.
        return _("Translation failed: unexpected answer from the translation service")
    # Translators: message presented when a translation failed for an unknown reason.
    return _("Translation failed")
