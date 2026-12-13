from datetime import date
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import install
import update
from common import read_json


class LatestReleaseTests(unittest.TestCase):
    def test_resolves_the_published_tag_to_its_commit(self):
        sha = "a" * 40
        with patch.object(update, "fetch", side_effect=[
            json.dumps({"tag_name": "v1.2.3", "target_commitish": "main"}),
            json.dumps({"sha": sha}),
        ]) as fetch:
            self.assertEqual(update.github_latest_release(), ("v1.2.3", sha))
        self.assertTrue(fetch.call_args_list[0].args[0].endswith("/releases/latest"))
        self.assertTrue(fetch.call_args_list[1].args[0].endswith("/commits/refs%2Ftags%2Fv1.2.3"))

    def test_rejects_non_release_tags_before_requesting_commit(self):
        with patch.object(update, "fetch", return_value=b'{"tag_name":"main"}') as fetch:
            with self.assertRaises(ValueError):
                update.github_latest_release()
        fetch.assert_called_once()


class UpdateTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.canonical = install.installed_directory(self.home)
        self.state_file = self.home / ".config/itsaplan-tracking/updates.json"
        self.revision = "a" * 40
        self.package = {
            install.MANIFEST: b"SKILL.md\nskill-files.txt\nscripts/update.py\n",
            "SKILL.md": b"new skill",
            "scripts/update.py": b"new updater",
        }
        self.old_package = {**self.package, "SKILL.md": b"old skill"}
        install.install_copy(self.old_package, self.canonical)
        day = patch.object(update, "date").start()
        self.addCleanup(patch.stopall)
        self.day = day.today
        self.day.return_value = date(2026, 12, 10)
        self.head = patch.object(update, "github_head", return_value=self.revision).start()
        self.download = patch.object(update, "github_package", return_value=self.package).start()

    def check(self):
        return update.check(self.canonical, self.state_file, read_json(self.state_file))["status"]

    def respond(self, action, revision):
        return update.respond(self.home, self.canonical, self.state_file, read_json(self.state_file),
                              action, revision)

    def test_defer_stays_quiet_until_tomorrow(self):
        self.assertEqual(self.check(), "update_available")
        self.assertEqual(self.respond("defer", self.revision)["status"], "deferred")
        self.assertEqual(self.check(), "already_checked")
        self.assertEqual(self.head.call_count, 1)
        self.assertEqual((self.canonical / "SKILL.md").read_bytes(), b"old skill")
        self.day.return_value = date(2026, 12, 11)
        self.assertEqual(self.check(), "update_available")
        self.assertEqual(self.check(), "already_checked")
        self.assertEqual(self.head.call_count, 2)

    def test_unanswered_offer_is_also_limited_to_once_per_day(self):
        self.assertEqual(self.check(), "update_available")
        self.assertEqual(self.check(), "already_checked")
        self.day.return_value = date(2026, 12, 11)
        self.assertEqual(self.check(), "update_available")

    def test_requires_the_offered_revision_and_keeps_configuration(self):
        with self.assertRaises(ValueError):
            self.respond("apply", self.revision)
        claude = self.home / ".claude/skills" / install.NAME
        install.install_copy(self.old_package, claude)
        preferences = claude / "local.json"
        preferences.write_bytes(b"local settings")
        gemini = self.home / ".gemini/skills" / install.NAME
        install.install_copy({**self.old_package, "SKILL.md": b"custom copy"}, gemini)
        self.assertEqual(self.check(), "update_available")
        with self.assertRaises(ValueError):
            self.respond("apply", "b" * 40)
        self.download.assert_called_once_with(self.revision)
        with patch.dict("os.environ", {"CODEX_HOME": str(self.home / ".codex")}):
            self.assertEqual(self.respond("apply", self.revision)["skipped"], [str(gemini)])
        self.assertEqual(self.download.call_args.args, (self.revision,))
        self.assertEqual(install.snapshot(self.canonical, self.package), self.package)
        self.assertEqual(install.snapshot(claude, self.package), self.package)
        self.assertEqual((gemini / "SKILL.md").read_bytes(), b"custom copy")
        self.assertEqual(preferences.read_bytes(), b"local settings")
        self.day.return_value = date(2026, 12, 11)
        self.assertEqual(self.check(), "up_to_date")
        self.assertEqual(self.download.call_count, 2)

    def test_identical_first_install_does_not_prompt(self):
        self.download.return_value = self.old_package
        self.assertEqual(self.check(), "up_to_date")
        self.assertEqual(self.check(), "already_checked")

    def test_unpublished_newer_installation_is_not_downgraded(self):
        self.assertEqual(self.check(), "update_available")
        header = b'---\nmetadata:\n  version: "1.2.0"\n---\n'
        (self.canonical / "SKILL.md").write_bytes(header)
        with self.assertRaises(ValueError):
            self.respond("apply", self.revision)
        self.day.return_value = date(2026, 12, 11)
        self.assertEqual(self.check(), "up_to_date")
        self.download.return_value = {**self.package, "SKILL.md": header.replace(b"1.2", b"1.10")}
        self.day.return_value = date(2026, 12, 12)
        self.assertEqual(self.check(), "update_available")

    def test_offline_attempt_is_counted_before_request(self):
        self.head.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.check()
        self.assertEqual(self.check(), "already_checked")
        self.assertEqual(self.head.call_count, 1)

    def test_refuses_paths_outside_the_package(self):
        for path in ("scripts/../../secret", "scripts/C:/Windows", "scripts\\update.py", ".git/config"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                install.package_paths(self.package[install.MANIFEST] + path.encode())


if __name__ == "__main__":
    unittest.main()
