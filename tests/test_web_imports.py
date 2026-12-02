"""Smoke test that the web server and UI files import/exist."""

from pathlib import Path

import self_learning_ai.server  # noqa: F401
import self_learning_ai.github_sync  # noqa: F401

WEB = Path(__file__).resolve().parent.parent / "self_learning_ai" / "web"


def test_ui_files_exist():
    assert (WEB / "index.html").exists()
    assert (WEB / "styles.css").exists()
    assert (WEB / "app.js").exists()


def test_github_sync_configured():
    sync = __import__("self_learning_ai.github_sync", fromlist=["GitHubSync"]).GitHubSync()
    ok = sync.ensure_configured()
    assert ok is True
