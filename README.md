# SelfLearningAI-SLA

A self-learning AI written in pure Python that learns from your input — facts, Q&A lessons, things about you, and your writing style — with a browser interface and automatic GitHub backups.

**Repository:** https://github.com/opftnlko-design/SelfLearningAI-SLA.git  
**Everything the AI learns is saved locally and can be committed/pushed to this repository automatically.**

---

## What it learns

| Source | Example input | What the AI remembers |
|--------|---------------|----------------------|
| World facts | `Paris is the capital of France.` | Subject → relation → object facts |
| Q&A lessons | `/teach What is Python? => Python is a programming language.` | Question → answer pairs |
| Your traits | `my name is Sam`, `I like pizza`, `I live in Dhaka` | Personal profile |
| Writing style | Every message you send | Word-transition model for free replies |
| Corrections | `no, 2+2 is 4`, `thanks`, `wrong` | Rewards/penalties on learned answers |

## Getting started

### Requirements
Python 3.8+. No third-party packages — standard library only.

### 1. Terminal chat
```bash
git clone https://github.com/opftnlko-design/SelfLearningAI-SLA.git
cd SelfLearningAI-SLA
python -m self_learning_ai
```

Talk naturally, then use commands:

```
You > Paris is the capital of France.
Nova > I learned something new: Paris is the capital of France. [learned]

You > What is the capital of France?
Nova > Paris is the capital of France.

You > my name is Sam
Nova > Nice to meet you, Sam. I'll remember your name. [learned]

You /teach What is AI? => AI is artificial intelligence.
You /stats
You /facts paris
You /forget paris
Type /quit to exit.
```

### 2. Browser UI (scrollable chat)
```bash
python -m self_learning_ai.server --open
# or double-click start.bat on Windows
```

This opens `http://127.0.0.1:8765` in your default browser. The chat scrolls as messages arrive, and a **"memory updated"** badge appears whenever the AI learns something new.

Sidebar buttons:
- **Sync to GitHub** — commits and pushes everything learned to this repo right now.
- **Save now** — writes `data/brain.json` locally.
- **Tidy memory** — merges duplicate lessons and prunes weak word links.

### 3. Automatic GitHub backups

The AI keeps a local Git repository here. `GitHubSync` runs `git add -A`, commits, and pushes to:

```
https://github.com/opftnlko-design/SelfLearningAI-SLA.git
```

It pushes at most once per minute (rate-limited), and you can trigger it manually with the **Sync to GitHub** button or `/api/sync`. All learned data lives in `data/brain.json` (JSON), so the full learning history is versioned on GitHub.

First push configures a neutral git identity (`SelfLearningAI` / `opftnlko-design@users.noreply.github.com`) and adds the origin remote automatically.

---

## Files

```
self_learning_ai/
  __main__.py     # terminal chat: python -m self_learning_ai
  brain.py        # learning engine (facts, Q&A, traits, style, feedback)
  github_sync.py  # automatic git commit + push to GitHub
  memory.py       # JSON persistence (brain.json)
  nlp.py          # tokenization, similarity, spelling correction, questions
  server.py       # HTTP server + browser API: python -m self_learning_ai.server
  web/
    index.html    # browser UI
    styles.css
    app.js        # chat UI + fetch API
data/
  brain.json      # everything the AI learned (created automatically)
tests/            # pytest suite
run_web.py        # convenience runner for the browser UI
start.bat         # Windows double-click launcher
```

---

## Commands (`/help`)

| Command | What it does |
|---------|--------------|
| `/help` | Show all commands |
| `/stats` | Memory and learning statistics |
| `/teach Q => A` | Teach a question/answer pair |
| `/teach Q` | Then reply with the answer |
| `/facts [query]` | Inspect learned world facts |
| `/lessons` | Inspect learned Q&A lessons |
| `/traits` | What the AI knows about you |
| `/forget <query>` | Delete matching memories |
| `/reflect` | Consolidate and tidy memory |
| `/name <name>` | Rename the AI |
| `/save` | Save memory now |
| `/export [file]` | Export memory as JSON |
| `/reset yes` | Erase everything learned |
| `/quit` | Leave (terminal) |

---

## Example session

```
You > The Moon is Earth's only natural satellite.
Nova > I learned something new: The Moon is Earth's only natural satellite. [learned]

You > What is the Moon?
Nova > The Moon is Earth's only natural satellite.

You > no, the Moon is a natural satellite of Earth
Nova > Got it — I updated my memory. Now: The Moon is a natural satellite of Earth. [learned]

You > my favorite color is blue
Nova > Noted — I'll remember that your favorite color is blue. [learned]

You > What is my favorite color?
Nova > Your favorite color is blue.

You /sync
Nova > pushed to GitHub
```

---

## Design notes

- **No pretrained model, no API keys, no internet required.** The AI starts empty and learns only from what you type.
- **Memory format:** plain JSON (`data/brain.json`), easy to inspect, back up, or version-control.
- **Browser UI:** served locally on `127.0.0.1:8765`; scrollable chat with learning badges.
- **Safety:** fact statements about `I/you/he/she/it/we/they` are not learned as world facts; personal traits go to your profile instead.
- **Tests:** `python -m pytest tests/` (19 tests covering facts, Q&A, corrections, traits, persistence, spelling, and math).

---

## License

MIT. Built by opftnlko-design.
