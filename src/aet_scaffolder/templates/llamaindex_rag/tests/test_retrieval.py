"""Verify LlamaIndex retrieval genuinely indexes documents without remote services."""
from itertools import product
import json
from string import ascii_lowercase, digits

import pytest

from app.knowledge import Document, load_documents
from app.retrieval import _STOPWORDS, retrieve


def test_retrieval_uses_keyword_content_and_preserves_source_identity():
    docs = [
        Document(id="returns", text="Return refunds are processed within 30 days."),
        Document(id="shipping", text="Packages ship in two business days."),
    ]
    results = retrieve("How does a return refund work?", docs, top_k=2)
    assert results
    assert results[0].id == "returns"


def test_unrelated_query_returns_no_results():
    docs = [Document(id="returns", text="Returns accepted after delivery.")]
    assert retrieve("astronomy supernova", docs, top_k=2) == []


def test_results_are_bounded_by_top_k():
    docs = [Document(id=f"policy-{i}", text=f"Sample returns apply to order {i}")
            for i in range(5)]
    assert len(retrieve("returns", docs, top_k=2)) <= 2


def test_native_keyword_index_cache_invalidates_on_document_change():
    from app.retrieval import _index_for_documents
    _index_for_documents.cache_clear()
    first_docs = [Document(id="unique-first", text="Rare saffron reminder")]
    assert retrieve("saffron", first_docs, top_k=1)
    before = _index_for_documents.cache_info()
    assert retrieve("saffron", list(first_docs), top_k=1)
    assert _index_for_documents.cache_info().hits == before.hits + 1
    new_docs = [Document(id="unique-second", text="Rare violet reminder")]
    hits = retrieve("violet", new_docs, top_k=1)
    assert hits and hits[0].id == "unique-second"
    assert _index_for_documents.cache_info().misses == before.misses + 1


def test_native_keyword_index_rejects_invalid_top_k():
    with pytest.raises(ValueError, match="top_k"):
        retrieve("returns", [Document("sample", "returns accepted")], 0)


@pytest.mark.parametrize(("question", "expected"), [
    ("refunds", "returns"),
    ("original payment method", "returns"),
    ("When is the help portal open?", "support"),
    ("delivery updates on the order status page", "shipping"),
])
def test_bundled_passages_are_searchable_beyond_their_opening_words(question, expected):
    hits = retrieve(question, load_documents(), top_k=3)
    assert hits and hits[0].id == expected


def test_last_term_of_densest_maximum_length_passage_is_searchable(tmp_path):
    # Two-character terms give the most distinct terms a 4,000-character passage can
    # hold. Unicode case variants matched by the tokeniser extend the ASCII pairs.
    alphabet = ascii_lowercase + digits + "\u017f\u0131"
    pairs = ("".join(pair) for pair in product(alphabet, repeat=2))
    terms = [pair for pair in pairs if pair not in _STOPWORDS][:1333]
    text = " ".join(terms).rjust(4000, "-")
    assert len(terms) == 1333 and len(text) == 4000
    corpus = tmp_path / "knowledge.jsonl"
    corpus.write_text(json.dumps({"id": "dense", "text": text}), encoding="utf-8")
    hits = retrieve(terms[-1], load_documents(corpus), top_k=1)
    assert [hit.id for hit in hits] == ["dense"]
