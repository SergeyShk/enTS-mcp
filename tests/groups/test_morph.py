import pytest
from ents import MorphStats
from ents.constants import (
    MORPHOLOGY_MARKERS_BASE,
    MORPHOLOGY_MARKERS_DESC,
    MORPHOLOGY_STATS_DESC,
)

from ents_mcp.analysis import Analysis, clean
from ents_mcp.groups.morph import MARKER_BASES, MARKER_NOTES, morph_group


def test_morph_group(seeds):
    stats, warnings = morph_group(Analysis(seeds))
    ms = MorphStats(seeds)
    features = ms.get_stats(filter_none=True)
    assert list(stats) == [*features, *ms.get_markers()]
    for name, counts in features.items():
        value, share = stats[name]["value"], stats[name]["share"]
        assert value == {ms.value_desc(name, code): count for code, count in counts.items()}
        assert list(value.values()) == sorted(value.values(), reverse=True)
        assert share == {label: clean(count / len(ms.words)) for label, count in value.items()}
        assert stats[name]["description"].startswith(f"{ms.stats_desc[name]}: ")
    for name, share in ms.get_markers().items():
        assert stats[name]["value"] == clean(share)
        assert stats[name]["description"].startswith(
            f"{MORPHOLOGY_MARKERS_DESC[name]}, from 0 to 1"
        )
    assert set(features) == set(MORPHOLOGY_STATS_DESC)
    assert set(MARKER_NOTES) <= set(MORPHOLOGY_MARKERS_DESC)
    assert warnings == []


def test_morph_shares_compare_lengths(seeds):
    """The share compares texts of different lengths, where the number of words misleads"""
    whole = morph_group(Analysis(seeds))[0]["pos"]
    start = morph_group(Analysis(" ".join(seeds.split()[:40])))[0]["pos"]
    assert whole["value"]["Noun"] > start["value"]["Noun"]
    assert whole["share"]["Noun"] != start["share"]["Noun"]


@pytest.mark.parametrize(
    ("text", "bases"),
    [
        ("The dog wants to sleep.", ["adverbs"]),
        ("The old house by the river.", ["finite forms", "verb forms", "adverbs"]),
    ],
    ids=["no-adverbs", "no-verbs"],
)
def test_morph_undefined_by_base(text, bases):
    """The warning names the base that is missing, and the shares of another base stay"""
    stats, warnings = morph_group(Analysis(text))
    assert [warning.split(" - ", 1)[1] for warning in warnings] == [
        f"the text has no {base}, of which the share is taken" for base in bases
    ]
    assert (stats["p_infinitive"]["value"] is None) == ("verb forms" in bases)


def test_morph_without_verbs():
    stats, _ = morph_group(Analysis("The old house by the river."))
    assert stats["tense"]["value"] == stats["tense"]["share"] == {}


def test_morph_contractions():
    """The words of a contraction are counted apart: do, n't, touch, it"""
    stats, _ = morph_group(Analysis("Don't touch it."))
    assert sum(stats["pos"]["value"].values()) == 4
    assert stats["p_contracted"]["value"] == 0.5


def test_marker_bases():
    """Every base of the shares of enTS has a name for the warning"""
    assert set(MARKER_BASES) == set(MORPHOLOGY_MARKERS_BASE.values())
    for name, base in MORPHOLOGY_MARKERS_BASE.items():
        assert MORPHOLOGY_MARKERS_DESC[name].endswith(f" among the {MARKER_BASES[base]}")
