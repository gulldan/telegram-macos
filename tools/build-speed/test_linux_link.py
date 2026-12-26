import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from linux_link import final_link, fingerprint


def link(product="Telegram", flags=""):
    command = f"    cd 'a folder'\n    /usr/bin/swiftc -use-ld\\=lld {flags} -o 'a folder/{product}'\n"
    return {
        "cat": "build", "ph": "X", "name": f"Link {product} (x86_64)", "dur": 4321,
        "args": {"result": "success", "commandLine": command},
    }


class LinuxLinkTests(unittest.TestCase):
    def test_only_the_app_counts(self):
        other = [link("TelegramTests.so"), link("loom-screens")]
        self.assertIsNone(final_link(other)["link_us"])
        app = link(flags="-Xlinker -z -Xlinker nostart-stop-gc -Xlinker --threads\\=8")
        self.assertEqual(final_link(other + [app]), {
            "link_us": 4321, "driver": "swiftc", "lld": True, "threads": 8, "nostart_stop_gc": True,
        })

    def test_unspecified_flags_stay_visible(self):
        result = final_link([link()])
        self.assertIsNone(result["threads"])
        self.assertFalse(result["nostart_stop_gc"])

    def test_ambiguous_and_failed_links_are_not_samples(self):
        failed = link()
        failed["args"]["result"] = "failed"
        wrong = link("tool")
        wrong["name"] = "Link Telegram (x86_64)"
        for events in ([], [link(), link()], [failed], [wrong]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                final_link(events)

    def test_invalid_durations_and_thread_counts(self):
        for duration in (-1, True, "5000"):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                final_link([dict(link(), dur=duration)])
        for flags in ("--threads=0", "--threads=4 --threads=8", "--threads=several"):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                final_link([link(flags=flags)])

    def test_all_binary_bytes_count(self):
        with TemporaryDirectory() as folder:
            binary = Path(folder) / "Telegram"
            data = b"\x7fELF" + bytes(1024 * 1024)
            binary.write_bytes(data)
            self.assertEqual(fingerprint(binary), {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            binary.write_bytes(b"text")
            with self.assertRaises(ValueError):
                fingerprint(binary)


if __name__ == "__main__":
    unittest.main()
