# Cloud — Self Learning AI

A clean, minimal self-learning AI written in pure Python. People just talk to it, and it learns silently from every message — facts, answers, and things about you — with no "I learned that" clues. Everything is saved automatically to:

**https://github.com/opftnlko-design/SelfLearningAI-SLA.git**

---

## How it works

You talk naturally; Cloud learns in the background:

| You say | Cloud learns |
|---------|--------------|
| `Paris is the capital of France.` | World fact (silent) |
| `my name is Sam` | Your name (silent) |
| `I like pizza` | Your preference (silent) |
| `/teach What is AI? => AI is artificial intelligence.` | Explicit Q&A lesson |
| `no, 2+2 is 4` | Correction (silent) |

Responses stay conversational — Cloud just says "Got it." or answers your questions. There are no learning badges or announcements in chat.

---

## Getting started

```bash
git clone https://github.com/opftnlko-design/SelfLearningAI-SLA.git
cd SelfLearningAI-SLA
```

Python 3.8+ only — no third-party packages.

### Terminal chat
```bash
python -m self_learning_ai
```

### Browser UI (clean white, minimal)
```bash
python -m self_learning_ai.server --open
# Windows: double-click start.bat
```

Opens `http://127.0.0.1:8765` with a white, minimal chat screen.

---

## Automatic GitHub saving

Every time Cloud learns something, it commits and pushes `data/brain.json` to this repository automatically (rate-limited to about once per minute). You can also save on demand with the **Save to GitHub** button or `/api/sync`.

All learned data lives in `data/brain.json` (plain JSON) and is versioned on GitHub.

---

## Commands (`/help`)

| Command | What it does |
|---------|--------------|
| `/help` | Show all commands |
| `/stats` | Memory and learning statistics |
| `/teach Q => A` | Teach a question/answer pair |
| `/teach Q` | Then reply with the answer |
| `/facts [query]` | Inspect learned facts |
| `/lessons` | Inspect learned Q&A lessons |
| `/traits` | What Cloud knows about you |
| `/forget <query>` | Delete matching memories |
| `/reflect` | Tidy memory |
| `/name <name>` | Rename Cloud |
| `/save` | Save memory now |
| `/export [file]` | Export memory as JSON |
| `/reset yes` | Erase everything learned |
| `/quit` | Leave (terminal) |

---

## Example session

```
You > Paris is the capital of France.
Cloud > Got it.

You > my name is Sam
Cloud > Nice to meet you, Sam.

You > What is the capital of France?
Cloud > Paris is the capital of France.

You > /save
Cloud > Memory saved to data/brain.json   (also pushed to GitHub)
```

---

## Files

```
self_learning_ai/
  __main__.py     # terminal chat
  brain.py        # learning engine (silent facts, Q&A, traits, feedback)
  github_sync.py  # auto git commit + push to GitHub
  memory.py       # JSON persistence (data/brain.json)
  nlp.py          # tokens, similarity, spelling, questions
  server.py       # HTTP server + browser API
  web/
    index.html    # clean white chat UI
    styles.css
    app.js
data/
  brain.json      # everything Cloud learned (auto-created)
tests/            # pytest suite
run_web.py        # `python run_web.py`
start.bat         # Windows launcher
```

---

Built by opftnlko-design. MIT license.
