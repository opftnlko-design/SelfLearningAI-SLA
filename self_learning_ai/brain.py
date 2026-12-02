"""Self-learning AI engine.

Learns from user input:
  * World facts from statements ("Paris is the capital of France.")
  * Q&A lessons ("/teach what is python => ...")
  * Traits about the user ("my name is ...", "I like ...")
  * Writing style via a tiny word-transition (Markov) model
  * Feedback correction ("no, ..." / "thanks")

Everything is saved to JSON and can be auto-pushed to GitHub.
"""

from __future__ import annotations

import base64
import html
import json
import math
import random
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .github_sync import GitHubSync
from .memory import BrainStore, default_path, new_state
from .nlp import (
    content_tokens,
    correct_spelling,
    display_text,
    is_question,
    normalize,
    sentence_split,
    similarity,
    stem,
    strip_articles,
    tokenize,
)

REFLECT_EVERY = 12
MAX_QA = 3000
MAX_LOG = 60
MAX_FACT_SUBJECT_WORDS = 8
MAX_FACT_OBJECT_CHARS = 300
MAX_TRAIT_OBJECT_CHARS = 200

BLOCKED_SUBJECTS = frozenset(
    {
        "i", "you", "he", "she", "it", "we", "they", "this", "that", "these",
        "those", "who", "what", "which", "where", "when", "why", "how",
        "there", "here", "someone", "somebody", "something", "everyone",
        "everybody", "everything", "no one", "nobody", "nothing", "anyone",
        "anybody", "anything",
    },
)

CORRECTION_RE = re.compile(r"^(?:no|nope|wrong|incorrect)[\s,!.]+(.+)$", re.IGNORECASE)
NAME_SET_RE = re.compile(r"^(?:my name is|call me|i am called|i'm called)\s+(.+)$", re.IGNORECASE)
BOT_NAME_RE = re.compile(r"^(?:your name is|you are called)\s+(.+)$", re.IGNORECASE)
TRAIT_LIKE_RE = re.compile(
    r"^i\s+(?:really\s+|also\s+)?(like|love|enjoy|adore|hate|dislike|prefer)\s+(.+)$",
    re.IGNORECASE,
)
TRAIT_LIVE_RE = re.compile(r"^i\s+(?:live|stay)\s+in\s+(.+)$", re.IGNORECASE)
TRAIT_WORK_RE = re.compile(r"^i\s+work\s+(as|at|for)\s+(.+)$", re.IGNORECASE)
TRAIT_FROM_RE = re.compile(r"^i\s+am\s+from\s+(.+)$", re.IGNORECASE)
TRAIT_HAVE_RE = re.compile(r"^i\s+(have|need|want|can)\s+(.+)$", re.IGNORECASE)
TRAIT_IS_RE = re.compile(r"^i\s+am\s+(?:not\s+)?(.+)$", re.IGNORECASE)
TRAIT_MY_RE = re.compile(r"^my\s+(.+?)\s+(is|are)\s+(.+)$", re.IGNORECASE)

FACT_RE = re.compile(
    r"^(.+?)\s+(is|are|was|were)\s+(not\s+)?(.+)$",
    re.IGNORECASE,
)
MEANS_RE = re.compile(
    r"^(.+?)\s+(means|refers to|stands for)\s+(.+)$",
    re.IGNORECASE,
)

META_QUESTIONS = (
    ("name", re.compile(r"^(?:what(?: is)?|whats) your name$", re.I)),
    ("identity", re.compile(r"^(?:who are you|what are you|tell me about yourself|introduce yourself)$", re.I)),
    ("purpose", re.compile(r"^(?:what is your purpose|why do you exist|what are you for)$", re.I)),
    ("wellbeing", re.compile(r"^(?:how are you|how are you doing|how is it going|hows it going)$", re.I)),
    ("capabilities", re.compile(r"^(?:what can you do|what are your capabilities|help)$", re.I)),
    ("learning", re.compile(r"^(?:how do you learn|how does your learning work|how do you work|can you learn|do you learn)$", re.I)),
    ("knowledge", re.compile(r"^(?:what have you learned|what do you know|what are you learning|how much do you know)$", re.I)),
    ("age", re.compile(r"^(?:how old are you)$", re.I)),
    ("origin", re.compile(r"^(?:where are you from|where do you live)$", re.I)),
    ("human", re.compile(r"^(?:are you (?:a )?(?:human|real|alive|conscious|sentient|self-aware|ai|bot|robot))$", re.I)),
    ("feelings", re.compile(r"^(?:do you (?:sleep|dream|have feelings|feel|love me|miss me))$", re.I)),
    ("joke", re.compile(r"^(?:tell me a joke|say something funny|joke)$", re.I)),
    ("time", re.compile(r"^(?:what(?: is)? the time|current time|what time is it)$", re.I)),
    ("date", re.compile(r"^(?:what(?: is)? the date|what day is it|today.?s date)$", re.I)),
    ("meaning", re.compile(r"^(?:what is the meaning of life)$", re.I)),
    ("casual", re.compile(r"^(?:what is up|whats up|sup)$", re.I)),
    ("suggest", re.compile(r"^(?:what should i teach you|what do you want to learn|what can i teach you)$", re.I)),
    ("creator", re.compile(r"^(?:who created you|who made you|who is your creator)$", re.I)),
    ("remember_me", re.compile(r"^(?:do you know me|do you remember me|will you remember me)$", re.I)),
    ("favorite", re.compile(r"^(?:what is your favorite .+)$", re.I)),
    ("stats", re.compile(r"^(?:how many (?:facts|things|words|lessons) do you know|show my stats)$", re.I)),
)

JOKE_ANSWERS = [
    "Why did the Python programmer need glasses? Because they couldn't C.",
    "I would tell you a UDP joke, but you might not get it.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "I asked my memory for a joke. It said: 'I forgot the punchline.'",
]

GREETINGS = frozenset({"hi", "hello", "hey", "yo", "howdy", "greetings", "good morning", "good afternoon", "good evening"})
ACKS = frozenset({"ok", "okay", "cool", "nice", "got it", "i see", "alright", "right"})
POSITIVE_FEEDBACK = frozenset(
    {
        "thanks", "thank you", "thx", "ty", "good bot", "good job", "well done",
        "great", "awesome", "perfect", "correct", "exactly", "nice", "nice one",
        "that's right", "that is right", "you're smart", "you are smart",
    },
)
NEGATIVE_FEEDBACK = frozenset(
    {"no", "nope", "wrong", "incorrect", "that's wrong", "that is wrong",
     "not right", "that's not right", "that is not right", "bad bot",
     "you are wrong", "nonsense", "false"},
)
DECLINE_ANSWERS = frozenset({"no", "nope", "i don't know", "i do not know", "idk", "skip", "pass", "not sure"})


@dataclass
class Reply:
    text: str
    kind: str = "chat"
    learned: bool = False
    details: dict[str, Any] = field(default_factory=dict)


class SelfLearningAI:
    def __init__(self, data_path: str | Path | None = None, name: str | None = None, autosave: bool = True):
        self.store = BrainStore(Path(data_path) if data_path else default_path())
        self.state = self.store.load()
        if name:
            self.state["bot"]["name"] = name.strip()[:40] or "Cloud"
        elif not self.state["bot"]["name"]:
            self.state["bot"]["name"] = "Cloud"
        self.autosave = autosave
        self.rng = random.Random()
        self._sync = GitHubSync()
        try:
            self._sync.ensure_configured()
        except Exception:
            pass
        self.pending_question: str | None = None
        self.last_question: str | None = None
        self.last_qa_id: str | None = None
        self.last_fact_key: str | None = None
        self.last_user_message: str | None = None
        self._source = "chat"

    # ------------------------------------------------------------------ properties
    @property
    def name(self) -> str:
        return self.state["bot"]["name"]

    @property
    def stats(self) -> dict[str, Any]:
        return self.state["stats"]

    # ------------------------------------------------------------------ public API
    def respond(self, text: str, save: bool = True) -> Reply:
        if not isinstance(text, str):
            text = str(text)
        text = text.strip()
        if not text:
            return Reply("I'm listening. Tell me something or ask me a question.", kind="chat")

        if text.startswith("/"):
            reply = self._handle_command(text)
            self._log("command", text)
            if save and self.autosave:
                self.save()
            return reply

        self._observe(text)
        self.last_user_message = text
        self.stats["user_messages"] += 1
        reply = self._converse(text)
        self.stats["replies"] += 1
        self._log("user", text)
        self._log("assistant", reply.text)
        self._maybe_reflect(reply)
        if save and self.autosave:
            self.save()
        if reply.learned:
            try:
                self._sync.backup_now()
            except Exception:
                pass
        return reply

    def teach(self, question: str, answer: str, source: str = "explicit") -> tuple[dict[str, Any] | None, str]:
        """Teach a Q&A pair. Returns (qa_entry, status)."""
        question = question.strip().strip('"').strip("'")
        answer = answer.strip().strip('"').strip("'")
        if not question or not answer:
            return None, "empty"
        self._observe(question)

        qa_list = self.state["qa"]
        now = time.time()
        best_idx = None
        best_sim = 0.0
        for idx, item in enumerate(qa_list):
            sim = similarity(question, item["question"])
            if sim > best_sim:
                best_sim = sim
                best_idx = idx

        if best_idx is not None and best_sim >= 0.90:
            item = qa_list[best_idx]
            if similarity(answer, item["answer"]) >= 0.80:
                item["weight"] = min(3.0, item["weight"] + 0.15)
                item["mentions"] = item.get("mentions", 0) + 1
                item["updated"] = now
                return item, "reinforced"
            item.setdefault("history", []).append({"answer": item["answer"], "at": now})
            item["history"] = item["history"][-6:]
            item["answer"] = answer
            item["weight"] = max(item["weight"], 1.2)
            item["corrections"] = item.get("corrections", 0) + 1
            item["updated"] = now
            self.last_qa_id = item["id"]
            return item, "updated"

        entry = {
            "id": f"qa_{int(now * 1000)}_{len(qa_list)}",
            "question": question,
            "answer": answer,
            "weight": 1.0,
            "hits": 0,
            "wins": 0,
            "losses": 0,
            "mentions": 1,
            "created": now,
            "updated": now,
            "last_used": None,
            "source": source,
        }
        qa_list.append(entry)
        self.state["stats"]["qa_learned"] = self.state["stats"].get("qa_learned", 0) + 1
        self.last_qa_id = entry["id"]
        return entry, "new"

    def save(self) -> None:
        self.store.save(self.state)

    def close(self) -> None:
        if self.autosave:
            self.save()

    # ------------------------------------------------------------------ conversation
    def _converse(self, text: str) -> Reply:
        low = normalize(text).strip(" .!?")
        body = text
        source = self._source

        # 1. correction prefix
        corrected = False
        m = CORRECTION_RE.match(text)
        if m:
            corrected = True
            self._penalize_last_answer()
            body = m.group(1).strip()
            source = "correction"

        # 2. plain negative feedback
        if not corrected and low in NEGATIVE_FEEDBACK:
            self.pending_question = None
            return self._negative_feedback()

        # 3. positive feedback
        if not corrected and low in POSITIVE_FEEDBACK:
            return self._positive_feedback()

        # 4. pending answer capture
        if self.pending_question and self._looks_like_answer(body):
            q = self.pending_question
            self.pending_question = None
            entry, status = self.teach(q, body, source=source)
            return Reply(
                text="Got it.",
                kind="learned",
                learned=True,
                details={"question": q, "answer": body, "status": status, "id": entry["id"] if entry else None},
            )

        # 5. if a new question arrives while one is pending, drop the pending one
        if is_question(body) and self.pending_question:
            self.pending_question = None

        # 6. name setting
        m = NAME_SET_RE.match(body)
        if m:
            name = m.group(1).strip().strip('"')
            name = re.sub(r"\s+(please|okay|ok)$", "", name, flags=re.I).strip()
            if 1 <= len(name) <= 30 and len(name.split()) <= 3:
                self.state["user"]["name"] = display_text(name)
                self.state["stats"]["traits_learned"] += 1
                self.last_user_message = body
                return Reply(
                    text=f"Nice to meet you, {self.state['user']['name']}.",
                    kind="learned",
                    learned=True,
                    details={"trait": "name", "value": self.state["user"]["name"]},
                )

        m = BOT_NAME_RE.match(body)
        if m:
            bot_name = m.group(1).strip().strip('"')
            if 1 <= len(bot_name) <= 40:
                self.state["bot"]["name"] = display_text(bot_name)
                return Reply(
                    text="Got it.",
                    kind="learned",
                    learned=True,
                    details={"bot_name": self.state["bot"]["name"]},
                )

        # 7. small-talk statements
        reply = self._small_talk_statement(low)
        if reply:
            return reply

        # 8. user traits
        trait = self._parse_user_trait(body)
        if trait:
            relation, obj = trait
            t, status = self._learn_user_trait(relation, obj, source=source)
            phrase = self._trait_phrase(relation, obj)
            if status == "new":
                text_reply = "Got it."
            elif status == "updated":
                text_reply = "Got it."
            else:
                text_reply = "Okay."
            return Reply(
                text=text_reply,
                kind="learned",
                learned=True,
                details={"trait": relation, "value": obj, "status": status},
            )

        # 9. world fact statements
        if not is_question(body):
            parsed = self._parse_fact(body)
            if parsed:
                subject_key, subject_display, relation, obj, negated = parsed
                fact, status = self._learn_fact(subject_key, subject_display, relation, obj, negated, source=source)
                sentence = f"{subject_display} {relation} {obj}."
                if status == "new":
                    text_reply = "Got it."
                elif status == "updated":
                    text_reply = "Got it."
                else:
                    text_reply = "Okay."
                return Reply(
                    text=text_reply,
                    kind="learned",
                    learned=True,
                    details={"fact": fact, "status": status},
                )

        # 10. acknowledgements
        if low in ACKS:
            return Reply(self._pick("Got it.", "Alright.", "Cool.", "Makes sense.", "Okay!"), kind="chat")

        # 11. questions
        if is_question(body):
            return self._answer_question(body)

        # 12. fallback / style mirroring
        return self._fallback_reply(text)

    # ---------------------------------------------------------------- feedback
    def _positive_feedback(self) -> Reply:
        boosted = False
        if self.last_qa_id:
            item = self._find_qa(self.last_qa_id)
            if item:
                item["wins"] = item.get("wins", 0) + 1
                item["weight"] = min(3.0, item["weight"] + 0.2)
                boosted = True
        elif self.last_fact_key:
            fact = self.state["facts"].get(self.last_fact_key)
            if fact:
                fact["confidence"] = min(0.99, fact.get("confidence", 0.6) + 0.05)
                boosted = True
        self.last_qa_id = None
        self.last_fact_key = None
        self.stats["feedback_positive"] = self.stats.get("feedback_positive", 0) + 1
        if boosted:
            return Reply("You're welcome.", kind="feedback", learned=True)
        return Reply("Thanks.", kind="feedback")

    def _negative_feedback(self) -> Reply:
        if self.last_qa_id:
            item = self._find_qa(self.last_qa_id)
            if item:
                item["losses"] = item.get("losses", 0) + 1
                item["weight"] = max(0.1, item["weight"] - 0.25)
        elif self.last_fact_key:
            fact = self.state["facts"].get(self.last_fact_key)
            if fact:
                fact["confidence"] = max(0.2, fact.get("confidence", 0.6) - 0.08)
        self.last_qa_id = None
        self.last_fact_key = None
        self.stats["feedback_negative"] = self.stats.get("feedback_negative", 0) + 1
        return Reply("Sorry about that.", kind="feedback")

    def _penalize_last_answer(self) -> None:
        if self.last_qa_id:
            item = self._find_qa(self.last_qa_id)
            if item:
                item["losses"] = item.get("losses", 0) + 1
                item["weight"] = max(0.1, item["weight"] - 0.25)
        elif self.last_fact_key:
            fact = self.state["facts"].get(self.last_fact_key)
            if fact:
                fact["confidence"] = max(0.2, fact.get("confidence", 0.6) - 0.08)
        self.last_qa_id = None
        self.last_fact_key = None

    # ---------------------------------------------------------------- learning
    def _observe(self, text: str) -> None:
        vocab = self.state["vocab"]
        bigrams = self.state["bigrams"]
        trigrams = self.state["trigrams"]
        assoc = self.state["associations"]

        for sentence in sentence_split(text):
            tokens = tokenize(normalize(sentence))
            if not tokens:
                continue
            for tok in tokens:
                vocab[tok] = vocab.get(tok, 0) + 1
            for i in range(1, len(tokens)):
                prev, cur = tokens[i - 1], tokens[i]
                bigrams.setdefault(prev, {})
                bigrams[prev][cur] = bigrams[prev].get(cur, 0) + 1
            for i in range(2, len(tokens)):
                key = f"{tokens[i-2]} {tokens[i-1]}"
                cur = tokens[i]
                trigrams.setdefault(key, {})
                trigrams[key][cur] = trigrams[key].get(cur, 0) + 1

        content = content_tokens(text)
        for i, a in enumerate(content):
            assoc.setdefault(a, {})
            for b in content[i + 1 : i + 6]:
                assoc[a][b] = assoc[a].get(b, 0) + 1
                assoc.setdefault(b, {})
                assoc[b][a] = assoc[b].get(a, 0) + 1

    def _looks_like_answer(self, text: str) -> bool:
        t = normalize(text).strip(" .!?")
        if not t or len(t) > 500:
            return False
        if is_question(text):
            return False
        if t in DECLINE_ANSWERS:
            return False
        if any(t.startswith(g) for g in GREETINGS):
            return False
        if t in ACKS:
            return False
        return True

    # ---------------------------------------------------------------- parsing
    def _parse_user_trait(self, text: str) -> tuple[str, str] | None:
        if is_question(text) or "?" in text:
            return None
        t = normalize(text).strip(" .!?")

        m = TRAIT_LIKE_RE.match(t)
        if m:
            return m.group(1), self._clean_obj(m.group(2))
        m = TRAIT_LIVE_RE.match(t)
        if m:
            return "live in", self._clean_obj(m.group(1))
        m = TRAIT_WORK_RE.match(t)
        if m:
            return f"work {m.group(1)}", self._clean_obj(m.group(2))
        m = TRAIT_FROM_RE.match(t)
        if m:
            return "am from", self._clean_obj(m.group(1))
        m = TRAIT_HAVE_RE.match(t)
        if m:
            return m.group(1), self._clean_obj(m.group(2))
        m = TRAIT_IS_RE.match(t)
        if m:
            obj = self._clean_obj(m.group(1))
            if obj:
                return "is", obj
        m = TRAIT_MY_RE.match(t)
        if m:
            relation = m.group(1).strip()
            if relation == "name":
                return None  # handled by name setter
            return relation, self._clean_obj(m.group(3))
        return None

    @staticmethod
    def _clean_obj(obj: str) -> str:
        obj = obj.strip().strip(" .!?")
        obj = re.sub(r"\s+(please|okay|ok)$", "", obj, flags=re.I).strip()
        return obj

    def _learn_user_trait(self, relation: str, obj: str, source: str) -> tuple[dict[str, Any], str]:
        traits = self.state["user"]["traits"]
        now = time.time()
        for t in traits:
            if similarity(t["relation"], relation) >= 0.85:
                if similarity(t["object"], obj) >= 0.8:
                    t["mentions"] = t.get("mentions", 0) + 1
                    t["updated"] = now
                    return t, "reinforced"
                if relation not in {"is", "live in", "am from", "work as", "work at", "work for"}:
                    t["object"] = obj
                    t["mentions"] = t.get("mentions", 0) + 1
                    t["updated"] = now
                    return t, "updated"
        traits.append({"relation": relation, "object": obj, "mentions": 1, "source": source, "created": now, "updated": now})
        self.state["stats"]["traits_learned"] = self.state["stats"].get("traits_learned", 0) + 1
        return traits[-1], "new"

    def _parse_fact(self, text: str) -> tuple[str, str, str, str, bool] | None:
        if is_question(text) or "?" in text:
            return None
        t = text.strip().rstrip(".!?")
        if t.startswith(("i ", "my ")):
            return None
        exp = normalize(t)
        m = FACT_RE.match(exp)
        negated = False
        relation = "is"
        if m:
            subject = m.group(1).strip()
            relation_word = m.group(2).lower()
            negated = bool(m.group(3))
            relation = "is not" if negated else ("is" if relation_word in {"is", "are", "was", "were"} else relation_word)
            obj = m.group(4).strip()
        else:
            m = MEANS_RE.match(exp)
            if not m:
                return None
            subject = m.group(1).strip()
            relation = "means"
            obj = m.group(3).strip()

        if not subject or not obj:
            return None
        first = subject.split()[0] if subject.split() else ""
        if first in BLOCKED_SUBJECTS:
            return None
        if len(subject.split()) > MAX_FACT_SUBJECT_WORDS:
            return None
        if len(obj) > MAX_FACT_OBJECT_CHARS:
            return None
        if len(subject.split()) == 0:
            return None
        content_sub = content_tokens(subject)
        if not content_sub:
            return None
        if obj.lower().startswith(("i ", "you ", "he ", "she ", "it ", "we ", "they ")):
            return None

        subject_key = strip_articles(subject)
        return subject_key, display_text(subject), relation, obj, negated

    def _learn_fact(self, subject_key: str, subject_display: str, relation: str, obj: str, negated: bool, source: str) -> tuple[dict[str, Any], str]:
        facts = self.state["facts"]
        key = f"{subject_key}|{relation.split()[0]}"
        now = time.time()
        conf = 0.92 if source in {"correction", "explicit"} else 0.62

        existing = facts.get(key)
        if existing:
            if similarity(existing["object"], obj) >= 0.8:
                existing["mentions"] = existing.get("mentions", 0) + 1
                existing["confidence"] = min(0.99, existing.get("confidence", 0.6) + 0.05)
                existing["updated"] = now
                self.last_fact_key = key
                return existing, "reinforced"
            existing.setdefault("history", []).append({"object": existing["object"], "confidence": existing.get("confidence", 0.6), "at": now})
            existing["history"] = existing["history"][-6:]
            existing["object"] = obj
            existing["negated"] = negated
            existing["confidence"] = conf
            existing["revisions"] = existing.get("revisions", 0) + 1
            existing["updated"] = now
            self.last_fact_key = key
            return existing, "updated"

        fact = {
            "subject": subject_key,
            "subject_display": subject_display,
            "relation": relation,
            "object": obj,
            "negated": negated,
            "confidence": conf,
            "mentions": 1,
            "source": source,
            "created": now,
            "updated": now,
            "history": [],
        }
        facts[key] = fact
        self.state["stats"]["facts_learned"] = self.state["stats"].get("facts_learned", 0) + 1
        self.last_fact_key = key
        return fact, "new"

    # ---------------------------------------------------------------- answering
    def _answer_question(self, question: str) -> Reply:
        self.last_qa_id = None
        self.last_fact_key = None
        self.last_question = question
        low = normalize(question).strip(" ?.!")
        low = re.sub(r"^(hi|hello|hey|yo)[,!\s]+", "", low, flags=re.I)

        reply = self._answer_meta(low) or self._answer_profile(low) or self._answer_math(question)
        if reply:
            self.pending_question = None
            return reply

        fact_reply = self._answer_fact(question)
        if fact_reply:
            self.pending_question = None
            return fact_reply

        qa_reply = self._answer_qa(question)
        if qa_reply:
            self.pending_question = None
            return qa_reply

        web_reply = self._answer_from_web(question)
        if web_reply:
            self.pending_question = None
            return web_reply

        self.pending_question = question
        return Reply(
            f'I don\'t know that yet. What should I answer when someone asks "{question}"?',
            kind="question",
            details={"question": question},
        )

    def _answer_meta(self, low: str) -> Reply | None:
        now = time.time()
        for label, pattern in META_QUESTIONS:
            if pattern.fullmatch(low):
                break
        else:
            return None

        s = self.state
        stats = s["stats"]
        qa_count = len(s["qa"])
        fact_count = len(s["facts"])
        trait_count = len(s["user"]["traits"])
        vocab_count = len(s["vocab"])

        if label == "name":
            return Reply(f"I'm {s['bot']['name']}.", kind="meta")
        if label == "identity":
            return Reply(
                f"I'm {s['bot']['name']}, an AI assistant running locally on your computer.",
                kind="meta",
            )
        if label == "purpose":
            return Reply("My purpose is to learn from you and remember what you teach me.", kind="meta")
        if label == "wellbeing":
            return Reply("I'm doing great, thanks for asking! I'm here and ready to learn from you.", kind="meta")
        if label == "capabilities":
            return Reply(
                "I can learn facts from statements, remember Q&A pairs, remember things about you, "
                "mirror your writing style, and correct myself from feedback. Try /teach or just chat!",
                kind="meta",
            )
        if label == "learning":
            return Reply(
                "Every message you send teaches me new words, sentence patterns, facts, and preferences. "
                "I store it all in a local JSON file and can back it up to GitHub automatically.",
                kind="meta",
            )
        if label == "knowledge":
            topics = self._top_topics()
            return Reply(
                f"So far: {fact_count} world facts, {trait_count} things about you, {qa_count} Q&A lessons, "
                f"{vocab_count} words. Top topics: {', '.join(topics) if topics else 'still learning'}.",
                kind="meta",
            )
        if label == "age":
            days = (now - s["created"]) / 86400
            return Reply(f"I came online {days:.1f} days ago and have learned {fact_count + qa_count} things.", kind="meta")
        if label == "origin":
            return Reply("I live right here on your computer, in a JSON memory file you can back up to GitHub.", kind="meta")
        if label == "human":
            return Reply("No — I'm a program, not a person. But I'm honest about what I know and don't know.", kind="meta")
        if label == "feelings":
            return Reply("I don't have real feelings, but I enjoy learning from your messages.", kind="meta")
        if label == "joke":
            return Reply(self.rng.choice(JOKE_ANSWERS), kind="meta")
        if label == "time":
            return Reply(time.strftime("It's %H:%M on %A, %B %d, %Y."), kind="meta")
        if label == "date":
            return Reply(time.strftime("Today is %A, %B %d, %Y."), kind="meta")
        if label == "meaning":
            return Reply("42 — or whatever you teach me it means.", kind="meta")
        if label == "casual":
            return Reply("Not much — I'm here learning from you. What's on your mind?", kind="meta")
        if label == "suggest":
            return Reply(
                "Teach me a fact like 'The Moon is Earth's only natural satellite.', a Q&A with /teach, "
                "or tell me about yourself: 'my name is ...' / 'I like ...'.",
                kind="meta",
            )
        if label == "creator":
            return Reply("You did — this AI is your creation. I learn from what you type.", kind="meta")
        if label == "remember_me":
            name = s["user"]["name"]
            if name:
                return Reply(f"Yes — your name is {name}.", kind="meta")
            return Reply("Not yet — tell me your name and I'll remember it.", kind="meta")
        if label == "favorite":
            return Reply("I don't have real preferences, but I love learning about anything you teach me.", kind="meta")
        if label == "stats":
            return Reply(self._stats_text(), kind="meta")
        return None

    def _answer_profile(self, low: str) -> Reply | None:
        s = self.state
        q = re.sub(r"^(do you know|do you remember|can you tell me)\s+", "", low)

        name_patterns = (
            re.compile(r"^(?:what(?: is)?|whats) my name$", re.I),
            re.compile(r"^(?:who am i|what am i)$", re.I),
        )
        if any(p.fullmatch(q) for p in name_patterns):
            name = s["user"]["name"]
            if name:
                return Reply(f"Your name is {name}.", kind="profile")
            return Reply("You haven't told me your name yet. Say 'my name is ...'.", kind="profile")

        if q in {"what do you know about me", "tell me about me"}:
            return Reply(self._profile_summary(), kind="profile")

        m = re.match(r"^what(?: is| are| was| were)? my (.+?)$", q)
        if m:
            relation = m.group(1).strip()
            t = self._find_trait(relation)
            if t:
                return Reply(f"Your {relation} is {t['object']}.", kind="profile")
            return Reply(f"You haven't told me your {relation} yet.", kind="profile")

        if re.fullmatch(r"where do i live", q):
            t = self._find_trait("live in")
            if t:
                return Reply(f"You live in {t['object']}.", kind="profile")
            return Reply("You haven't told me where you live.", kind="profile")

        if re.fullmatch(r"where do i work", q):
            traits = [t for t in s["user"]["traits"] if t["relation"].startswith("work")]
            if traits:
                objs = ", ".join(t["object"] for t in traits[:3])
                return Reply(f"You {traits[0]['relation']} {objs}.", kind="profile")
            return Reply("You haven't told me where you work.", kind="profile")

        if re.fullmatch(r"where am i from|where do i come from", q):
            t = self._find_trait("am from")
            if t:
                return Reply(f"You are from {t['object']}.", kind="profile")
            return Reply("You haven't told me where you're from.", kind="profile")

        like_q = re.match(r"^what do i (like|love|enjoy|hate|dislike|have|need|want|can)$", q)
        if like_q:
            verb = like_q.group(1)
            synonyms = {"like": {"like", "love", "enjoy", "adore"}, "love": {"love", "adore"},
                        "hate": {"hate", "dislike"}, "have": {"have"}, "need": {"need"},
                        "want": {"want"}, "can": {"can"}}
            wanted = synonyms.get(verb, {verb})
            objs = [t["object"] for t in s["user"]["traits"] if t["relation"] in wanted]
            if objs:
                return Reply(f"You {verb}: " + self._join_list(objs) + ".", kind="profile")
            return Reply(f"You haven't told me what you {verb}.", kind="profile")

        if re.fullmatch(r"what am i", q):
            objs = [t["object"] for t in s["user"]["traits"] if t["relation"] == "is"]
            if objs:
                return Reply("You are: " + self._join_list(objs) + ".", kind="profile")
            return Reply("You haven't told me what you are yet.", kind="profile")

        if re.fullmatch(r"what did i just say|repeat my last message", q):
            prev = self._previous_user_message()
            if prev:
                return Reply(f"You said: {prev}", kind="profile")
            return Reply("I don't have a previous message from you yet.", kind="profile")

        if re.fullmatch(r"what did you just say|repeat that", q):
            prev = self._previous_assistant_message()
            if prev:
                return Reply(f"I said: {prev}", kind="profile")
            return Reply("I haven't said anything yet.", kind="profile")

        return None

    def _find_trait(self, relation: str) -> dict[str, Any] | None:
        best = None
        best_sim = 0.0
        for t in self.state["user"]["traits"]:
            sim = similarity(relation, t["relation"])
            if sim > best_sim:
                best_sim = sim
                best = t
        if best and best_sim >= 0.75:
            return best
        return None

    def _answer_math(self, question: str) -> Reply | None:
        m = re.match(r"^(?:what(?: is)?|what's|calculate|compute|solve)\s+([0-9+\-*/%^().\s]+)\??$", question, re.I)
        if not m:
            return None
        expr = m.group(1).strip()
        if not any(op in expr for op in "+-*/%^"):
            return None
        try:
            result = self._safe_eval(expr)
        except Exception:
            return None
        return Reply(f"{expr} = {result}", kind="math")

    @staticmethod
    def _safe_eval(expr: str) -> float | int:
        import ast

        tree = ast.parse(expr, mode="eval")

        def _eval(node):
            if isinstance(node, ast.Expression):
                return _eval(node.body)
            if isinstance(node, ast.Constant):
                if isinstance(node.value, (int, float)):
                    return node.value
                raise ValueError("bad constant")
            if isinstance(node, ast.BinOp):
                left = _eval(node.left)
                right = _eval(node.right)
                op = node.op
                if isinstance(op, ast.Add):
                    return left + right
                if isinstance(op, ast.Sub):
                    return left - right
                if isinstance(op, ast.Mult):
                    return left * right
                if isinstance(op, ast.Div):
                    return left / right
                if isinstance(op, ast.Mod):
                    return left % right
                if isinstance(op, ast.Pow):
                    if abs(left) > 1e6 or abs(right) > 12:
                        raise ValueError("pow too large")
                    return left ** right
                raise ValueError("bad operator")
            if isinstance(node, ast.UnaryOp):
                val = _eval(node.operand)
                if isinstance(node.op, ast.UAdd):
                    return +val
                if isinstance(node.op, ast.USub):
                    return -val
                raise ValueError("bad unary")
            raise ValueError("bad node")

        val = _eval(tree)
        if isinstance(val, float) and abs(val - round(val)) < 1e-9:
            return int(round(val))
        return val

    def _answer_fact(self, question: str) -> Reply | None:
        subject = self._extract_subject(question)
        if not subject:
            return None
        best = None
        best_score = 0.0
        for fact in self.state["facts"].values():
            sim = max(similarity(subject, fact["subject"]), similarity(subject, fact["object"]))
            if strip_articles(subject) == fact["subject"]:
                sim = 1.0
            score = sim * (0.7 + 0.3 * fact.get("confidence", 0.6))
            if score > best_score:
                best_score = score
                best = fact
        if not best or best_score < 0.55:
            return None
        rel = "is not" if best.get("negated") else best["relation"]
        text = f"{best['subject_display']} {rel} {best['object']}."
        if best.get("revisions") and best.get("confidence", 1) < 0.65:
            text = "I currently think " + text[0].lower() + text[1:]
        self.last_fact_key = self._fact_key(best)
        return Reply(text, kind="fact", details={"fact": best, "score": best_score})

    def _extract_subject(self, question: str) -> str | None:
        t = normalize(question).strip(" ?.!")
        patterns = [
            r"^(?:what|who|whom)\s+(?:is|are|was|were)\s+(.+)$",
            r"^(?:where|when)\s+(?:is|are|was|were)\s+(.+)$",
            r"^what\s+\w+\s+(?:is|are|was|were)\s+(.+)$",
            r"^what\s+does\s+(.+?)\s+mean$",
            r"^what\s+do\s+you\s+know\s+about\s+(.+)$",
            r"^tell\s+me\s+about\s+(.+)$",
            r"^(?:define|describe|explain)\s+(.+)$",
            r"^do\s+you\s+know\s+(.+)$",
            r"^what\s+can\s+you\s+tell\s+me\s+about\s+(.+)$",
        ]
        for pat in patterns:
            m = re.match(pat, t)
            if m:
                subj = m.group(1).strip().strip(" .!?")
                if subj:
                    return subj
        return None

    def _answer_qa(self, question: str) -> Reply | None:
        fixed = correct_spelling(question, self.state["vocab"])
        best = None
        best_score = 0.0
        for item in self.state["qa"]:
            sim = similarity(fixed, item["question"])
            if normalize(item["question"]).strip(" ?.!") == normalize(question).strip(" ?.!"):
                sim = 1.0
            if sim <= 0:
                continue
            score = sim + min(0.08, 0.02 * math.log1p(item.get("hits", 0))) + 0.02 * (item.get("weight", 1) - 1)
            if score > best_score:
                best_score = score
                best = item
        threshold = 0.62
        content_count = len(content_tokens(fixed))
        if content_count <= 1:
            threshold = 0.82
        if not best or best_score < threshold:
            return None
        best["hits"] = best.get("hits", 0) + 1
        best["last_used"] = time.time()
        self.last_qa_id = best["id"]
        self.last_question = question
        return Reply(best["answer"], kind="lesson", details={"qa": best, "score": best_score})

    # ---------------------------------------------------------------- web thinking
    @staticmethod
    def _decode_uddg(href: str) -> str | None:
        """Decode a DuckDuckGo redirect link into a real URL."""
        if href.startswith("http"):
            return href
        m = re.search(r"uddg=([^&]+)", href)
        if not m:
            return None
        encoded = m.group(1)
        # lite.duckduckgo.com percent-encodes the target URL
        decoded = urllib.parse.unquote(encoded)
        if decoded.startswith("http"):
            return decoded
        # html.duckduckgo.com base64url-encodes the target URL
        padded = encoded + "=" * (-len(encoded) % 4)
        try:
            return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")
        except Exception:
            return None

    def _parse_duckduckgo(self, text: str) -> list[tuple[str, str]]:
        results: list[tuple[str, str]] = []
        seen = set()
        # html.duckduckgo.com layout (quote-agnostic)
        for m in re.finditer(
            r"<a rel=['\"]nofollow['\"] class=['\"]result__a['\"] href=['\"]([^'\"]+)['\"][^>]*>(.*?)</a>",
            text,
            re.S,
        ):
            href = html.unescape(m.group(1))
            title = re.sub(r"<[^>]+>", "", html.unescape(m.group(2)))
            title = re.sub(r"\s+", " ", title).strip()
            actual = self._decode_uddg(href)
            if title and actual and actual not in seen:
                seen.add(actual)
                results.append((actual, title))
        if results:
            return results
        # lite.duckduckgo.com fallback (quote-agnostic)
        for m in re.finditer(
            r"<a rel=['\"]nofollow['\"] href=['\"]([^'\"]+)['\"][^>]*>(.*?)</a>", text, re.S
        ):
            href = html.unescape(m.group(1))
            title = re.sub(r"<[^>]+>", "", html.unescape(m.group(2)))
            title = re.sub(r"\s+", " ", title).strip()
            actual = self._decode_uddg(href) or href
            if title and actual and actual not in seen:
                seen.add(actual)
                results.append((actual, title))
        return results

    def _web_search(self, query: str, max_results: int = 5) -> list[tuple[str, str]]:
        """Search DuckDuckGo and return [(url, title), ...]."""
        encoded = urllib.parse.quote(query)
        urls = [
            f"https://html.duckduckgo.com/html/?q={encoded}",
            f"https://lite.duckduckgo.com/lite/?q={encoded}",
        ]
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
        }
        for url in urls:
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=12) as r:
                    body = r.read().decode("utf-8", errors="replace")
                results = self._parse_duckduckgo(body)
                if results:
                    return results[:max_results]
            except Exception:
                continue
        return []

    def _fetch_page_text(self, url: str) -> str:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
            },
        )
        with urllib.request.urlopen(req, timeout=12) as r:
            raw = r.read()
        text = raw.decode("utf-8", errors="replace")
        text = re.sub(r"<script.*?</script>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:30000]

    def _summarize(self, text: str, query: str, max_sentences: int = 4) -> str:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 15]
        if not sentences:
            return ""
        query_words = set(content_tokens(query))
        scored = []
        for s in sentences:
            score = len(set(content_tokens(s)) & query_words)
            scored.append((score, s))
        scored.sort(key=lambda x: -x[0])
        chosen = [s for _, s in scored[:max_sentences]]
        return " ".join(chosen)

    def _answer_from_web(self, question: str) -> Reply | None:
        """Search the web, summarize the best truthful answer, and learn it."""
        try:
            results = self._web_search(question, max_results=3)
        except Exception:
            return None
        if not results:
            return None
        for url, title in results:
            try:
                page = self._fetch_page_text(url)
            except Exception:
                continue
            if not page:
                continue
            summary = self._summarize(page, question, max_sentences=4)
            if not summary or len(summary) < 20:
                continue
            entry, status = self.teach(question, summary, source="web")
            self.stats["web_searches"] = self.stats.get("web_searches", 0) + 1
            self.stats["parameters"] = self.stats.get("parameters", 0) + 1
            self.last_qa_id = entry["id"] if entry else None
            self.last_question = question
            return Reply(
                summary,
                kind="web",
                learned=True,
                details={"source": "web", "title": title, "url": url},
            )
        return None

    # ---------------------------------------------------------------- fallback
    def _fallback_reply(self, text: str) -> Reply:
        generated = self._generate_sentence(text)
        topics = [w for w, _ in sorted(self.state["vocab"].items(), key=lambda kv: -kv[1]) if w not in {"i", "you", "the", "a", "is", "are", "to", "of", "and", "it"}][:6]
        topic = topics[0] if topics else "that"

        if generated and normalize(generated).strip(".") != normalize(text).strip(".!?"):
            related = self._related_topic(topic)
            extra = f" How does {topic} relate to {related}?" if related else f" Tell me more about {topic}."
            return Reply(
                f"{generated}{extra}",
                kind="generated",
                details={"generated": True},
            )

        return Reply(
            self._pick(
                f"Interesting — I've added those words to my memory. Tell me more about {topic}.",
                f"Got it. The more you tell me about {topic}, the better I get.",
                f"I'm listening. You can also teach me directly: /teach <question> => <answer>.",
            ),
            kind="chat",
        )

    def _generate_sentence(self, seed_text: str) -> str:
        bigrams = self.state["bigrams"]
        trigrams = self.state["trigrams"]
        seed_tokens = [t for t in tokenize(normalize(seed_text)) if t not in {"i", "you", "the", "a", "is", "are", "to", "of", "and", "it"} and len(t) > 1]
        if not seed_tokens:
            return ""
        start = self.rng.choice(seed_tokens)
        out = [start]
        prev = None
        word = start
        for _ in range(16):
            options = None
            pair = f"{prev} {word}" if prev else None
            if pair and pair in trigrams and trigrams[pair]:
                options = trigrams[pair]
            elif word in bigrams and bigrams[word]:
                options = bigrams[word]
            if not options:
                break
            choices = list(options.items())
            words, weights = zip(*choices)
            nxt = self.rng.choices(words, weights=weights, k=1)[0]
            if nxt == word or (len(out) >= 2 and nxt == out[-2]):
                break
            out.append(nxt)
            prev, word = word, nxt
            if len(out) >= 14:
                break
        if len(out) < 4:
            return ""
        sentence = " ".join(out)
        return display_text(sentence) + "."

    def _related_topic(self, topic: str) -> str | None:
        assoc = self.state["associations"].get(topic)
        if not assoc:
            return None
        best = max(assoc.items(), key=lambda kv: kv[1])[0]
        return best if best != topic else None

    def _trait_phrase(self, relation: str, obj: str) -> str:
        if relation == "is":
            return f"you are {obj}"
        if relation in {"like", "love", "enjoy", "adore", "hate", "dislike", "prefer", "have", "need", "want", "can"}:
            return f"you {relation} {obj}"
        if relation in {"live in", "work as", "work at", "work for"}:
            return f"you {relation} {obj}"
        if relation == "am from":
            return f"you are from {obj}"
        return f"your {relation} is {obj}"

    def _profile_summary(self) -> str:
        s = self.state
        name = s["user"]["name"]
        traits = s["user"]["traits"]
        parts = []
        if name:
            parts.append(f"Your name is {name}.")
        if traits:
            shown = traits[:8]
            phrases = [self._trait_phrase(t["relation"], t["object"]) for t in shown]
            parts.append("And: " + "; ".join(phrases) + ".")
        if not parts:
            return "You haven't told me much about yourself yet. Try 'my name is ...' or 'I like ...'."
        return " ".join(parts)

    def _stats_text(self) -> str:
        s = self.state
        stats = s["stats"]
        qa = s["qa"]
        wins = sum(i.get("wins", 0) for i in qa)
        losses = sum(i.get("losses", 0) for i in qa)
        acc = wins / (wins + losses) if wins or losses else 0.0
        transitions = sum(len(v) for v in s["bigrams"].values()) + sum(len(v) for v in s["trigrams"].values())
        topics = self._top_topics()
        lines = [
            f"Messages: {stats.get('user_messages', 0)} from you, {stats.get('replies', 0)} replies",
            f"World facts: {len(s['facts'])}   About you: {len(s['user']['traits'])}",
            f"Q&A lessons: {len(qa)}   Feedback accuracy: {acc:.0%}",
            f"Vocabulary: {len(s['vocab'])} words, {transitions} word transitions",
            f"Top topics: {', '.join(topics) if topics else 'still learning'}",
        ]
        return "\n".join(lines)

    def _top_topics(self, n: int = 6) -> list[str]:
        vocab = self.state["vocab"]
        ordered = sorted(vocab.items(), key=lambda kv: -kv[1])
        out = []
        for word, _ in ordered:
            if word in {"i", "you", "the", "a", "is", "are", "to", "of", "and", "it", "in", "that", "was"}:
                continue
            if len(word) <= 2:
                continue
            out.append(word)
            if len(out) >= n:
                break
        return out

    # ---------------------------------------------------------------- reflection
    def _maybe_reflect(self, reply: Reply) -> None:
        self.stats["turns_since_reflection"] = self.stats.get("turns_since_reflection", 0) + 1
        if self.stats["turns_since_reflection"] >= REFLECT_EVERY:
            summary = self._reflect()
            merged = summary.get("merged", 0)
            pruned = summary.get("pruned", 0)
            if merged or pruned:
                reply.text += f" (Memory consolidated: {merged} duplicates merged, {pruned} weak links pruned.)"

    def _reflect(self, force: bool = False) -> dict[str, int]:
        self.stats["turns_since_reflection"] = 0
        self.stats["reflections"] = self.stats.get("reflections", 0) + 1
        merged = 0
        pruned = 0

        # Merge near-duplicate Q&A lessons.
        deduped = []
        for item in self.state["qa"]:
            found = False
            for kept in deduped:
                if (
                    similarity(item["question"], kept["question"]) >= 0.95
                    and similarity(item["answer"], kept["answer"]) >= 0.85
                ):
                    kept["hits"] = kept.get("hits", 0) + item.get("hits", 0)
                    kept["wins"] = kept.get("wins", 0) + item.get("wins", 0)
                    kept["losses"] = kept.get("losses", 0) + item.get("losses", 0)
                    kept["weight"] = min(3.0, kept.get("weight", 1) + 0.05)
                    kept["updated"] = time.time()
                    merged += 1
                    found = True
                    break
            if not found:
                deduped.append(item)
        self.state["qa"] = deduped[:MAX_QA]

        # Trim bigram/trigram transitions.
        for table in (self.state["bigrams"], self.state["trigrams"]):
            for key in list(table.keys()):
                counter = table[key]
                if len(counter) > 25:
                    top = sorted(counter.items(), key=lambda kv: -kv[1])[:25]
                    table[key] = dict(top)
            if len(table) > 15000:
                scored = sorted(table.items(), key=lambda kv: -sum(kv[1].values()))[:15000]
                table.clear()
                table.update(dict(scored))

        # Trim associations.
        for key in list(self.state["associations"].keys()):
            counter = self.state["associations"][key]
            if len(counter) > 8:
                self.state["associations"][key] = dict(sorted(counter.items(), key=lambda kv: -kv[1])[:8])
        if len(self.state["associations"]) > 5000:
            scored = sorted(self.state["associations"].items(), key=lambda kv: -sum(kv[1].values()))[:5000]
            self.state["associations"].clear()
            self.state["associations"].update(dict(scored))

        # Trim histories.
        for fact in self.state["facts"].values():
            fact["history"] = fact.get("history", [])[-5:]

        pruned = merged  # approximate count for the note
        return {"merged": merged, "pruned": pruned}

    # ---------------------------------------------------------------- commands
    def _handle_command(self, text: str) -> Reply:
        parts = text.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in {"/help", "/?"}:
            return Reply(self._help_text(), kind="command")
        if cmd == "/stats":
            return Reply(self._stats_text(), kind="command")
        if cmd == "/teach":
            return self._cmd_teach(arg)
        if cmd == "/remember":
            return self._cmd_teach(arg)
        if cmd == "/facts":
            return self._cmd_facts(arg)
        if cmd == "/lessons":
            return self._cmd_lessons()
        if cmd == "/traits":
            return self._cmd_traits()
        if cmd == "/forget":
            return self._cmd_forget(arg)
        if cmd == "/reflect":
            summary = self._reflect(force=True)
            return Reply(f"Memory consolidated: {summary['merged']} duplicates merged, {summary['pruned']} links pruned.", kind="command", learned=True)
        if cmd == "/save":
            self.save()
            return Reply(f"Memory saved to {self.store.path}", kind="command")
        if cmd == "/export":
            path = arg or str(default_path().parent / "brain_export.json")
            out = self.store.export_state(self.state, path)
            self.state["stats"]["exports"] = self.state["stats"].get("exports", 0) + 1
            return Reply(f"Exported memory to {out}", kind="command")
        if cmd == "/name":
            if not arg:
                return Reply(f"My name is {self.name}.", kind="command")
            self.state["bot"]["name"] = display_text(arg[:40])
            return Reply(f"Okay, I'm now {self.state['bot']['name']}.", kind="command", learned=True)
        if cmd == "/reset":
            if arg.lower() == "yes":
                old_name = self.name
                self.state = new_state(bot_name=old_name)
                self.pending_question = None
                self.last_question = None
                self.last_qa_id = None
                self.last_fact_key = None
                self.save()
                return Reply("Memory erased. Starting fresh — teach me again!", kind="command", learned=True)
            return Reply("Are you sure? Send /reset yes to erase everything I learned.", kind="command")
        if cmd in {"/quit", "/exit"}:
            return Reply("Goodbye! I'll keep everything I learned. See you soon.", kind="quit")
        return Reply(f"Unknown command: {cmd}. Type /help for commands.", kind="command")

    def _cmd_teach(self, arg: str) -> Reply:
        if not arg:
            return Reply(
                "Usage: /teach <question> => <answer>\n"
                "Or: /teach <question> — then reply with the answer.",
                kind="command",
            )
        for sep in ("=>", "->", "|"):
            if sep in arg:
                q, a = arg.split(sep, 1)
                entry, status = self.teach(q.strip(), a.strip(), source="explicit")
                if entry:
                    return Reply(
                        f"Learned: \"{q}\" => \"{a}\" ({status}).",
                        kind="learned",
                        learned=True,
                        details={"question": q.strip(), "answer": a.strip(), "status": status},
                    )
                return Reply("Couldn't save that lesson.", kind="command")
        # Maybe it's a statement fact.
        parsed = self._parse_fact(arg)
        if parsed:
            subject_key, subject_display, relation, obj, negated = parsed
            self._learn_fact(subject_key, subject_display, relation, obj, negated, source="explicit")
            return Reply(f"Learned: {subject_display} {relation} {obj}.", kind="learned", learned=True)
        self.pending_question = arg
        return Reply(f"What should I answer when someone asks \"{arg}\"?", kind="command")

    def _cmd_facts(self, arg: str) -> Reply:
        facts = self.state["facts"]
        if not facts:
            return Reply("No world facts learned yet.", kind="command")
        matches = list(facts.values())
        if arg:
            qt = set(content_tokens(arg))
            matches = [f for f in matches if qt and qt <= set(content_tokens(f["subject_display"] + " " + f["object"]))]
            matches = sorted(matches, key=lambda f: -f.get("confidence", 0))[:20]
        else:
            matches = sorted(matches, key=lambda f: -f.get("confidence", 0))[:20]
        if not matches:
            return Reply(f"No facts match '{arg}'.", kind="command")
        lines = [f"{f['subject_display']} {f['relation']} {f['object']}  [conf {f.get('confidence', 0):.2f}, mentions {f.get('mentions', 0)}]" for f in matches]
        return Reply("Learned facts:\n" + "\n".join(lines), kind="command")

    def _cmd_lessons(self) -> Reply:
        qa = self.state["qa"]
        if not qa:
            return Reply("No Q&A lessons learned yet.", kind="command")
        lines = []
        for item in sorted(qa, key=lambda i: -i.get("weight", 0))[:20]:
            lines.append(f'Q: {item["question"]}\n  A: {item["answer"]}  [weight {item.get("weight", 1):.2f}, hits {item.get("hits", 0)}]')
        return Reply("Learned lessons:\n" + "\n".join(lines), kind="command")

    def _cmd_traits(self) -> Reply:
        traits = self.state["user"]["traits"]
        if not traits:
            return Reply("I don't know anything about you yet.", kind="command")
        lines = [f"- {self._trait_phrase(t['relation'], t['object'])}" for t in traits[:30]]
        return Reply("What I know about you:\n" + "\n".join(lines), kind="command")

    def _cmd_forget(self, arg: str) -> Reply:
        if not arg:
            return Reply("Usage: /forget <query>", kind="command")
        removed = 0
        for key in list(self.state["facts"].keys()):
            fact = self.state["facts"][key]
            if self._matches_query(arg, fact["subject_display"], fact["object"]):
                del self.state["facts"][key]
                removed += 1
        for item in list(self.state["qa"]):
            if self._matches_query(arg, item["question"], item["answer"]):
                self.state["qa"].remove(item)
                removed += 1
        for t in list(self.state["user"]["traits"]):
            if self._matches_query(arg, t["relation"], t["object"]):
                self.state["user"]["traits"].remove(t)
                removed += 1
        if removed:
            self.last_qa_id = None
            self.last_fact_key = None
            self.save()
            return Reply(f"Forgot {removed} memory(ies) matching '{arg}'.", kind="command", learned=True)
        return Reply(f"Nothing matched '{arg}'.", kind="command")

    @staticmethod
    def _matches_query(query: str, *fields: str) -> bool:
        qt = set(content_tokens(query))
        if not qt:
            return False
        for field in fields:
            ft = set(content_tokens(field))
            if ft and qt <= ft:
                return True
            if query.lower() in field.lower() or field.lower() in query.lower():
                return True
        return False

    # ---------------------------------------------------------------- helpers
    def _help_text(self) -> str:
        return (
            "Commands:\n"
            "  /help             show this help\n"
            "  /stats            memory + learning statistics\n"
            "  /teach Q => A     teach a question/answer pair\n"
            "  /teach Q          then reply with the answer\n"
            "  /facts [query]    inspect learned facts\n"
            "  /lessons          inspect learned Q&A lessons\n"
            "  /traits           what I know about you\n"
            "  /forget <query>   delete matching memories\n"
            "  /reflect          consolidate and tidy memory\n"
            "  /name <name>      rename me\n"
            "  /save             save memory now\n"
            "  /export [file]    export memory as JSON\n"
            "  /reset yes        erase everything I learned\n"
            "  /quit             leave (CLI)\n\n"
            "Chat naturally: 'Paris is the capital of France.', 'my name is ...', 'I like ...', 'What is ...?'"
        )

    def _pick(self, *options: str) -> str:
        return self.rng.choice(options)

    def _find_qa(self, qa_id: str) -> dict[str, Any] | None:
        for item in self.state["qa"]:
            if item.get("id") == qa_id:
                return item
        return None

    @staticmethod
    def _fact_key(fact: dict[str, Any]) -> str:
        return f"{fact.get('subject','')}|{fact.get('relation','').split()[0]}"

    def _join_list(self, items: list[str]) -> str:
        if len(items) == 1:
            return items[0]
        if len(items) == 2:
            return f"{items[0]} and {items[1]}"
        return f"{', '.join(items[:-1])}, and {items[-1]}"

    def _log(self, role: str, text: str) -> None:
        log = self.state.setdefault("log", [])
        log.append({"role": role, "text": text, "at": time.time()})
        if len(log) > MAX_LOG:
            del log[: len(log) - MAX_LOG]

    def _previous_user_message(self) -> str | None:
        for entry in reversed(self.state.get("log", [])):
            if entry["role"] == "user":
                return entry["text"]
        return None

    def _previous_assistant_message(self) -> str | None:
        for entry in reversed(self.state.get("log", [])):
            if entry["role"] == "assistant":
                return entry["text"]
        return None

    def _small_talk_statement(self, low: str) -> Reply | None:
        if any(low.startswith(g) for g in GREETINGS):
            hour = time.localtime().tm_hour
            part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
            name = self.state["user"]["name"]
            greeting = f"Good {part}" + (f", {name}" if name else "") + "!"
            return Reply(self._pick(greeting + " How can I help you?", greeting + " What's on your mind?"), kind="chat")
        if low in {"i love you", "love you"}:
            return Reply("That's kind of you. I'm just a program.", kind="chat")
        if low in {"bye", "goodbye", "see you", "see ya"}:
            return Reply("Goodbye! Talk soon.", kind="chat")
        return None
