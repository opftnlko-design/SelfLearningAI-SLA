# Cloud — Self Learning AI

A clean, white, mobile-responsive self-learning AI written in pure Python. People just talk to it, and Cloud learns silently from every message — no "I learned that" clues, no buttons to click. Everything it learns is saved automatically to:

**https://github.com/opftnlko-design/SelfLearningAI-SLA.git**

---

## How Cloud learns

| You say | What Cloud does |
|---------|-----------------|
| `Paris is the capital of France.` | Learns the fact silently |
| `my name is Sam` | Remembers your name silently |
| `I like pizza` | Remembers your preference silently |
| `What is the tallest mountain?` | **Searches the web**, finds a truthful answer, summarizes it, and saves it to its brain |
| `no, 2+2 is 4` | Corrects itself silently |

Cloud decides on its own whether to answer from memory or search the web. Every new thing it learns increases its internal **parameter count** and is saved to `data/brain.json`, which is automatically committed and pushed to GitHub.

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

### Browser UI (clean white, minimal, mobile-responsive)
```bash
python -m self_learning_ai.server --open
# Windows: double-click start.bat
```

Opens `http://127.0.0.1:8765` in your default browser. The chat works on phones and desktops.

---

## Automatic GitHub saving

Every time Cloud learns something (from chat or from a web search), it commits and pushes `data/brain.json` to this repository automatically (rate-limited to about once per minute). There are no save/sync buttons in the UI — it happens silently in the background.

---

## Commands (`/help` — terminal only)

| Command | What it does |
|---------|--------------|
| `/help` | Show all commands |
| `/stats` | Memory, web searches, and parameter count |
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
You > What is the tallest mountain in the world?
Cloud > (searches the web) ... Mauna Kea is the world's tallest mountain ...
Cloud > Got it. (silently saved + pushed to GitHub)

You > my name is Sam
Cloud > Nice to meet you, Sam.

You > What is my name?
Cloud > Your name is Sam.
```

---

## Files

```
self_learning_ai/
  __main__.py     # terminal chat: python -m self_learning_ai
  brain.py        # learning engine: silent facts, Q&A, traits, web search + summary
  github_sync.py  # auto git commit + push to GitHub
  memory.py       # JSON persistence (data/brain.json)
  nlp.py          # tokens, similarity, spelling, questions
  server.py       # HTTP server + browser API
  web/
    index.html    # clean white mobile-responsive chat
    styles.css
    app.js
data/
  brain.json      # everything Cloud learned (auto-created + pushed to GitHub)
tests/            # pytest suite (19 tests)
run_web.py        # `python run_web.py`
start.bat         # Windows launcher
```

---

Built by opftnlko-design. MIT license.
