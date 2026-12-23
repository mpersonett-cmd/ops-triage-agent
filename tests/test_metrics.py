import pytest

from ops_triage.evaluation.metrics import (
    accuracy,
    citation_hit_rate,
    confusion_matrix,
    macro_f1,
    per_class,
)

LABELS = ("a", "b", "c")
GOLD = ["a", "a", "a", "b", "b", "c"]
PRED = ["a", "a", "b", "b", "c", "c"]


def test_confusion_matrix():
    m = confusion_matrix(GOLD, PRED, LABELS)
    assert m == {
        "a": {"a": 2, "b": 1, "c": 0},
        "b": {"a": 0, "b": 1, "c": 1},
        "c": {"a": 0, "b": 0, "c": 1},
    }


def test_per_class_precision_recall_f1():
    s = per_class(GOLD, PRED, LABELS)
    # a: tp=2, predicted=2, actual=3
    assert s["a"].precision == pytest.approx(1.0)
    assert s["a"].recall == pytest.approx(2 / 3)
    assert s["a"].f1 == pytest.approx(0.8)
    # b: tp=1, predicted=2, actual=2
    assert (s["b"].precision, s["b"].recall, s["b"].f1) == pytest.approx((0.5, 0.5, 0.5))
    # c: tp=1, predicted=2, actual=1
    assert s["c"].precision == pytest.approx(0.5)
    assert s["c"].recall == pytest.approx(1.0)
    assert s["c"].f1 == pytest.approx(2 / 3)
    assert [s[x].support for x in LABELS] == [3, 2, 1]


def test_accuracy_and_macro_f1():
    assert accuracy(GOLD, PRED) == pytest.approx(4 / 6)
    assert macro_f1(GOLD, PRED, LABELS) == pytest.approx((0.8 + 0.5 + 2 / 3) / 3)


def test_macro_f1_skips_absent_labels():
    assert macro_f1(["a", "a"], ["a", "a"], LABELS) == pytest.approx(1.0)


def test_zero_division_is_zero():
    s = per_class(["a"], ["b"], LABELS)
    assert s["a"].precision == 0.0 and s["b"].recall == 0.0 and s["c"].f1 == 0.0


def test_length_and_label_validation():
    with pytest.raises(ValueError):
        accuracy(["a"], [])
    with pytest.raises(ValueError):
        confusion_matrix(["a"], ["z"], LABELS)


def test_citation_hit_rate():
    expected = [["KB-1"], ["KB-2", "KB-3"], [], ["KB-4"]]
    cited = [["KB-1", "KB-9"], ["KB-3"], ["KB-5"], []]
    # The empty-expectation row is excluded: 2 hits out of 3 eligible.
    assert citation_hit_rate(expected, cited) == pytest.approx(2 / 3)
    assert citation_hit_rate([[]], [["x"]]) == 0.0
