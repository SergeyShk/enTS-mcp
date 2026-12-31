import pytest
from ents import LexicalStats
from ents.constants import LEXICAL_STATS_DESC
from ents.datasets import FreqDict

from ents_mcp.analysis import NO_WORDS_WARNING, Analysis, clean
from ents_mcp.groups.lexical import (
    CONTENT_NOT_FOUND_REASON,
    LEXICAL_NOTES,
    NOT_FOUND_REASON,
    lexical_group,
)
from ents_mcp.groups.verse import verse_group
from tests.conftest import CAT

DICT_STATS = [
    "coverage",
    "mean_ipm",
    "mean_ipm_content",
    "mean_log_ipm",
    "mean_log_ipm_content",
    "mean_range",
    "mean_dispersion",
    "surprisal",
    "perplexity",
]


def test_lexical_group(dicts):
    stats, warnings = lexical_group(Analysis(CAT))
    expected = LexicalStats(CAT, freq_dict=FreqDict(data_dir=dicts)).get_stats()
    assert list(LEXICAL_NOTES) == list(LEXICAL_STATS_DESC)
    assert {name: item["value"] for name, item in stats.items()} == {
        name: clean(value) for name, value in expected.items()
    }
    for name, item in stats.items():
        assert item["description"].startswith(f"{LEXICAL_STATS_DESC[name]}: ")
    assert "among the 10,000 most frequent lemmas" in stats["p_top10000"]["description"]
    assert stats["coverage"]["value"] == 1.0
    assert warnings == []


def test_lexical_without_dict(data_dir):
    """Without the dictionary the metrics by it are None, the bands and the shares are computed"""
    stats, warnings = lexical_group(Analysis(CAT))
    assert [name for name, item in stats.items() if item["value"] is None] == DICT_STATS
    assert stats["p_top1000"]["value"] == 0.6
    assert stats["lexical_density"]["value"] == 0.6
    assert stats["p_proper_nouns"]["value"] == 0.0
    (warning,) = warnings
    assert warning.startswith(
        "The frequency dictionary of Google Books Ngram is not downloaded: the metrics "
        f"{', '.join(DICT_STATS)} are not computed. The command ents-mcp download"
    )
    assert f"to the directory {data_dir}; run it with the variable ENTS_DATA_DIR=" in warning


NOT_FOUND = (
    "Undefined on this text: mean_ipm, mean_log_ipm, mean_range, mean_dispersion - "
    f"{NOT_FOUND_REASON}"
)
CONTENT_NOT_FOUND = (
    f"Undefined on this text: mean_ipm_content, mean_log_ipm_content - {CONTENT_NOT_FOUND_REASON}"
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Xyzzy plugh", [NOT_FOUND, CONTENT_NOT_FOUND]), ("of the", [CONTENT_NOT_FOUND])],
)
def test_lexical_undefined(dicts, text, expected):
    """The means without words found in the dictionary are undefined, the reason is a warning"""
    stats, warnings = lexical_group(Analysis(text))
    assert warnings == expected
    assert stats["coverage"]["value"] == (0.0 if len(expected) == 2 else 1.0)


@pytest.mark.parametrize("group", [lexical_group, verse_group])
def test_numbers_only(group):
    """Numbers are no words for lexical and verse: the group is empty, the call does not fail"""
    name = group.__name__.removesuffix("_group")
    assert group(Analysis("2020 5.5")) == ({}, [NO_WORDS_WARNING.format(group=name)])


def test_lexical_damaged_dict(damaged_dict):
    """A damaged dictionary does not fail the call: the metrics by the dictionary are None with a warning"""
    stats, warnings = lexical_group(Analysis(CAT))
    assert stats["coverage"]["value"] is None
    assert stats["p_top1000"]["value"] is not None
    assert "is damaged: the metrics coverage, mean_ipm" in warnings[0]
    assert "ents-mcp download --force" in warnings[0]


def test_lexical_value_error(dicts, monkeypatch):
    """A ValueError with a sound dictionary is an error, not a damaged dictionary"""

    def fail(self):
        raise ValueError("another error")

    monkeypatch.setattr(LexicalStats, "coverage", property(fail))
    with pytest.raises(ValueError, match="another error"):
        lexical_group(Analysis(CAT))
