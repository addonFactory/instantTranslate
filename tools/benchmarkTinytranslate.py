import argparse
import gzip
import importlib.util
import os
import shutil
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BINDING_PATH = os.path.join(
    ROOT, "addon", "globalPlugins", "instantTranslate", "tinytranslate", "binding.py"
)
QUALITIES = {"fast": 1, "balanced": 2, "best": 4}
SENTENCE = {
    "en": "The weather is nice today, so we are going to the park with the children after lunch.",
    "de": "Das Wetter ist heute schön, deshalb gehen wir nach dem Mittagessen mit den Kindern in den Park.",
    "fr": "Il fait beau aujourd'hui, alors nous allons au parc avec les enfants après le déjeuner.",
    "ru": "Сегодня хорошая погода, поэтому после обеда мы идём с детьми в парк.",
}
TEXT_SENTENCES = (1, 4, 11)
CANCEL_AFTER_SECONDS = 0.05


def loadBinding():
    spec = importlib.util.spec_from_file_location("tinytranslateBinding", BINDING_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def unpacked(models, cache, name):
    target = os.path.join(cache, name)
    if not os.path.isfile(target):
        with (
            gzip.open(os.path.join(models, name + ".gz"), "rb") as source,
            open(target + ".part", "wb") as file,
        ):
            shutil.copyfileobj(source, file, 1 << 20)
        os.replace(target + ".part", target)
    return target


def timed(function, *args):
    started = time.perf_counter()
    result = function(*args)
    return result, time.perf_counter() - started


def benchmarkPair(library, core, models, cache, source, target, threads):
    paths = [
        unpacked(models, cache, name)
        for name in (
            f"{source}.ttpack",
            f"{source}_in.ttpack",
            f"{target}.ttpack",
            f"{target}_out.ttpack",
        )
    ]
    handle, seconds = timed(library.loadTranslator, core, *paths)
    print(f"{source} to {target}: loaded in {seconds:.2f} s")
    library.setThreads(handle, threads)
    try:
        for count in TEXT_SENTENCES:
            text = " ".join([SENTENCE[source]] * count)
            for quality, beam in QUALITIES.items():
                translation, seconds = timed(library.translate, handle, text, beam, 0)
                print(
                    f"  {len(text):5} chars, {quality:8}: {seconds:6.2f} s  {ascii(translation[:60])}"
                )
        measureCancel(
            library, handle, " ".join([SENTENCE[source]] * TEXT_SENTENCES[-1])
        )
    finally:
        library.freeTranslator(handle)


def measureCancel(library, handle, text):
    cancel = library.newCancel()
    timer = threading.Timer(CANCEL_AFTER_SECONDS, cancel.set)
    timer.start()
    try:
        result, seconds = timed(
            library.translate, handle, text, QUALITIES["best"], 0, cancel
        )
    finally:
        timer.cancel()
        cancel.free()
    outcome = "stopped" if result is None else "finished first"
    print(
        f"  cancel after {CANCEL_AFTER_SECONDS * 1000:.0f} ms: {outcome} after {seconds:.2f} s"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Measures local translation with the real tinytranslate DLL, outside NVDA."
    )
    parser.add_argument(
        "--models", required=True, help="folder of the .ttpack.gz files"
    )
    parser.add_argument(
        "--dll", help="the tinytranslate library; the add-on's own by default"
    )
    parser.add_argument(
        "--cache", default=os.path.join(tempfile.gettempdir(), "tinytranslateBenchmark")
    )
    parser.add_argument(
        "--pairs", default="en:de,de:en", help="comma-separated source:target codes"
    )
    parser.add_argument(
        "--threads", type=int, default=max(1, (os.cpu_count() or 2) // 2)
    )
    args = parser.parse_args()
    binding = loadBinding()
    pairs = [tuple(pair.split(":")) for pair in args.pairs.split(",")]
    unknown = {code for pair in pairs for code in pair} - set(SENTENCE)
    if unknown:
        sys.exit(f"No sample text for {sorted(unknown)}; known: {sorted(SENTENCE)}")
    os.makedirs(args.cache, exist_ok=True)
    library = binding.Library.load(args.dll)
    print(
        f"tinytranslate {library.version()}, {binding.platformTag()}, {args.threads} threads"
    )
    core, seconds = timed(
        library.loadCore, unpacked(args.models, args.cache, "core.ttpack")
    )
    print(f"core loaded in {seconds:.2f} s")
    try:
        for source, target in pairs:
            benchmarkPair(
                library, core, args.models, args.cache, source, target, args.threads
            )
    finally:
        library.freeCore(core)


if __name__ == "__main__":
    main()
