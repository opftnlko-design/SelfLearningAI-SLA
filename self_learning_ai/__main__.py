"""Entry point: `python -m self_learning_ai` runs the terminal chat."""

from __future__ import annotations

import sys

from .brain import SelfLearningAI
from .github_sync import GitHubSync


def main() -> None:
    ai = SelfLearningAI(autosave=True)
    sync = GitHubSync()
    sync.ensure_configured()

    print("=" * 52)
    print(f"  {ai.name} — a self-learning AI")
    print("  Type /help for commands, /quit to exit.")
    print(f"  Memory: {ai.store.path}")
    print("=" * 52)

    try:
        while True:
            try:
                text = input("\nYou > ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                break
            if not text:
                continue
            if text.lower() in {"/quit", "/exit"}:
                print(f"{ai.name} > Goodbye! I'll keep everything I learned.")
                break
            reply = ai.respond(text)
            tag = " [learned]" if reply.learned else ""
            print(f"{ai.name} > {reply.text}{tag}")
    finally:
        ai.close()


if __name__ == "__main__":
    main()
