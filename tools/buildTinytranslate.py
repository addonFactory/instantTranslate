import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(
    ROOT, "addon", "globalPlugins", "instantTranslate", "tinytranslate"
)
MODELS_URL = "https://raw.githubusercontent.com/dkaraush/tinytranslate/{commit}/models/"
TARGETS = {"x86": "i686-pc-windows-msvc", "x64": "x86_64-pc-windows-msvc"}
DLL_NAME = "tinytranslate.dll"
DETECTOR = "detect.ttpack.gz"
DYNAMIC_CRT_MARKERS = (b"VCRUNTIME140", b"api-ms-win-crt-")
VERSION_INFO_MARKER = "VS_VERSION_INFO".encode("utf-16-le")
REQUIRED_EXPORTS = (
    b"tinytranslate_translate_ex",
    b"tinytranslate_cancel_new",
    b"tinytranslate_detect",
    b"tinytranslate_ctrl_mask_for_locale",
)
HASH_BLOCK = 1 << 20


class BuildError(Exception):
    pass


def run(command, cwd):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise BuildError(f"{' '.join(command)} failed:\n{result.stdout}{result.stderr}")
    return result.stdout.strip()


def windowsPath(path):
    if sys.platform == "win32":
        return path
    return run(["wslpath", "-w", path], cwd=None)


def cargoCommand():
    cargo = "cargo" if sys.platform == "win32" else "cargo.exe"
    if shutil.which(cargo) is None:
        raise BuildError(
            f"{cargo} is not on PATH; install Rust with the MSVC toolchain on Windows"
        )
    return cargo


def buildDll(tinytranslate, arch):
    target = TARGETS[arch]
    crateDir = windowsPath(tinytranslate)
    command = [
        cargoCommand(),
        "build",
        "--release",
        "--features",
        "c-api",
        "--target",
        target,
        "--manifest-path",
        crateDir + "\\Cargo.toml",
        "--target-dir",
        crateDir + "\\target\\nvda",
        "--config",
        f'target.{target}.rustflags=["-C", "target-feature=+crt-static"]',
    ]
    print(f"Building {arch} ({target})")
    run(command, cwd=tinytranslate)
    return os.path.join(tinytranslate, "target", "nvda", target, "release", DLL_NAME)


def checkDll(path):
    with open(path, "rb") as dll:
        data = dll.read()
    linked = [marker.decode() for marker in DYNAMIC_CRT_MARKERS if marker in data]
    if linked:
        raise BuildError(
            f"{path} links the C runtime dynamically ({', '.join(linked)})"
        )
    missing = [name.decode() for name in REQUIRED_EXPORTS if name not in data]
    if missing:
        raise BuildError(f"{path} lacks exports: {', '.join(missing)}")
    if VERSION_INFO_MARKER not in data:
        raise BuildError(f"{path} has no version information")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while block := file.read(HASH_BLOCK):
            digest.update(block)
    return digest.hexdigest()


def fileInfo(path):
    return {"size": os.path.getsize(path), "sha256": sha256(path)}


def unpackedSize(path):
    with open(path, "rb") as file:
        file.seek(-4, os.SEEK_END)
        return int.from_bytes(file.read(4), "little")


def packInfo(path):
    return {**fileInfo(path), "unpackedSize": unpackedSize(path)}


def modelsCommit(tinytranslate, ref):
    commit = run(
        ["git", "log", "-1", "--format=%H", ref, "--", "models/"], cwd=tinytranslate
    )
    if not commit:
        raise BuildError(f"{ref} has no commit changing models/")
    tracked = ["models/models.json", "models/*.ttpack.gz", f":!models/{DETECTOR}"]
    diff = subprocess.run(
        ["git", "diff", "--quiet", commit, "--", *tracked],
        cwd=tinytranslate,
        capture_output=True,
        text=True,
    )
    if diff.returncode > 1:
        raise BuildError(f"git diff failed: {diff.stderr}")
    if diff.returncode == 1:
        raise BuildError(
            f"models/ differs from {commit[:12]}, the packs at {ref}; downloads would not match"
        )
    return commit


def languagePacks(models):
    languages = []
    for entry in models:
        codes = entry["lang"]
        if codes == ["core"]:
            continue
        files = [entry[key] for key in ("file", "input_file", "output_file")]
        code = codes[0]
        if files != [
            f"{code}.ttpack.gz",
            f"{code}_in.ttpack.gz",
            f"{code}_out.ttpack.gz",
        ]:
            raise BuildError(f"the packs of {code} are not named after it: {files}")
        languages.append(codes)
    return languages


def makePin(tinytranslate, commit, dlls):
    modelsDir = os.path.join(tinytranslate, "models")
    with open(os.path.join(modelsDir, "models.json"), encoding="utf-8") as file:
        models = json.load(file)
    with open(os.path.join(tinytranslate, "Cargo.toml"), "rb") as file:
        version = tomllib.load(file)["package"]["version"]
    packFiles = sorted(
        {
            entry[key]
            for entry in models
            for key in ("file", "input_file", "output_file")
            if key in entry
        }
    )
    return {
        "tinytranslate": {
            "version": version,
            "commit": run(["git", "rev-parse", "HEAD"], cwd=tinytranslate),
        },
        "dlls": {arch: fileInfo(path) for arch, path in dlls.items()},
        "detector": fileInfo(os.path.join(modelsDir, DETECTOR)),
        "modelsUrl": MODELS_URL.format(commit=commit),
        "packs": {
            name.removesuffix(".gz"): packInfo(os.path.join(modelsDir, name))
            for name in packFiles
        },
        "languages": languagePacks(models),
    }


def install(tinytranslate, dlls):
    for arch, path in dlls.items():
        os.makedirs(os.path.join(OUTPUT, arch), exist_ok=True)
        shutil.copyfile(path, os.path.join(OUTPUT, arch, DLL_NAME))
    shutil.copyfile(
        os.path.join(tinytranslate, "models", DETECTOR), os.path.join(OUTPUT, DETECTOR)
    )


def main():
    parser = argparse.ArgumentParser(
        description="Builds the tinytranslate DLLs for NVDA and pins the language packs the add-on downloads."
    )
    parser.add_argument(
        "--tinytranslate", default=os.path.dirname(ROOT), help="tinytranslate checkout"
    )
    parser.add_argument(
        "--models-ref",
        default="origin/main",
        help="published ref whose packs the add-on downloads",
    )
    args = parser.parse_args()
    tinytranslate = os.path.abspath(args.tinytranslate)
    try:
        if not os.path.isfile(os.path.join(tinytranslate, "models", DETECTOR)):
            raise BuildError(
                f"models/{DETECTOR} is missing; build it first (see the tinytranslate README)"
            )
        commit = modelsCommit(tinytranslate, args.models_ref)
        dlls = {arch: buildDll(tinytranslate, arch) for arch in TARGETS}
        for path in dlls.values():
            checkDll(path)
        install(tinytranslate, dlls)
        pin = makePin(tinytranslate, commit, dlls)
    except BuildError as error:
        sys.exit(str(error))
    with open(
        os.path.join(OUTPUT, "pin.json"), "w", encoding="utf-8", newline="\n"
    ) as file:
        json.dump(pin, file, indent=1, sort_keys=True)
        file.write("\n")
    for arch, info in pin["dlls"].items():
        print(f"{arch}: {info['size']} bytes")
    print(f"Pinned {len(pin['packs'])} packs at {commit[:12]} into {OUTPUT}")


if __name__ == "__main__":
    main()
