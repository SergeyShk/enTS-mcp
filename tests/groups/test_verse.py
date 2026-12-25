from ents import VerseStats
from ents.constants import VERSE_METERS, VERSE_STATS_DESC

from ents_mcp.analysis import UNDEFINED_PREFIX, Analysis, clean
from ents_mcp.groups.verse import (
    MAX_SCHEME,
    METER_REASON,
    NEAREST_METER,
    NO_LINES_REASON,
    VERSE_NOTES,
    stanza_scheme,
    verse_group,
)
from tests.conftest import SONNET, TYGER

UNDEFINED_METER = (
    f"{UNDEFINED_PREFIX}meter, n_feet, p_deviations, p_pyrrhics - "
    f"{METER_REASON.format(max_feet=8, min_feet=6)}; {NEAREST_METER}"
)


def test_verse_group():
    stats, warnings = verse_group(Analysis(SONNET))
    assert list(VERSE_NOTES) == list(VERSE_STATS_DESC)
    assert {name: stats[name]["value"] for name in VERSE_STATS_DESC} == {
        name: clean(value) for name, value in VerseStats(SONNET).get_stats().items()
    }
    for name in VERSE_STATS_DESC:
        assert stats[name]["description"].startswith(f"{VERSE_STATS_DESC[name]}: ")
    assert all(meter in stats["meter"]["description"] for meter in VERSE_METERS)
    assert (stats["meter"]["value"], stats["n_feet"]["value"]) == ("iambic", 5)
    assert stats["rhyme_schemes"]["value"] == {"ABABCDCDEFEFGG": 1}
    assert stats["rhymes"]["value"] == {"perfect": 12, "imperfect": 2}
    assert stats["strophes"]["value"] == {}
    assert stats["form"]["value"] == "Shakespearean sonnet"
    assert "at most 4 lines away" in stats["p_rhymed"]["description"]
    assert warnings == []


def test_verse_stanza_schemes():
    """The stanzas of one strophe share a scheme, though enTS letters the whole poem"""
    stats, _ = verse_group(Analysis(TYGER))
    assert VerseStats(TYGER).rhyme_schemes == ("AABB", "CCDD")
    assert stats["meter"]["value"] == "trochaic"
    assert stats["rhyme_schemes"]["value"] == {"AABB": 2}
    assert stats["strophes"]["value"] == {"quatrain": 2}


def test_stanza_scheme_alphabet():
    """A long stanza with all the letters of the alphabet, the last of them met again"""
    assert stanza_scheme("ZYXWVUTSRQPONMLKJIHGFEDCBA-A") == "ABCDEFGHIJKLMNOPQRSTUVWXYZ-Z"


def test_verse_prose(seeds):
    """Prose has no meter, and the warning says why"""
    stats, warnings = verse_group(Analysis(seeds))
    assert stats["meter"]["value"] is None
    assert stats["form"]["value"] is None
    assert warnings == [UNDEFINED_METER]


def test_verse_no_lines():
    """A text with letters but without English words has no lines"""
    stats, warnings = verse_group(Analysis("Ελλάδα"))
    assert stats["n_lines"]["value"] == 0
    assert warnings == [
        f"{UNDEFINED_PREFIX}meter, n_feet, p_deviations, p_pyrrhics, p_rhymed, p_masculine, "
        f"p_feminine, p_dactylic, form - {NO_LINES_REASON}"
    ]


def test_verse_long_scheme():
    """A scheme longer than MAX_SCHEME lines is cut with an ellipsis"""
    stats, _ = verse_group(Analysis("\n".join(["The curfew tolls the knell of parting day"] * 40)))
    assert stats["rhyme_schemes"]["value"] == {"A" * (MAX_SCHEME - 1) + "…": 1}
