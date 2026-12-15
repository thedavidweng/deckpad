"""Check the Git index, not generated or untracked editor files."""

import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import unittest
from unittest.mock import patch


OTHER_NAMES = {
    "AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".windsurfrules",
}


def check(root):
    entry = root / "AGENTS.md"
    if entry.is_symlink() or not entry.is_file():
        raise ValueError("expected a regular root AGENTS.md")
    index = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=root)
    found = False
    for record in index.split(b"\0"):
        if not record:
            continue
        metadata, raw = record.split(b"\t", 1)
        path = PurePosixPath(os.fsdecode(raw))
        if path == PurePosixPath("AGENTS.md"):
            mode, _, stage = metadata.split()
            found = mode in (b"100644", b"100755") and stage == b"0"
        elif path.name in OTHER_NAMES or ".clinerules" in path.parts or "/.cursor/rules/" in f"/{path}/":
            raise ValueError(f"competing agent rules: {path}")
    if not found:
        raise ValueError("expected a tracked regular root AGENTS.md")


class AgentEntrypoint(unittest.TestCase):
    def test_checkout(self):
        check(Path(__file__).resolve().parents[1])

    def test_tracked_rules(self):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        with patch.dict(os.environ, env, clear=True), tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True)

            git("init", "-q")
            git("config", "core.symlinks", "true")
            entry = root / "AGENTS.md"
            entry.touch()
            with self.assertRaisesRegex(ValueError, "tracked regular"):
                check(root)
            git("add", "-f", "AGENTS.md")
            for name in ("docs/AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "src/GEMINI.md",
                         ".cursorrules", "docs/.windsurfrules", ".clinerules", "src/.clinerules/a.md",
                         "docs/.cursor/rules/example.mdc", ".cursor/rules"):
                with self.subTest(name=name):
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                    check(root)
                    git("add", "-f", name)
                    with self.assertRaisesRegex(ValueError, "competing"):
                        check(root)
                    git("rm", "--cached", "-q", name)
            entry.unlink()
            entry.symlink_to("CLAUDE.md")
            with self.assertRaisesRegex(ValueError, "regular root"):
                check(root)
            git("add", "-f", "AGENTS.md")
            entry.unlink()
            entry.touch()
            with self.assertRaisesRegex(ValueError, "tracked regular"):
                check(root)
