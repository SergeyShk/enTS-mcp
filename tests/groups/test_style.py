import re
from collections import Counter
from pathlib import Path

import pytest
from ents import StyleStats
from ents.constants import STYLE_STATS_DESC

from ents_mcp.analysis import Analysis, clean
from ents_mcp.groups.style import MAX_WORDS, MIN_WORDS, STYLE_NOTES, STYLE_REASONS, style_group
from ents_mcp.prompts import officialese_review

ROOT = Path(__file__).parents[2]
NOTICE = (
    "Pursuant to the provisions of the regulation, and prior to the commencement of the program, "
    "the applicant shall utilize the attached form for the purpose of the notification of the "
    "agency. However, in the event that the form is not set forth in the annex, the agency is "
    "authorized to take action to ensure the completion of the review in a timely manner."
)


def test_style_group(seeds):
    stats, warnings = style_group(Analysis(seeds))
    ss = StyleStats(seeds)
    assert list(STYLE_NOTES) == list(STYLE_STATS_DESC)
    assert list(stats) == ["n_words", "top_words", "nausea_words", *STYLE_STATS_DESC]
    assert stats["n_words"]["value"] == len(ss.words) == 266
    assert stats["top_words"]["value"] == dict(Counter(ss.words).most_common(ss.top_n))
    assert stats["nausea_words"]["value"] == ss.nausea_words()
    metrics = {name: stats[name] for name in STYLE_STATS_DESC}
    assert {name: item["value"] for name, item in metrics.items()} == {
        name: clean(value) for name, value in ss.get_stats().items()
    }
    for name, item in metrics.items():
        assert item["description"].startswith(f"{STYLE_STATS_DESC[name]}: ")
    assert f"{ss.top_n} most frequent significant" in stats["academic_nausea"]["description"]
    assert all("{" not in item["description"] for item in stats.values())
    assert warnings == []


def test_verbal_noun_examples():
    """The nouns the note names are counted, all but the frequent nouns of other origins"""
    pairs = re.findall(r"\((\w+), (\w+)\)", STYLE_NOTES["verbal_nouns"])
    counted, derived, _, sifted = pairs
    text = "\n".join(f"The {noun} was there." for pair in pairs for noun in pair)
    found = style_group(Analysis(text))[0]["verbal_nouns"]["found"]
    assert set(found) == {*counted, *derived, *sifted}
    leave_out = f"{', '.join(sifted)}: leave them out"
    assert leave_out in officialese_review("The text.")
    assert leave_out in (ROOT / "plugins/ents/skills/ents/SKILL.md").read_text(encoding="utf-8")
    page = (ROOT / "docs/tools/analyze_text.md").read_text(encoding="utf-8")
    assert re.search(r"come from no verb \(«(\w+)»\)", page)[1] in sifted


@pytest.mark.parametrize(
    ("text", "interpretation"),
    [
        ("The dog eats meat.", "plain English"),
        (NOTICE, "longer than plain English advises"),
    ],
)
def test_style_norm(text, interpretation):
    """Only the mean length of a sentence is read: the SEO metrics have no norms for English"""
    stats, _ = style_group(Analysis(text))
    readings = {k: v["interpretation"] for k, v in stats.items() if "interpretation" in v}
    assert readings == {"mean_sentence_len": interpretation}


@pytest.mark.parametrize(
    ("text", "undefined"),
    [
        ("The dog eats meat.", ["zipf_naturalness"]),
        ("Yes, yes, yes.", ["zipf_naturalness", "verbal_nouns"]),
        ("John loves Mary.", ["zipf_naturalness", "verbal_nouns"]),
    ],
)
def test_style_undefined(text, undefined):
    """An undefined metric comes with the reason in a warning"""
    stats, warnings = style_group(Analysis(text))
    for name in undefined:
        assert stats[name]["value"] is None
    assert warnings[1:] == [
        f"Undefined on this text: {name} - {STYLE_REASONS[name]}" for name in undefined
    ]


@pytest.mark.parametrize(
    ("n_words", "expected"),
    [
        (MIN_WORDS - 1, [f"Words in the text: {MIN_WORDS - 1}, fewer than {MIN_WORDS}."]),
        (MIN_WORDS, []),
        (MAX_WORDS, []),
        (MAX_WORDS + 1, [f"Words in the text: {MAX_WORDS + 1}, more than {MAX_WORDS}."]),
    ],
)
def test_style_length(n_words, expected):
    """The SEO metrics are meant for texts of several hundred words"""
    text = "cat dog. " * (n_words // 2) + "cat" * (n_words % 2)
    _, warnings = style_group(Analysis(text))
    assert [w[: len(start)] for w, start in zip(warnings, expected, strict=True)] == expected


def test_style_no_punctuation():
    """A text without periods has no sentences to measure"""
    warning = style_group(Analysis("cat dog " * 101))[1][0]
    assert warning.startswith("The sentences have more than 100 words on average")
    assert warning.names == ("mean_sentence_len",)


def test_style_new_metric(monkeypatch):
    """A metric of a new version of enTS without a note of the server keeps the enTS description"""
    monkeypatch.setitem(StyleStats.stats_desc, "keyword_stuffing", "Keyword stuffing (%)")
    monkeypatch.setattr(StyleStats, "keyword_stuffing", 1.0, raising=False)
    stats, _ = style_group(Analysis("The dog eats meat."))
    assert stats["keyword_stuffing"] == {"value": 1.0, "description": "Keyword stuffing (%)"}


def test_style_officialese_markers():
    stats, _ = style_group(Analysis(NOTICE))
    assert stats["compound_prepositions"]["found"] == {
        "pursuant to": 1,
        "prior to": 1,
        "for the purpose of": 1,
    }
    assert stats["parentheticals"]["found"] == {"however": 1}
    assert stats["cliches"]["found"] == {
        "utilize": 1,
        "in the event that": 1,
        "set forth in": 1,
        "is authorized to": 1,
        "take action to": 1,
        "in a timely manner": 1,
    }
    assert "completion" in stats["verbal_nouns"]["found"]
    n_words = stats["n_words"]["value"]
    for name in ("compound_prepositions", "parentheticals", "cliches"):
        assert stats[name]["count"] == sum(stats[name]["found"].values())
        assert stats[name]["value"] == clean(100 * stats[name]["count"] / n_words)
    assert "found - the words and phrases found" in stats["cliches"]["description"]
    assert "count" not in stats["water"]


def test_style_found_top(monkeypatch):
    monkeypatch.setattr("ents_mcp.groups.style.TOP_FOUND", 2)
    stats, _ = style_group(
        Analysis("The decision, the decision, the decision, the payment, the approval.")
    )
    assert stats["verbal_nouns"]["count"] == 5
    assert stats["verbal_nouns"]["found"] == {"decision": 3, "payment": 1}
