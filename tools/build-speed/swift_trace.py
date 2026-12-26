import argparse
import json
import re
from collections import defaultdict


def count(events, module=None):
    if not isinstance(events, list):
        raise ValueError("Expected a Swift Build trace event array")
    compiled = defaultdict(set)
    emitted = set()
    linked = []
    timing = defaultdict(lambda: [0, 0])
    saw_build = False
    for event in events:
        if event.get("cat") != "build" or event.get("ph") != "X":
            continue
        saw_build = True
        name = event["name"]
        args = event["args"]
        if args["result"] != "success":
            raise ValueError(f"Unsuccessful task: {name}")
        if re.fullmatch(r"Compiling .*\(\d+ (?:Swift )?files?\)", name):
            raise ValueError(f"Missing individual source names: {name}")
        if name.startswith("Compiling ") and name.endswith(".swift"):
            owner = re.search(r"'Compile ([^'\n]+?) \([^)]+\)'", args.get("backtrace", ""))
            if not owner:
                raise ValueError(f"Missing owner for {name}. Capture with --experimental-task-backtraces")
            files = re.split(r"(?<=\.swift), ", name[len("Compiling "):])
            compiled[owner[1]].update(files)
            rule = "SwiftCompile"
        elif name.startswith("Emitting module for "):
            emitted.add(name[len("Emitting module for "):])
            rule = "SwiftEmitModule"
        elif link := re.fullmatch(r"Link (.+) \([^)]+\)", name):
            linked.append(link[1])
            rule = "Ld"
        elif re.search(r"(?m)^\s*builtin-copy(?:Plist|Strings)?\s", args.get("commandLine", "")):
            rule = "Copy"
        else:
            continue
        timing[rule][0] += 1
        timing[rule][1] += event["dur"]
    if not saw_build:
        raise ValueError("No Swift Build tasks in trace")
    result = {
        "swift_files": sum(map(len, compiled.values())),
        "modules_rebuilt": len(emitted),
        "targets_relinked": len(linked),
        "relinked": sorted(linked),
        "copy_tasks": timing.get("Copy", [0])[0],
        "compiled_per_target": {target: len(compiled[target]) for target in sorted(compiled)},
        "emitted_modules": sorted(emitted),
        "timing": {rule: [n, us / 1_000_000] for rule, (n, us) in sorted(timing.items())},
    }
    if module:
        result["module"] = module
        result["files_in_module"] = sorted(compiled.get(module, ()))
        result["other_modules"] = sorted((compiled.keys() | emitted) - {module})
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Count Swift files, modules, links and copy tasks for one incremental Debug build.",
        epilog="Capture with swift build --experimental-task-backtraces --experimental-trace-events-file FILE",
    )
    parser.add_argument("trace", help="Swift Build JSON trace")
    parser.add_argument("--module", help="List the files compiled in this module and any other modules affected")
    args = parser.parse_args()
    try:
        with open(args.trace, encoding="utf-8") as source:
            result = count(json.load(source), args.module)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(f"{args.trace}: {error}")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
