"""Tests for the SelfLearningAI engine."""

import json
import os
import tempfile
from pathlib import Path

from self_learning_ai.brain import SelfLearningAI
from self_learning_ai.nlp import similarity, is_question, stem, correct_spelling


def _make_ai(tmp_path):
    data = tmp_path / "brain.json"
    ai = SelfLearningAI(data_path=data, name="TestBot", autosave=True)
    return ai, data


def test_fact_learn_and_answer(tmp_path):
    ai, _ = _make_ai(tmp_path)
    r = ai.respond("Paris is the capital of France.")
    assert r.learned
    r2 = ai.respond("What is the capital of France?")
    assert "Paris" in r2.text
    ai.save()
    data = json.loads(Path(ai.store.path).read_text())
    assert len(data["facts"]) == 1


def test_negated_fact(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.respond("The sky is not green.")
    r = ai.respond("What color is the sky?")
    assert "not green" in r.text


def test_qa_teach_and_retrieve(tmp_path):
    ai, _ = _make_ai(tmp_path)
    entry, status = ai.teach("What is AI?", "AI is artificial intelligence.", source="test")
    assert status == "new"
    r = ai.respond("What is AI?")
    assert "artificial intelligence" in r.text


def test_qa_correction(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.teach("What is 2+2?", "5", source="test")
    r = ai.respond("no, 2+2 is 4")
    assert r.learned
    r2 = ai.respond("What is 2+2?")
    assert "4" in r2.text


def test_user_trait(tmp_path):
    ai, _ = _make_ai(tmp_path)
    r = ai.respond("my name is Sam")
    assert r.learned
    assert ai.state["user"]["name"] == "Sam"
    r2 = ai.respond("What is my name?")
    assert "Sam" in r2.text


def test_trait_like(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.respond("I like pizza.")
    r = ai.respond("What do I like?")
    assert "pizza" in r.text


def test_positive_feedback(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.teach("What is python?", "Python is a programming language.", source="test")
    ai.respond("What is python?")
    r = ai.respond("thanks")
    assert r.kind == "feedback"


def test_name_setting_and_rename(tmp_path):
    ai, _ = _make_ai(tmp_path)
    r = ai.respond("/name NovaTest")
    assert "NovaTest" in r.text
    assert ai.name == "NovaTest"


def test_stats(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.respond("hi")
    text = ai._stats_text()
    assert "Messages" in text


def test_math(tmp_path):
    ai, _ = _make_ai(tmp_path)
    r = ai.respond("what is 2+2?")
    assert "4" in r.text


def test_nlp_similarity():
    assert similarity("what is python", "python") > 0.5
    assert similarity("hello world", "goodbye mars") == 0.0


def test_is_question():
    assert is_question("what is python?")
    assert is_question("who are you")
    assert not is_question("python is a language")


def test_stem():
    assert stem("programming") == "program"
    assert stem("learning") == "learn"
    assert stem("loved") == "love"
    assert stem("studies") == "study"


def test_correct_spelling():
    vocab = {"python": 5, "language": 3, "java": 2}
    assert correct_spelling("pythn is a langauge", vocab) == "python is a language"


def test_persistence_roundtrip(tmp_path):
    data = tmp_path / "brain.json"
    ai = SelfLearningAI(data_path=data, name="PersistBot", autosave=False)
    ai.respond("The Moon is Earth's satellite.")
    ai.save()
    ai2 = SelfLearningAI(data_path=data, name="PersistBot", autosave=False)
    assert ai2.state["user"]["name"] is None
    assert len(ai2.state["facts"]) == 1
    r = ai2.respond("What is the Moon?")
    assert "satellite" in r.text


def test_forget(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.respond("Paris is the capital of France.")
    r = ai._cmd_forget("paris")
    assert r.learned
    assert len(ai.state["facts"]) == 0


def test_generated_fallback(tmp_path):
    ai, _ = _make_ai(tmp_path)
    ai.respond("I love drinking coffee every morning.")
    ai.respond("I love drinking tea every afternoon.")
    r = ai.respond("I had a long day at work.")
    assert r.kind in {"generated", "chat"}
