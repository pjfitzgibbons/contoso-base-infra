#!/usr/bin/env python3
"""Tests for no_ai_attribution.py: no commit or PR description names an AI.

Run:  python3 .claude/hooks/test_no_ai_attribution.py

A control without a test is an assertion. The suite passes whole or fails.

The fixtures below look like real commits because, to the hook, they are.
Writing this file through a shell heredoc trips the live hook for exactly
that reason; it was written with a file tool instead. Nothing here commits.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import no_ai_attribution as hook  # noqa: E402

HOOK = Path(hook.__file__)

AI_CO_AUTHOR = "Co-Authored-By: Claude <noreply@anthropic.com>"

ALLOW = [
    ("plain commit", 'git commit -m "Act 0.3: attribution hook"'),
    ("human co-author", 'git commit -m "Fix" -m "Co-Authored-By: Jane Doe <jane@example.com>"'),
    ("human sign-off", 'git commit -m "Fix" -m "Signed-off-by: Jane Doe <jane@example.com>"'),
    ("human assisted-by", 'git commit -m "Fix" -m "Assisted-by: Jane Doe <jane@example.com>"'),
    ("message in heredoc", "git commit -m \"$(cat <<'M'\nAct 0.3: hook\n\nCloses MSS-1\nM\n)\""),
    ("stdin heredoc", "git commit -F - <<'M'\nFix\nM"),
    ("unrelated command", "ls -la && echo Co-Authored-By: Claude"),
    ("amend no-edit", "git commit --amend --no-edit"),
    ("prose in heredoc", "python3 - <<'PY'\ns=\"if it is a `git commit` whose text carries `Co-Authored-By: Claude`\"\nPY"),
    ("committer in prose", 'echo "the git committer said Co-Authored-By: Claude"'),
    ("gh pr view", "gh pr view 1 --json body | grep Claude-Session"),
    ("plain pr", 'gh pr create --title x --body "Closes #6"'),
    ("gt create", 'gt create -am "Fix"'),
    ("gt modify keeping its message", "gt modify"),
    ("jj commit", 'jj commit -m "Fix"'),
    ("jj -R repo describe", 'jj -R /tmp/x describe -m "Fix"'),
    ("hg commit", 'hg commit -m "Fix"'),
    ("gt submit", "gt submit --stack"),
    ("jj log is not a commit", "jj log -r @"),
]

BLOCK = [
    ("claude co-author", f'git commit -m "Fix" -m "{AI_CO_AUTHOR}"'),
    ("claude sign-off", 'git commit -m "Fix" -m "Signed-off-by: Claude <noreply@anthropic.com>"'),
    ("model assisted-by", 'git commit -m "Fix" -m "Assisted-by: Claude:claude-opus-5-5"'),
    ("kernel-style assisted-by", 'git commit -m "Fix" -m "Assisted-by: LLM coccinelle"'),
    ("claude-session heredoc", 'git commit -m "$(cat <<\'M\'\nAct 0.3: hook\n\nClaude-Session: https://claude.ai/code/session_abc\nM\n)"'),
    ("gh pr generated-with", 'gh pr create --title x --body "🤖 Generated with [Claude Code](https://claude.com/claude-code)"'),
    ("gh pr assisted-by", 'gh pr edit 1 --body "Fix\n\nAssisted-by: Claude:claude-opus-5-5"'),
    ("chained after &&", 'git add -A && git commit -m "x" -m "Claude-Session: y"'),
    ("git -C path commit", f'git -C /tmp/x commit -m "x" -m "{AI_CO_AUTHOR}"'),
    ("commit on second line", 'cd /tmp\ngit commit -m "Generated with Claude Code"'),
    ("inside $( )", 'x=$(git commit -m "claude.ai/code/session_1")'),
    ("gt create co-author", f'gt create -am "Fix" -m "{AI_CO_AUTHOR}"'),
    ("gt modify co-author", f'gt modify -m "Fix" -m "{AI_CO_AUTHOR}"'),
    ("jj commit co-author", f'jj commit -m "Fix" -m "{AI_CO_AUTHOR}"'),
    ("jj describe co-author", f'jj describe -m "Fix" -m "{AI_CO_AUTHOR}"'),
    ("hg commit co-author", f'hg commit -m "Fix" -m "{AI_CO_AUTHOR}"'),
    ("gt submit generated-with", 'gt submit --body "Generated with Claude Code"'),
]


class RuleTests(unittest.TestCase):
    """The pure function, no process boundary."""

    def test_allows(self):
        for label, command in ALLOW:
            with self.subTest(label):
                self.assertFalse(hook.should_block(command), label)

    def test_blocks(self):
        for label, command in BLOCK:
            with self.subTest(label):
                self.assertEqual(hook.violation(command), hook.BLOCKED_AUTHORSHIP, label)

    def test_message_file(self):
        """git commit -F hides the message in a file; the file is read."""
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "ai.txt").write_text(f"Msg\n\n{AI_CO_AUTHOR}\n")
            Path(tmp, "plain.txt").write_text("Msg\n")
            self.assertTrue(hook.should_block("git commit -F ai.txt", cwd=tmp))
            self.assertTrue(hook.should_block(f"git commit -F {tmp}/ai.txt"))
            self.assertFalse(hook.should_block("git commit -F plain.txt", cwd=tmp))


class ProcessTests(unittest.TestCase):
    """The hook as Claude Code runs it: JSON on stdin, exit code out."""

    @staticmethod
    def run_hook(command: str) -> subprocess.CompletedProcess:
        payload = json.dumps({"tool_name": "Bash", "cwd": os.getcwd(), "tool_input": {"command": command}})
        return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True)

    def test_exit_0_allows(self):
        result = self.run_hook(ALLOW[0][1])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")

    def test_exit_2_blocks_with_reason(self):
        result = self.run_hook(BLOCK[0][1])
        self.assertEqual(result.returncode, 2)
        self.assertIn("BLOCKED", result.stderr)

    def test_missing_command_allows(self):
        result = subprocess.run([sys.executable, str(HOOK)], input="{}", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
