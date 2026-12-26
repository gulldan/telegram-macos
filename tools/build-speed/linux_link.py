import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex


def final_link(events):
    if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
        raise ValueError("Expected a Swift Build trace array")
    tasks = [e for e in events if e.get("ph") == "X" and e.get("cat") == "build"]
    if not tasks or any(e["args"]["result"] != "success" for e in tasks):
        raise ValueError("Expected a successful build")
    links = [e for e in tasks if re.fullmatch(r"Link Telegram \([^)]+\)", e["name"])]
    if not links:
        return {"link_us": None}
    if len(links) != 1:
        raise ValueError("Expected one architecture per trace")
    event = links[0]
    duration = event["dur"]
    if type(duration) is not int or duration < 0:
        raise ValueError("Invalid link duration")
    lines = event["args"]["commandLine"].splitlines()
    commands = [shlex.split(line) for line in lines if " -o " in line]
    if len(commands) != 1 or commands[0].count("-o") != 1:
        raise ValueError("Expected one linker command")
    command = commands[0]
    if Path(command[command.index("-o") + 1]).name != "Telegram":
        raise ValueError("Unexpected linker output")
    flags = [arg for arg in command if arg != "-Xlinker"]
    threads = [arg.removeprefix("--threads=") for arg in flags if arg.startswith("--threads=")]
    if len(threads) > 1 or threads and int(threads[0]) < 1:
        raise ValueError("Invalid linker thread count")
    return {
        "link_us": duration,
        "driver": Path(command[0]).name,
        "lld": "-use-ld=lld" in flags or "-fuse-ld=lld" in flags,
        "threads": int(threads[0]) if threads else None,
        "nostart_stop_gc": any(a == "-z" and b == "nostart-stop-gc" for a, b in zip(flags, flags[1:])),
    }


def fingerprint(binary):
    digest = hashlib.sha256()
    with binary.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            raise ValueError("Expected an ELF executable")
        stream.seek(0)
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return {"bytes": stream.tell(), "sha256": digest.hexdigest()}


def main():
    parser = argparse.ArgumentParser(description="Report the final Telegram link from a Swift Build trace on Linux.")
    parser.add_argument("trace", type=Path, help="SwiftPM 6.4 --experimental-trace-events-file output")
    parser.add_argument("--binary", type=Path, help="Telegram from the same build, before another edit")
    args = parser.parse_args()
    try:
        result = final_link(json.loads(args.trace.read_bytes()))
        if args.binary:
            result.update(fingerprint(args.binary))
    except (OSError, KeyError, TypeError, IndexError, AttributeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
