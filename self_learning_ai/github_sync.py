"""Automatic GitHub backup for learned memory.

Commits and pushes the local repository so everything the AI learns is saved
to https://github.com/opftnlko-design/SelfLearningAI-SLA.git
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Optional

REPO_URL = "https://github.com/opftnlko-design/SelfLearningAI-SLA.git"


class GitHubSync:
    def __init__(self, repo_root: str | Path | None = None):
        self.repo_root = Path(repo_root) if repo_root else Path(__file__).resolve().parent.parent
        self.enabled = False
        self._last_push = 0.0
        self._interval = 60.0  # seconds between pushes

    def _run(self, *args: str, timeout: int = 60) -> tuple[int, str, str]:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=str(self.repo_root),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return proc.returncode, proc.stdout, proc.stderr
        except FileNotFoundError:
            return -1, "", "git is not installed"
        except subprocess.TimeoutExpired:
            return -1, "", "git command timed out"

    def ensure_configured(self) -> bool:
        """Make sure git exists and the repo is ready for commits."""
        code, _, err = self._run("--version")
        if code != 0:
            return False

        # Configure a neutral identity if missing.
        code, _, _ = self._run("config", "user.name")
        if code != 0:
            self._run("config", "user.name", "SelfLearningAI")
        code, _, _ = self._run("config", "user.email")
        if code != 0:
            self._run("config", "user.email", "opftnlko-design@users.noreply.github.com")

        # Add remote if missing.
        code, out, _ = self._run("remote", "get-url", "origin")
        if code != 0 or REPO_URL not in out:
            self._run("remote", "remove", "origin")
            self._run("remote", "add", "origin", REPO_URL)
        self.enabled = True
        return True

    def has_changes(self) -> bool:
        code, out, _ = self._run("status", "--porcelain")
        return code == 0 and bool(out.strip())

    def commit_and_push(self, message: str = "Learn: update memory", force: bool = False) -> tuple[bool, str]:
        if not self.enabled and not self.ensure_configured():
            return False, "git not available"

        now = time.time()
        if not force and (now - self._last_push) < self._interval:
            return True, "push skipped (rate limit)"

        code, _, err = self._run("add", "-A")
        if code != 0:
            return False, f"git add failed: {err.strip()}"

        if not self.has_changes():
            # Still may need to push first commit.
            code, out, err = self._run("commit", "--allow-empty", "-m", message)
            if code != 0:
                return False, f"git commit failed: {err.strip()}"
        else:
            code, out, err = self._run("commit", "-m", message)
            if code != 0 and "nothing to commit" not in (out + err):
                return False, f"git commit failed: {err.strip()}"

        code, _, err = self._run("push", "-u", "origin", "HEAD:main", timeout=120)
        if code != 0:
            return False, f"git push failed: {err.strip()}"

        self._last_push = now
        return True, "pushed to GitHub"

    def backup_now(self, state_summary: str = "") -> tuple[bool, str]:
        message = f"chore: memory backup {time.strftime('%Y-%m-%d %H:%M:%S')}" + (
            f" — {state_summary}" if state_summary else ""
        )
        return self.commit_and_push(message=message)
