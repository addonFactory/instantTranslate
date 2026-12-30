# Instant Translate #

* Authors: Alexy Sadovoy, Beka Gozalishvili, Mesar Hameed, Alberto Buffolino and other NVDA contributors.
* Download [stable version][1]
* Download [development version][2]

Instant Translate translates the selection, the clipboard, the navigator object, the review cursor, the last spoken text or everything NVDA says. It uses Google Translate, DeepL, Yandex Translate or MyMemory, or translates on your computer with the local service, without sending the text anywhere.

It needs NVDA 2025.1 or later. Its commands are disabled on secure screens.

## Getting started ##

1. Open the Instant Translate settings: NVDA menu, Preferences, Settings, Instant Translate, or NVDA+Shift+T, then O.
2. Choose the target language. The source language detects the language of the text by default.
3. Select some text and press NVDA+Shift+T, then T.

## Commands ##

Press NVDA+Shift+T, then one of these keys. Escape leaves the layer.

| Key | Command |
| --- | --- |
| T | Translates the selection; without one, the line at the caret, or else the focused control |
| Shift+T | Translates the clipboard |
| G | Translates the navigator object |
| W | Translates the line at the review cursor |
| Shift+W | Translates the word at the review cursor |
| L | Translates the last text NVDA spoke |
| V | Turns automatic translation of speech on or off |
| S | Swaps the source and target languages |
| 1 to 0 | Switches to one of the language pairs |
| N | Switches to the next translation service |
| A | Announces the current languages |
| I | Identifies the language of the selection or the current line |
| C | Copies the last translation |
| E | Shows the last translation and its original in a window |
| P | Announces the progress of a translation or download |
| X | Stops the translations and downloads in progress |
| R | Clears the cache of recent translations |
| O | Opens the settings |
| H | Lists the commands and the gestures you assigned |

Every command can also get its own gesture in the NVDA Input gestures dialog.

## Settings ##

* Translation service, source language and target language. The languages you used last are listed first; a service is offered only the languages it supports.
* Translate locally when the service cannot be reached: uses the installed local languages, and says "Local:" before the result. Off by default.
* Language for swapping and automatic swapping, shown when the source language is automatic: text already in the target language is translated into the language for swapping. S swaps by hand.
* Present translations: speak them, show them in a window, or both.
* Replace underscores with spaces, and copy the translation to the clipboard.
* Announce when a translation starts, announce the detected language, and beep while a translation is in progress.
* Service settings, shown for the selected service: the Google Translate dictionary of single words, the local translation settings, and an optional MyMemory email, which raises its free quota from 5000 to 50000 characters a day.
* Language pairs: up to 10 source and target pairs, switched with 1 to 0.

## Automatic translation of speech ##

V translates everything NVDA says until you press it again. NVDA keeps working while a translation is awaited, and newer speech drops it. Single characters, text without letters, control names such as "button", and the add-on's own messages are spoken as they are. When the translation fails, or the text is already in the target language, the original is spoken.

With the local service, each sentence or line is spoken as soon as it is translated, and text mixing languages is translated part by part.

## Local translation ##

The "Local (tinytranslate)" service translates between 82 languages with [tinytranslate][4], on your computer. Only the language packs are downloaded, from GitHub, and checked against the checksums the add-on was built with.

* A language takes about 17 MB to download, plus 24 MB shared by all languages, and about 2 times as much once unpacked. Languages not installed are marked "not installed" in the lists.
* Translating with a language which is not installed offers to download it. The "Local languages..." button of the service settings installs, removes and updates languages.
* Settings: quality (Fast, Balanced or Best; speech always uses Fast), processor threads, and formality and gender of address for the languages which make the difference.
* The source language is detected locally too; when it is unsure, the source language you used last is assumed.
* The languages are stored in the instantTranslate\tinytranslate folder of the NVDA user configuration. Removing the add-on keeps them: remove them in "Local languages..." first, or delete that folder.

## Translation services ##

The online services are used without an account, the way their apps reach them, and may change without notice; when one stops working, switch with N. MyMemory translates about 5000 characters a day for free.

Recent translations are kept until NVDA exits. With a multilingual synthesizer, check "Automatic language switching" in the NVDA Speech settings to hear translations in their language's voice.

## Troubleshooting ##

A failed translation says why: no connection, no answer within 15 seconds, too many requests, a refused request, a service error or an unexpected answer. Switch services with N when one keeps failing, and report the problem. When local translation fails, remove the language in "Local languages..." and install it again.

The text you translate is never written to the NVDA log.

## Credits ##

Local translation uses [tinytranslate][4], under the MIT License; see THIRD_PARTY_NOTICES.txt in the add-on folder.

## Changes ##

See the [changelog][3].

[1]: https://addons.nvda-project.org/legacy?file=instantTranslate

[2]: http://addons.nvda-project.org/files/get.php?file=it-dev

[3]: https://github.com/addonFactory/instantTranslate/blob/master/changelog.md

[4]: https://github.com/dkaraush/tinytranslate
