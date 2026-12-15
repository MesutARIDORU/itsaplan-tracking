from argparse import Namespace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import project


class TrackingInstructionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        home = patch.object(Path, "home", return_value=self.root / "home")
        home.start()
        self.addCleanup(home.stop)
        self.args = Namespace(workspace=str(self.root), site="https://example.test",
                              endpoint=None, separate_endpoint=False, id=3, ref="team.KEY",
                              name="Example", team="team", key="KEY", project_url=None, replace=False)

    def test_bind_all_clients_and_rebind_without_rewriting(self):
        project.bind(self.args)
        files = [self.root / name for name in ("AGENTS.md", "GEMINI.md", "CLAUDE.md")]
        for file in files:
            text = file.read_text(encoding="utf-8")
            self.assertIn("Skip experiments", text)
            self.assertIn("hourly summaries", text)
            self.assertNotIn("background sub-agent", text)
            self.assertIn("without waiting", text)
            self.assertNotIn("No automatic attachments", text)
            self.assertIn("before the first edit and again after verification", text)
            self.assertIn("initiatives for approved phases", text)
            self.assertIn("cycles for confirmed work periods", text)
            self.assertNotIn(project.LEGACY_RULE, text)
        before = {file: file.stat().st_mtime_ns for file in files}
        project.bind(self.args)
        self.assertEqual(before, {file: file.stat().st_mtime_ns for file in files})

    def test_upgrade_only_original_rule_preserving_pause_and_line_endings(self):
        file = self.root / "AGENTS.md"
        for newline in ("\n", "\r\n"):
            def contents(rule):
                return newline.join(("Tracking paused.", project.BEGIN,
                                     rule.replace("\n", newline), project.END, "Local notes")).encode()
            for legacy in (project.LEGACY_RULE, project.DELEGATE_RULE, project.HOURLY_RULE, project.CAPTURE_RULE,
                           project.PLANNING_RULE):
                file.write_bytes(contents(legacy))
                self.assertEqual(project.instructions(file), contents(project.RULE))
            custom = contents(project.LEGACY_RULE + "\nCustom exception")
            file.write_bytes(custom)
            self.assertEqual(project.instructions(file), custom)

    def test_refresh_preserves_custom_rules_and_missing_files(self):
        managed = self.root / "AGENTS.md"
        custom = self.root / "CLAUDE.md"
        managed.write_text("\n".join(["My rules", project.BEGIN, project.HOURLY_RULE, project.END]))
        custom.write_text("\n".join([project.BEGIN, "Do not upload.", project.END]))
        before = custom.read_bytes()
        project.refresh_rules(self.root)
        self.assertIn("afterPath", managed.read_text())
        self.assertTrue(managed.read_text().startswith("My rules"))
        self.assertEqual(before, custom.read_bytes())
        self.assertFalse((self.root / "GEMINI.md").exists())

    def test_malformed_block_prevents_partial_workspace_changes(self):
        file = self.root / "CLAUDE.md"
        file.write_text(project.BEGIN, encoding="utf-8")
        with self.assertRaises(ValueError):
            project.bind(self.args)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".itsaplan/project.json").exists())
