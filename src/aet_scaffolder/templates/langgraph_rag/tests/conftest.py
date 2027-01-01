"""Run every test on the bundled sample corpus, whichever documents the app uses."""
import pytest


@pytest.fixture(autouse=True)
def sample_corpus(monkeypatch):
    monkeypatch.setenv("AET_KNOWLEDGE_PATH", "data/knowledge.jsonl")
