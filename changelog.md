# Instant Translate changelog #

## Changes for 6.0.0 ##

This version needs NVDA 2025.1 or later. Its settings are stored under new names: they are converted, but an older version of the add-on resets them.

### New features ###

* Local translation with tinytranslate: 82 languages translated on the computer, downloaded when first needed or from the "Local languages..." dialog, with quality, threads and form of address settings. An option uses it when the online service cannot be reached.
* Yandex Translate and MyMemory services.
* G translates the navigator object, W and Shift+W the line and word at the review cursor, and E shows the last translation in a window. Every command can get its own gesture.
* The language lists show the languages the selected service supports, the recently used ones first.
* Service settings: the Google Translate dictionary of single words, and an optional MyMemory email.
* An option announces the detected language.
* A failed translation says why. A failed part is retried 1 time, and requests time out after 15 seconds.

### Changes ###

* Translations reuse the open connection to the service, and stopping cuts off the request in progress.
* Automatic translation of speech no longer freezes NVDA, and speaks control names, single characters and the add-on's own messages as they are.
* Without a selection, T and I use the line at the caret, or else the focused control.
* The settings are arranged in groups, and the default target language follows the NVDA language.
* The user guide was rewritten, and the changelog moved out of it.

### Bug fixes ###

* Long texts are no longer cut in the middle of words.
* The translated text is no longer written to the NVDA log.
* The commands are disabled on secure screens.
* A collapsed caret is no longer taken for a selection.

## Changes for 5.1.0 ##
* Added DeepL as a translation service. The service can be chosen from settings.
* Switching to a language pair now triggers automatic translation.
* Added the N command to cycle through available translation services.
* Message announcing that a translation has started can now be turned off from settings.
* Fixed the formatting of the translated text.

## Changes for 5.0.0 ##
* Rewrote the Google Translate provider. It uses newer endpoint the service exposes.
* languages offered for Google Translate are now fetched from the service itself.
* Added language pairs: up to 10 source and target combinations are managed from the settings and activated with the keys 1 to 0, which switch to the pair.
* Added the X command, stopping the translations in progress.
* Added the P command, announcing translation progress, in parts and as a percentage.
* Added the R command, clearing the cache of recent translations.
* The command list (H) is now presented in a browseable window, so the commands can be reviewed one by one instead of being spoken as a single long message.
* beeps played while a translation is in progress can be turned off from settings.
* Added a message announcing that a translation has started.
* Identifying the language of the selected text no longer freezes NVDA until the service answers.

## Changes for 4.7 ##
* Updated to be compatible with python3.11 and nvda 2024.1
* Implemented speakOnDemand mode
* Fixed case with caching failled translations
* Added chinese mirror for translation


## Changes for 4.4.2 ##
* Restore language detection and auto-swapping (Thanks to Cyrille for fix)
* updated languages for translation (thanks to Cyrille)

## Changes for 4.4 ##
* Instant translate is now compatible with NVDA 2019.3 (Python 3 versions of NVDA)

## Changes for 4.3 ##
* nvda compatibility fix Now instant translate will be compatible with latest nvda builds.
* found a way to use google as a translation service again.

## Changes for 4.2 ##
* Restored working state with newer versions of nvda.
* Restored automatic language detection.

## Changes for 4.1 ##
* InstantTranslate is working again, now with Yandex translator service instead of Google.

## Changes for 4.0 ##
* Translation is automatically performed after swapping.
* Cache bug fixed.

## Changes for 3.0 ##
* Change way how Shortcuts are used, now you can press instantTranslate modifier key "NVDA+Shift+t", and then single letter key to perform some action (see all Commands in the "Shortcuts" section).
* Implemented swapping languages.
* Changed configuration format, now we can change instant translate settings if we are in readonly pane, but remember that this will work before first restart of NVDA.
* Removed limit on amount of text that can be translated.
* Added shortcut t to the Instant Translate Settings menu item
* The auto option is now in first position in source combo, and absent in target combo.
* Added a checkbox for configuring copying translation results.
* Store config file in the root of settings folder.
* Source and target languages syncronized with what Google Translate currently exposes (22 Apr 2015).

## Changes for 2.1 ##
* Now addon can translate text from clipboard when pressing nvda+shift+y. 

## Changes for 2.0 ##
* Added gui configurator where you can choose source and target languages.
* Added addon menu item found under preferences menu.
* Settings now is written in separate config file.
* Translation results now automatically copies into the clipboard for future manipulations.

## Changes for 1.0 ##
* Initial version.
