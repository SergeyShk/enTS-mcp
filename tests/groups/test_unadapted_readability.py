from ents import UnadaptedReadabilityStats

from ents_mcp.analysis import NO_WORDS_WARNING, Analysis, clean
from ents_mcp.groups.unadapted_readability import UNADAPTED_NOTES, unadapted_readability_group

TEXT = "In 2026 the dog eats meat. The girl plays in the park."


def test_unadapted_readability_group():
    stats, warnings = unadapted_readability_group(Analysis(TEXT))
    urs = UnadaptedReadabilityStats(TEXT, filter_nums=True)
    assert list(stats) == list(urs.get_stats()) == list(UNADAPTED_NOTES)
    assert {name: item["value"] for name, item in stats.items()} == {
        name: clean(value) for name, value in urs.get_stats().items()
    }
    assert stats["gulpease"]["description"] == (
        "Gulpease index: Italian, by letters, 0 to 100 for most texts; the higher the easier "
        "the text"
    )
    assert "texts of one length" in stats["dickes_steiwer"]["description"]
    assert all("interpretation" not in item for item in stats.values())
    (warning,) = warnings
    assert warning.startswith(
        "The formulas of unadapted_readability were made for German and Italian"
    )


def test_unadapted_readability_numbers_only():
    expected = ({}, [NO_WORDS_WARNING.format(group="unadapted_readability")])
    assert unadapted_readability_group(Analysis("123 456")) == expected


def test_no_punctuation():
    """A text without periods has no sentences to measure"""
    warning = unadapted_readability_group(Analysis("cat dog " * 101))[1][-1]
    assert warning.startswith("The sentences have more than 100 words on average")
    assert set(warning.names) == set(UNADAPTED_NOTES)
