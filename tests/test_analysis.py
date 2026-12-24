import pytest
from ents import BasicStats

from ents_mcp.analysis import Analysis, Options, clean, stat, undefined_warnings


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.0061549, 0.006155),
        (1771.13, 1771.0),
        (-9.00333, -9.003),
        (float("nan"), None),
        (float("inf"), None),
        (float("-inf"), None),
        (7, 7),
        ("iambic", "iambic"),
        (None, None),
    ],
)
def test_clean(value, expected):
    assert clean(value) == expected


def test_stat():
    assert stat(1, "Words") == {"value": 1, "description": "Words"}
    item = stat(0.12345, "Share", share=0.56789, interpretation="low")
    assert item == {
        "value": 0.1235,
        "share": 0.5679,
        "interpretation": "low",
        "description": "Share",
    }
    assert list(item) == ["value", "share", "interpretation", "description"]
    assert stat(float("inf"), "Measure") == {"value": None, "description": "Measure"}


def test_undefined_warnings():
    stats = {"a": stat(float("nan"), "A"), "b": stat(1.0, "B"), "c": stat(float("inf"), "C")}
    assert undefined_warnings(stats, "reason") == ["Undefined on this text: a, c - reason"]
    assert undefined_warnings({"b": stat(1.0, "B")}, "reason") == []


def test_analysis():
    analysis = Analysis("The dog eats meat.")
    assert analysis.options == Options(
        distributions=False, reader_grade=None, norms_genre="fiction"
    )
    assert isinstance(analysis.basic, BasicStats)
    assert analysis.basic is analysis.basic
