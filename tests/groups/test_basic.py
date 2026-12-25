import re

from ents import BasicStats

from ents_mcp.analysis import Analysis, Options, clean
from ents_mcp.groups.basic import BASIC_DISTRIBUTIONS, BASIC_STATS, basic_group
from ents_mcp.tools import analyze_text

TEXT = "Every cloud has a silver lining, said Mr. Smith, and the cloud passed. How nice, 3 km!"


def test_basic_group():
    expected = BasicStats(TEXT, normalize=True).get_stats()
    stats, warnings = basic_group(Analysis(TEXT))
    assert warnings == []
    assert list(stats) == list(BASIC_STATS)
    assert set(BASIC_STATS) == set(BasicStats.stats_desc)
    for name, item in stats.items():
        assert item["value"] == clean(expected[name])
        assert item.get("share") == clean(expected.get("p" + name[1:]))
    assert stats["n_unique_words"] == {
        "value": 16,
        "share": 0.9412,
        "description": "Unique words, case ignored; share of all words",
    }
    assert list(stats["letters_entropy"]) == ["value", "description"]


def test_words_without_vowels():
    """The words the description of n_words names have no syllables, the abbreviation has three"""
    silent, spelled = re.findall(r"\(([^)]+)\)", BASIC_STATS["n_words"])
    assert basic_group(Analysis(silent))[0]["n_syllables"]["value"] == 0
    assert basic_group(Analysis(spelled))[0]["n_syllables"]["value"] == 3


def test_basic_thresholds():
    """The descriptions name the thresholds the values were computed with"""
    bs = BasicStats(TEXT)
    stats, _ = basic_group(Analysis(TEXT))
    assert stats["n_long_words"]["description"] == (
        f"Long words, {bs.long_word_letter_factor} or more letters; share of all words"
    )
    assert f"{bs.complex_syl_factor} or more syllables" in stats["n_complex_words"]["description"]
    assert f"1 to {bs.complex_syl_factor - 1} syllables" in stats["n_simple_words"]["description"]
    assert all("{" not in item["description"] for item in stats.values())


def test_tool_description_thresholds():
    """The tool description is static, so its thresholds are checked against enTS"""
    bs = BasicStats(TEXT)
    assert f"long ({bs.long_word_letter_factor} or more letters)" in analyze_text.__doc__
    assert f"complex ({bs.complex_syl_factor} or more syllables)" in analyze_text.__doc__


def test_basic_distributions():
    stats, _ = basic_group(Analysis(TEXT, Options(distributions=True)))
    assert stats["c_letters"]["value"] == {
        "0": 1,
        "1": 1,
        "2": 2,
        "3": 4,
        "4": 2,
        "5": 4,
        "6": 3,
    }
    assert stats["c_syllables"]["value"] == {"0": 2, "1": 11, "2": 3, "3": 1}
    assert stats["c_punctuations"]["value"] == {"comma": 3, "period": 2, "exclamation": 1}
    assert not BASIC_DISTRIBUTIONS.keys() & basic_group(Analysis(TEXT))[0].keys()
