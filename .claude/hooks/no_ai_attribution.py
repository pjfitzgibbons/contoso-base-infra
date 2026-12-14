#!/usr/bin/env python3
"""PreToolUse hook (matcher: Bash). Keeps AI authorship out of change records.

An AI is never an author and never signs. Only the human who reviewed the
change can take responsibility for it, so no Co-Authored-By, Signed-off-by,
Assisted-by or "Generated with" line may name an AI in a commit or a PR
description. AI use is disclosed once, in the repo's README.

The Linux kernel's rule: "AI agents MUST NOT add Signed-off-by tags."
https://docs.kernel.org/process/coding-assistants.html#signed-off-by-and-developer-certificate-of-origin
The kernel also dropped its Assisted-by tag (commit 1e035297ffda, 2026-10-14),
so no per-commit AI tag is required here either.

A CLAUDE.md rule says so; this hook enforces it. Context might be ignored;
enforcement cannot.

Claude Code sends the pending tool call as JSON on stdin:
    {"tool_name": "Bash", "cwd": "...", "tool_input": {"command": "..."}}

Exit 0 allows the call. Exit 2 blocks it and returns stderr to the model,
which then rewrites the message.
"""

import json
import re
import sys
from pathlib import Path

# A commit or PR verb counts only in command position: the start of a line, or
# right after ; && || | ( $(. Prose that merely *mentions* "git commit" (in a
# heredoc that edits a document, say) is not a commit and must pass.
COMMAND_POSITION = r"(?:^|[;&|(]\s*|\$\(\s*)"
GLOBAL_OPTIONS = r"(?:\s+-\S+(?:\s+[^-\s]\S*)?)*"  # git -C <path>, jj -R <repo>, --no-pager

# Every tool verb that writes a commit message or a PR description.
# The list is closed: a verb missing from it is a bypass.
CHANGE_RECORD_VERBS = {
    "git": ("commit",),
    "gt": ("create", "modify", "submit"),  # Graphite; submit writes PR descriptions
    "jj": ("commit", "describe"),  # Jujutsu; describe rewrites a message
    "hg": ("commit",),  # Mercurial
    "gh": ("pr create", "pr edit"),
}


def invocation_pattern(verbs_by_tool: dict[str, tuple[str, ...]]) -> re.Pattern:
    """Any of the tools' verbs, in command position, after any global options."""
    alternatives = (
        tool + GLOBAL_OPTIONS + r"\s+(?:" + "|".join(v.replace(" ", r"\s+") for v in verbs) + r")"
        for tool, verbs in verbs_by_tool.items()
    )
    return re.compile(COMMAND_POSITION + r"(?:" + "|".join(alternatives) + r")(?:\s|$)", re.MULTILINE)


CHANGE_RECORD = invocation_pattern(CHANGE_RECORD_VERBS)

# Markers of AI authorship. A trailer naming a human is a legitimate record and
# does not match.
AI_AUTHORSHIP = re.compile(
    # [^\n"']* keeps each match inside one trailer, so a human's Co-Authored-By
    # on the same command line as another message part still passes.
    r"(?:co-authored-by|signed-off-by|assisted-by):[^\n\"']*(?:claude|anthropic|\bllm\b)"
    r"|claude-session:"
    r"|generated with[^\n\"']*claude"
    r"|claude\.ai/code",
    re.IGNORECASE,
)

# git commit -F <file> and gh pr --body-file <file> keep the message where the
# command string can't show it. Those files are read too.
MESSAGE_FILE = re.compile(r"(?:-F|--file|--body-file)[= ]+['\"]?([^\s'\"]+)")

BLOCKED_AUTHORSHIP = """\
BLOCKED: commit message or PR description names an AI.
An AI never co-authors, signs off or signs as an assistant; only the human who
reviewed the change does. Remove the Co-Authored-By, Signed-off-by, Assisted-by,
Claude-Session or "Generated with" line and retry. AI use is disclosed in the
repo's README, not per commit.
"""


def is_change_record(command: str) -> bool:
    """True if the command commits or writes a PR description."""
    return CHANGE_RECORD.search(command) is not None


def read_file(name: str, cwd: str) -> str:
    """A message file's contents, or "" if it isn't a readable file."""
    path = Path(name)
    if not path.is_absolute():
        path = Path(cwd) / path
    return path.read_text(errors="replace") if path.is_file() else ""


def message_text(command: str, cwd: str = ".") -> str:
    """The command plus the contents of any message file it names."""
    text = command
    for match in MESSAGE_FILE.finditer(command):
        text += "\n" + read_file(match.group(1), cwd)
    return text


def violation(command: str, cwd: str = ".") -> str | None:
    """The whole rule. Returns the reason to block, or None to allow."""
    if is_change_record(command) and AI_AUTHORSHIP.search(message_text(command, cwd)):
        return BLOCKED_AUTHORSHIP
    return None


def should_block(command: str, cwd: str = ".") -> bool:
    return violation(command, cwd) is not None


def main() -> int:
    if len(sys.argv) > 2 and sys.argv[1] == "--check":
        # Hand-check from a shell, no JSON needed:
        #   python3 no_ai_attribution.py --check 'git commit -m "..."'
        command, cwd = " ".join(sys.argv[2:]), "."
    else:
        payload = json.load(sys.stdin)
        command = (payload.get("tool_input") or {}).get("command") or ""
        cwd = payload.get("cwd") or "."
    reason = violation(command, cwd)
    if reason:
        sys.stderr.write(reason)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
