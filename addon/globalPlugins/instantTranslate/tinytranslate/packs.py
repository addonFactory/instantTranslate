# tinytranslate/packs.py
# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.


from dataclasses import dataclass
import gzip
import hashlib
import json
import os
import shutil
import threading
import urllib.request

from logHandler import log

from ..httpClient import USER_AGENT
from .binding import PACKAGE_DIR

PIN_PATH = os.path.join(PACKAGE_DIR, "pin.json")
CORE = "core.ttpack"
MANIFEST = "installed.json"
PART_SUFFIX = ".part"
DOWNLOAD_BLOCK_SIZE = 1 << 16
DOWNLOAD_TIMEOUT = 30
DISK_MARGIN = 1.1


class PackError(Exception):
    pass


class DownloadCancelled(PackError):
    pass


class NotEnoughSpace(PackError):
    def __init__(self, required, free):
        super().__init__(f"{required} bytes are needed, {free} are free")
        self.required = required
        self.free = free


@dataclass(frozen=True)
class PackInfo:
    name: str
    url: str
    size: int
    unpackedSize: int
    sha256: str


@dataclass(frozen=True)
class LanguagePacks:
    codes: tuple[str, ...]

    @property
    def code(self):
        return self.codes[0]

    @property
    def embedding(self):
        return f"{self.code}.ttpack"

    @property
    def input(self):
        return f"{self.code}_in.ttpack"

    @property
    def output(self):
        return f"{self.code}_out.ttpack"

    @property
    def files(self):
        return (self.embedding, self.input, self.output)


class Pin:
    def __init__(self, data):
        self.packs = {
            name: PackInfo(name, f"{data['modelsUrl']}{name}.gz", **info)
            for name, info in data["packs"].items()
        }
        self.languages = tuple(
            LanguagePacks(tuple(codes)) for codes in data["languages"]
        )
        self._byCode = {}
        for language in self.languages:
            for code in language.codes:
                self._byCode.setdefault(code, language)

    @classmethod
    def load(cls, path=PIN_PATH):
        with open(path, encoding="utf-8") as file:
            return cls(json.load(file))

    def language(self, code):
        return self._byCode.get(code) or self._byCode.get(code.split("-")[0])


def openUrl(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT)


class PackStore:
    def __init__(self, pin, directory, openUrl=openUrl):
        self.pin = pin
        self.directory = directory
        self._openUrl = openUrl
        self._downloadLock = threading.Lock()
        self._manifestLock = threading.Lock()

    def path(self, name):
        return os.path.join(self.directory, name)

    def _readManifest(self):
        try:
            with open(self.path(MANIFEST), encoding="utf-8") as file:
                manifest = json.load(file)
        except FileNotFoundError:
            return {}
        return manifest if isinstance(manifest, dict) else {}

    def _writeManifest(self, manifest):
        os.makedirs(self.directory, exist_ok=True)
        temporary = self.path(MANIFEST + PART_SUFFIX)
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(manifest, file, indent="\t", sort_keys=True)
        os.replace(temporary, self.path(MANIFEST))

    def installed(self):
        with self._manifestLock:
            manifest = self._readManifest()
        return {
            name: digest
            for name, digest in manifest.items()
            if os.path.isfile(self.path(name))
        }

    def isLanguageInstalled(self, language, installed=None):
        installed = self.installed() if installed is None else installed
        return CORE in installed and all(name in installed for name in language.files)

    def isInstalled(self, code):
        language = self.pin.language(code)
        return language is not None and self.isLanguageInstalled(language)

    def installedLanguages(self):
        installed = self.installed()
        return [
            language
            for language in self.pin.languages
            if self.isLanguageInstalled(language, installed)
        ]

    def missingPacks(self, languages):
        installed = self.installed()
        names = [CORE] + [name for language in languages for name in language.files]
        return [
            self.pin.packs[name]
            for name in dict.fromkeys(names)
            if name not in installed
        ]

    def outdatedPacks(self):
        return [
            self.pin.packs[name]
            for name, digest in self.installed().items()
            if name in self.pin.packs and self.pin.packs[name].sha256 != digest
        ]

    def checkSpace(self, packs):
        os.makedirs(self.directory, exist_ok=True)
        required = int(
            sum(pack.size + pack.unpackedSize for pack in packs) * DISK_MARGIN
        )
        free = shutil.disk_usage(self.directory).free
        if free < required:
            raise NotEnoughSpace(required, free)

    def install(self, packs, onProgress=None, cancel=None):
        if not self._downloadLock.acquire(blocking=False):
            raise PackError("a download is already running")
        try:
            self.checkSpace(packs)
            for pack in packs:
                self._installPack(pack, onProgress, cancel)
        finally:
            self._downloadLock.release()

    def _installPack(self, pack, onProgress, cancel):
        download = self.path(pack.name + ".gz" + PART_SUFFIX)
        unpacked = self.path(pack.name + PART_SUFFIX)
        try:
            self._download(pack, download, onProgress, cancel)
            with gzip.open(download, "rb") as source, open(unpacked, "wb") as target:
                shutil.copyfileobj(source, target, DOWNLOAD_BLOCK_SIZE)
            os.replace(unpacked, self.path(pack.name))
        except BaseException:
            for path in (download, unpacked):
                if os.path.exists(path):
                    os.remove(path)
            raise
        os.remove(download)
        with self._manifestLock:
            manifest = self._readManifest()
            manifest[pack.name] = pack.sha256
            self._writeManifest(manifest)
        log.info(f"Instant translate: installed {pack.name}")

    def _download(self, pack, path, onProgress, cancel):
        digest = hashlib.sha256()
        size = 0
        with self._openUrl(pack.url) as response, open(path, "wb") as file:
            while block := response.read(DOWNLOAD_BLOCK_SIZE):
                if cancel is not None and cancel.is_set():
                    raise DownloadCancelled(
                        f"the download of {pack.name} was cancelled"
                    )
                file.write(block)
                digest.update(block)
                size += len(block)
                if onProgress is not None:
                    onProgress(len(block))
        if size != pack.size or digest.hexdigest() != pack.sha256:
            raise PackError(f"{pack.name} does not match its checksum")

    def remove(self, languages):
        removed = {name for language in languages for name in language.files}
        remaining = [
            language
            for language in self.installedLanguages()
            if language not in languages
        ]
        if not remaining:
            removed.add(CORE)
        with self._manifestLock:
            manifest = self._readManifest()
            for name in removed:
                manifest.pop(name, None)
                if os.path.exists(self.path(name)):
                    os.remove(self.path(name))
            self._writeManifest(manifest)


class PackDownload:
    def __init__(self, store, packs, onFinished):
        self.store = store
        self.packs = list(packs)
        self.onFinished = onFinished
        self.total = sum(pack.size for pack in self.packs)
        self.done = 0
        self._cancel = threading.Event()

    @property
    def percent(self):
        return 100 if not self.total else self.done * 100 // self.total

    def _progress(self, size):
        self.done += size

    def start(self):
        threading.Thread(
            target=self._run, daemon=True, name="InstantTranslatePackDownload"
        ).start()

    def _run(self):
        error = None
        try:
            self.store.install(self.packs, self._progress, self._cancel)
        except Exception as caught:
            log.warning(
                "Instant translate: cannot install language packs", exc_info=True
            )
            error = caught
        self.onFinished(error)

    def cancel(self):
        self._cancel.set()
