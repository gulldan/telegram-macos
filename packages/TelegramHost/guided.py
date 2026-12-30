#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import build
import pages

BUILD = build.PACKAGE / "build.py"
WINDOWS = 8
ELSEWHERE = {"chat.screen", "progress.modal"}
CHATS = (pages.GROUP, pages.USER, pages.MESSAGE_LAB, pages.CHANNEL)


def made(*options):
    command = [sys.executable, "-B", BUILD, *options]
    with subprocess.Popen([str(part) for part in command], stdout=subprocess.PIPE, encoding="utf-8") as process:
        for line in process.stdout:
            print(line, end="", flush=True)
    if process.returncode:
        sys.exit(process.returncode)
    return Path(line.strip())


def requests(program):
    found, broken = pages.registry(program.parent)
    sources = {name: file.read_text(encoding="utf-8") for name, file in pages.documents().items()}
    opened = [pages.request(page, sources.get(name, "")) for name, page in found.items() if name not in broken and name not in ELSEWHERE]
    return opened + [{"id": "chat.screen", "state": {"peerId": peer}} for peer in CHATS]


def walk(program, listed, counts):
    with tempfile.TemporaryDirectory(prefix="telegram-guided-", ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        (folder / "sample").mkdir()
        (folder / "pages").write_text("".join(json.dumps(page) + "\n" for page in listed), encoding="utf-8", newline="\n")
        environment = os.environ | {name: str(folder) for name in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME")}
        environment |= {"TG_OFFLINE_SEED_MESSAGES": "1", "TG_OFFLINE_SEED_CHATS": "200", "LLVM_PROFILE_FILE": str(counts / f"%{WINDOWS}m.profraw")}
        command = [program, "--root", folder / "root", "--sample", folder / "sample", "--pages", folder / "pages", "--day"]
        done = subprocess.run([str(part) for part in command], env=environment, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    walked = sum(line.startswith("page-opens ") for line in done.stderr.splitlines())
    if done.returncode or walked != len(listed):
        sys.exit(f"The program ended with {done.returncode} after {walked} of {len(listed)} pages:\n{done.stderr[-2000:]}")


def merge(counts, hints):
    libraries = build.run("rustc", "--print", "target-libdir", cwd=build.WINDOW, output=subprocess.PIPE)
    tool = Path(libraries.strip()).parent / "bin" / build.PROGRAM("llvm-profdata")
    if not tool.is_file():
        sys.exit("llvm-profdata is missing: rustup component add llvm-tools")
    build.run(tool, "merge", "-o", hints, counts)


def main():
    parser = argparse.ArgumentParser(description="Builds Telegram twice: a Debug build counts what its pages run, the release build has its window library arranged by these counts. Needs a display. Other options go to build.py.")
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--configuration", choices=("release",), help="only a release is worth it, package.py names it")
    options, more = parser.parse_known_args()
    folder = build.PACKAGE / ".build/guided"
    counts, hints = folder / "counts", folder / "hints.profdata"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    program = made("--engine", options.engine, "--record", counts, *more)
    shutil.rmtree(counts, ignore_errors=True)
    listed = requests(program)
    with ThreadPoolExecutor(WINDOWS) as windows:
        list(windows.map(lambda index: walk(program, listed[index::WINDOWS], counts), range(WINDOWS)))
    merge(counts, hints)
    made("--engine", options.engine, "--configuration", "release", "--hints", hints, *more)


if __name__ == "__main__":
    main()
