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
LIBRARY_NAME = "tinytranslate"
LIBRARY_PREFIXES = {"win": "", "linux": "lib"}
LIBRARY_SUFFIXES = {"win": ".dll", "linux": ".so"}
TARGETS = {
    "win": {
        "x86": "i686-pc-windows-msvc",
        "x64": "x86_64-pc-windows-msvc",
        "arm64": "aarch64-pc-windows-msvc",
    },
    "linux": {
        "x64": "x86_64-unknown-linux-gnu",
        "arm64": "aarch64-unknown-linux-gnu",
    },
}
LINKERS = {"aarch64-unknown-linux-gnu": "aarch64-linux-gnu-gcc"}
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


def libraryFileName(system):
    return f"{LIBRARY_PREFIXES[system]}{LIBRARY_NAME}{LIBRARY_SUFFIXES[system]}"


def requireTool(name, hint):
    if shutil.which(name) is None:
        raise BuildError(f"{name} is not on PATH; {hint}")
    return name


def buildLibrary(tinytranslate, system, architecture):
    target = TARGETS[system][architecture]
    print(f"Building {system}/{architecture} ({target})")
    if system == "win":
        return buildWindowsLibrary(tinytranslate, target)
    return buildLinuxLibrary(tinytranslate, target)


def buildWindowsLibrary(tinytranslate, target):
    cargo = requireTool(
        "cargo" if sys.platform == "win32" else "cargo.exe",
        "install Rust with the MSVC toolchain on Windows",
    )
    crateDir = windowsPath(tinytranslate)
    command = [
        cargo,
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
    run(command, cwd=tinytranslate)
    return os.path.join(
        tinytranslate, "target", "nvda", target, "release", libraryFileName("win")
    )


def buildLinuxLibrary(tinytranslate, target):
    if sys.platform != "linux":
        raise BuildError(f"{target} must be built on Linux or WSL")
    targetDir = os.path.join(tinytranslate, "target", "nvda-linux")
    command = [
        requireTool("cargo", "install Rust with rustup"),
        "build",
        "--release",
        "--features",
        "c-api",
        "--target",
        target,
        "--manifest-path",
        os.path.join(tinytranslate, "Cargo.toml"),
        "--target-dir",
        targetDir,
    ]
    linker = LINKERS.get(target)
    if linker is not None:
        requireTool(linker, f"install the cross compiler for {target}")
        command += ["--config", f'target.{target}.linker="{linker}"']
    run(command, cwd=tinytranslate)
    return os.path.join(targetDir, target, "release", libraryFileName("linux"))


def checkLibrary(path, system):
    with open(path, "rb") as library:
        data = library.read()
    missing = [name.decode() for name in REQUIRED_EXPORTS if name not in data]
    if missing:
        raise BuildError(f"{path} lacks exports: {', '.join(missing)}")
    if system == "win":
        checkDll(path, data)


def checkDll(path, data):
    linked = [marker.decode() for marker in DYNAMIC_CRT_MARKERS if marker in data]
    if linked:
        raise BuildError(
            f"{path} links the C runtime dynamically ({', '.join(linked)})"
        )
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


def makePin(tinytranslate, commit, libraries):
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
        "libraries": {
            system: {
                architecture: fileInfo(path) for architecture, path in paths.items()
            }
            for system, paths in libraries.items()
        },
        "detector": fileInfo(os.path.join(modelsDir, DETECTOR)),
        "modelsUrl": MODELS_URL.format(commit=commit),
        "packs": {
            name.removesuffix(".gz"): packInfo(os.path.join(modelsDir, name))
            for name in packFiles
        },
        "languages": languagePacks(models),
    }


def install(tinytranslate, libraries):
    for system, paths in libraries.items():
        for architecture, path in paths.items():
            folder = os.path.join(OUTPUT, system, architecture)
            os.makedirs(folder, exist_ok=True)
            shutil.copyfile(path, os.path.join(folder, libraryFileName(system)))
    shutil.copyfile(
        os.path.join(tinytranslate, "models", DETECTOR), os.path.join(OUTPUT, DETECTOR)
    )


def main():
    parser = argparse.ArgumentParser(
        description="Builds the tinytranslate libraries for NVDA and pins the language packs the add-on downloads."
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
        libraries = {
            system: {
                architecture: buildLibrary(tinytranslate, system, architecture)
                for architecture in targets
            }
            for system, targets in TARGETS.items()
        }
        for system, paths in libraries.items():
            for path in paths.values():
                checkLibrary(path, system)
        install(tinytranslate, libraries)
        pin = makePin(tinytranslate, commit, libraries)
    except BuildError as error:
        sys.exit(str(error))
    with open(
        os.path.join(OUTPUT, "pin.json"), "w", encoding="utf-8", newline="\n"
    ) as file:
        json.dump(pin, file, indent=1, sort_keys=True)
        file.write("\n")
    for system, files in pin["libraries"].items():
        for architecture, info in files.items():
            print(f"{system}/{architecture}: {info['size']} bytes")
    print(f"Pinned {len(pin['packs'])} packs at {commit[:12]} into {OUTPUT}")


if __name__ == "__main__":
    main()
