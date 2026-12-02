"""Lightweight NLP helpers — no third-party dependencies."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, Tuple

WORD_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?", re.IGNORECASE)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|(?<=[.!?])$")
QUESTION_STARTERS = frozenset(
    {
        "what", "who", "whom", "whose", "where", "when", "why", "how", "which",
        "is", "are", "was", "were", "do", "does", "did", "can", "could", "will",
        "would", "should", "shall", "may", "might", "have", "has", "had", "am",
    },
)
QUESTION_VERBS = frozenset({"tell", "explain", "define", "describe", "list", "show"})
AUXILIARY_STARTS = frozenset({"can", "could", "will", "would", "should", "do", "does", "did", "is", "are", "was", "were", "has", "have", "had"})
QUESTION_PRONOUNS = frozenset({"i", "you", "he", "she", "it", "we", "they", "this", "that", "what", "who", "which", "where", "when", "why", "how"})

_CONTRACTIONS = [
    (r"\bi'm\b", "i am"),
    (r"\bi'll\b", "i will"),
    (r"\bi've\b", "i have"),
    (r"\bi'd\b", "i would"),
    (r"\byou're\b", "you are"),
    (r"\byou'll\b", "you will"),
    (r"\byou've\b", "you have"),
    (r"\byou'd\b", "you would"),
    (r"\bwe're\b", "we are"),
    (r"\bwe'll\b", "we will"),
    (r"\bwe've\b", "we have"),
    (r"\bwe'd\b", "we would"),
    (r"\bthey're\b", "they are"),
    (r"\bthey'll\b", "they will"),
    (r"\bthey've\b", "they have"),
    (r"\bthey'd\b", "they would"),
    (r"\bhe's\b", "he is"),
    (r"\bshe's\b", "she is"),
    (r"\bit's\b", "it is"),
    (r"\bthat's\b", "that is"),
    (r"\bthere's\b", "there is"),
    (r"\bhere's\b", "here is"),
    (r"\bwhat's\b", "what is"),
    (r"\bwho's\b", "who is"),
    (r"\bwhere's\b", "where is"),
    (r"\bwhen's\b", "when is"),
    (r"\bwhy's\b", "why is"),
    (r"\bhow's\b", "how is"),
    (r"\bcan't\b", "can not"),
    (r"\bcannot\b", "can not"),
    (r"\bwon't\b", "will not"),
    (r"\bdon't\b", "do not"),
    (r"\bdoesn't\b", "does not"),
    (r"\bdidn't\b", "did not"),
    (r"\bisn't\b", "is not"),
    (r"\baren't\b", "are not"),
    (r"\bwasn't\b", "was not"),
    (r"\bweren't\b", "were not"),
    (r"\bhaven't\b", "have not"),
    (r"\bhasn't\b", "has not"),
    (r"\bhadn't\b", "had not"),
    (r"\bwouldn't\b", "would not"),
    (r"\bshouldn't\b", "should not"),
    (r"\bcouldn't\b", "could not"),
    (r"\bmustn't\b", "must not"),
    (r"\blet's\b", "let us"),
]

_STOPWORDS = frozenset(
    {
        "a", "about", "above", "after", "again", "against", "all", "am", "an",
        "and", "any", "are", "as", "at", "be", "because", "been", "before",
        "being", "below", "between", "both", "but", "by", "can", "could",
        "did", "do", "does", "doing", "down", "during", "each", "few", "for",
        "from", "further", "had", "has", "have", "having", "he", "her", "here",
        "hers", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its",
        "itself", "just", "me", "more", "most", "my", "no", "nor", "not", "now",
        "of", "off", "on", "once", "only", "or", "other", "our", "out", "over",
        "own", "same", "she", "so", "some", "such", "than", "that", "the",
        "their", "them", "then", "there", "these", "they", "this", "those",
        "through", "to", "too", "under", "until", "up", "very", "was", "we",
        "were", "what", "when", "where", "which", "while", "who", "whom", "why",
        "will", "with", "would", "you", "your", "yours", "yourself",
        "yourselves", "himself", "herself", "itself", "ourselves", "themselves",
        "please", "thanks", "thank", "okay", "ok", "uh", "um", "like",
    },
)

_STEM_EXCEPTIONS = {
    "was": "was",
    "has": "have",
    "does": "do",
    "goes": "go",
    "made": "make",
    "said": "say",
    "built": "build",
    "got": "get",
    "went": "go",
    "read": "read",
    "people": "person",
    "children": "child",
    "men": "man",
    "women": "woman",
    "teeth": "tooth",
    "feet": "foot",
    "mice": "mouse",
    "better": "good",
    "best": "good",
    "worse": "bad",
    "worst": "bad",
    "saw": "see",
    "told": "tell",
}

_ING_E = {
    "mak": "make",
    "tak": "take",
    "giv": "give",
    "hav": "have",
    "writ": "write",
    "rid": "ride",
    "us": "use",
    "lov": "love",
    "com": "come",
    "mov": "move",
    "liv": "live",
    "danc": "dance",
    "sing": "sing",
    "bring": "bring",
    "think": "think",
    "drink": "drink",
    "ring": "ring",
    "sink": "sink",
}


def expand_contractions(text: str) -> str:
    for pattern, repl in _CONTRACTIONS:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    return text


def normalize(text: str) -> str:
    text = text.lower().strip()
    text = expand_contractions(text)
    text = re.sub(r"\s+", " ", text)
    return text


def tokenize(text: str) -> list[str]:
    return WORD_RE.findall(text.lower())


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in _STOPWORDS]


def _undouble(word: str) -> str:
    if len(word) >= 2 and word[-1] == word[-2] and word[-1] not in "aeiouy":
        return word[:-1]
    return word


def stem(word: str) -> str:
    w = word.lower()
    if len(w) <= 3:
        return w
    if w in _STEM_EXCEPTIONS:
        return _STEM_EXCEPTIONS[w]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("sses"):
        return w[:-2]
    if w.endswith(("ches", "shes", "xes", "zes", "oes")):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if w.endswith("ing") and len(w) > 5:
        base = _undouble(w[:-3])
        return _ING_E.get(base, base)
    if w.endswith("ed") and len(w) > 4:
        if w[-2] == "e":
            return w[:-1]
        base = _undouble(w[:-2])
        return base
    return w


def sentence_split(text: str) -> list[str]:
    parts = SENTENCE_SPLIT_RE.split(text)
    out = [p.strip() for p in parts if p.strip()]
    return out or [text.strip()]


def _levenshtein_bounded(a: str, b: str, limit: int) -> int:
    """Levenshtein distance, returning limit+1 once it exceeds limit."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i] + [0] * len(b)
        best = current[0]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            current[j] = min(
                current[j - 1] + 1,
                previous[j] + 1,
                previous[j - 1] + cost,
            )
            if current[j] < best:
                best = current[j]
        if best > limit:
            return limit + 1
        previous = current
    return previous[-1]


def _best_spelling_match(word: str, vocabulary: dict) -> str | None:
    max_d = 1 if len(word) <= 5 else 2
    best = None
    best_d = max_d + 1
    first = word[0]
    for candidate in vocabulary:
        if len(candidate) < len(word) - max_d or len(candidate) > len(word) + max_d:
            continue
        if candidate[0] != first:
            continue
        d = _levenshtein_bounded(word, candidate, max_d)
        if d < best_d:
            best_d = d
            best = candidate
            if d == 1:
                return best
    return best if best_d <= max_d else None


def correct_spelling(text: str, vocabulary: dict) -> str:
    """Correct obvious typos using the learned vocabulary (first-letter locked)."""
    tokens = tokenize(text.lower())
    fixed = []
    for token in tokens:
        if (
            len(token) < 3
            or token.isdigit()
            or token in vocabulary
            or token in _STOPWORDS
        ):
            fixed.append(token)
            continue
        candidate = _best_spelling_match(token, vocabulary)
        fixed.append(candidate if candidate else token)
    return " ".join(fixed)


def similarity(a: str, b: str) -> float:
    """Blended cosine / jaccard / containment similarity over stemmed content tokens."""
    ca = Counter(stem(t) for t in content_tokens(a))
    cb = Counter(stem(t) for t in content_tokens(b))
    if not ca or not cb:
        return 0.0

    inter = sum((ca & cb).values())
    if inter == 0:
        return 0.0

    union = sum((ca | cb).values())
    dot = inter
    norm_a = math.sqrt(sum(v * v for v in ca.values()))
    norm_b = math.sqrt(sum(v * v for v in cb.values()))
    cos = dot / (norm_a * norm_b) if norm_a and norm_b else 0.0
    jac = inter / union if union else 0.0
    containment = inter / min(sum(ca.values()), sum(cb.values()))

    return max(cos, 0.55 * jac + 0.45 * containment)


def is_question(text: str) -> bool:
    t = normalize(text).strip(" .!?")
    if not t:
        return False
    if "?" in text:
        return True
    words = tokenize(t)
    if not words:
        return False
    if words[0] in QUESTION_STARTERS:
        return True
    if words[0] in QUESTION_VERBS and len(words) >= 2:
        return True
    if len(words) >= 2 and words[0] in AUXILIARY_STARTS and words[1] in QUESTION_PRONOUNS:
        return True
    return False


def strip_articles(text: str) -> str:
    text = normalize(text)
    text = re.sub(r"^(?:the|a|an)\s+", "", text)
    text = re.sub(r"\s+(?:the|a|an)$", "", text)
    return text.strip()


def display_text(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    return text[0].upper() + text[1:]
