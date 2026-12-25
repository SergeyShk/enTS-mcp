import pytest
from ents import CohesionStats
from ents.constants import COHESION_STATS_DESC

from ents_mcp.analysis import UNDEFINED_PREFIX, Analysis, Options, clean
from ents_mcp.groups.cohesion import (
    COHESION_NOTES,
    CONNECTOR_NOTES,
    FEW_SENTS_REASON,
    ONE_PARAGRAPH_REASON as PARAGRAPH_REASON,
    OVERLAP_REASON,
    TEMPORAL_REASON,
    cohesion_group,
)

NO_NOUNS = "the text has no nouns"
NO_SENT_NOUNS = "the sentences of the text but the last two have no nouns"
ONE_PARAGRAPH_REASON = PARAGRAPH_REASON.format(paragraph="a line of the text")


def test_cohesion_group(seeds):
    stats, warnings = cohesion_group(Analysis(seeds))
    assert set(COHESION_NOTES) | set(CONNECTOR_NOTES) <= set(stats)
    assert {name: item["value"] for name, item in stats.items()} == {
        name: clean(value) for name, value in CohesionStats(seeds).get_stats().items()
    }
    for name, item in stats.items():
        assert item["description"].startswith(COHESION_STATS_DESC[name])
        assert item["description"].endswith(", from 0 to 1") == (name in COHESION_NOTES)
    assert stats["noun_overlap_para"]["description"] == (
        "Share of the nouns of a paragraph repeated in the next one: share of the nouns of "
        "a paragraph (a line of the text) repeated in the next paragraph, from 0 to 1"
    )
    assert warnings == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "The dog eats.",
            {OVERLAP_REASON: 8, FEW_SENTS_REASON: 3, ONE_PARAGRAPH_REASON: 3, TEMPORAL_REASON: 3},
        ),
        (
            "He left. She came. We slept.",
            {NO_SENT_NOUNS: 1, ONE_PARAGRAPH_REASON: 3, NO_NOUNS: 1},
        ),
        (
            "He left.\nShe came.\nWe slept.",
            {
                NO_SENT_NOUNS: 1,
                "the paragraphs of the text but the last one have no nouns": 1,
                NO_NOUNS: 1,
            },
        ),
        (
            "The dog can swim. The dog may run. The dog must eat.",
            {ONE_PARAGRAPH_REASON: 3, TEMPORAL_REASON: 2},
        ),
        (
            "123 456 789",
            {
                OVERLAP_REASON: 8,
                FEW_SENTS_REASON: 3,
                ONE_PARAGRAPH_REASON: 3,
                NO_NOUNS: 1,
                "the text has no content words": 1,
                TEMPORAL_REASON: 3,
            },
        ),
    ],
    ids=["one-sentence", "no-nouns", "lines", "modals", "numbers"],
)
def test_cohesion_reasons(text, expected):
    """Every warning names the reason of its metrics"""
    stats, warnings = cohesion_group(Analysis(text))
    reasons = {}
    for warning in warnings:
        names, reason = warning.removeprefix(UNDEFINED_PREFIX).split(" - ", 1)
        reasons[reason] = len(names.split(", "))
        assert all(stats[name]["value"] is None for name in names.split(", "))
    assert reasons == expected


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("He was tired. However, he stayed.", ["inter", "adversative", "primary"]),
        ("He was tired. He, however, stayed.", ["intra", "adversative", "primary"]),
        ("When he came, she left.", ["intra", "temporal", "primary"]),
        ("Because it rained, he stayed.", ["inter", "causal", "primary"]),
        ("She slept while he read.", ["intra", "temporal", "primary"]),
        ("He eats fruit, for example, apples.", ["intra", "reformulative", "secondary"]),
    ],
)
def test_cohesion_connectors(text, names):
    """A connector counts by its place, class and kind, as the descriptions say"""
    stats, _ = cohesion_group(Analysis(text))
    found = {name for name in CONNECTOR_NOTES if name != "connectors" and stats[name]["value"] > 0}
    assert found == {f"connectors_{name}" for name in names}


def test_cohesion_blank_lines():
    """With blank_lines a paragraph is a part between blank lines: two lines of it are no pair"""
    text = (
        "The cat slept at the window.\nThe cat watched the street.\n\n"
        "The dog barked in the yard.\nThe dog ran."
    )
    lines, _ = cohesion_group(Analysis(text))
    blocks, _ = cohesion_group(Analysis(text, Options(blank_lines=True)))
    assert lines["noun_overlap_para"]["value"] == clean(CohesionStats(text).noun_overlap_para)
    assert blocks["noun_overlap_para"]["value"] == clean(
        CohesionStats(text, blank_lines=True).noun_overlap_para
    )
    assert lines["noun_overlap_para"]["value"] != blocks["noun_overlap_para"]["value"]
    description = blocks["noun_overlap_para"]["description"]
    assert "(a part of the text between blank lines)" in description
    _, warnings = cohesion_group(
        Analysis("The cat sleeps.\nThe cat eats.", Options(blank_lines=True))
    )
    assert any(
        "a paragraph is a part of the text between blank lines" in item for item in warnings
    )
