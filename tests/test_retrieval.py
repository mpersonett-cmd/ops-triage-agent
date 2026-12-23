import pytest

from ops_triage.kb import Article, KBError, parse_article
from ops_triage.retrieval import BM25, tokenize


def _article(id_, title, body, tags=()):
    return Article(id=id_, title=title, category="other", body=body, tags=tuple(tags))


def test_tokenize_drops_stopwords_and_plurals():
    assert tokenize("How do I fix the Pods?") == ["fix", "pod"]


def test_bm25_ranks_the_matching_document_first():
    docs = [
        _article("A", "Terraform state lock", "force-unlock a stale lock"),
        _article("B", "DNS records", "create a cname record"),
        _article("C", "Pods crash", "crashloopbackoff logs previous"),
    ]
    hits = BM25(docs).search("stale terraform lock", k=3)
    assert hits[0].article.id == "A"
    assert all(h.score > 0 for h in hits)
    assert [h.article.id for h in hits] == ["A"]  # zero-score docs are excluded


def test_bm25_idf_prefers_rare_terms():
    docs = [
        _article("A", "common", "deploy deploy deploy"),
        _article("B", "common", "deploy rare"),
        _article("C", "common", "deploy"),
    ]
    hits = BM25(docs).search("rare deploy", k=1)
    assert hits[0].article.id == "B"


def test_bm25_ties_are_deterministic():
    docs = [_article("B", "x", "same words"), _article("A", "x", "same words")]
    assert [h.article.id for h in BM25(docs).search("same")] == ["A", "B"]


def test_bm25_requires_documents():
    with pytest.raises(ValueError):
        BM25([])


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Error acquiring the state lock", "KB-011"),
        ("pods stuck in ImagePullBackOff manifest unknown", "KB-007"),
        ("FATAL: sorry, too many clients already", "KB-018"),
        ("exceeded quota limits.memory", "KB-009"),
        ("504 gateway timeout from ingress", "KB-015"),
    ],
)
def test_real_kb_retrieval(articles, query, expected):
    assert BM25(articles).search(query, k=1)[0].article.id == expected


def test_kb_loads_and_is_sorted(articles):
    ids = [a.id for a in articles]
    assert ids == sorted(ids)
    assert 15 <= len(ids) <= 25


def test_parse_article_validates_front_matter():
    with pytest.raises(KBError):
        parse_article("no front matter here")
    with pytest.raises(KBError):
        parse_article("---\nid: X\ntitle: T\ncategory: nope\n---\nbody")
    a = parse_article("---\nid: X\ntitle: T\ncategory: ci\ntags: [a, b]\n---\nbody text")
    assert a.tags == ("a", "b") and a.body == "body text"
