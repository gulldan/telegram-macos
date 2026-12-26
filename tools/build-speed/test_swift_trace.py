import unittest

from swift_trace import count


def task(name, backtrace="", duration=1, result="success"):
    return {
        "name": name, "cat": "build", "ph": "X", "dur": duration,
        "args": {"result": result, "backtrace": backtrace},
    }


class SwiftTraceTests(unittest.TestCase):
    def test_incremental_build(self):
        frames = (
            "#1: task was scheduled by the Swift driver\n"
            "#2: an input of 'Compile Telegram (x86_64)' changed\n"
            "#3: file '/Sources/Telegram/Extra.swift' changed\n"
        )
        result = count([
            task("Compile Extra.swift"),
            task("Compiling Extra.swift", frames, 31592),
            task("Discovering Swift tasks after 'Compiling Extra.swift'"),
            task("Emitting module for Telegram", frames, 31446),
            task("Compile Telegram (x86_64)"),
            task("Link Telegram (x86_64)", duration=59833),
        ], "Telegram")
        self.assertEqual(result["swift_files"], 1)
        self.assertEqual(result["modules_rebuilt"], 1)
        self.assertEqual(result["targets_relinked"], 1)
        self.assertEqual(result["relinked"], ["Telegram"])
        self.assertEqual(result["compiled_per_target"], {"Telegram": 1})
        self.assertEqual(result["files_in_module"], ["Extra.swift"])
        self.assertEqual(result["other_modules"], [])
        self.assertEqual(result["timing"], {
            "SwiftCompile": [1, 0.031592], "SwiftEmitModule": [1, 0.031446], "Ld": [1, 0.059833],
        })

    def test_batches_and_dependents(self):
        owner = "#2: 'Compile SettingsUI (arm64)' had never run"
        result = count([
            task("Compiling View.swift, Edit Avatar.swift", owner),
            task("Compiling View.swift", owner),
            task("Compiling View.swift", "#2: an input of 'Compile ChatUI (arm64)' changed\n" + owner),
            task("Emitting module for Hooks"),
            task("Emitting module for Hooks"),
            task("Link Telegram.exe (x86_64)"),
        ], "SettingsUI")
        self.assertEqual(result["swift_files"], 3)
        self.assertEqual(result["compiled_per_target"], {"ChatUI": 1, "SettingsUI": 2})
        self.assertEqual(result["files_in_module"], ["Edit Avatar.swift", "View.swift"])
        self.assertEqual(result["other_modules"], ["ChatUI", "Hooks"])
        self.assertEqual(result["emitted_modules"], ["Hooks"])
        self.assertEqual(result["relinked"], ["Telegram.exe"])

    def test_noop(self):
        result = count([task("Create build description"), {"cat": "", "ph": "M"}])
        self.assertEqual(result["swift_files"], 0)
        self.assertEqual(result["modules_rebuilt"], 0)
        self.assertEqual(result["targets_relinked"], 0)
        self.assertEqual(result["copy_tasks"], 0)
        self.assertEqual(result["timing"], {})

    def test_copy_tasks(self):
        events = [task("Write resource_bundle_accessor.swift"), task("Process empty-Telegram.plist")]
        for command in ("builtin-copy", "builtin-copyPlist", "builtin-copyStrings", "echo builtin-copy", "builtin-copyHelper"):
            event = task("Copy resource")
            event["args"]["commandLine"] = f"    cd /src\n    {command} resource /out\n"
            events.append(event)
        result = count(events)
        self.assertEqual(result["copy_tasks"], 3)
        self.assertEqual(result["timing"]["Copy"], [3, 0.000003])

    def test_missing_backtrace(self):
        with self.assertRaisesRegex(ValueError, "task-backtraces"):
            count([task("Compiling Extra.swift")])

    def test_abbreviated_batch(self):
        with self.assertRaisesRegex(ValueError, "individual source names"):
            count([task("Compiling View.swift, ... (42 files)")])

    def test_unusable_traces(self):
        for events in ([], {}, [{"ph": "M"}], [task("Link App (arm64)", result="failed")]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                count(events)
