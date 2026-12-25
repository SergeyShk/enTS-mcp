import pytest
from ents import PhonStats

from ents_mcp.analysis import Analysis, clean
from ents_mcp.groups.phon import (
    JUNCTION_REASON,
    NO_SOUNDS_REASON,
    PHON_NOTES,
    PHON_REASONS,
    REPETITION_REASON,
    phon_group,
)


def test_phon_group(seeds):
    stats, warnings = phon_group(Analysis(seeds))
    ps = PhonStats(seeds)
    assert set(PHON_NOTES) | set(PHON_REASONS) <= set(PhonStats.stats_desc)
    assert {name: item["value"] for name, item in stats.items()} == {
        name: clean(value) for name, value in ps.get_stats().items()
    }
    for name, item in stats.items():
        assert item["description"].startswith(PhonStats.stats_desc[name])
    assert stats["mean_syllable_len"]["description"] == PhonStats.stats_desc["mean_syllable_len"]
    assert f"windows of {ps.window_len} words" in stats["alliteration"]["description"]
    assert warnings == []


@pytest.mark.parametrize(
    ("text", "name", "value"),
    [
        ("night", "p_vowels", 0.3333),
        ("thing", "p_voiceless", 0.3333),
        ("poet radio time", "hiatuses_per_word", 0.6667),
        ("the apple", "p_junction_hiatus", 1.0),
        ("next street", "p_junction_clusters", 1.0),
    ],
)
def test_phon_sounds(text, name, value):
    """The metrics count the sounds of the pronunciation, not the letters"""
    assert phon_group(Analysis(text))[0][name]["value"] == value


@pytest.mark.parametrize(
    ("text", "reasons"),
    [
        ("Yes", [JUNCTION_REASON, REPETITION_REASON]),
        ("Sun, sun, moon.\nSun", [JUNCTION_REASON]),
        ("123 456 789", [NO_SOUNDS_REASON, JUNCTION_REASON, REPETITION_REASON]),
    ],
    ids=["one-word", "no-junctions", "numbers"],
)
def test_phon_undefined(text, reasons):
    """The undefined metrics come with their reason: one word, no junctions, no sounds"""
    stats, warnings = phon_group(Analysis(text))
    warnings = [warning for warning in warnings if warning.startswith("Undefined")]
    assert [warning.split(" - ", 1)[1] for warning in warnings] == reasons
    undefined = {name for name, item in stats.items() if item["value"] is None}
    assert undefined == {name for name in stats if any(name in item for item in warnings)}


@pytest.mark.parametrize(("n_words", "expected"), [(99, 1), (100, 0)])
def test_phon_short_text(n_words, expected):
    """The indices of alliteration and assonance are not read on a text shorter than 100 words"""
    text = " ".join(["the cat sat on a mat"] * 17)
    _, warnings = phon_group(Analysis(" ".join(text.split()[:n_words])))
    assert len(warnings) == expected
    assert all(warning.names == ("alliteration", "assonance") for warning in warnings)


def test_phon_short_text_undefined():
    """An index without a value gets its reason only"""
    assert [warning.names for warning in phon_group(Analysis("Sun, moon."))[1]] == [
        ("p_junction_hiatus", "p_junction_clusters"),
        ("alliteration", "assonance"),
    ]
